# Hydrogen-Line Hardware Recommendations — ClockworkPi uConsole + AIO

Tailored to an existing uConsole + HackerGadgets AIO extension board (RTL2832U + R820T tuner, TCXO, 5 V bias-tee, SMA antenna input). Don't replace the SDR — it's already a good H-line receiver. Just add the RF front end.

---

## The three antenna options (pick one)

### Option A — Pyramidal horn antenna  *(recommended for uConsole portability)*

A ~40×40×50 cm horn built from aluminum sheet, copper foil, or even foil-covered cardboard. About **18–22 dBi** at 1420 MHz — enough to see the line clearly on Cygnus with a proper ON/OFF reference subtraction.

Why it's the best match for a uConsole-shaped use case:
- Compact enough to hand-point from a picnic table
- No moving parts, no alignment, no tripod drama
- Unambiguous beam direction — point at the sky, done
- Robust to field damage
- Flat-packs for transport if built in panels

**Cost:** ~$0–60 (DIY from aluminum sheet + rivets + SMA chassis connector), or a pre-made kit from MTM Scientific.

**Build guides:**
- Lichfield Radio Astronomy Observatory — full dimensions and photos: <https://www.astronomy.me.uk/how-to-build-a-horn-antenna-at-1420-mhz>
- Pictor Telescope beginner PDF with horn plans: <https://pictortelescope.com/Building_your_very_first_Radio_Telescope.pdf>
- MTM Scientific hydrogen line page (kit + components, US-based): <https://www.mtmscientific.com/hydrogen.html>

**Electrical detail:** a quarter-wave monopole probe ~53 mm long in the back wall of the horn, feeding an SMA chassis connector.

---

### Option B — RTL-SDR Blog Discovery Dish 65 cm + 1420 MHz feed  *(best performance, still portable)*

A 65 cm mesh dish that **breaks down for transport**, plus the dedicated 1420 MHz feed with a Qorvo QPL9547 LNA already integrated. Significantly outperforms any of the DIY options. Sets up on a standard camera tripod in a few minutes.

**Important:** with this option, **skip the SAWbird+ H1** — the Discovery Dish feed already has an integrated LNA and filter.

Best for:
- Clean, clearly-visible H-line on the first try
- Willingness to carry a 65 cm dish to an observing site (breaks down smaller)
- Future use for L-band weather satellites (GOES, NOAA L-band, Inmarsat) — same feed family covers those

**Cost:** ~$200 for the dish + 1420 MHz feed bundle.

**Where to buy:**
- Crowd Supply: <https://www.crowdsupply.com/krakenrf/discovery-dish>
- RTL-SDR Blog store (direct): <https://www.rtl-sdr.com/store>

---

### Option C — Coffee-can "cantenna"  *(cheapest, educational, marginal performance)*

A 10×15 cm tomato or coffee can with a 53 mm monopole probe inside. Gain is only ~8 dBi. You will see the HI bump on Cygnus after a long integration and ON/OFF subtraction, but the margin is thin and you will spend more time fighting the SNR than looking at the sky.

Best for:
- First-principles learning and understanding what the LNA is doing
- Zero-budget proof of concept before investing in Option A or B

**Cost:** ~$0 (parts you already have) + whatever you spend on an SMA chassis connector.

**Build guide:**
- RTL-SDR.com cereal-box H-line telescope: <https://www.rtl-sdr.com/a-hydrogen-line-telescope-made-from-cereal-boxes-and-an-rtl-sdr/>

---

## The LNA+filter — essential for Options A and C

### Nooelec SAWbird+ H1  *(skip this if using Option B)*

Integrated LNA + SAW bandpass filter tuned to 1420 MHz. ~0.5 dB noise figure, ~40 dB gain, 65 MHz passband.

Why it's a near-perfect match for your uConsole AIO setup:

| Property | Why it matters for this setup |
|---|---|
| **Bias-tee powered** | The AIO's 5 V bias-tee drives it directly over the same coax — no extra battery, no wall-wart |
| **SMA in / SMA out** | Matches the AIO's SMA-female connector, no adapter chain |
| **~0.5 dB NF, 40 dB gain** | Sets the system noise temperature at 1420 MHz — essentially as good as it gets at this price |
| **65 MHz SAW passband centered 1420 MHz** | Rejects cellular / GPS / WiFi, preventing 8-bit ADC compression |
| **Enclosed version is rugged** | Survives field use |

**Cost:** ~$65 (get the enclosed kit, not the "Barebones" version — $10 saved is not worth losing the enclosure for field work).

**Where to buy:**
- Official: <https://www.nooelec.com/store/sawbird-h1.html>
- Amazon (enclosed kit): <https://www.amazon.com/Nooelec-SAWbird-H1-Applications-Frequency/dp/B07XPV9RX2>

### Enabling the AIO bias-tee to power it

In GNU Radio / osmosdr, add `bias=1` to the device string:

```python
osmosdr.source(args="numchan=1 rtl=0,bias=1")
```

In SDR++, tick the **"Bias-T"** checkbox in the RTL-SDR source panel. (Currently `false` in your `~/.config/sdrpp/rtl_sdr_config.json` — turn on only after the SAWbird is physically connected.)

---

## Full bill of materials for each option

### Option A total (DIY horn + SAWbird)

| Item | Cost |
|---|---|
| Nooelec SAWbird+ H1 (enclosed kit) | ~$65 |
| Aluminum sheet + rivets + SMA chassis connector | ~$30 |
| 2× short SMA-M/SMA-M coax (15 cm and 50 cm) | ~$10 |
| **Total** | **~$105** |

Fits in a small camera bag alongside the uConsole. Runs on the uConsole battery via bias-tee. No external PSU, no tripod required.

### Option B total (Discovery Dish, premium all-in-one)

| Item | Cost |
|---|---|
| Discovery Dish 65 cm + 1420 MHz feed | ~$200 |
| Short SMA coax | ~$5 |
| Light camera tripod (if you don't have one) | ~$30 |
| **Total** | **~$235** |

Needs a tripod but sets up in minutes. Best data quality.

### Option C total (cantenna + SAWbird)

| Item | Cost |
|---|---|
| Nooelec SAWbird+ H1 | ~$65 |
| Can, monopole wire, SMA chassis connector | ~$5 |
| Short SMA coax | ~$5 |
| **Total** | **~$75** |

Educational, ultra-cheap, but expect marginal SNR.

---

## Connection diagram

For Options A and C (SAWbird route):

```
        Horn / cantenna
              │  (SMA)
              │  5-15 cm short coax (short because LNA must be near antenna)
              ▼
     ┌──────────────────┐
     │ Nooelec SAWbird+ │ ◄── powered by bias-tee DC over the NEXT cable
     │   H1 (LNA+SAW)   │
     └──────────────────┘
              │
              │  30-50 cm coax
              ▼
     ┌──────────────────┐
     │  uConsole AIO    │  bias-tee = ON, rf_gain ≈ 30-40
     │  RTL-SDR (SMA)   │
     └──────────────────┘
```

For Option B (Discovery Dish):

```
       Discovery Dish 65 cm
              │
              ▼
     ┌──────────────────────┐
     │  1420 MHz feed with  │  ◄── powered by bias-tee
     │  integrated Qorvo    │
     │  LNA + filter        │
     └──────────────────────┘
              │
              │  coax
              ▼
     ┌──────────────────┐
     │  uConsole AIO    │  bias-tee = ON
     │  RTL-SDR (SMA)   │
     └──────────────────┘
```

The **LNA must be physically close to the antenna**, not close to the SDR. Coax loss before the LNA adds directly to the system noise figure. After the LNA, cable loss is essentially free.

---

## What NOT to buy for this setup

- **Another SDR dongle.** Your AIO's R820T + TCXO is already solid — TCXO drift stability is actually better than most standalone RTL-SDR v3 dongles, which matters for long integrations. Upgrade only if you need 12-bit ADC for very low-SNR work.
- **A WiFi grid antenna (60×100 cm).** Works fine for a permanent backyard setup but is completely at odds with a handheld cyberdeck form factor.
- **A generic low-NF LNA without an integrated SAW filter.** Strong out-of-band RFI (cell towers at 1800 MHz, GPS at 1575 MHz, WiFi at 2400 MHz) will compress the RTL-SDR's 8-bit ADC and bury the H-line in intermodulation products. The filter is not optional.
- **HackRF / PlutoSDR / LimeSDR.** Receive-only H-line observation does not benefit from transmit capability, and these cost 3–5× more than your entire current setup. Only revisit these if you pick up a separate TX-based project like FMCW radar.

---

## Concrete recommendation for this uConsole

**If you want to get on the air cheaply and learn:** Option A (DIY horn + SAWbird+ H1, ~$105). Maximum portability, minimal spend, educational value, works.

**If budget is not the constraint and you want "clean data first try":** Option B (Discovery Dish, ~$235). Best performance, still transportable, opens the door to L-band weather satellites later.

**If you want to prove the concept for near-zero money before committing:** Option C (cantenna + SAWbird, ~$75). Temper your expectations on SNR.

---

## Reference to the rest of the setup

The scripts and configs from the earlier tutorials already support everything here. The only runtime change is **enabling the bias-tee** as shown in the section above, once the LNA/feed is physically connected.

Related documents in this directory:

- `uconsole_hline_tutorial.md` — GNU Radio pipeline (live, headless integration)
- `sdrpp_hline_tutorial.md` — SDR++ pipeline (record IQ, post-process)
- `hardware_recommendations.md` — this document
