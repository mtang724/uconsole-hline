# Hydrogen-Line Radio Astronomy on the ClockworkPi uConsole + AIO Extension

A complete, reproducible tutorial for turning a ClockworkPi uConsole (CM4) with
the HackerGadgets AIO extension board into a working 1420 MHz hydrogen-line
radio telescope using GNU Radio.

Author notes: written against the exact system this was set up on —
Debian 12 "bookworm", kernel 6.12.78-v8+, aarch64, GNU Radio 3.10.5.1,
gr-osmosdr 0.2.0, Virgo 3.8.2.

---

## 1. What you'll build

A receive-only radio telescope capable of detecting the 21 cm neutral-hydrogen
emission line at **1420.405751768 MHz** from the Milky Way. By the end of this
tutorial you will have:

- A working GNU Radio + RTL-SDR software stack on the uConsole.
- A long-integration Python script that averages tens of thousands of FFT
  frames to pull the weak H-line out of the noise floor.
- A higher-level Virgo-based workflow that plots sky position, expected
  velocity, and the observed spectrum.
- An isolated Python environment (`~/venvs/hline`) and a general-purpose
  Miniforge conda install (`~/miniforge3`) for future projects.

### Hardware bill of materials

| Item | Notes |
|------|-------|
| ClockworkPi uConsole (CM4 4 GB) | Host computer; confirmed `aarch64 / bookworm`. |
| HackerGadgets AIO extension board | Provides RTL2832U + R820T tuner, 0.1–1.74 GHz, bias-tee, TCXO, LoRa, GNSS, RTC, USB hub. |
| Antenna | Cantenna, horn, ~1 m offset dish with a 1420 MHz feed, or a helical. Bigger = narrower beam and more signal. |
| LNA (low-noise amplifier) | Mounted at the antenna. Noise figure <1 dB ideally. Examples: RAS 1420 MHz LNA, Nooelec H1 LNA, SPF5189Z-based. |
| Bandpass filter | Centered ~1420 MHz, rejects cellular and Wi-Fi out-of-band energy. Often integrated in the LNA. |
| Coax | RG-58 or better; short runs. |
| Bias-tee | The AIO board already has a 5 V bias-tee — use it to power the LNA over the coax. |

> **Important: the RTL-SDR is receive-only.** You cannot build an FMCW radar or
> transmit of any kind with this hardware alone. For that you need a TX-capable
> SDR such as HackRF, PlutoSDR, LimeSDR, or a standalone VCO/PLL chirp source.

---

## 2. System inventory (verified state)

Run these commands to confirm your system matches the reference setup:

```bash
uname -a                 # kernel + arch
cat /etc/os-release      # Debian 12 bookworm
cat /proc/device-tree/model   # Raspberry Pi Compute Module 4 Rev 1.1
lsusb                    # look for "RTL2838 DVB-T"
```

Expected lsusb line:

```
Bus 001 Device 003: ID 0bda:2838 Realtek Semiconductor Corp. RTL2838 DVB-T
```

If present under a different VID/PID, check your AIO board is seated properly
and the RTL-SDR jumper/switch (if any) is in the SDR position.

---

## 3. Install GNU Radio and gr-osmosdr

Debian ships recent GNU Radio in the standard repos; no third-party PPAs are
needed.

```bash
sudo apt update
sudo apt install -y gnuradio gnuradio-dev gr-osmosdr \
                    soapysdr-module-rtlsdr python3-pip
```

### 3.1 Known issue: `xtrx-dkms` failure

GNU Radio pulls in `xtrx-dkms` as a recommended package. It tries to build a
kernel module for the XTRX SDR hardware (which this setup does not use) and
**will fail** on the Pi kernel because DKMS targets the Debian stock kernel
(`6.1.0-*-arm64`) rather than the running Pi kernel (`6.12.78-v8+`).

The rest of GNU Radio installs successfully. Purge the broken module:

```bash
sudo apt purge -y xtrx-dkms
```

### 3.2 Verify the install

```bash
gnuradio-config-info --version    # expect 3.10.5.1 or newer
python3 -c "from gnuradio import gr; import osmosdr; print('ok', gr.version())"
```

Both commands should succeed with no tracebacks.

---

## 4. Verify the RTL-SDR dongle

### 4.1 Direct device access

```bash
rtl_eeprom
```

Expected output (abridged):

```
Found 1 device(s):
  0:  Generic RTL2832U OEM
Using device 0: Generic RTL2832U OEM
Detached kernel driver
Found Rafael Micro R820T tuner

Current configuration:
  Manufacturer:    HackerGadgets
  Product:         UC AIO Ext
  Serial number:   25072201
  ...
```

The *"Detached kernel driver / Reattached kernel driver"* messages are normal.
The Linux DVB-T driver (`dvb_usb_rtl28xxu`) claims the device on plug-in, and
librtlsdr detaches it on the fly. If you want to stop that dance permanently:

```bash
echo 'blacklist dvb_usb_rtl28xxu' | sudo tee /etc/modprobe.d/blacklist-rtl.conf
sudo modprobe -r dvb_usb_rtl28xxu
```

It is **not** required — everything works without it — so skip if you also use
the dongle as a DVB-T tuner for something else.

### 4.2 User-level permissions (already correct on this system)

The Debian `rtl-sdr` package installs udev rules in
`/usr/lib/udev/rules.d/60-librtlsdr0.rules` and `rtl-sdr.rules`, and your user
should be in the `plugdev` group:

```bash
groups        # expect to see "plugdev"
```

No `sudo` should be required for `rtl_test`, `rtl_eeprom`, etc.

---

## 5. Verify the GNU Radio → osmosdr → RTL-SDR path

Save this as `/tmp/gr_rtl_test.py`:

```python
#!/usr/bin/env python3
from gnuradio import gr, blocks
import osmosdr, numpy as np, sys

class tb(gr.top_block):
    def __init__(self):
        gr.top_block.__init__(self)
        self.src = osmosdr.source(args="numchan=1 rtl=0")
        self.src.set_sample_rate(2.048e6)
        self.src.set_center_freq(100e6)   # FM band, known-loud test target
        self.src.set_gain(30)
        self.head = blocks.head(gr.sizeof_gr_complex, 2_000_000)
        self.sink = blocks.vector_sink_c()
        self.connect(self.src, self.head, self.sink)

t = tb(); t.run()
data = np.array(t.sink.data())
if len(data) == 0:
    print("FAIL: no samples"); sys.exit(1)
pwr_db = 10*np.log10(np.mean(np.abs(data)**2) + 1e-12)
print(f"OK: {len(data)} samples, mean power {pwr_db:.1f} dBFS")
```

Run it:

```bash
python3 /tmp/gr_rtl_test.py
```

Expected output:

```
gr-osmosdr 0.2.0.0 (0.2.0) gnuradio 3.10.5.1
Using device #0 HackerGadgets UC AIO Ext SN: 25072201
Found Rafael Micro R820T tuner
OK: 2000000 samples, mean power -36.5 dBFS
```

If you get samples, the full chain works.

### 5.1 Launch the GUI flowgraph editor (optional)

```bash
gnuradio-companion
```

Requires an X display. On the uConsole desktop, drop an **RTL-SDR Source**
block, wire it to a **QT GUI Frequency Sink**, set sample rate 2.4e6, center
1.42e9, and run the flowgraph for a live spectrum.

---

## 6. Python environments

You have two independent Python environments for different jobs.

### 6.1 Miniforge (general-purpose conda)

Installed to `~/miniforge3`, initialized in `~/.bashrc`. Open a new shell and
`conda` is on PATH. Use this for unrelated projects — **do not** put GNU Radio
here; it would duplicate the system install.

```bash
conda --version
conda create -n myproject python=3.12    # example
```

### 6.2 `~/venvs/hline` — H-line Python environment

A `venv` created with `--system-site-packages` so it can import the
system-installed GNU Radio and `osmosdr`, and it adds Virgo + Astropy on top.

```bash
source ~/venvs/hline/bin/activate
python -c "import virgo, gnuradio, osmosdr; print('ok')"
deactivate
```

If you ever need to recreate it:

```bash
rm -rf ~/venvs/hline
python3 -m venv --system-site-packages ~/venvs/hline
~/venvs/hline/bin/pip install --upgrade pip
~/venvs/hline/bin/pip install astro-virgo
```

---

## 7. Antenna front-end chain

Signal path from sky to uConsole:

```
 antenna → LNA (at the antenna!) → bandpass filter → coax → RTL-SDR (bias-tee on)
```

Important points:

1. **LNA must be physically close to the antenna.** Coax loss before the LNA
   adds directly to the system noise temperature. 1 dB of coax loss before the
   LNA is 1 dB of signal you never get back. After the LNA, coax loss is
   mostly harmless.
2. **Bandpass filter after the LNA.** Its job is to keep strong out-of-band
   signals (cellular 1.8 GHz, GPS 1.575 GHz, Wi-Fi 2.4 GHz, pagers) from
   saturating the RTL-SDR's 8-bit ADC. Without it, gain compression will bury
   the H-line.
3. **Enable the bias-tee** to power the LNA over coax (saves a separate PSU).
   With osmosdr you pass the `bias=1` device argument:
   ```python
   osmosdr.source(args="numchan=1 rtl=0,bias=1")
   ```
   Only enable this if your LNA actually expects DC on the coax. Enabling it
   into a short will not damage the dongle (it is current-limited) but do
   check.
4. **Gain.** Start at RF gain 30–40. Too much gain and the front end
   compresses; too little and the quantization noise floor dominates. Sweep it
   once and pick the setting where noise power stops rising.

---

## 8. The two observation scripts

Both live in `~/hline/`.

### 8.1 `observe_gnuradio.py` — pure GNU Radio, no Virgo

This is the simpler and more transparent script. It:

1. Opens the RTL-SDR at 1420.4 MHz, 2.4 MS/s, RF gain 40.
2. Captures `duration × samp_rate` samples into a `blocks.head`.
3. Reshapes into FFT-sized chunks, runs an in-process FFT, squares to power.
4. Averages all frames to get a long-integration PSD.
5. Saves `psd.npy` (frequency + power arrays) and `psd.txt` (metadata).
6. Prints the peak bin within ±500 kHz of the HI rest frequency.

Run it:

```bash
python3 ~/hline/observe_gnuradio.py
```

Default duration is 60 seconds; edit `DURATION_S` at the top of the file.
The script has been smoke-tested: in a 3-second run it averaged ~1757 FFT
frames and saved output correctly (with no antenna connected, the peak is of
course just noise — it's a plumbing check, not an observation).

Plot the result:

```bash
python3 -c "
import numpy as np, matplotlib.pyplot as plt
f, p = np.load('/home/ming/hline/psd.npy')
plt.plot(f/1e6, 10*np.log10(p))
plt.axvline(1420.405751768, color='r', ls='--', label='HI rest')
plt.xlabel('MHz'); plt.ylabel('dB'); plt.legend()
plt.savefig('/home/ming/hline/psd.png')
print('wrote psd.png')
"
```

### 8.2 `observe_virgo.py` — high-level Virgo workflow

Virgo adds sky geometry (where is my beam pointed, what galactic longitude),
flux calibration hooks, and a built-in spectrum plotter.

Edit these three lines at the top of the file for your site and target:

```python
LAT_LON_ELEV = "22.28 114.17 50"     # your latitude, longitude, elevation [m]
AZ_ALT       = "180.0 45.0"          # where you're pointed, degrees (azimuth, altitude)
DURATION_S   = 60                    # bump to 300-600 for a real observation
```

Then run inside the hline venv:

```bash
source ~/venvs/hline/bin/activate
python ~/hline/observe_virgo.py
```

Outputs:
- `~/hline/observation.dat` — raw spectrometer dump
- `~/hline/observation.png` — median-filtered, slope-corrected spectrum plot

---

## 9. Planning your first real observation

### 9.1 Where to point

The hydrogen line is brightest toward the **Galactic plane**. Easy targets:

| Target | Galactic coordinates | Comments |
|--------|----------------------|----------|
| Cygnus X region | ℓ≈80°, b≈0° | Very bright; high in northern-hemisphere summer evenings. |
| Sagittarius A | ℓ=0°, b=0° | The galactic center; southern-hemisphere favored. |
| Anticenter | ℓ=180°, b=0° | Weaker but still detectable. |
| Cold sky reference | |b|>30° | For background subtraction. |

Use a planetarium app (Stellarium) to translate these into az/alt at your
location and time.

### 9.2 Integration time

Signal-to-noise grows as √t. A well-built system can see the HI bump in
~30 seconds on bright targets; weaker targets need 5–30 minutes. The
uConsole's CPU is the bottleneck for real-time processing, but the averaging
script is cheap — it just sums FFTs — so long integrations are fine.

### 9.3 Reference subtraction

A single spectrum will be dominated by the **bandpass shape** of your front
end, not the H-line. The trick is to take two spectra:

1. **ON**: pointed at the target (galactic plane).
2. **OFF**: pointed at cold sky (high galactic latitude), same total time.

Then plot `10*log10(ON / OFF)`. The bandpass cancels and the H-line bump
emerges. Virgo does this kind of calibration for you when you supply both
files; the pure-GNU-Radio script is simple enough that you can do it by hand
in a few lines of NumPy.

---

## 10. Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `usb_claim_interface error -6` | DVB-T kernel module holding the device. | Unplug/replug, or blacklist `dvb_usb_rtl28xxu` (§4.1). |
| `Kernel driver is active, blacklisting is recommended` (warning only) | Same as above, osmosdr detached it cleanly. | Ignore, or blacklist. |
| Spectrum is flat / featureless | No antenna signal, or LNA not powered. | Check bias-tee, LNA power, coax connections. |
| Spectrum has a single huge spike at DC | Normal RTL-SDR DC offset. | Ignore — it's at center frequency, not at 1420.4 MHz. |
| Spectrum heavily contaminated by broadband signals | Strong out-of-band RFI compressing the front end. | Add the bandpass filter, or reduce RF gain. |
| `rtlsdr_demod_write_reg failed` / `PLL not locked` on startup | Harmless startup chatter. | Ignore — the earlier device probe, not the actual tune. |
| GUI `gnuradio-companion` crashes on Qt | No X display, or Qt plugin missing. | Run from a desktop session, or use the Python scripts headlessly. |
| `externally-managed-environment` error from pip | Debian 12 PEP 668 protection. | Use the `~/venvs/hline` venv, not system pip. |

---

## 11. Going further

- **Better ADC**: the RTL-SDR's 8-bit ADC limits dynamic range. Upgrading to
  an Airspy Mini (12-bit) or SDRplay RSP1A is a noticeable step up.
- **Tracked mount**: a motorized alt-az mount (even a small equatorial) lets
  you drift-scan or do position switching reliably.
- **Drift-scan imaging**: hold the antenna fixed, let the sky rotate through
  the beam, and stack spectra vs. time to map galactic longitude.
- **TX-capable SDR** for active projects: HackRF One, ADALM-PlutoSDR,
  LimeSDR Mini, BladeRF. Required for FMCW radar, transmitters, repeaters,
  etc. — the RTL-SDR cannot transmit.

---

## 12. Reference: key file locations on this system

```
~/hline/observe_gnuradio.py     Pure GNU Radio long-integration PSD observer
~/hline/observe_virgo.py        Virgo-based high-level H-line observer
~/hline/psd.npy                 Smoke-test PSD output (overwritten on re-run)
~/hline/psd.txt                 Smoke-test metadata
~/venvs/hline/                  Python venv for Virgo + system GNU Radio
~/miniforge3/                   Miniforge conda install (unrelated projects)
/tmp/gr_rtl_test.py             End-to-end plumbing test
/usr/bin/gnuradio-companion     GRC GUI
/usr/bin/rtl_test rtl_sdr rtl_eeprom rtl_fm     librtlsdr tools
/usr/lib/udev/rules.d/60-librtlsdr0.rules       udev rule granting plugdev access
```

All commands in this tutorial have been verified end-to-end on this machine
during the install session.
