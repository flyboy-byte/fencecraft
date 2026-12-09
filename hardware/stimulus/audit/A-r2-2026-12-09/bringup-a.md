# Bring-up plan, board A (multimeter only)

Scope CHOSEN (owner, 2026-12-09): multimeter tests only; the pulse-shape test (old T10, scope and HV probe) is dropped from
this board's plan. Adapted from the draft in `SCOPE.md` §6. Read `handling-a.md` first. Terminals as printed on the
silkscreen; wiring in `board-a-guide.md`.

**Reading the store:** meter on J2 "5 VCAP" to J2 "2 GND". Store volts ≈ 110.6 × reading (divider 4 × 2.74 MΩ + 100 kΩ).
312 V reads 2.82 V; 330 V reads 2.98 V; 50 V reads 0.45 V; 30 V reads 0.27 V.

**Load for these tests, PROPOSED (Claude):** no output transformer exists yet (blocker 1), so a dummy primary load goes
across P1 and P2: one 10 Ω wirewound resistor, 5 W or more. One pulse puts ~0.8 J into it over about 0.2 ms at up to
31 A, inside the BT151D's 10 ms surge rating. Nothing goes on S2 or E2, so HIT reads 0 in these tests. Bench only: P1
carries 312 V whenever the store is charged.

**Drive:** ARM and FIRE from any 3.3 V source on J2: the collar MCU board, or a bench microcontroller (ARM: a square
wave, a held level disarms; FIRE: one rising edge).

| # | Do | Measure | Pass |
| --- | --- | --- | --- |
| T1 | Unpowered: meter across J3 "1+" to "2-", then P1 to J4 (GND) | resistance | no short: VBAT > 1 kΩ (rising while C1-C3 charge is fine); P1 (meter +) to J4: rising toward ~1.9 MΩ, the four dividers in parallel, as the film caps charge; leads reversed, D4 reads as a diode |
| T2 | Battery on J3, ARM and FIRE held low | battery current (meter in series) | < 5 µA target (INF: U1, U5 quiescent; U2 is unpowered while ARM is idle) |
| T3 | ARM held high 30 s, then low 30 s, then open 30 s | VCAP | < 0.05 V each time (store < 5 V): a held level never charges |
| T4 | ARM toggling | VCAP settles at | ≤ 2.98 V (store ≤ 330 V, the OV cut); the dummy-load test fires from here |
| T5 | Stop ARM, wait 50 ms, one FIRE edge (one MCU sequence: FIRE is accepted only from ~5 ms after ARM stops, when the pump rail has decayed, to ~0.4 s, when the dump starts; INF from the RC values) | VCAP before and after; the 10 Ω resistor warms | falls to < 0.45 V; one click; nothing else hot |
| T6 | FIRE held high while ARM toggles | VCAP over 30 s | recharges to the T4 level and stays: one pulse per edge, not per level |
| T7 | Charge (T4), stop ARM, no FIRE | VCAP against time | < 0.27 V (30 V) within 2 s: the dump works |
| T8 | Keep ARM toggling 60 s past the T4 level (as if the firmware never stopped) | VCAP peak | holds 2.98-3.07 V (330-340 V): the independent OV cut, not firmware |
| T9 | Mid-charge, pull the battery from J3 | VCAP; any click from the load | no pulse; VCAP < 0.27 V within 2 s (dump on loss of ARM) |

A fail stops the bring-up: discharge (handling sheet, step 3), write what was seen in `../LESSONS.md`, and don't go on
to the next test. Results go in `../STATE.md` as the bring-up record for rev A.

Not covered by this plan (owner's choice): pulse shape, energy delivered into 500 Ω, secondary voltage, transformer
behaviour. Those are the physical blockers in `../CANDIDATE.md`; they need other gear and a transformer that exists.
