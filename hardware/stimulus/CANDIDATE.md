# First-generation candidate: pulse module A (store → SCR → output transformer)

Status 2026-12-08: **candidate for independent electrical review. Not authorised for fabrication or animal use.**
Preference PROPOSED (Claude), after the owner asked for convergence (2026-12-08). The other five architectures stay in
`options/` and in the generator; none is deleted, none is advanced further for now. Evidence tags: DOC (datasheet or
listing), sim (ngspice, this repo), INF (reasoned), phys (needs a measurement; none made).

## Why A
1. **A shorted output switch puts no DC through the animal.** `sim/system.py --variant XFMRC` T8: 0.0 mA mean,
   0.24 mA peak (sim). D, E and the Marx put 5.7-21.5 mA DC through her until firmware notices (sim). On a strapped-on
   device that is the failure that matters most (`options/energy-decision.md`: a fence standard doesn't cover it).
2. **It reaches through hair.** 2.6-9 kV across 400-3200 Ω (sim); D and E reach 0.3-0.9 kV, which may not break through
   a dry winter coat (hair breakdown unmeasured: 0.3-6 kV modelled).
3. **Fewest parts of the kV options:** 83 placed, $4.15 @100 without the transformer (`gen/module_metrics.py`), vs the
   Marx's 173 / $7.64 and F's 111 / $5.14.
4. **Its core caps dry-skin energy:** at N·Ae 100 saturation holds a 3.2 kΩ pulse at ~0.48 J instead of 0.77 J (sim, `sim/xfmr_sat.py --only A45`).

**Against it:** the output transformer is the one part no one sells. The owner's rule is that custom magnetics are never a
prerequisite (#116 j). The answer here is that A's transformer is wound by hand on a catalog core and bobbin (below), not ordered as a custom
part, and **the fallback is D** (direct 312 V, no transformer). D uses the same front end and board, so if the transformer can't be made, the
module still exists. F (split rail) is the second kV option if A's transformer proves too lossy; it needs a 1:20
winding instead of 1:40.

## The module
Shared front end, unchanged from the six-way design (`BLOCKS.md` B1-B8, B11; `gen/gen_sch.py`):
- B2 charger: flyback on TDK ATB322524 (NRND) with XR6014D second source fitted as an option (not fitted), 312 V target.
- B3 OV cut 330 V + TVS backup; B4 ARM detect; B5 self-biased dump (2 × 10 kΩ 2 W); B6 VCAP sense; B7 FIRE
  one-shot with Schmitt buffer (71 mA gate, 2 × IGT at -40 °C); B8 BT151D SCR; B11 0.1 Ω delivery shunt and peak hold.

A's output stage, the candidate values:
| Item | Value | Source |
|---|---|---|
| Store | C6 10 µF 500 V PP (KNSCHA C55250713) + C6B 6.8 µF 500 V PP (JURCC C47279143) = 16.8 µF; either 27.5 mm position takes 5/6.8/10 µF from either maker | DOC listings |
| Stored | 0.82 J at 312 V; 0.91 J at the 330 V OV cut (under the 1 J stored cap, #113); 1.48 J at the TVS's 420 V if the OV cut has also failed (double fault) | INF |
| Delivered | 0.44 J into 500 Ω, 0.48 J into 400 Ω (system model), 0.07 J into 50 Ω, ~0.7 J into 2 kΩ (linear core) | sim |
| Series L | 12 µH total primary-referred, **as transformer leakage, not a part** (a discrete coil at 280 A would outgrow the store) | sim + INF |
| Transformer T2 | see the build spec below; off-board, the hot secondary lead goes straight to electrode 1 | |
| Energy target | 0.45 J into 500 Ω is a **research assumption** (`options/energy-decision.md`), not a requirement | owner 2026-12-08 |

### Transformer T2 build spec (what a reviewer and a winder need)
| Parameter | Target | Why |
|---|---|---|
| Ratio | 1:40 | kV reach at 400-3200 Ω (sim) |
| N_pri × Ae | ≥ 100 turn·cm² (≥ 80 hard floor) | below ~80 the 500 Ω pulse clips and open-air di/dt passes the SCR's 50 A/µs (sim, `xfmr_sat.py`) |
| Core | power ferrite E/ETD, e.g. ETD39 (Ae ~1.25 cm², maker table, to confirm): 80 t primary, 3,200 t secondary; ETD44: 58 / 2,300 | INF |
| Primary R | ≤ 0.1 Ω | 0.05 → 0.436 J, 0.1 → 0.410, 0.2 → 0.364 into 500 Ω (sim, `output_compare.py --rpri`) |
| Secondary R | ≤ ~150 Ω | 100 Ω → 0.436 J, 300 Ω → 0.374 (sim) |
| Leakage (primary-referred) | ~12 µH (with wiring) | SCR di/dt 26 A/µs = 52 % of rating; 7.5 µH gives 84 % (DOC + INF) |
| Insulation | secondary to primary/core ≥ 25 kV, layer insulation between secondary layers | open-air peak 21-24 kV (sim) |
| Build | potted, -40..85 °C | outdoor collar |
Fitting 3,200 turns of ~0.25 mm wire, plus HV layer insulation, into an ETD39 window under 150 Ω is **unverified** (INF: likely tight).
A larger core (ETD44/49) means fewer turns and more room.

## Numbers for the whole module
| | Value | Tag |
|---|---|---|
| Parts | 83 placed, 4 THT (2 film boxes, transformer pads) | gen |
| Cost | $5.34 @1, $4.15 @100, excluding T2 and the PCB | DOC prices, `module_metrics.py` |
| Stock | 131 boards (JURCC 6.8 µF); KNSCHA 10 µF 1,390 | DOC, 2026-12-08 |
| Board | ~62 × 65 mm (62 × 53 mm with one film box, plus ~12 mm for the second) | INF from the earlier layout |
| Transformer | ETD39 potted ~45 × 45 × 35 mm, ~100-130 g | INF, no part exists |
| Charge | ~1.6-2 s from empty to 312 V at 3.7 V (sim: 198 V at 0.49 s) | sim |
| Safety sequences T1-T8 | all pass at the candidate values | sim, `sim/system.py --variant XFMRC` |

## The open problems, sorted
**Blocking further development:** none in the electrical design. Design work left:
- ~~The VCAP-rise firmware rule~~ done 2026-12-08: `STIM_FAULT_NO_RISE` in `firmware/common/src/stim.cpp`; a charge
  that starts under 50 V and is still under 50 V at 300 ms latches a fault and stops ARM (`limits.hpp`
  CHARGE_RISE_MS / CHARGE_RISE_MIN_MV; host tests `sequencer_no_rise_shorted_switch`, timeout test kept). Not run on a board.
- A board file for variant A alone (placement only), for the packaging numbers. The estimate above is enough for review.

**Can stay provisional while developing** (each is a working assumption; change it only on new evidence):
energy 0.45 J into 500 Ω; 1 J stored cap; 500 Ω as our reference load; 1:40; 12 µH leakage; B_sat 0.3 T; the film
box sizes of KNSCHA (no datasheet on JLC); per pulse vs per event (firmware caps: 2 per event, 20 per day).

**Need physical evidence** (no more simulation will settle these):
| Question | Smallest measurement |
|---|---|
| Can a 1:40, N·Ae ≥ 100 transformer be wound within the R, leakage and insulation targets? | wind one; measure R, L_leak, L_m, hipot |
| Real transfer and core loss at 20 µs | fire the store into a 500 Ω resistor; scope the secondary |
| Cattle neck + hair impedance and hair breakdown | qualified measurement on animals (not ours to do alone) |
| BT151D at ~280 A, 20 µs, repeated, at -40 °C | bench fire 1,000+ times into a load, cold |
| Film caps' pulse rating (dv/dt, peak current) | maker datasheet (JURCC has one; KNSCHA not on JLC), then bench |
| XR6014D saturation current (second-source charger) | bench charge, scope the primary current |
| 24 kV open-air lead and wet tracking in the enclosure | enclosure mock-up hipot |

**Product qualification, later** (don't spend the current investigation on these):
fault limits for a worn device (qualified review); IEC/AS-NZS 60335-2-76 alignment; EMC/FCC, with the pulse next to
GNSS and LoRa; environmental (UV, water, -40..85 °C cycling); life (20 pulses a day for years); veterinary and welfare review.

## What we ask the reviewer
1. Is A a sound first-generation choice over D, F and the Marx, for the reasons above?
2. The safety blocks B3-B7 at a 16.8 µF store: can any single fault fire, hold charge, or exceed the 1 J stored cap?
3. The transformer build spec: realistic for hand-winding on a catalog core? What would you change?
4. The BT151D at ~280 A / 20 µs / 26 A/µs: adequate, or a different SCR?
5. Which claims tagged sim or INF would you not accept without measurement?
Code: `gen/gen_sch.py` (variant XFMR is this candidate), `sim/system.py --variant XFMRC`, `sim/output_compare.py`,
`sim/xfmr_sat.py`. Hand-off and report format: `AUDIT.md`.
