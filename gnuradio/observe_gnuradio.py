#!/usr/bin/env python3
"""
Hydrogen line (1420.4 MHz) observation using pure GNU Radio + osmosdr.

No Virgo dependency — runs from the system Python.
Builds an averaged power spectral density (PSD) via long integration,
saves it to a .npy file, and prints the peak bin near 1420.4 MHz.

Run:
    python3 gnuradio/observe_gnuradio.py

Outputs are written to <repo>/out/psd.{npy,txt}. Tweak DURATION_S and N_FFT
below.
"""
from gnuradio import gr, blocks, fft
from gnuradio.fft import window
import osmosdr
import numpy as np
import time, sys, os
from pathlib import Path

# ---- knobs --------------------------------------------------------------
CENTER_FREQ = 1_420_400_000          # Hz
SAMP_RATE   = 2_400_000              # Hz (RTL-SDR practical max)
RF_GAIN     = 40                     # 0..49
N_FFT       = 4096                   # FFT bins => ~586 Hz/bin
DURATION_S  = 60                     # total integration time
OUT_DIR     = Path(__file__).resolve().parents[1] / "out"
OUT_PSD     = str(OUT_DIR / "psd.npy")
OUT_META    = str(OUT_DIR / "psd.txt")
# -------------------------------------------------------------------------

OUT_DIR.mkdir(parents=True, exist_ok=True)

TOTAL_SAMPLES = int(SAMP_RATE * DURATION_S)

class HLineObs(gr.top_block):
    def __init__(self):
        gr.top_block.__init__(self, "HLine Observer")
        self.src = osmosdr.source(args="numchan=1 rtl=0")
        self.src.set_sample_rate(SAMP_RATE)
        self.src.set_center_freq(CENTER_FREQ)
        self.src.set_freq_corr(0)
        self.src.set_gain_mode(False)          # manual gain
        self.src.set_gain(RF_GAIN)
        self.src.set_if_gain(0)
        self.src.set_bb_gain(0)
        self.src.set_bandwidth(0)

        self.head = blocks.head(gr.sizeof_gr_complex, TOTAL_SAMPLES)
        self.s2v  = blocks.stream_to_vector(gr.sizeof_gr_complex, N_FFT)
        self.fft  = fft.fft_vcc(N_FFT, True, window.blackmanharris(N_FFT), True, 1)
        self.mag2 = blocks.complex_to_mag_squared(N_FFT)
        self.sink = blocks.vector_sink_f(N_FFT)

        self.connect(self.src, self.head, self.s2v, self.fft, self.mag2, self.sink)

def main():
    tb = HLineObs()
    print(f"[+] Integrating {DURATION_S}s @ {SAMP_RATE/1e6:.2f} MS/s, "
          f"FFT={N_FFT}, bin={SAMP_RATE/N_FFT:.0f} Hz")
    t0 = time.time()
    tb.start()
    tb.wait()
    t1 = time.time()
    print(f"[+] Captured in {t1-t0:.1f}s")

    raw = np.array(tb.sink.data(), dtype=np.float32)
    n_frames = raw.size // N_FFT
    if n_frames == 0:
        print("FAIL: no FFT frames"); sys.exit(1)
    psd = raw[:n_frames*N_FFT].reshape(n_frames, N_FFT).mean(axis=0)

    # FFT bins are in natural order because fft.fft_vcc has shift=True
    freqs = CENTER_FREQ + (np.arange(N_FFT) - N_FFT/2) * (SAMP_RATE / N_FFT)

    np.save(OUT_PSD, np.stack([freqs, psd]))
    with open(OUT_META, "w") as f:
        f.write(f"center_freq_hz={CENTER_FREQ}\n")
        f.write(f"samp_rate_hz={SAMP_RATE}\n")
        f.write(f"n_fft={N_FFT}\n")
        f.write(f"n_frames_averaged={n_frames}\n")
        f.write(f"duration_s={DURATION_S}\n")
        f.write(f"rf_gain={RF_GAIN}\n")

    psd_db = 10*np.log10(psd + 1e-20)
    # Peak within +/-500 kHz of HI rest frequency
    hi_rest = 1_420_405_751.768
    mask = (freqs > hi_rest - 500e3) & (freqs < hi_rest + 500e3)
    if mask.any():
        local = psd_db[mask]
        lf = freqs[mask]
        k = int(np.argmax(local))
        print(f"[+] Peak near HI: {lf[k]/1e6:.4f} MHz at {local[k]:.1f} dB")
    print(f"[+] Averaged {n_frames} FFT frames -> {OUT_PSD}")
    print(f"[+] Metadata -> {OUT_META}")
    print("[+] Plot with:")
    print(f"    python3 -c \"import numpy as np, matplotlib.pyplot as plt; "
          f"f,p=np.load('{OUT_PSD}'); "
          f"plt.plot(f/1e6, 10*np.log10(p)); plt.xlabel('MHz'); "
          f"plt.ylabel('dB'); plt.axvline(1420.405751768,color='r',ls='--'); "
          f"plt.savefig('{OUT_DIR / 'psd.png'}'); print('psd.png')\"")

if __name__ == "__main__":
    main()
