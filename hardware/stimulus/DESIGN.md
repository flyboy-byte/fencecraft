# Collar pulse stage: current design (2026-12-08)

> **Not board A (note added 2026-12-09).** This page is the collar stage as of 2026-12-08 (6.8 µF store, US1M clamp). Board A, the
> one being reviewed, builds candidate A: 16.8 µF (C6 + C6B), F1 fuse, D4 = S5MC, OV cut 322-345 V. For board A read
> [archive/rev-a/board-a-guide.md](archive/rev-a/board-a-guide.md) and `gen/gen_sch.py`; kept here as the why behind it (owner: useful, keep).

Only the current design. How it got here (v0, the rev A bench board, the split ±300 V charger, the 1 J sweeps and the
corrections): [archive/design-history-to-2026-12-08.md](archive/design-history-to-2026-12-08.md).
**Nothing here is built or measured.** Simulation results are model results with guessed parasitics; they are not
hardware validation and say nothing about use on animals.

## Requirements now
| Requirement | Value | Provenance |
|---|---|---|
| What this is | the collar's own pulse stage, not a bench prototype | owner, 2026-12-08 (#116) |
| Energy | **1 J stored ceiling** (#113). Per pulse or per shock is OPEN; built per pulse, interim (#135): v1 stores up to 0.73 J per pulse (15 µF, 312 V). Was written here as "1 J per shock, 3-4 pulses" (#116 e), which the owner reopened ("I don't know", 2026-12-08) | owner (#113); #135 |
| Output | **kV at the electrodes, through an output transformer only** (multipliers, Marx and the other outputs ruled out, owner 2026-12-09) | owner (#116) |
| Storage voltage | **~300 V, single rail** | owner (#116 c, reversed from 600 V the same day) |
| Patents | not a design input for now | owner (#116 d) |
| Safety rules | ARM wave needed to charge, FIRE edge to fire, dump when not armed, hardware energy cap, VCAP sense | `../docs/stimulus-scope.md` §8 (design rules in AGENTS.md) |
| Temperature | -40..+85 °C on every part | REQUIREMENTS.md |
Superseded figures still in older files: SCOPE.md's 0.45 J / sheep ceiling, REQUIREMENTS.md's open size, the 600 V and
1 J-per-pulse designs (archive).

## Block diagram
```
VBAT ─ TDK ATB322524 primary ─ NMOS (AO3422) ─ 0.75 Ω ─ GND        secondary ─ US1M ─► +312 V ─ C_STORE 6.8 µF 450 V
ARM (MCU PWM 3.3 V) ─ 1 nF ─┬─ 2.2 kΩ ─ GND      (AC coupling: DC, low or floating ARM = no switching)
                            ├─ Schottky to GND    (DC restore)
                            ├─ NPN collector      (peak-current cut, base from the 0.75 Ω sense: ~0.8 A)
                            └─ Schmitt buffer (VBAT) ─ gate
drain ─ RCD clamp (fast diode, 22 nF ∥ 22 kΩ to VBAT)
C_STORE+ ─ output transformer primary (1:40, series/leakage L) ─ SCR anode; SCR cathode ─ GND; secondary (kV) ─► electrodes
FIRE ─ one-shot ─ SCR gate (ground-referenced)       VCAP ─ divider ─ ADC and OV cut
```

## Charger (PROPOSED (Claude); simulated, a check)
Discrete flyback on a TDK ATB322524 xenon-flash transformer (1:10.2, 7 µH, 500 V rms, -40..85 °C, $0.96, LCSC C249001,
DOC). Every one-cell photoflash charger IC was out of stock at JLC on 2026-12-08 (LT3750 3, LT3468 0, LT3484 14, LT3585
8). Firmware sets the switching frequency from VCAP (boundary mode with margin); a wrong schedule costs efficiency, the
hardware cut bounds the current and the cap bounds the energy.

`sim/charger.py` (a check, `checks/checks.json`; the other is `sim/system.py`), 0 → 0.33 J (312 V on 6.8 µF):
| VBAT | 3.0 V | 3.5 V | 3.7 V | 4.2 V |
|---|---|---|---|---|
| charge time | 1.10 s | **0.85 s** (mark ≤ 1.0 s) | 0.77 s | 0.62 s |
Peak primary ≤ 1.0 A in every case including faults (mark 1.2 A, the TDK DC-bias curve); drain ≤ 37 V (mark 48 V);
ARM held high: no switching. Design changes made to meet the marks: clamp 4.7 → 22 kΩ, cut 0.82 → 0.75 Ω, schedule
follows the cut. Efficiency falls to ~50 % near 312 V: hard switching of the reflected winding capacitance (8 pF guessed).
A 3-pulse shock: ~3 × 0.85 s at 3.5 V, plus firing.

## Output stage (PROPOSED (Claude); sized by sweep, not a check)
`sim/output_stage.py --e 0.33 --v 316 --grid 40:7.5` (linear transformer; Lm, leakage, winding R and C guessed):
| 0.33 J stored, 1:40, 7.5 µH series | 400 Ω | 50 Ω | 2 kΩ | open |
|---|---|---|---|---|
| delivered | 0.135 J | 0.022 J | 0.285 J | ~0 |
| peak at the electrodes | 2.1 kV | 0.3 kV | 6.8 kV | 25 kV (linear model; a real core saturates) |
| SCR peak, di/dt | 214 A, 37 A/µs | 243 A | 136 A | 18 A |
- Core: N1·Ae ≈ 35 cm²·turn at 400 Ω (ΔB 0.3 T, INF): e.g. 30 turns on Ae ≈ 1.2 cm², N2 ≈ 1200.
- **Open circuit (collar fires into air):** ~36 mV·s on the core; no practical core stays linear, so saturation, and where
  that energy goes, must be designed for: the series L limits the SCR current then (open).
- SCR: ~214 A for ~15 µs is I²t ≈ 0.34 A²s (INF), far inside a 10 ms surge rating; di/dt 37 A/µs: check the part's
  rating. Candidate: JieJie JCT151K-800R (800 V, 132 A at 10 ms, C191693) or a 600 V part at 300 V.
- Series L: as the transformer's leakage (no part, but leakage becomes a controlled spec at the winding house) or a
  discrete inductor (one more part, catalog-controlled): open, compare.
- Production magnetics: **unresolved.** The output transformer is the one custom part; no supplier, spec or sample yet.

## Evidence ledger
| Result | Status |
|---|---|
| `sim/charger.py` at 0.33 J / 312 V | **current**; model, not hardware |
| `sim/system.py`: blocks B3-B8, B11 through 7 safety sequences | **current**; a check; averaged charger, linear transformer |
| `sim/output_stage.py` at 0.33 J, 300 V vs 600 V | **current**; sizing only; transformer values guessed |
| open-circuit saturation (any energy) | **current** finding |
| `sim/marx_trigger.py` A2: opto-triggered 10-stage Marx, 0.16 J stored | **current**; exploration, not a check; all marks pass (BLOCKS.md). A1 breakover cascade failed |
| `sim/output_compare.py`: transformer vs Marx vs CW at 0.33 J | **current**; comparison, not a check; transformer delivers 41 %, Marx 99 % (BLOCKS.md B9) |
| `sim/charger.py` at 1 J / 246 V (`acf04cd`) | superseded design; its drive circuit (current cut, DC restore, AC coupling) carries over |
| `sim/charger_split.py` ±300 V (`db23d62`) | superseded (600 V dropped); kept, not a check |
| `sim/output_stage.py` at 1 J (`3db72ad`) | superseded by 3-4 pulses |
| "600 V gives an easier output transformer" | **wrong** (Claude's claim; `b032504`) |
| kV needed to get through hair | patents (Halter, dog collars): not measured on our electrodes |
| Halter patent numbers | what a patent says; not a design input (#116 d) |

## Open (in rough order)
1. **Firmware per-shock model:** parked until hardware with the cue rules and dose counts (#135,
   `../../firmware/docs/cue-behaviour-open.md`). The board must stay neutral to it: one pulse per charge, any level.
2. Output: secondary clamp for an off-skin pulse; series L as leakage or a part; saturation into air.
3. ~~Dump, OV cut, VCAP sense, FIRE one-shot and interlock~~ first-pass circuits in [BLOCKS.md](BLOCKS.md), all 7 safety
   sequences pass in `sim/system.py` (2026-12-08). Open there: B1 connector, B9 source, B10 clamp, B11 sense route.
4. Parts: SCR di/dt; the ATB is NRND at Mouser (Coilcraft DA2032, 5.9 g, ~$7, rated to 300 V, is the active fallback).
5. Then the schematic.
