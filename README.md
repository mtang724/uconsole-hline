# uconsole-hline

Hydrogen-line (1420 MHz / 21 cm) radio astronomy on a **ClockworkPi uConsole**
with the **HackerGadgets AIO extension** (RTL2832U + R820T tuner, TCXO,
5 V bias-tee, SMA antenna input).

Two complete, verified pipelines for observing the neutral-hydrogen emission
line of the Milky Way, plus hardware notes and a MIT licence.

## What's here

```
uconsole-hline/
├── docs/
│   ├── gnuradio_pipeline.md   Full tutorial for the GNU Radio pipeline
│   ├── sdrpp_pipeline.md      Full tutorial for the SDR++ pipeline
│   └── hardware.md            uConsole-specific hardware recommendations
├── gnuradio/
│   ├── observe_gnuradio.py    Pure GNU Radio long-integration PSD observer
│   └── observe_virgo.py       Higher-level observation using the Virgo library
└── sdrpp/
    ├── sdrpp_iq_integrate.py  Post-process SDR++ IQ WAV recordings
    └── record_test_iq.sh      rtl_sdr CLI helper for smoke-testing
```

## The two pipelines at a glance

| | GNU Radio pipeline | SDR++ pipeline |
|---|---|---|
| **Live visualization** | Clunky (gnuradio-companion) | Yes, GUI waterfall |
| **Save raw IQ** | No | Yes (WAV baseband) |
| **Long-integration averaging** | In-flowgraph, real time | Post-process on recorded IQ |
| **Headless** | Fully | Only the post-processor |
| **Reprocess later with different params** | No | Yes — WAV is preserved |
| **Disk usage** | Minimal | ~9.6 MB/s at 2.4 MS/s |
| **Recommended for** | Quick tests, live monitoring | Real observations you want to keep |

In practice: use **SDR++ to record** what you saw, and the **GNU Radio
script** for fast iteration and headless runs.

## Quick start

### Prerequisites

- Debian 12 bookworm on the uConsole (kernel 6.12.x, aarch64).
- `rtl-sdr` tools installed and the AIO dongle detected by `rtl_eeprom`.

### GNU Radio pipeline

```bash
sudo apt install -y gnuradio gnuradio-dev gr-osmosdr soapysdr-module-rtlsdr
sudo apt purge -y xtrx-dkms      # pulls in, fails to build against Pi kernel
python3 gnuradio/observe_gnuradio.py     # 60 s integration by default
```

Output goes to `~/hline/psd.npy` / `psd.txt` (or wherever the script is
configured). Plot with any matplotlib snippet — see `docs/gnuradio_pipeline.md`.

### SDR++ pipeline

```bash
sudo apt install -y sdrpp-brown   # or build from source
sdrpp &                           # configure RTL-SDR source + baseband recorder
# record an IQ WAV in SDR++...
python3 sdrpp/sdrpp_iq_integrate.py \
    ~/sdrpp_recordings/baseband_YYYYMMDD_HHMMSSZ_2400000Hz.wav \
    --center 1420400000 --out on
```

`ON/OFF` reference subtraction (the trick that actually makes the line
visible above the RTL-SDR's bandpass shape):

```bash
python3 sdrpp/sdrpp_iq_integrate.py --subtract on off
```

### Smoke test with no antenna

```bash
chmod +x sdrpp/record_test_iq.sh
./sdrpp/record_test_iq.sh 1420400000 5 2400000
python3 sdrpp/sdrpp_iq_integrate.py \
    ~/sdrpp_hline/test_raw.iq --raw-u8 \
    --rate 2400000 --center 1420400000 --out smoke_test
```

You should see `Peak within ±500 kHz of HI: ...` — this is the RTL-SDR's DC
offset, not real hydrogen. It confirms the plumbing works.

## Required RF front end

The RTL-SDR alone will **not** see the H-line. You need:

1. A **low-noise amplifier** at the antenna (≤0.6 dB NF) with an integrated
   **SAW bandpass filter** at 1420 MHz — the
   [Nooelec SAWbird+ H1](https://www.nooelec.com/store/sawbird-h1.html)
   is the obvious choice because it is powered by the AIO's 5 V bias-tee
   over coax.
2. An **antenna** with real aperture at 1420 MHz — a pyramidal horn, a
   parabolic dish with a matched feed, or (cheapest usable) a WiFi grid
   antenna detuned from 2.4 GHz.

See `docs/hardware.md` for three concrete options (DIY horn, Discovery Dish
all-in-one, budget cantenna) with build links and BOMs.

### Enabling the bias-tee to power the LNA

In the GNU Radio scripts, add `bias=1` to the osmosdr device args:

```python
osmosdr.source(args="numchan=1 rtl=0,bias=1")
```

In SDR++, tick **Bias-T** in the RTL-SDR source panel. Only turn it on
after the LNA is physically connected.

## Observation procedure in one paragraph

Point the antenna at the Galactic plane (Cygnus is the easy northern
target), record 5–10 minutes of baseband IQ with SDR++, move the antenna
to a cold-sky region (|b|>30°), record another 5–10 minutes with the same
settings, then run `sdrpp_iq_integrate.py --subtract on off`. The resulting
`on_over_off.png` will show the H-line as a bump within ±250 kHz of
1420.406 MHz. Bigger antenna + longer integration = clearer bump.

## License

MIT — see [LICENSE](LICENSE).

## Related reading

- Pictor Telescope beginner guide (PDF): https://pictortelescope.com/Building_your_very_first_Radio_Telescope.pdf
- Lichfield RAO horn antenna build: https://www.astronomy.me.uk/how-to-build-a-horn-antenna-at-1420-mhz
- RTL-SDR.com: cheap-and-easy H-line with WiFi grid + LNA: https://www.rtl-sdr.com/cheap-and-easy-hydrogen-line-radio-astronomy-with-a-rtl-sdr-wifi-parabolic-grid-dish-lna-and-sdrsharp/
- Virgo library: https://pypi.org/project/astro-virgo/
