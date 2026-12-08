# Option B: 10-stage opto-triggered Marx (MARX)

Status 2026-12-08: **sim** (output, triggering) + netlist variant MARX. Not built, not chosen. System sequences not run.

## How it works
Ten 0.33 µF 450 V film caps charge in parallel to 312 V through 2 kΩ resistors (0.16 J stored). On FIRE, ten BT151
SCRs, each fired by its own MOC3052 opto triac (LED side at GND), switch the stages into series: ~3.1 kV at the
electrodes. Netlist: `gen/gen_sch.py` variant MARX (B9-Marx block; opto LEDs on LEDN through Q11).

## Numbers (sim; `marx_trigger.py`, `capability.py`)
| Load | Energy | Peak |
|---|---|---|
| 25-3200 Ω | 0.155-0.159 J (flat) | 2.4 kV at 50 Ω, 3.0 kV at 400 Ω |
| 10 kΩ | 0.143 J (400 µs window) | 3.15 kV |
| hair gaps 0.3-4 kV | 0.158 J | |
| 6 kV gap | 0.158 J* (*model ringing, fragile) | |
| open air | 0 | ~3.1 kV; each stage keeps ~143 V after (the 312 V dump still works) |
- Triggering: A1 breakover cascade **failed** (0/9 stages); A2 opto per stage **passes** (9/9 into loads, 8/9 into
  gap/air, last stage within 5 µs). Optos were driven from ideal sources there; the real drive (Q11, 68 Ω, 27-44 mA)
  is sized for the cold corner by hand (doc curves + reason), not yet simulated with the Marx.
- Switch stress: **unknown**. The behavioural SCR gives 60-220 A peaks into 400 Ω (impossible: the load takes ~8 A):
  model artefacts. Energy holds 0.13-0.15 J across output inductance 1-220 µH, so an output inductor costs nothing.

## Faults (reason)
DC-coupled: a shorted switch chain lets the charger push DC through the animal until firmware stops ARM (D's sim
figure: 21.5 mA; B's not simulated). OV cut watches stage 1 only. Dump: stages bleed through the charge chain (~18 s).
A single shorted stage switch: one stage's voltage missing from the output (reason); other stages still work.

## Parts, sourcing, manufacturing
173 parts, 21 THT, $9.72 @1 / $7.65 @100, all catalog; film caps (C47279112, 10 a board) limit one listing to 79
boards (other makers exist). Board 62 × 136 mm uncoated (17.5 mm kV gap). Nothing custom. Potting voids between
stages at 3 kV matter.

## What it asks of the collar
A long board (2.4 × 5.4 in) or a folded/stacked module; 3 kV spread across the board (potting, creepage); no HV lead
beyond the electrodes. Firmware: the VCAP-rise rule for the DC fault. Delivered energy is ~equal to stored, so the
hard limit (#113, in stored energy) would mean something different here than for A: a cap of 1 J stored is ~1 J delivered.

## Under the owner's kV hypothesis
Passes at ~3 kV — only if hair breaks at ≤ ~3 kV. Fence practice (2-5 kV on the wire, reported) sits around and above
that, so B is marginal if cattle-neck hair needs more than 3 kV. More stages = more kV and more parts.

## Strongest case for / against
For: entirely catalog and reproducible by anyone (FOSS fit), same energy wet or dry, ~92 % of stored energy delivered,
no magnetics. Against: largest boards with C, ten floating switches at up to 3 kV, switch stress unknown, more parts
to fail, opto working isolation at 3 kV continuous not confirmed (5 kV rms is a 1-minute test).

## Open, and the cheapest way to close each
| Question | Closes by |
|---|---|
| SCR stress and timing spread in a real stack | vendor SPICE model (none found for BT151), else bench (phys) |
| Opto continuous isolation at 3 kV | datasheet working-voltage line (doc) |
| Does it misfire (one stage late or early) | bench (phys); the sim guessed 5 µs spread |
| DC fault current | `sim/system.py --variant MARX` (sim, to write) |
| Is 3 kV enough | the hair question (shared) |
