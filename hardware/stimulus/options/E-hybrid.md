# Option E: hybrid, kV trigger breaks the hair, energy at 312 V (HYBRID)

Status 2026-12-08: **sim** + netlist variant HYBRID. Not built, not chosen. System sequences not run.
D plus a ~2 mJ kV starter: the way a xenon flash or an arc welder's HF start works.

## How it works
A small 47 nF cap at 312 V fires through a 1:20 trigger coil T3 (off board) to put a ~5 kV spike on the electrodes;
the hair arcs; the main 312 V store (3.3 µF electrolytic, 0.16 J) follows through the arc via 16 × US1M blocking
diodes and a second SCR. Netlist: `gen/gen_sch.py` variant HYBRID.

## Numbers (sim)
| Load | Energy | |
|---|---|---|
| 25-3200 Ω | 0.158-0.161 J (flat) | ms pulse, as D |
| hair gaps 0.3-4 kV | 0.159-0.160 J | 6 kV gap: 0 |
| open air | ~0 | **5.4 kV** (sim; my first estimate 12.5 kV was wrong) |
Trigger energy 2.3 mJ: the only magnetic carries ~1 % of the pulse, so it can be tiny.
**Key assumption (sim model, unverified):** once struck, the hair arc keeps conducting at 312 V. Real arcs need a
sustaining current and voltage; through hair at 312 V this is untested anywhere we've found.

## Faults (reason)
DC-coupled like D: a shorted main SCR lets the charger push DC through the animal until firmware stops ARM (D's sim:
21.5 mA). Trigger coil failure leaves D (works only on skin contact).

## Parts, sourcing, manufacturing
105 parts, 5 THT, $4.95 @1 / $3.83 @100 plus the trigger coil. **No stocked trigger coil found** (JLC none; DigiKey
lists Excelitas 202-0180B "TR-180B", an external xenon flashlamp trigger transformer, active; its kV and energy rows
not read yet; Excelitas's catalog covers up to 40 kV (doc, catalog)). Board 62 × 89 mm uncoated (27 mm gap for 5.4 kV).

## What it asks of the collar
5.4 kV on the board in its zone (spacing, potting); trigger coil volume (small; flash coils are ~10 mm class, reason).
Firmware: the DC-fault rule; sequencing of two SCRs.

## Under the owner's kV hypothesis
Passes up to ~5 kV breakdown, with D's simplicity for the energy path, **if the arc holds at 312 V**. That single
assumption decides E.

## Strongest case for / against
For: kV reach with a tiny, possibly catalog magnetic; D's flat energy and small store; the cheapest kV option. Against:
the arc-sustain assumption; DC-coupled; two switches; 5.4 kV on the PCB; a xenon trigger coil is rated for a lamp's
capacitive load, not a cow.

## Open
| Question | Closes by |
|---|---|
| Does a 312 V store follow a kV-struck arc through hair | bench on a hair sample or animal (phys); literature on arc sustain voltage in air (~tens of V once struck, doc to find) |
| TR-180B ratings (kV out, primary V, energy) | the Excelitas datasheet (doc). 2026-12-08: datasheets.com and DigiKey pages return 403 to automated fetches; search listings only say "external trigger transformer for xenon flashlamps", "Voltage Rating 100V" (which side unstated) and 25 mm diameter, free-hanging (REPORTED, snippets). Needs the PDF read by hand |
| DC fault, two-SCR sequencing | `sim/system.py --variant HYBRID` (sim, to write) |

## System sequences (2026-12-08, `sim/system.py --variant HYBRID`; energy path only: store 3.3 µF + 47 nF trigger store
on the HV node, its kV path into a resistive load left out)
T1-T7 as D: one pulse, 0.162 J into 400 Ω, dump, interlock, OV cut (T4), FIRE stuck, train of 3, cell lost: pass;
**HIT 0.30 V fails the 0.5 V mark** (as D). **T8, shorted output SCR: 21.5 mA DC through the animal, VCAP held at
8.6 V**, caught by the proposed VCAP-rise rule at 0.3 s. Not covered: the trigger SCR, the coil, the arc.
