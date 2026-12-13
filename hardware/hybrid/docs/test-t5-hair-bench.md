# T5 before any board: does a kV trigger let 312 V get through hair? (bench plan, 2026-12-12)

PROPOSED (Claude). Nothing bought. **Buying the parts and running the test is up to the owner.** Tools: a Fluke 87, no scope (owner profile).

## The one question
Does a ~4 kV trigger spark break the hair, and does the 312 V store then keep the arc going and drain into a
400 Ω "body"? If yes, the hybrid lives. If no, it is parked for good. Everything else on the board is routine.

## Pass and fail, fixed before the test (don't move them afterwards)
Every reading is the store voltage on the Fluke, 2 s after FIRE.

| Run | Setup | Pass | What it shows |
| --- | --- | --- | --- |
| A, control | Store → 400 Ω directly, no hide | < 30 V | the store and the meter work (T4) |
| B, no trigger | Store → hide → 400 Ω, trigger coil disconnected | stays > 280 V | hair blocks 312 V on its own (expected) |
| C, the test | Store + trigger → hide → 400 Ω | < 30 V in ≥ 8 of 10 shots | **the hair broke and held**: the hybrid works |
| D, wet hide | as C, hide misted with water | < 30 V | sanity check (wet hair conducts anyway) |

If run C drops only part way (30-280 V), the arc started but didn't hold. Write down the number: that is a partial
result, not a pass. If you have the Fluke 87's Peak Min/Max mode (about 250 µs capture: check your model's manual),
also log the peak across the 400 Ω. With 12 µF into 400 Ω the time constant is 4.9 ms (SIM), so the peak should read
close to the store voltage on a good shot.

## The rig: a disposable camera's flash circuit plus 2 diodes
A disposable camera's flash board is already a small version of this circuit. It has a ~330 V charger running from
one AA cell, a trigger cap, a trigger coil (the same kind of part as the MODE 90-150-0, which is out of stock) and a
button. So the bench needs no high-voltage supply.

1. **Discharge the camera's big cap first** (120-160 µF, about 6 J at 330 V: a hard hit). Put a 10 kΩ 2 W resistor
   across it for 10 s, then check < 5 V on the Fluke. Desolder it.
2. In its place fit a **10 µF 400 V+ capacitor** (0.5 J at 312 V, near the board's 0.59 J: SIM).
3. Desolder the flash tube. Its trigger wire came from the coil's high-voltage end: that end is now **TS**.
4. Wire it like the board (`docs/design.md`): store + → diode DH → OUT; TS → diode DT → OUT. The two diode
   **cathodes** go to OUT. OUT → electrode 1. Electrode 2 → 400 Ω → store −.
5. Hide: two hand-sized patches of hair-on cowhide, flesh side down on aluminium foil. Electrode 1 presses on the
   hair of patch 1. Patch 1's foil connects to patch 2's foil through the 400 Ω. Electrode 2 presses on patch 2's
   hair. That's two layers of hair, as on a cow between two collar electrodes.
6. **Fit a 100 kΩ 2 W bleed resistor across the store permanently**: it empties to safe levels in about 5 s after
   the charger stops.

## Shopping list (owner's buy; prices are estimates, not checked)
| Part | Why | ~Price |
| --- | --- | --- |
| Disposable camera with flash (or a "xenon flash trigger" board kit) | charger, trigger coil, button | $10-15 |
| 2 × high-voltage diode ≥ 12 kV (microwave-oven type such as HVR-1X, or 2 × YFW CL04-12 from LCSC, C41382582) | DH, DT | $5-8 |
| 10 µF 400-450 V capacitor (film or electrolytic) | the store | $1-2 |
| 390-470 Ω, 10 W+ wirewound resistor | the "body" | $2 |
| 100 kΩ 2 W and 10 kΩ 2 W resistors | bleed and discharge | $1 |
| Scrap of hair-on cowhide (leathercraft or tannery offcut) | the hair | $10-20 |
| Alligator leads, two M4 bolts as electrodes, aluminium foil | wiring | on hand |

## Safety
- One hand at a time near the rig, the other in a pocket. Never touch OUT, TS, the store or the electrodes while the
  camera is switched on.
- Before touching anything: camera off, wait 10 s, Fluke across the store < 5 V.
- The trigger spark is kV with tiny energy. The store is the dangerous part. Keep the 10 µF; never the camera's own cap.

## Then
Log each shot in `STATE.md` under "Bring-up results" (test T5, board "camera rig"). Claude turns the numbers into the
go or no-go for the hybrid. A pass also checks the sim's trigger assumption (`sim/hybrid.py`, MODE 90-150-0 numbers).
