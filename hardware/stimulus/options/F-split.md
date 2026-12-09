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

## System sequences (2026-12-08, `sim/system.py --variant SPLIT`)
Model: +312 V on 3.3 µF and −312 V on 3.3 µF, the negative rail from a second averaged charger with the same P(V) run
by the same ARM; 1:20 primary between the rails through the output SCR; the negative rail's OV cut ORed into the
shared cut; its dump held off by the PC817C while CHG_SLOW is up (opto modelled as a switch, INF). Firmware sees
only the + rail (as on the board). Negative-rail marks were written before the first run.
| Case | Result |
|---|---|
| T1 | 1 pulse, 5.6 A peak, **0.21 J into 400 Ω** (0.32 J stored on the two rails), both rails ~0 V 1 s after, HIT 2.6 V |
| T2 / T2n dump | + rail 1.3 V, − rail −1.3 V, 1 s after ARM stops |
| T3 interlock | no pulse, but the weak case: 3.3 µF is full by 0.49 s, so FIRE at 0.5 s lands after the charge, not during it |
| T4 / T4n ARM never stops | +324.4 V / −326.6 V: both cuts hold under 340 V |
| T5 / T6 / T7 / T7n | 1 pulse / 3 pulses, 0.63 J total / +1.3 V and −1.3 V 1 s after the cell is lost |
| T8 output SCR shorted | **0 mA DC through the animal** (the transformer passes no DC); the rails never charge (+0.006 V at 0.31 s), so the VCAP-rise rule catches it, while the chargers run into the primary until firmware stops ARM |
Read (reason): F's two-rail control logic holds in this model; its fault behaviour is the best of the options seen so
far, with no DC path to the animal. Not modelled: a negative-rail charger fault that the firmware cannot see (no − rail
sense: the − rail's own OV cut is the only guard), and the opto's CTR at −40 °C. T3 for F should be rerun with FIRE
at ~0.2 s to land inside the charge.
**T3 rerun inside the charge (2026-12-08, `sim/t3_early.py SPLIT`, marks written first):** FIRE high 0.20-0.30 s
while the + rail rises 252 → 293 V: no output current (0 A), charge continues. PASS: the interlock holds mid-charge.
