#!/usr/bin/env python3
"""
Hydrogen line (1420.4 MHz) observation using the Virgo library.

Run inside the hline venv:
    source ~/venvs/hline/bin/activate
    python gnuradio/observe_virgo.py

Outputs are written to <repo>/out/:
    observation.dat   raw spectrometer output
    observation.png   plotted spectrum (after virgo.plot)

Edit LOCATION and POINTING for your site and target.
"""
from pathlib import Path
import virgo

# ---- EDIT THESE ----------------------------------------------------------
LAT_LON_ELEV = "0.0 0.0 0"         # "lat lon elev_m"  e.g. "22.28 114.17 50"
AZ_ALT       = "180.0 45.0"        # "az alt"  degrees (takes precedence over RA/Dec)
RA_DEC       = "0.0 0.0"           # fallback if AZ_ALT not used
DURATION_S   = 60                  # total observing time, seconds
# --------------------------------------------------------------------------

OUT_DIR   = Path(__file__).resolve().parents[1] / "out"
OBS_FILE  = str(OUT_DIR / "observation.dat")
PLOT_FILE = str(OUT_DIR / "observation.png")
OUT_DIR.mkdir(parents=True, exist_ok=True)

obs_parameters = {
    "dev_args":  "rtl=0",          # gr-osmosdr device string
    "rf_gain":   30,               # tuner gain (0..49, try 30-40)
    "if_gain":   0,
    "bb_gain":   0,
    "frequency": 1_420_400_000,    # HI line center
    "bandwidth": 2_400_000,        # 2.4 MS/s - RTL-SDR practical max
    "channels":  2048,             # FFT size -> ~1.17 kHz/bin
    "t_sample":  1.0,              # seconds per averaged spectrum row
    "duration":  DURATION_S,
    "loc":       LAT_LON_ELEV,
    "ra_dec":    RA_DEC,
    "az_alt":    AZ_ALT,
}

print(f"[+] Observing H-line for {DURATION_S}s at {obs_parameters['frequency']/1e6} MHz")
virgo.observe(obs_parameters=obs_parameters, obs_file=OBS_FILE)

print("[+] Observation complete. Plotting...")
virgo.plot(obs_parameters=obs_parameters,
           n=20, m=35,                 # median filter sizes (rows, cols)
           f_rest=1_420_405_751.768,   # HI rest frequency
           slope_correction=True,
           dB=True,
           obs_file=OBS_FILE,
           plot_file=PLOT_FILE)
print(f"[+] Saved plot to {PLOT_FILE}")
