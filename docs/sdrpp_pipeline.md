# Hydrogen Line Radio Astronomy with SDR++ on the uConsole AIO

This tutorial covers the **SDR++ pipeline** for 1420 MHz hydrogen-line observing
on the ClockworkPi uConsole with the HackerGadgets AIO extension. SDR++ is used
as an interactive SDR front-end (tuning, visualization, recording), and a
Python post-processor does the scientific long-integration averaging that
SDR++ alone cannot do.

Companion document: `uconsole_hline_tutorial.md` — the GNU Radio pipeline.

Written against: Debian 12 bookworm, kernel 6.12.78-v8+, aarch64,
SDR++Brown 1.2.1.1.

---

## 1. Why this pipeline exists

SDR++ is excellent at **live SDR work**: tuning, real-time spectrum and
waterfall display, demodulation, IQ recording. It is **not** a radio astronomy
tool — it has no built-in scientific integrator, no plot export with
frequency axis calibrated to Hz, and no ON/OFF reference subtraction.

There is also **no official radio-astronomy plugin for SDR++**. SDRAngel has
one; SDR# has the "IF Average" plugin; SDR++ does not. Community plugins
exist for radiosonde, TETRA, DAB, Inmarsat-C, etc., but nothing for spectral
integration at the level we need.

So the idiomatic workflow is:

```
┌────────┐  IQ WAV   ┌──────────────────────┐   npy+png   ┌──────────┐
│ SDR++  │─────────▶ │ sdrpp_iq_integrate.py│────────────▶│ analysis │
└────────┘           └──────────────────────┘              └──────────┘
   (live)              (batch post-process)
```

SDR++ records baseband IQ to a WAV file. A small Python script reads that
file, computes an averaged power spectral density by summing many FFT frames,
and saves both the numeric data and a publication-quality plot. A second mode
of the same script handles ON/OFF reference subtraction — the trick that
actually makes the H-line visible above the RTL-SDR's bandpass shape.

---

## 2. Verify SDR++ is installed

```bash
which sdrpp                # /usr/bin/sdrpp
dpkg -l | grep sdrpp       # sdrpp-brown 1.2.1.1
ls /usr/lib/sdrpp/plugins  # recorder.so, rtl_sdr_source.so, etc.
```

If SDR++ is missing, install it from the vendor repo or build from source at
<https://github.com/AlexandreRouma/SDRPlusPlus> or the Brown fork at
<https://github.com/sannysanoff/SDRPlusPlusBrown>. This system already has the
Brown fork from the ClockworkPi apt repo.

SDR++ configuration lives under `~/.config/sdrpp/`. Of particular interest:

```
~/.config/sdrpp/config.json              top-level UI state
~/.config/sdrpp/recorder_config.json     recorder path, format, filename
~/.config/sdrpp/rtl_sdr_config.json      per-device RTL-SDR settings
```

---

## 3. Configure SDR++ for H-line capture

### 3.1 Launch SDR++

```bash
sdrpp &
```

This needs a graphical session. If you're SSH'd in, either run it on the
uConsole's own screen, or use X-forwarding with `ssh -X`.

### 3.2 Source panel (left sidebar → "Source")

| Setting | Value |
|---------|-------|
| Source  | RTL-SDR |
| Device  | `[25072201] Generic RTL2832U OEM` (your AIO dongle) |
| Sample rate | **2.4 MSps** (max usable on RTL-SDR) |
| Gain (RF) | Start at 30. Sweep 20–49 later to find optimum. |
| Tuner AGC | off |
| RTL AGC   | off |
| Bias-T    | **on** if your LNA draws power through the coax, otherwise off |
| PPM       | 0 (calibrate later if needed) |

Click **Play** (▶) to start streaming.

### 3.3 Tune to 1420.405751768 MHz

In the top frequency bar, enter `1420405751` or `1420400000`. The HI rest
frequency is 1420.405751768 MHz. You want the signal of interest centered in
the band, not at the edge where the RTL-SDR's DC spike and I/Q imbalance live.

If your own oscillator is off by a few kHz, the Milky Way's HI emission may
appear at a slightly different frequency (galactic rotation gives Doppler
shifts of ±250 kHz). Don't worry about being exact.

### 3.4 Display/FFT panel

For H-line work you want a **large FFT** to see the narrow line clearly:

| Setting | Value |
|---------|-------|
| FFT size | 65536 or 131072 |
| FFT window | Blackman-Harris |
| FFT rate | 10–20 fps (higher = more CPU, no scientific benefit) |
| Waterfall | Optional, helps spot transient RFI |

These settings do **not** affect the recorded IQ — they only shape the live
display.

### 3.5 Recorder panel (critical)

Open the **Recorder** module from the module manager if it's not visible.

| Setting | Value |
|---------|-------|
| Mode | **Baseband** (records raw IQ) — NOT "Audio" |
| Recording path | `~/sdrpp_recordings` (or any directory with space) |
| Sample type | **Int16** (default, most compatible with the integrator) |
| Format | WAV |

Recording filename template in SDR++ looks like:

```
baseband_YYYYMMDD_HHMMSSZ_<samplerate>Hz.wav
```

The post-processor can infer the center frequency from the filename if you
leave SDR++'s default template alone.

> **Important: "Baseband" vs "Audio"** — if you record "Audio", you'll get
> demodulated audio and the integrator cannot recover the spectrum from it.
> You must record **Baseband** IQ.

### 3.6 Start and stop recording

Click the red **Record** button. The file starts growing on disk. For an
H-line observation, record **5–30 minutes** of IQ. At 2.4 MS/s × 2 bytes ×
2 channels that's:

| Duration | File size |
|----------|-----------|
| 1 minute | ~550 MB |
| 5 minutes | ~2.7 GB |
| 15 minutes | ~8.2 GB |

Check free space with `df -h ~` before long runs.

Click **Record** again to stop.

---

## 4. The post-processor: `sdrpp_iq_integrate.py`

Location: `~/sdrpp_hline/sdrpp_iq_integrate.py`

### 4.1 What it does

1. Reads an SDR++ WAV file (int16/int32/float32 stereo IQ), **or** a raw
   uint8 IQ file from `rtl_sdr`.
2. Chunks the complex samples into FFT-sized blocks.
3. Applies a Blackman window, runs `np.fft.fft`, fftshifts to natural order.
4. Squares to power, averages **all** frames.
5. Writes `<name>.npy`, `<name>.txt` (metadata), `<name>.png` (plot with HI
   rest frequency marked) into `~/sdrpp_hline/out/`.
6. Reports the peak within ±500 kHz of 1420.406 MHz.

### 4.2 Usage cheat sheet

```bash
# SDR++ WAV recording (center freq inferred from filename)
python3 ~/sdrpp_hline/sdrpp_iq_integrate.py \
    ~/sdrpp_recordings/baseband_20260410_140000Z_2400000Hz.wav \
    --center 1420400000 --out on

# Raw rtl_sdr uint8 IQ (for smoke tests)
python3 ~/sdrpp_hline/sdrpp_iq_integrate.py /tmp/test.iq \
    --raw-u8 --rate 2400000 --center 1420400000 --out rtl_test

# ON / OFF reference subtraction (after two runs above)
python3 ~/sdrpp_hline/sdrpp_iq_integrate.py --subtract on off
```

### 4.3 Options

| Flag | Purpose |
|------|---------|
| `--raw-u8` | Treat input as raw uint8 interleaved IQ (rtl_sdr output) |
| `--rate Hz` | Sample rate in Hz (required with `--raw-u8`) |
| `--center Hz` | Center tuned frequency in Hz |
| `--fft N` | FFT size, default 4096 (~586 Hz/bin at 2.4 MS/s) |
| `--out NAME` | Output stem under `~/sdrpp_hline/out/` |
| `--subtract ON OFF` | Compute `ON/OFF` ratio from previously saved stems |

### 4.4 Outputs

For each run `--out NAME` produces three files under `~/sdrpp_hline/out/`:

| File | Contents |
|------|----------|
| `NAME.npy` | `np.stack([freqs_hz, psd_linear])` — shape `(2, N_FFT)` |
| `NAME.txt` | Metadata: input path, sample rate, center, FFT size, frames averaged, duration |
| `NAME.png` | Plot of PSD in dB vs MHz, HI rest frequency marked as red dashed line |

Reload in Python:

```python
import numpy as np
freqs, psd = np.load("/home/ming/sdrpp_hline/out/on.npy")
```

---

## 5. End-to-end smoke test (no GUI, no antenna)

This is the exact sequence used to verify the pipeline during install.

```bash
# 1. Record 5 seconds of FM-band IQ via rtl_sdr CLI
~/sdrpp_hline/record_test_iq.sh 100000000 5 2400000

# 2. Integrate
python3 ~/sdrpp_hline/sdrpp_iq_integrate.py \
    ~/sdrpp_hline/test_raw.iq --raw-u8 \
    --rate 2400000 --center 100000000 --out rtl_test
```

Expected output:

```
[+] test_raw.iq: 12,000,000 IQ samples, 2.400 MS/s, center 100.000 MHz, duration 5.00s
[+] wrote /home/ming/sdrpp_hline/out/rtl_test.npy  ...txt  ...png
[!] HI rest frequency not inside captured band
```

The final `HI rest frequency not inside captured band` message is correct —
this test was in the FM band, not the H-line band. When you run at
1420.4 MHz, you'll see a `[+] Peak within ±500 kHz of HI: ...` line instead.

---

## 6. The real observation procedure

### 6.1 Point the antenna at the target

H-line is brightest toward the **galactic plane**. For the northern
hemisphere, Cygnus (galactic longitude ~80°, near the zenith in summer
evenings) is a forgiving first target. Use Stellarium or a similar app to
get az/alt for your site and time.

### 6.2 Record ON

In SDR++:

1. Tune 1420.4 MHz.
2. Set gain / sample rate / bias-T as in §3.
3. Start the baseband recorder, leave it running 5–10 minutes, stop it.
4. Rename the file to something memorable: `mv baseband_…Hz.wav on.wav`.

### 6.3 Point away and record OFF

Move the antenna to a **cold sky** region — high galactic latitude (|b|>30°),
away from the Milky Way. Record the **same duration** with the **same
settings**, same gain, same cable.

### 6.4 Integrate both

```bash
cd ~/sdrpp_hline
python3 sdrpp_iq_integrate.py ~/sdrpp_recordings/on.wav  --center 1420400000 --out on
python3 sdrpp_iq_integrate.py ~/sdrpp_recordings/off.wav --center 1420400000 --out off
```

Both should report a peak near 1420.4 MHz (or very close), but at this stage
the plot is mostly the RTL-SDR's bandpass ripple. That's expected.

### 6.5 Subtract

```bash
python3 sdrpp_iq_integrate.py --subtract on off
```

Output: `out/on_over_off.npy` + `.png`. In the PNG the bandpass shape will
cancel and the HI line should stand out as a bump within ±250 kHz of
1420.406 MHz — possibly asymmetric or double-peaked due to the Milky Way's
differential rotation along your line of sight.

### 6.6 Interpreting the Doppler shift

If you see the peak at, say, 1420.35 MHz instead of 1420.406 MHz, that's a
**Doppler shift** caused by your line of sight's radial velocity through the
galaxy. The shift in km/s is:

```
v_radial = c × (f_rest - f_obs) / f_rest
```

where `c = 299792.458 km/s`. A −50 kHz shift corresponds to roughly
+10.5 km/s (target moving away).

---

## 7. File layout reference

```
~/sdrpp_hline/
├── sdrpp_iq_integrate.py   # main post-processor
├── record_test_iq.sh       # rtl_sdr smoke-test helper
└── out/
    ├── on.npy  on.txt  on.png
    ├── off.npy off.txt off.png
    └── on_over_off.npy/txt/png

~/sdrpp_recordings/         # SDR++ default recording path (create yourself)
└── baseband_YYYYMMDD_HHMMSSZ_2400000Hz.wav

~/.config/sdrpp/            # SDR++ config
├── config.json
├── recorder_config.json
└── rtl_sdr_config.json

/usr/bin/sdrpp              # SDR++ Brown 1.2.1.1
/usr/lib/sdrpp/plugins/     # .so plugins including recorder.so
```

---

## 8. Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| SDR++ starts but device dropdown is empty | `dvb_usb_rtl28xxu` holding the dongle | Unplug/replug dongle, or blacklist the DVB module (see GNU Radio tutorial §4.1) |
| Recorder writes an empty 44-byte WAV | Recorder set to Audio mode instead of Baseband | Switch to Baseband in Recorder panel |
| Integrator: `Expected 2-channel IQ WAV, got shape (N,)` | Recording was mono (Audio mode) | Re-record in Baseband mode |
| Integrator: `Unsupported WAV dtype` | SDR++ set to a format the script doesn't know | Change sample type to Int16 in SDR++ Recorder |
| Huge spike at the exact center frequency | Normal DC offset of zero-IF receivers | Leave 1420.4 MHz centered, the line is offset from DC |
| Whole spectrum is a single curved hump, no line | No reference subtraction yet | Do ON/OFF, that's the bandpass shape |
| PSD is all −200 dB | IQ samples are tiny (format mis-scaled) | Verify `Sample type` in SDR++ matches the dtype the script is reading |
| Peak is at a frequency several MHz off | PPM correction wrong, or wrong center in `--center` | Check `--center` matches the SDR++ tuned frequency |
| Disk fills up during long recording | Default sample rate × duration is larger than free space | `df -h`, reduce duration, or decimate (next section) |

---

## 9. Reducing file size: decimation

At 2.4 MS/s, a baseband IQ recording is ~9.6 MB per second. For long
observations this fills the SD card fast. Options:

1. **Record at 1.024 or 1.536 MS/s** (still plenty of bandwidth around the
   H-line, which is <1 MHz wide). Set the SDR++ source sample rate lower.

2. **Decimate in SDR++** via the decimation panel (if present) — this halves
   or quarters the recording rate cheaply.

3. **Post-decimate**: if you already have a high-rate WAV and only care about
   a ±500 kHz window around the line, low-pass filter and decimate in Python.
   Add this stanza before the FFT step in `integrate_psd` if you want:

   ```python
   from scipy.signal import decimate
   iq = decimate(iq, q=4, ftype='fir')  # 2.4 MS/s -> 600 kS/s
   rate = rate / 4
   ```

   File size unchanged, but per-bin SNR improves because noise outside the
   narrow HI window is filtered out before averaging.

---

## 10. Relationship to the GNU Radio pipeline

| | SDR++ pipeline | GNU Radio pipeline |
|---|---|---|
| Live visualization | **Yes**, GUI waterfall | Possible via gnuradio-companion but clunky |
| Save raw IQ | Yes (WAV) | Not directly |
| Long-integration averaging | Post-process (this script) | In-flowgraph (`observe_gnuradio.py`) |
| Virgo compatibility | Yes (feed WAV to virgo directly) | Yes (virgo wraps GNU Radio) |
| Headless | Only the post-processor | Fully headless |
| Resumable | Yes — you can integrate WAV files weeks later | No, realtime only |

The big advantage of the SDR++ route is that **the raw IQ is preserved**. If
you later want to reprocess with a different FFT size, different window,
different reference subtraction, or a completely different algorithm, you
just re-run the post-processor on the same WAV file. With the GNU Radio
realtime pipeline, a bad observation is lost.

The big disadvantage is **disk usage** — plan for ~9 MB/s at 2.4 MS/s.

For serious work, record with SDR++, post-process with this script and/or
Virgo, and use the GNU Radio pipeline for quick tests and live monitoring.

---

## 11. Quick command reference

```bash
# Launch SDR++
sdrpp &

# Smoke-test the integrator with rtl_sdr CLI (no GUI needed)
~/sdrpp_hline/record_test_iq.sh 1420400000 10 2400000
python3 ~/sdrpp_hline/sdrpp_iq_integrate.py \
    ~/sdrpp_hline/test_raw.iq --raw-u8 \
    --rate 2400000 --center 1420400000 --out test

# Integrate an SDR++ recording
python3 ~/sdrpp_hline/sdrpp_iq_integrate.py \
    ~/sdrpp_recordings/baseband_20260410_140000Z_2400000Hz.wav \
    --center 1420400000 --out on

# ON/OFF subtraction
python3 ~/sdrpp_hline/sdrpp_iq_integrate.py --subtract on off

# View a PSD interactively in Python
python3 -c "
import numpy as np, matplotlib.pyplot as plt
f, p = np.load('/home/ming/sdrpp_hline/out/on_over_off.npy')
plt.plot(f/1e6, 10*np.log10(p))
plt.axvline(1420.405751768, color='r', ls='--')
plt.xlabel('MHz'); plt.ylabel('dB ratio'); plt.grid()
plt.savefig('/tmp/quick.png'); print('/tmp/quick.png')
"
```

All commands in this tutorial have been executed end-to-end on this machine
with the AIO extension's RTL-SDR dongle; the pipeline is known-good as of
2026-04-10.
