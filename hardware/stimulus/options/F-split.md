# Option F: ±312 V split store, 1:20 output transformer (SPLIT)

Status 2026-12-08: **sim** (output, saturation, negative-rail logic) + netlist variant SPLIT. Not built, not chosen.
The owner reversed his earlier pick of this (#116 c); kept as an option.

## How it works
Two 3.3 µF 500 V PP films, one charged to +312 V, one to -312 V (a second charger), discharge 624 V through 30 µH
into a 1:20 transformer T5. Half A's ratio, half A's SCR current. The negative rail has its own dump (Q12 via
PC817C U7) and OV cut (U6, ORed into Q3), designed in round 3 and logic-checked. Netlist: `gen/gen_sch.py` variant SPLIT.

## Numbers (sim)
| Load | Energy | Peak |
|---|---|---|
| 50 Ω | 0.026 J | 0.33 kV |
| 400 Ω | 0.149-0.159 J | 2.3 kV |
| 3.2 kΩ | 0.28-0.32 J | 8.6 kV |
| 10 kΩ | 0.31 J | 11.3 kV |
| hair gaps 0.3-6 kV | 0.159 J | |
| open air | 0 | 21-24 kV |
SCR 115-118 A, 20 A/µs (vs A's 218 A, 37 A/µs) with N·Ae ≥ ~170 turn·cm²; an undersized core starves a dry animal
(0.03 J at 3.2 kΩ with 17) and raises di/dt to 54 A/µs into air.

## Faults (reason)
Transformer-isolated like A. The negative rail: dump and OV logic-sim only, no VCAP sense on it, not in system.py.

## Parts, sourcing, manufacturing
112 parts, 6 THT, $6.57 @1 / $5.18 @100 + custom transformer; films limit one listing to 45 boards; 62 × 71 mm.
A second charger (shared ATB part, doubles exposure to the NRND listing).

## What it asks of the collar
As A (24 kV lead, custom magnetic), plus 624 V spacing and a second charger's peak current.

## Under the owner's kV hypothesis
Passes, as A.

## Strongest case for / against
For: A's isolation and reach with half the switch stress. Against: A's custom transformer *and* a bigger core
(170 vs 100 turn·cm²), a second charger, more parts; the stress it halves (SCR) may not be A's binding problem.

## Open
| Question | Closes by |
|---|---|
| Negative rail in the whole-stage sim | `sim/system.py --variant SPLIT` (sim, to write) |
| VCAP sense on the negative rail | design (reason), then sim |
| Is A's SCR stress a real problem? (if not, F's reason to exist weakens) | the µs surge question under A (phys/vendor) |
