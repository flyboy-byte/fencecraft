# First-generation candidate: pulse module A (store → SCR → output transformer)

Status 2026-12-08: **reviewed once (`../../docs/audits/claude-pulse-candidate-review-2026-12-09.md`): A holds as the
provisional candidate, ~~D as the live fallback~~ (no fallback: transformer only, owner 2026-12-09); three blockers open, all physical (below). Not authorised for fabrication or animal use.**
Preference PROPOSED (Claude), after the owner asked for convergence (2026-12-08). The other five architectures stay in
`options/` and in the generator; none is deleted, none is advanced further for now. Evidence tags: DOC (datasheet or
listing), sim (ngspice, this repo), INF (reasoned), phys (needs a measurement; none made).

## Why A
1. **A shorted output switch puts no DC through the animal.** `sim/system.py --variant XFMRC` T8: 0.0 mA mean,
   0.24 mA peak (sim). D, E and the Marx put 5.7-21.5 mA DC through her until firmware notices (sim). On a strapped-on
   device that is the failure that matters most (`options/energy-decision.md`: a fence standard doesn't cover it).
   **Only as good as the transformer's insulation:** a secondary-to-primary breakdown puts the 312 V store on the
   animal through winding resistance (review fault table). That is blocker 3.
2. **It may reach through hair** (unproven; must not carry the decision). 2.6-9 kV across 400-3200 Ω (sim); D and E reach 0.3-0.9 kV, which may not break through
   a dry winter coat (hair breakdown unmeasured: 0.3-6 kV modelled).
3. **Fewest parts of the kV options:** 83 placed, $4.15 @100 without the transformer (`gen/module_metrics.py`), vs the
   Marx's 173 / $7.64 and F's 111 / $5.14.
~~4. Its core caps dry-skin energy~~ withdrawn (review): a behavioural core is a hypothesis, and real saturation raises
the SCR current. A's energy rises ~27× from wet to dry skin; that is a welfare-relevant property, not a protection.
Part count excludes the transformer, which dominates cost and risk: don't compare cost until one is built or quoted.

**Against it:** the output transformer is the one part no one sells. Hand-wound on a catalog core is still custom
magnetics (review finding 4; the earlier "catalog core, so not custom" framing is withdrawn): acceptable for a
prototype, not a product claim against #116 j. A bought fence-energiser transformer would remove that objection.
~~**The fallback is D** (direct 312 V, no transformer). D uses the same front end and board, so if the transformer can't be made, the module still exists. F (split rail) is the second kV option if A's transformer proves too lossy; it needs a 1:20 winding instead of 1:40.~~ **Ruled out (owner, 2026-12-09): transformer only, no fallback topology.** If T2 can't be made as specced, the answer is a different transformer (core, ratio, winding), not a different output.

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

### Transformer T2 build spec: first draft, **not buildable as written** (review Q3)
The review's hand arithmetic (INF, windows to confirm): 80/3,200 turns needs ~400 mm² of copper against an ETD39
window of ~180 mm²; ETD49-class is the smallest that plausibly fits (finished part likely ≥ 250 g, not 100-130 g).
Usable ΔB is ~0.15-0.2 T in ungapped ferrite, not 0.3 T. Leakage with 25 kV insulation is ~50-90 µH, not 12 µH
(slower di/dt, but a ~100 µs pulse and more volt-seconds); secondary C 40-100 pF, not 15. The revised direction, to
be settled by winding one, not by simulation: **ratio 1:25-1:30, ETD49/E55-class core with a small gap, sectioned
bobbin, leakage as a 30-100 µH range, a volt-second budget per load.** The first draft is kept below for the record.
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
| Cost | $5.34 @1, $4.15 @100, excluding T2, the PCB, potting and hipot: a subtotal, not a module cost | DOC prices, `module_metrics.py` |
| Stock | 131 boards (JURCC 6.8 µF); KNSCHA 10 µF 1,390 | DOC, 2026-12-08 |
| Board | ~62 × 65 mm (62 × 53 mm with one film box, plus ~12 mm for the second) | INF from the earlier layout |
| Transformer | ETD49-class potted, likely ≥ 250 g (review, INF); first estimate ETD39 100-130 g withdrawn | INF, no part exists |
| Charge | ~1.6-2 s from empty to 312 V at 3.7 V (sim: 198 V at 0.49 s) | sim |
| Safety sequences T1-T8 | all pass at the candidate values. These are sequencing checks, not fault coverage. T6 fires 3 pulses 1.35 s apart, beyond what firmware allows (2 per event, 5 s apart): a stress case | sim, `sim/system.py --variant XFMRC` |

## The open problems, sorted
**Blockers (any one could change A to D; all need physical evidence, none simulation):**
1. **The transformer** can't be built within size, mass, winding R, leakage and 25 kV insulation together. Settled by
   measuring a fence-energiser spare and winding one ETD49-class sample. D wins if it comes out over ~250 g, over ~70 mm,
   or with leakage or R off by 2× or more.
2. **The switch:** the BT151D at ~280 A for ~20 µs is ~3× its 10 ms ITSM, with no repetitive rating. D4 (US1M, 30 A surge)
   carries the ring-back at 100-200 A. Settled by firing ~10 parts of a few types (pulse-rated SCR, flash IGBT) to failure.
3. **The insulation system** at 25 kV, potted and cycled: A's no-DC claim depends on it. Settled by hipot and ageing.

**Ordinary design work, desk:** ~~VCAP-rise firmware rule~~ done 2026-12-08 (`STIM_FAULT_NO_RISE`, < 50 V at 300 ms,
host tests; not on a board); ~~the 1 J cap with tolerances~~ settled 2026-12-08: 1 J is nominal; ~1.07 J at tolerance
with nothing failed is accepted (owner, #113); ~~D4 sizing~~ moved to blocker 2 only (round 1 CL6: no vendor data at 100-200 A,
20 µs, so desk work can't settle it); TVS dissipation if the OV cut fails while ARM runs (fails short: safe, ends the unit).
~~No board file until A vs D is decided.~~ Overtaken 2026-12-08 by the owner ("just make the pulse board"): rev A is the bench
rig that answers the blockers, with swap pads for the switch and diode (round 1 CL3).

### Single faults (review's netlist reading, not simulated)
| Fault | Result | Sim? |
|---|---|---|
| SCR shorted | one pulse, then the transformer blocks DC; NO_RISE trips at 300 ms | T8, unit tests |
| SCR open | no delivery; dump bleeds on ARM stop | partly |
| FIRE stuck high | one pulse | T5 |
| OV comparator or reference fails | firmware target holds; TVS behind it (over 1 J also needs ARM to keep running: a second fault) | no |
| ARM stuck toggling (MCU hang) | OV cut holds 330-340 V: 0.9-1.07 J | partly (T4) |
| Dump FET fails off | ~37 s passive bleed | stated |
| Film cap shorts | charger into a short; NO_RISE trips | T8 analogue |
| Film cap opens (one of two) | store roughly halves; no safety issue | no |
| D4 open | ring-back has nowhere to go; possible SCR/primary overvoltage | no |
| D4 short | store shorted; NO_RISE trips | no |
| Charged-lamp chain R400-R430 leaks | ~78 µA more bleed; benign (round 1 review) | no |
| D20 LED shorted | lamp chain bleeds at ~78 µA through 4 MΩ; benign | no |
| **Transformer interwinding breakdown** | **312 V store reaches the animal through winding R** | no, not simulable |
| Secondary lead tracking in wet | same class, partial | no |

**Can stay provisional while developing** (each is a working assumption; change it only on new evidence):
energy 0.45 J into 500 Ω; 1 J stored cap; 500 Ω as our reference load; 1:40; 12 µH leakage; B_sat 0.3 T; the film
box sizes of KNSCHA (no datasheet on JLC); per pulse vs per event (firmware caps: 2 per event, 20 per day).

**Need physical evidence** (no more simulation will settle these; the review adds: anything transformer-dependent, the 26 A/µs, the 0.24 mA shorted-SCR figure, charger Isat and the dump at -40 °C):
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
