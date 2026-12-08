# Option C: Cockcroft-Walton ladder off the flyback (CW)

Status 2026-12-08: **sim** + netlist variant CW. Not built, not chosen. System sequences not run.
In the comparison so far, **dominated by B on every count found** (reason), kept for completeness and because its
remaining question (switch string) is shared with B.

## How it works
The flyback secondary swings ~-37..+312 V, so a 9-stage diode-capacitor ladder builds ~3 kV directly (no AC drive
needed, as in CRT TVs). A 10-SCR string, each opto-fired, switches the ladder top to the electrodes.
Netlist: `gen/gen_sch.py` variant CW (18 film caps, 18 diodes, 10 SCR + 10 opto).

## Numbers (sim)
| Load | Energy | Peak |
|---|---|---|
| 25-3200 Ω | 0.123-0.129 J (flat) | 2.9 kV |
| 10 kΩ | 0.115 J | 2.9 kV |
| hair gaps 0.3-4 kV | 0.128 J; 6 kV gap: 0 | |
| open air | 0 | **2.8-3.0 kV left standing on the stack** |
OV cut at 330 V stops stage 1 there: top ~2.97 kV, 0.114 J (a choice: ~370 V needs a TVS change).

## Faults (reason)
One shorted string switch: the other 9 still block (redundant). Stages 2-9 have **no dump** beyond the bleed: a
standing 3 kV after use. The string's sharing resistors **leak ~0.14 mA DC into the animal** while charged.

## Parts, sourcing, manufacturing
180 parts, 30 THT, $9.10 @1 / $7.14 @100; films limit one listing to 50 boards; 62 × 143 mm uncoated — the biggest.

## What it asks of the collar
The largest module; a kV stack that stays charged (service hazard inside a sealed collar); DC leakage into the animal
by design (a welfare and regulatory question, not small).

## Under the owner's kV hypothesis
Same as B (~3 kV), minus the 6 kV gap.

## Strongest case for / against
For: no magnetics beyond the shared flyback, no custom parts. Against: biggest, most THT, standing kV, built-in DC
leakage, no dump for most of the energy. Everything B offers with more drawbacks.

## Open
Whether anything rescues it (a dump for the whole ladder; fewer, higher-voltage stages): not worth sim time unless B's
switch string proves unworkable and C's single-switch-at-top variant becomes interesting (reason).
