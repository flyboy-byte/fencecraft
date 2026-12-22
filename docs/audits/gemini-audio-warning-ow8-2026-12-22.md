# Gemini: OW-8 audio warning loudness, pitch, and waterproof sounders, 2026-12-22

**Verdict:** Aim for **90–96 dB SPL at the cow's ear (~20 cm, i.e., 76–82 dB at 1 m)** at **2–4 kHz** (with room to sweep upward toward ~8 kHz, cattle's peak hearing sensitivity) — **PROPOSED (Gemini)**; two compact IP67 dynamic micro-speakers (`Same Sky CES-303206-240L40-67` and `CMS-405-158N-67`) meet that target from one Li-ion cell via a BTL Class-D amp, while 14 mm IP67 piezos and the Wio Tracker L1's onboard buzzer likely fall short.

**Commit:** `96e7e05` · **Reviewer:** Gemini · **Job:** OW-8 (`docs/outside-work.md:40`) · **Time spent:** ~20 min

## Coverage
| Area | Covered? | How (ran / read / skimmed) |
|---|---|---|
| Repo start files (`hardware/collar/README.md`, `firmware/docs/hardware-architecture.md`) | yes | read |
| Repo rules and scope (`AGENTS.md`, `docs/audits/README.md`, `docs/audits/TEMPLATE.md`, `docs/outside-work.md`) | yes | read |
| Free-field SPL distance scaling, BTL power, and Boersma (1997) wind-noise calculations | yes | ran (`python3`) |
| Cattle audiogram, wind noise, welfare thresholds, commercial collars | partly | read (secondary/indexed summaries; primary PDFs/patents not all opened) |
| Sounder and Class-D amp datasheets and distributor pricing | yes | read (manufacturer/distributor listings and datasheet summaries) |
| Physical measurement on Wio Tracker L1 or cow-collar mock-up | no | hardware not in hand; marked UNCHECKED |

## Findings (most severe first)

### F1. Pin budget and drive path assume a single-pin passive buzzer, not a loud collar sounder
- **Severity:** RISK
- **Evidence:** READ (`firmware/docs/hardware-architecture.md:56,59`), INFERRED
- **Where:** `firmware/docs/hardware-architecture.md:56` ("Brain board | Buzzer | 1 (+GND)") and `:59` ("buzzer PWM")
- **What's wrong:** An nRF52840 GPIO cannot drive either recommended class of loud sounder directly. A 4 Ω micro-speaker needs a BTL Class-D amplifier powered from VBAT (PWM/audio input + shutdown pin, e.g., `PAM8302A`), and a 12–28 Vp-p passive piezo needs a boost stage/inductor plus H-bridge.
- **How to see it:** Compare `firmware/docs/hardware-architecture.md:56` against the rated drive of any sounder capable of ~80–82 dB at 1 m (see sounder table below).
- **Smallest fix (proposal):** Hold the hardware change until the Wio buzzer is measured on arrival. If it falls short, update `firmware/docs/hardware-architecture.md` §3 to budget VBAT + audio/PWM + amp shutdown (1–2 GPIO pins) and add a `PAM8302A` (or equivalent) to `hardware/collar/bom.py`.
- **Assumptions:** Collar power stays 1-cell Li-ion nominal 3.7 V (3.2–4.2 V range).

### F2. `2–4 kHz` pitch claim is not recorded in either start file
- **Severity:** NOTE
- **Evidence:** READ
- **Where:** `docs/outside-work.md:40` ("Our tone is 2-4 kHz") vs `hardware/collar/README.md` and `firmware/docs/hardware-architecture.md`
- **What's wrong:** Neither start file states a tone frequency; `hardware/collar/README.md:23` leaves loudness open, and `firmware/docs/hardware-architecture.md:45` gives only "~82 dB at 1 m like the commercial units (welfare doc)".
- **How to see it:** Search both start files for `kHz` or `Hz` — no warning-tone frequency appears.
- **Smallest fix (proposal):** Once a target and sounder are chosen, record both dB (with measurement distance) and frequency band in `hardware/collar/README.md` and `firmware/docs/hardware-architecture.md`.
- **Assumptions:** Firmware cue pitch may live elsewhere in the repo; only the OW-8 start files were read per brief.

### F3. Wio Tracker L1 onboard buzzer is likely ~17 dB below Nofence (confirms README warning)
- **Severity:** RISK
- **Evidence:** READ (Seeed schematic snippet), RAN (distance math), UNCHECKED (test distance in snippet)
- **Where:** `hardware/collar/README.md:23` ("The L1's buzzer is a handheld part")
- **What's wrong:** The Seeed schematic snippet lists passive buzzer `E130XB-W-C30-110` on `Gpio1.00---Buz_pwm` rated **85 dB**. The test distance is not stated in that snippet; assuming standard handheld **10 cm**, that is **79.0 dB at 20 cm / 65.0 dB at 1 m** — **17 dB below** Nofence's 82 dB at 1 m.
- **How to see it:** Measure the ordered Wio L1 at 20 cm and 1 m indoors and in a breezy yard (see test plan below).
- **Smallest fix (proposal):** Confirm by measurement before redesigning; plan for an external IP67 sounder if it measures under ~76 dB at 1 m.
- **Assumptions:** 10 cm assumed as typical handheld-buzzer test distance until measured.

### F4. `Same Sky CPT-3095C-300` is sometimes listed as IP67 by distributors, but its datasheet omits an IP rating
- **Severity:** NOTE
- **Evidence:** READ
- **Where:** Sounder selection / distributor listings
- **What's wrong:** Filtering DigiKey/Mouser for IP67 piezos surfaces `CPT-3095C-300` (Ø30 mm, 2.5 kHz, 86 dB @ 10 cm / 10 Vp-p = 66 dB @ 1 m), yet its official datasheet lists no ingress-protection rating.
- **How to see it:** Check the Same Sky / Farnell datasheet for `CPT-3095C-300` (30,000 pF typ, 4.3 g, −30 to +85 °C): no IP rating specified.
- **Smallest fix (proposal):** Do not rely on `CPT-3095C-300` for unmembraned outdoor IP67 sealing.
- **Assumptions:** None.

### F5. Commercial `82 dB at 1 m` sits above cattle sudden-noise avoidance thresholds (~85–90 dB) at the ear
- **Severity:** RISK
- **Evidence:** READ (literature), RAN (distance math), INFERRED (context gap)
- **Where:** `firmware/docs/hardware-architecture.md:45`
- **What's wrong:** `82 dB at 1 m` converts to **96.0 dB at 20 cm** (collar-to-ear estimate), above the **85–90 dB** threshold where cattle show elevated heart rate and avoidance in sudden/broadband facility-noise studies (Waynert et al. 1999; Arnold et al. 2007/2008; Grandin). Conversely, eShepherd is cited at **58 dB** (`72 dB at 20 cm` if measured at 1 m) — a **24 dB** spread across working products.
- **How to see it:** Free-field math: `82 + 20*log10(1.0/0.20) = 96.0 dB`; `58 + 20*log10(1.0/0.20) = 72.0 dB`.
- **Smallest fix (proposal):** Size the hardware ceiling for **90–96 dB at 20 cm (76–82 dB at 1 m)** so wind margin exists, but drive it with software-adjustable volume (e.g., PWM duty / gain) and test non-aversive response in the field rather than running max level blindly.
- **Assumptions:** Real collar-to-ear distance is ~20 cm (range ~15–25 cm) with unmeasured fur/head shadowing. Pure tones may be tolerated differently than broadband metal clanging.

---

## Detailed OW-8 Analysis

### 1. Proposed target at the ear (**PROPOSED, Gemini**)
- **Level:** **90–96 dB SPL at the cow's ear** (~20 cm from collar top), equivalent to **76–82 dB SPL at 1 m** in free field (**INFERRED**; conversion **RAN**: `+14.0 dB` for 1 m → 0.20 m, `+20.0 dB` for 1 m → 0.10 m).
- **Membrane allowance:** If using a **non-IP** sounder behind an ePTFE waterproof vent, add **+2–3 dB** (Gore AVS 700/701 series: `<2 dB` through 1.5 kHz, `<3 dB` through 5 kHz — **READ**). Front-sealed IP67 speakers avoid a separate membrane.
- **Pitch:** **2–4 kHz** is a strong baseline against wind; sweeping upward into **4–8 kHz** moves toward cattle's sharpest hearing without wasting energy below 1 kHz where wind dominates (**INFERRED**).

### 2. Cattle hearing and wind noise
- **Cattle audiogram (Heffner & Heffner 1983, 1992 — READ):**
  - Hearing range: **23 Hz to 35 kHz** (at 60 dB SPL reference).
  - Peak sensitivity: **8 kHz**, lowest absolute threshold **−21 dB SPL** (re 20 µPa).
  - Sound-localization acuity (MAA, 1992): **~30°**.
  - Exact numeric thresholds at 500 Hz, 1, 2, and 4 kHz were not listed in retrieved summaries (**UNCHECKED** — need the plotted curve from the 1983 PDF).
- **Open-grassland wind noise (Boersma 1997 — READ; calculation — RAN):**
  - Unweighted: $L_{95} = 37.9 \log_{10}(v) + 42.5\text{ dB}$
  - A-weighted: $L_{A95} = 22.6 \log_{10}(v) + 22.7\text{ dBA}$

| Wind speed | Unweighted $L_{95}$ | A-weighted $L_{A95}$ | Notes |
|---|---|---|---|
| 5 m/s (11.2 mph) | 69.0 dB | **38.5 dBA** | Light/moderate breeze |
| 10 m/s (22.4 mph) | 80.4 dB | **45.3 dBA** | Common plains wind |
| 15 m/s (33.6 mph) | 87.1 dB | **49.3 dBA** | Windy day |
| 20 m/s (44.7 mph) | 91.8 dB | **52.1 dBA** | Strong Texas panhandle gust |

  - The **30–40 dB** gap between unweighted and A-weighted wind noise shows wind energy is dominated by low frequencies (`f⁻²` roll-off below ~500 Hz — **READ**, Boersma 1997 / van den Berg 2006). A tone at **2–4 kHz** (or higher) escapes most open-field wind energy compared with 785 Hz.
  - Aerodynamic **turbulence directly across the cow's ear/hair** (pseudo-noise) is **UNCHECKED** and is not captured by screened-microphone formulas; keeping a substantial margin (e.g., 76–82 dB @ 1 m) covers wind pseudo-noise, pod orientation, and fur shadowing.

### 3. Commercial virtual-fence collar comparison
| System | Published SPL | Free-field equivalent (20 cm / 1 m, RAN) | Pitch / pattern | Evidence |
|---|---|---|---|---|
| **Nofence** | `82 dB @ 1 m` | **96.0 / 82.0 dB** | Ascending pitch tones, 5–20 s | READ (exact Hz endpoints vary in secondary sources — UNCHECKED) |
| **Gallagher eShepherd** | `58 dB` (commonly cited @ 1 m) | **72.0 / 58.0 dB** | `785 Hz ± 15 Hz`, 2.5 s | READ (primary test distance — UNCHECKED) |
| **Vence (Merck)** | `~75–80 dB` (distance unspecified) | UNCHECKED | `~4 kHz`, ~0.5 s | READ |
| **Halter / Monil** | not retrieved | UNCHECKED | directional audio / dynamic tones | UNCHECKED |

### 4. Candidate sounders (3 that could meet the target + 1 ruled out)
*(Free-field conversion: $-20\log_{10}(d_2/d_1)$; direct 1-cell BTL sine power: $P = V_{\text{bat}}^2 / (2R)$; all math **RAN**.)*

| Part | Type / IP | Rated SPL (datasheet) | At 20 cm / 1 m (calc) | Drive & power | Size / mass / temp | Price (READ) | Notes |
|---|---|---|---|---|---|---|---|
| **Same Sky `CES-303206-240L40-67`** *(recommended, PROPOSED Gemini)* | Enclosed dynamic speaker, **IP67 front** | `101 dB` typ @ 2.0 W, 10 cm, 2.0 kHz (`1.28–20 kHz`, `F₀ = 1.6 kHz`) | **95.0 / 81.0 dB** rated; **94.3 / 80.3 dB** @ 3.7 V BTL sine (1.71 W); **93.0 / 79.1 dB** @ 3.2 V (1.28 W) | 4 Ω, 2.0 W rated (2.5 W max); BTL Class-D amp from VBAT (no boost) | 30.0 × 20.0 × 6.1 mm, **5.0 g**, **−30 to +70 °C** | DigiKey: `$9.27` (1), `$7.12` (10), `$6.44` (25), `$5.98` (50), `$5.56` (100), `$4.56` (1k) | Built-in back cavity, broadband (can sweep 1.6–8 kHz), hits Nofence within ~1 dB without boost |
| **Same Sky `CMS-405-158N-67`** | Round dynamic speaker, **IP67 front** | `103 dB` typ @ 1.5 W, 10 cm, 2.0 kHz (`680 Hz–20 kHz`, `F₀ = 850 Hz`) | **97.0 / 83.0 dB** rated; **94.5 / 80.6 dB** @ 3.7 V BTL sine (0.86 W); **93.3 / 79.3 dB** @ 3.2 V (0.64 W) | 8 Ω, 1.5 W rated (2.0 W max); BTL Class-D amp (needs 5 V boost or square-wave to hit 1.5 W) | Ø40.0 × 5.6 mm, **8.5 g**, **−20 to +60 °C** | DigiKey: `~$7.25` (1), `~$5.54` (10), `~$4.72` (42), `~$3.38–4.38` (100+) | **+60 °C max** is tight for a sun-baked Texas pod; needs its own rear cavity |
| **Mallory `PT-3529FWQ`** | Externally driven piezo transducer, **no IP rating** | `≥90 dB` @ 30 cm, 12 Vp-p (`2,900 ± 500 Hz`) | **93.5 / 79.5 dB** @ 12 Vp-p; **~100.9 / 86.9 dB** ideal @ 28 Vp-p max (+7.4 dB, **UNCHECKED** linearity) | `3–28 Vp-p`, **≤8.0 mA** @ 12 Vp-p; needs boost/inductor/H-bridge | ~Ø42 × 16 mm flange, **11.8 g**, **−20 to +90 °C** | Mouser: `~$4.35` (1, ~76 in stock); DigiKey non-stock | Lowest current & no magnet, **but** needs ePTFE membrane (−2 to −3 dB) and boosted drive |
| *Ruled out:* **Same Sky `CPT-1495C-300`** *(twin: `PUI AT-1442-T-WP-LW80-R`)* | Passive piezo, **IP67** | `84 dB` @ 10 cm, 10 Vp-p (`4,250 Hz`) | **78.0 / 64.0 dB** @ 10 Vp-p; **87.5 / 73.5 dB** ideal @ 30 Vp-p max (+9.5 dB, **UNCHECKED**) | `10–30 Vp-p`, ≤12 mA @ 10 Vp-p | Ø14 mm, **2.6 g**, **−30 to +85 °C** | DigiKey: `$5.18` (1), `$3.96` (10), `$3.40` (40), `$2.43` (1k) | ~8.5 dB short of Nofence even at 30 Vp-p max; viable only if field tests prove eShepherd-like levels suffice |

**Recommended Class-D BTL amp (`PROPOSED, Gemini`):**
- **Diodes Inc. `PAM8302A`** — `2.0–5.5 V`, `2.5 W` into 4 Ω at 5 V (10% THD+N; `2.0 W` at 1%), `<1 µA` shutdown current, MSOP-8 / SOIC-8 / U-DFN3030-8, `~$0.38–$0.70` single / `~$0.30–$0.31` reel (DigiKey/Mouser, **READ**).
- *Smaller alternative:* **TI `TPA2011D1`** — `2.5–5.5 V`, `3.2 W` into 4 Ω at 5 V (10% THD+N), `0.1–0.5 µA` shutdown, 9-DSBGA, `~$0.40–$0.80` (**READ**).
- **Daily battery impact (INFERRED):** Even 50 s/day at ~0.5 A peak during cues is `0.5 × (50 / 3600) ≈ 6.9 mAh/day` — small compared to GPS.
- **Magnet note (INFERRED):** Dynamic speakers carry a neodymium magnet; keep away from any future magnetometer/compass.

### 5. What would prove this wrong, and the cheapest test
1. **The Wio L1's own buzzer may be quieter or louder than 85 dB @ 10 cm.** *Test:* on the ordered Wio L1, measure its buzzer SPL at 20 cm and 1 m indoors and outdoors in wind.
2. **Real cow-collar geometry, fur, and wind pseudo-noise may shift the target by ±6–10 dB.** *Test:* mount `CES-303206-240L40-67` + a `PAM8302A` breakout in the inert collar mock-up on a strap; measure SPL at ear position (15–25 cm behind/side of poll) and check non-aversive ear-flick/head-turn response in 10–15 m/s wind **before** adding pulse hardware.
3. **Thermal ceiling on `CMS-405-158N-67` (+60 °C):** log internal pod temperature during the summer sun test (`firmware/docs/hardware-architecture.md:77`). `CES-303206-240L40-67` adds 10 °C margin (+70 °C).

### 6. What to build (minimal, after bench check)
- No CAD or PCB edits until the ordered Wio L1 buzzer is measured.
- If the Wio buzzer falls short as expected, update:
  - `hardware/collar/README.md` (add the target in dB at ear / 1 m and frequency band once approved).
  - `firmware/docs/hardware-architecture.md` §2–3 (update pin/power budget for Class-D BTL amp + shutdown; note that an IP67 front-sealed speaker removes the separate acoustic membrane).
  - `hardware/collar/bom.py` (add sounder + amp, mass, and cost).

## Ideas beyond the brief (optional)
- **Software volume & pitch ramp (INFERRED):** A broadband enclosed speaker (`CES-303206-240L40-67`, 1.28–20 kHz) lets the firmware test ascending cues between 2 kHz and 8 kHz (toward cattle's 8 kHz peak sensitivity) and tune SPL downward if 96 dB @ 20 cm proves louder than needed, without spinning new hardware.
- **Keep speaker power off when idle (INFERRED):** Drive the `PAM8302A` shutdown pin low between cues (<1 µA quiescent). Check breakout boards carefully — some add a pull-up resistor that raises shutdown draw unless modified.

## Sources
- Heffner, R. S. & Heffner, H. E. (1983), *"Hearing in large mammals: Horses (Equus caballus) and cattle (Bos taurus)"*, Behavioral Neuroscience 97(2):299–309; Heffner & Heffner (1992), sound localization in cattle and goats (~30° MAA).
- Boersma, H. (1997), *"Characterization of the natural ambient sound environment: Measurements in open agricultural grassland"*, J. Acoust. Soc. Am. 101:2104–2110.
- van den Berg, G. P. (2006), *"Wind-induced noise in a screened microphone"*, J. Acoust. Soc. Am. 119:824–833.
- Waynert, D. F. et al. (1999), *"The response of beef cattle to noise during handling"*; Arnold, N. A. et al. (2007/2008), dairy heifer response to milking-facility noise; Grandin, T., livestock handling acoustics.
- Commercial virtual-fence systems: Nofence (`82 dB @ 1 m`, ascending pitch, 5–20 s); Gallagher eShepherd (`785 Hz ± 15 Hz`, `58 dB`, 2.5 s); Vence / Merck (`~4 kHz`, `~75–80 dB`, ~0.5 s).
- Datasheets / distributors: Same Sky `CES-303206-240L40-67`, `CMS-405-158N-67`, `CPT-1495C-300`, `CPT-3095C-300`; PUI Audio `AT-1442-T-WP-LW80-R`; Mallory Sonalert `PT-3529FWQ`; Diodes Inc. `PAM8302A`; Texas Instruments `TPA2011D1`; Gore Acoustic Vents (AVS 700/701); Seeed Studio Wio Tracker L1 schematic (`E130XB-W-C30-110`).

## Triage (filled in by the owner or his agent)
| Finding | Status | Where it went / why |
|---|---|---|
| F1 | open | for the v2 board: a louder sounder needs an amplifier or a boost stage |
| F2 | done | 2-4 kHz is in `firmware/common/src/cue.cpp`; the ear target waits for a measurement |
| F3 | open | measure the Wio's buzzer on arrival |
| F4 | taken | that part is out |
| F5 | open | volume should be adjustable; cue behaviour is parked until hardware (#135) |
