#!/usr/bin/env python3
"""
Long-integration FFT averager for SDR++ IQ recordings.

Reads an IQ file (SDR++ WAV int16/int32/float32 stereo, OR raw uint8 IQ from
rtl_sdr), computes an averaged power spectral density by summing many FFT
frames, saves the result as .npy + .png, and reports the peak near the HI
rest frequency.

Usage:
    sdrpp_iq_integrate.py FILE [options]

Examples:
    # SDR++ WAV recording tuned at 1420.4 MHz
    sdrpp_iq_integrate.py ~/sdrpp_recordings/baseband_20260410_140000Z_2400000Hz.wav \
        --center 1420.4e6

    # rtl_sdr raw uint8 IQ test file
    sdrpp_iq_integrate.py /tmp/test.iq --raw-u8 --rate 2.4e6 --center 100e6

    # ON/OFF reference subtraction
    sdrpp_iq_integrate.py on.wav  --center 1420.4e6 --out on
    sdrpp_iq_integrate.py off.wav --center 1420.4e6 --out off
    sdrpp_iq_integrate.py --subtract on off
"""
from __future__ import annotations
import argparse, os, sys, re
from pathlib import Path
import numpy as np

HI_REST_HZ = 1_420_405_751.768
DEFAULT_FFT = 4096
DEFAULT_OUT_DIR = Path(__file__).resolve().parents[1] / "out"

# --- input readers --------------------------------------------------------

def read_wav_iq(path: Path) -> tuple[np.ndarray, float]:
    """Return (complex64 samples, samp_rate_hz) from an SDR++ WAV file."""
    from scipy.io import wavfile
    rate, data = wavfile.read(str(path))
    if data.ndim != 2 or data.shape[1] != 2:
        raise ValueError(f"Expected 2-channel IQ WAV, got shape {data.shape}")
    if data.dtype == np.int16:
        scale = 1.0 / 32768.0
    elif data.dtype == np.int32:
        scale = 1.0 / 2_147_483_648.0
    elif data.dtype == np.float32:
        scale = 1.0
    elif data.dtype == np.uint8:
        data = data.astype(np.int16) - 128
        scale = 1.0 / 128.0
    else:
        raise ValueError(f"Unsupported WAV dtype: {data.dtype}")
    iq = (data[:, 0].astype(np.float32) +
          1j * data[:, 1].astype(np.float32)) * scale
    return iq.astype(np.complex64), float(rate)

def read_raw_u8(path: Path) -> np.ndarray:
    """Raw interleaved uint8 IQ, as produced by rtl_sdr(1)."""
    buf = np.fromfile(str(path), dtype=np.uint8)
    if buf.size % 2:
        buf = buf[:-1]
    iq = (buf[0::2].astype(np.float32) - 127.5) / 127.5 \
       + 1j * (buf[1::2].astype(np.float32) - 127.5) / 127.5
    return iq.astype(np.complex64)

def guess_center_from_name(path: Path) -> float | None:
    """SDR++ names recordings like baseband_YYYYMMDD_HHMMSSZ_1420400000Hz.wav"""
    m = re.search(r"(\d+)\s*Hz", path.stem)
    return float(m.group(1)) if m else None

def guess_rate_from_name(path: Path) -> float | None:
    m = re.search(r"_(\d{6,})Hz", path.stem)
    return float(m.group(1)) if m else None

# --- core DSP -------------------------------------------------------------

def integrate_psd(iq: np.ndarray, n_fft: int) -> tuple[np.ndarray, int]:
    """Return (averaged PSD linear, n_frames) for complex IQ samples."""
    n_frames = iq.size // n_fft
    if n_frames == 0:
        raise ValueError(f"IQ too short: {iq.size} samples < FFT {n_fft}")
    iq = iq[: n_frames * n_fft].reshape(n_frames, n_fft)
    win = np.blackman(n_fft).astype(np.float32)
    iq = iq * win[np.newaxis, :]
    spec = np.fft.fftshift(np.fft.fft(iq, axis=1), axes=1)
    psd = (np.abs(spec) ** 2).mean(axis=0)
    return psd.astype(np.float32), n_frames

def freqs_for(center_hz: float, rate_hz: float, n_fft: int) -> np.ndarray:
    return center_hz + (np.arange(n_fft) - n_fft / 2) * (rate_hz / n_fft)

# --- plotting / output ----------------------------------------------------

def save_outputs(freqs, psd, out_stem: Path, meta: dict,
                 mark_hi: bool = True, title: str | None = None):
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    np.save(f"{out_stem}.npy", np.stack([freqs, psd]))
    with open(f"{out_stem}.txt", "w") as f:
        for k, v in meta.items():
            f.write(f"{k}={v}\n")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        psd_db = 10 * np.log10(psd + 1e-20)
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.plot(freqs / 1e6, psd_db, lw=0.7)
        ax.set_xlabel("Frequency (MHz)")
        ax.set_ylabel("Power (dB, relative)")
        ax.set_title(title or out_stem.name)
        ax.grid(True, alpha=0.3)
        if mark_hi and freqs.min() < HI_REST_HZ < freqs.max():
            ax.axvline(HI_REST_HZ / 1e6, color="red", ls="--",
                       lw=1, label="HI rest 1420.406 MHz")
            ax.legend()
        fig.tight_layout()
        fig.savefig(f"{out_stem}.png", dpi=120)
        plt.close(fig)
    except Exception as e:
        print(f"[!] plot skipped: {e}", file=sys.stderr)
    print(f"[+] wrote {out_stem}.npy  {out_stem}.txt  {out_stem}.png")

def report_hi_peak(freqs, psd, half_window_hz=500e3):
    if not (freqs.min() < HI_REST_HZ < freqs.max()):
        print("[!] HI rest frequency not inside captured band")
        return
    mask = (freqs > HI_REST_HZ - half_window_hz) & (freqs < HI_REST_HZ + half_window_hz)
    psd_db = 10 * np.log10(psd + 1e-20)
    k = int(np.argmax(psd_db[mask]))
    local_freq = freqs[mask][k]
    local_db   = psd_db[mask][k]
    print(f"[+] Peak within ±{half_window_hz/1e3:.0f} kHz of HI: "
          f"{local_freq/1e6:.4f} MHz @ {local_db:.1f} dB "
          f"(Δ={(local_freq-HI_REST_HZ)/1e3:+.1f} kHz)")

# --- subtract -------------------------------------------------------------

def subtract(on_stem: Path, off_stem: Path, out_stem: Path):
    f_on, p_on   = np.load(f"{on_stem}.npy")
    f_off, p_off = np.load(f"{off_stem}.npy")
    if f_on.shape != f_off.shape or not np.allclose(f_on, f_off):
        raise ValueError("ON and OFF frequency grids do not match")
    ratio = p_on / np.where(p_off == 0, 1e-20, p_off)
    save_outputs(f_on, ratio, out_stem,
                 meta={"mode": "on_over_off", "on": str(on_stem), "off": str(off_stem)},
                 title=f"{on_stem.name} / {off_stem.name}")
    report_hi_peak(f_on, ratio)

# --- CLI ------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="SDR++ WAV file or raw IQ")
    ap.add_argument("--raw-u8", action="store_true",
                    help="Treat input as raw uint8 IQ (rtl_sdr output)")
    ap.add_argument("--rate", type=float,
                    help="Sample rate Hz (required for --raw-u8)")
    ap.add_argument("--center", type=float,
                    help="Center frequency Hz (inferred from SDR++ filename if possible)")
    ap.add_argument("--fft", type=int, default=DEFAULT_FFT,
                    help=f"FFT size (default {DEFAULT_FFT})")
    ap.add_argument("--out", type=str,
                    help="Output stem (basename under <repo>/out/)")
    ap.add_argument("--subtract", nargs=2, metavar=("ON", "OFF"),
                    help="Instead of integrating, compute ON/OFF from two saved .npy stems")
    args = ap.parse_args()

    if args.subtract:
        on_stem  = DEFAULT_OUT_DIR / args.subtract[0]
        off_stem = DEFAULT_OUT_DIR / args.subtract[1]
        out_stem = DEFAULT_OUT_DIR / f"{args.subtract[0]}_over_{args.subtract[1]}"
        subtract(on_stem, off_stem, out_stem)
        return

    if not args.file:
        ap.error("file is required unless --subtract is used")
    path = Path(args.file).expanduser()
    if not path.is_file():
        ap.error(f"file not found: {path}")

    if args.raw_u8:
        if args.rate is None or args.center is None:
            ap.error("--raw-u8 requires --rate and --center")
        iq = read_raw_u8(path)
        rate = args.rate
        center = args.center
    else:
        iq, rate = read_wav_iq(path)
        center = args.center
        if center is None:
            center = guess_center_from_name(path)
            if center is None:
                ap.error("--center is required (could not infer from filename)")
            print(f"[i] inferred center freq from filename: {center/1e6:.3f} MHz")

    print(f"[+] {path.name}: {iq.size:,} IQ samples, {rate/1e6:.3f} MS/s, "
          f"center {center/1e6:.3f} MHz, duration {iq.size/rate:.2f}s")
    psd, n = integrate_psd(iq, args.fft)
    freqs = freqs_for(center, rate, args.fft)

    out_name = args.out or path.stem
    out_stem = DEFAULT_OUT_DIR / out_name
    save_outputs(freqs, psd, out_stem, meta={
        "input": str(path),
        "samp_rate_hz": rate,
        "center_hz": center,
        "fft": args.fft,
        "frames_averaged": n,
        "duration_s": iq.size / rate,
    })
    report_hi_peak(freqs, psd)

if __name__ == "__main__":
    main()
