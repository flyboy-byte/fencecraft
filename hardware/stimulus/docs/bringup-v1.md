# Bring-up plan, v1 (board B, multimeter only)

Scope CHOSEN (owner, 2026-12-09): multimeter tests only; the pulse-shape test (old T10, scope and HV probe) is dropped from
this board's plan. Adapted from the draft in `SCOPE.md` §6; corrected after audit round 2 (F2, F3, F6, F9). Read
`handling-v1.md` first. **v1:** this is rev A's plan (same circuit, store and J2 pin order) with v1's terminals: J2's
pin names and J3's 1+ / 2- are printed on the **back**, by the pins; ground is J2 pin 2 (v1 has no J4). The bench drive
sketch and its wiring are rev A's ([bench-drive-a.md](bench-drive-a.md)): J2 is the same 6 pins in the same order.

**Reading the store:** meter on J2 "5 VCAP" to J2 "2 GND". Store volts ≈ 133.8 × reading (divider 4 × 2.74 MΩ + 82.5 kΩ; R27 was 100 kΩ until 2026-12-09, STATE.md P13).
150 V reads 1.12 V; 312 V reads 2.33 V; **30 V reads 0.22 V, which is "discharged" everywhere in these docs.**

**The OV cut:** 333 V nominal (U2's internal 1.248 V reference × the 4 × 2.74 MΩ + 41.2 kΩ 0.1 % divider; raised 2026-12-09, owner). U2 (TP2021) runs
from VBAT, so the cut works whether or not ARM is running (changed 2026-12-09: the old comparator ran from the ARM pump,
which gives only ~1-1.7 V; STATE.md P1-P3). The reference is 1.230-1.265 V (3PEAK datasheet). With the 1 % chain, the
0.1 % R10, the drift over -40..85 °C and the offset, the cut lands between 322 and 345 V (arithmetic worst case; ~326-341 V
RSS). That reads 2.36-2.63 V at VCAP once the VCAP divider's own 1 % is included (CALCULATED). The low end is above the 312 V
firmware target, so a normal charge always ends at the firmware's stop, never at the cut (was 311-340 V until 2026-12-09).

**Two stages, because of the bare board (handling step 4):** some HV gaps inside parts (Q4 0.53 mm) are thin uncoated.
**Stage 1** runs every sequencing test with the store stopped at **150 V or less**: the drive stops ARM when VCAP
reaches 1.05 V (140 V nominal, ≤ 150 V with the ADC up to 5 % low: Codex BP4, 2026-12-11; check it against the meter at T4). **Stage 2** (the tests marked ★, full voltage) only after the HV side is conformal-coated. Running
stage 2 bare, in dry air, is the owner's call to make knowingly; write it down if so.

**Load, PROPOSED (Claude):** no output transformer exists yet (blocker 1), so a dummy primary load goes across P1 and P2:
one 10 Ω **wirewound** resistor, 5 W or more, in series with an air coil of ≥ 7 µH (30 turns of 22 AWG hook-up wire
close-wound on 3/4" PVC pipe, ≈ 11 µH, inferred: `docs/readiness-v1.md`; Codex RD3). One pulse from 312 V puts ~0.73 J into it (15 µF) at up to 31 A over ~0.2 ms (from
150 V: 15 A, 0.17 J), inside the BT151D's 10 ms surge rating. The coil keeps the SCR's turn-on under the
BT151D's 50 A/µs (≥ 3 µH at 150 V, ≥ 7 µH at 345 V); a wirewound resistor's own inductance is unspecified. This test checks sequencing, not
blocker 2 (the real pulse is ~280 A). Nothing goes on S2 or E2, so HIT reads 0 here.

**Before the first charge (round 4 R4-2):** with the battery off J3, type `a` (10 s of ARM; the sketch refuses `t` without a battery, PM-2) and put the meter's Hz and duty modes on J2 "3 ARM" to "2 GND": expect 40 kHz and about 7 % (6.8 %). The sketch was never run on a board; if the meter disagrees, stop. Then `x`.

**Drive:** ARM and FIRE from a 3.3 V source on J2: the sketch and wiring in [bench-drive-a.md](bench-drive-a.md) (an ESP32 dev board; its commands are named in the table below).
- **ARM: 40 kHz, high for 1.7 µs** (about 7 % duty). Why: each charger cycle ends at its own current cut (0.8 A in T1's
  primary), and the next ARM edge must come after the core has reset. The reset is slowest with the store at 0 V:
  `sim/charger.py` `f_sched` gives 45 kHz, 1.67 µs high there (boundary mode, 3.7 V cell). So 40 kHz is safe at every
  store voltage. The collar firmware's schedule speeds up to ~500 kHz as the store charges, so this fixed rate charges
  more slowly (INF: roughly 15-30 s to 312 V; T4 records the time). A held level, high or low, disarms.
- **FIRE:** one rising edge.

| # | Stage | Do | Measure | Pass |
| --- | --- | --- | --- | --- |
| T0 | 1 | Unpowered, by eye (a loupe or phone camera): R35, the 2 mΩ shunt left of the SCR (Q8) | solder at both ends | a fillet along each end of R35, no end lifted: its land is a compromise that covers the terminal at nominal size only (Codex D1, PR #114). A lifted end: reflow it with the iron before any charge |
| T1 | 1 | Unpowered: meter across J3 "1+" to "2-", then P1 (meter +) to J2 "2 GND" | resistance | J3: > 1 kΩ (rising while C1-C3 charge is fine). P1 to J2 pin 2: rising toward ~1.9 MΩ (the four dividers in parallel) as the film caps charge; leads reversed, D4 reads as a diode |
| T2 | 1 | Battery on J3, ARM and FIRE held low; **wait 5 minutes** (C3, a 220 µF polymer, soaks in) | battery current (meter in series) | < 20 µA. Expected: U1, U5 and U2 quiescent only (U2, the TP2021, runs from VBAT all the time: 0.39 µA typ, 3PEAK datasheet; corrected 2026-12-09, audit E11-1). Higher: note it, don't fail: C3's leakage spec alone allows up to 500 µA (jieerrui datasheet: 0.2CV or 500 µA, whichever is greater) |
| T3 | 1 | ARM held high 30 s, then low 30 s, then open 30 s (`H`, `L`, `O`) | VCAP | < 0.05 V each time (store < 5 V): a held level never charges |
| T4 | 1 | ARM running; the drive stops ARM at VCAP 1.05 V (`t`) | VCAP; seconds to reach it; the meter on J2 "5 VCAP" against the sketch at the stop | reaches 1.05 V (140 V) in a few seconds; meter and sketch within 5 % (if the meter reads higher, stop: stage 1 may pass 150 V). "VCAP not rising" from the sketch: VCAP lead or T1, see below; write down the time **and VCAP every 5 s** (it fits T1's unknown winding capacitance, PM-3). **Stops rising near VCAP 0.3 V (~40 V):** T1's secondary is the other way round (its polarity isn't on TDK's sheet): `x`, discharge (handling step 3), move the two 0 Ω links from R200/R201 to the empty R202/R203 pads beside them, repeat T4 (PM-4) |
| T5 | 1 | Charge to 140 V, stop ARM, wait 50 ms, one FIRE edge (`p`; FIRE is accepted from ~1 ms after ARM stops, when the pump rail has decayed, to ~0.25 s, when the dump starts: sim at the bench rate, 25 °C, 2026-12-09, audit E11-2; ~0.14 s at -40 °C, E1) | the sketch's "VCAP 30 ms later" line; the 10 Ω warms | **30 ms reading < 0.50 V** (the SCR fired; the dump only starts ~0.14-0.25 s after ARM stops, so it can't explain a fast fall: Codex BP2, sim: 0.03 V fired, 1.08 V open SCR); one click; nothing else hot. A falling final reading alone proves nothing: T7 gets it with no FIRE |
| T6 | 1 | FIRE held high while ARM runs (`F`, then `t`, then `F` to end) | the time to the stop; the sketch's 80 ms line | reaches 1.05 V in about T4's time and the 80 ms reading is ≥ 0.95 V: a held FIRE level gives no pulse (one pulse per edge, not per level). The earlier "over 30 s" check watched an idle store (Codex BP2) |
| T7 | 1 | Charge to 140 V, stop ARM, no FIRE (`t`) | the 80 ms line; VCAP against time | 80 ms reading ≥ 0.95 V (the control for T5), then < 0.22 V within 2 s: the dump works |
| T8 | 1 | Hold at VCAP ~0.82 V, ~110 V (`h`), then pull the battery from J3 **and type `x` at the same moment**. The drive must drop ARM and FIRE as the battery goes; a drive that keeps running holds the dump off and fails a good board (round 3 R3-1). Its own VBAT watch sees the pull only once the charger loads the rail (C1-C3 hold it otherwise; tens of ms, round 4 R4-1), so `x` makes the test not depend on that | VCAP; any click from the load; the drive's STOP line | no pulse; VCAP < 0.22 V within 2 s: the dump path works on battery loss |
| T9 | 1 | **The interlock (audit E11-3):** start `t`; when VCAP passes ~0.5 V (~67 V), type `F` (a FIRE edge while ARM runs); let it reach 1.05 V and stop; type `F` again (FIRE low), then wait 2 s | click from the load; VCAP | **no click**; VCAP keeps rising to 1.05 V after the edge; then falls < 0.22 V within 2 s (the dump: FIRE stayed high, so no new edge). A click means the interlock is broken (Q6, R30, C8 side): stop |
| T4★ | 2 | ARM running with no stop (as if the firmware never stopped), 60 s (`FULL`, which follows the firmware's ARM schedule: at a fixed 40 kHz the store stalls near ~265 V, PM-1) | VCAP peak, and VCAP every 5 s | 2.36-2.63 V (322-345 V), widened by your meter's DC accuracy (e.g. ±0.5 % + 2 digits: ±0.014 V): the independent OV cut holds, not firmware. Record the value **and the seconds to reach it**: the collar's `vmax_mv` is set a margin below the cut (or plateau) and its charge timeout from that time (owner 2026-12-11, A1/A2). **Levels off below 2.36 V and stays there:** not an OV-cut failure: the charger can't outrun the bleed (T1's winding capacitance, readiness row 8). Record the plateau. The OV cut is then untested at full voltage; say so in the record |
| T5★ | 2 | From T4★: stop ARM, wait 50 ms, one FIRE edge | as T5 | as T5 |
| T7★ | 2 | From T4★: stop ARM, no FIRE | as T7 | < 0.22 V within 2 s |

The earlier draft's "OV cut holds" test is T4★ here, and its brown-out test is T8.

A fail stops the bring-up: discharge (handling sheet, step 3), write what was seen in `../LESSONS.md`, and don't go on
to the next test. Results go in `../STATE.md` as the bring-up record for v1.

Not covered by this plan (owner's choice): pulse shape, energy delivered into 500 Ω, secondary voltage, transformer
behaviour. Those are the physical blockers in `../CANDIDATE.md`; they need other gear and a transformer that exists.

What a pass here shows (Codex B-R3, taken 2026-12-11): **board sequencing with the bench driver**. Record the board,
the driver (ESP32 sketch version) and the load with the results. T8 passes with the driver told to stop; it does not show
that the Wio and its battery drop ARM on a real brown-out. That, and delivered output, stay separate evidence.

**v1 notes (2026-12-10):** the bench drive is an ESP32, so F-B7 (ARM on a Wio NFC pin, `../audit/FINDINGS-B-round1-claude-self-2026-12-10.md`)
does not touch this plan; it matters when the Wio drives the board. C6 and C6B sit on the back, 24.5 and 20 mm tall: rest
the board on a spacer or the caps, not on the parts on top.
