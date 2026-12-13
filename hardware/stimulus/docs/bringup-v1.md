# Bring-up plan, v1 (board B, multimeter only)

Scope CHOSEN (owner, 2026-12-09): multimeter tests only; the pulse-shape test (old T10, scope and HV probe) is dropped from
this board's plan. Adapted from the draft in `../archive/SCOPE-2026-11-26.md` §6; corrected after audit round 2 (F2, F3, F6, F9). Read
`handling-v1.md` first. **v1:** this is rev A's plan (same circuit, store and J2 pin order) with v1's terminals: J2's
pin names and J3's 1+ / 2- are printed on the **back**, by the pins; ground is J2 pin 2 (v1 has no J4). The drive is a Wio running the collar firmware (below).

**Reading the store:** meter on J2 "5 VCAP" to J2 "2 GND". Store volts ≈ 133.8 × reading (divider 4 × 2.74 MΩ + 82.5 kΩ; R27 was 100 kΩ until 2026-12-09, STATE.md P13).
150 V reads 1.12 V; 312 V reads 2.33 V; **30 V reads 0.22 V, which is "discharged" everywhere in these docs.**

**The OV cut:** 333 V nominal (U2's internal 1.248 V reference × the 4 × 2.74 MΩ + 41.2 kΩ 0.1 % divider; raised 2026-12-09, owner). U2 (TP2021) runs
from VBAT, so the cut works whether or not ARM is running (changed 2026-12-09: the old comparator ran from the ARM pump,
which gives only ~1-1.7 V; STATE.md P1-P3). The reference is 1.230-1.265 V (3PEAK datasheet). With the 1 % chain, the
0.1 % R10, the drift over -40..85 °C and the offset, the cut lands between 322 and 345 V (arithmetic worst case; ~326-341 V
RSS). That reads 2.36-2.63 V at VCAP once the VCAP divider's own 1 % is included (CALCULATED). The low end is above the 312 V
firmware target, so a normal charge always ends at the firmware's stop, never at the cut (was 311-340 V until 2026-12-09).

**Two stages, because of the bare board (handling step 4):** some HV gaps inside parts (Q4 0.53 mm) are thin uncoated.
**Stage 1** runs every sequencing test with the store stopped at **150 V or less**: `charge 130` / `pulse 130`
(≤ 141 V with the reading 5 % low, the dividers at their 1 % corners and a 10 MΩ meter on VCAP: Codex #115 C2, which showed 140 could reach 152 V; T4 checks reading against meter). **Stage 2** (the tests marked ★, full voltage) only after the HV side is conformal-coated. Running
stage 2 bare, in dry air, is the owner's call to make knowingly; write it down if so.

**Load, PROPOSED (Claude):** no output transformer exists yet (blocker 1), so a dummy primary load goes across P1 and P2:
one 10 Ω **wirewound** resistor, 5 W or more, in series with an air coil of ≥ 7 µH (30 turns of 22 AWG hook-up wire
close-wound on 3/4" PVC pipe, ≈ 11 µH, inferred: `docs/readiness-v1.md`; Codex RD3). One pulse from 312 V puts ~0.73 J into it (15 µF) at up to 31 A over ~0.2 ms (from
150 V: 15 A, 0.17 J), inside the BT151D's 10 ms surge rating. The coil keeps the SCR's turn-on under the
BT151D's 50 A/µs (≥ 3 µH at 150 V, ≥ 7 µH at 345 V); a wirewound resistor's own inductance is unspecified. This test checks sequencing, not
blocker 2 (the real pulse is ~280 A). Nothing goes on S2 or E2, so HIT reads 0 here.

**Drive: the collar itself (owner, 2026-12-11).** A Seeed Wio Tracker L1 running the collar firmware built with
`FC_PULSE_BOARD=y tools/build_collar.sh`, **not provisioned** (the bench commands work only then). `charge`, `pulse`, `ilock` and `hold` run
the collar's own pulse sequencer, so bring-up tests the code the cows get. **Step 0: build it.** The bench commands (`ilock`, `hold`, the `run` stop) were only
syntax-checked against stub headers (PR #118, 2026-12-11); run `FC_PULSE_BOARD=y tools/build_collar.sh` and fix any error before flashing. The ESP32 sketch ([bench-drive-a.md](bench-drive-a.md)) is retired.
Commands on the Wio's USB console:

| Command | What it does |
|---|---|
| `vcap` | store volts (the collar's reading), HIT mV, the Wio's battery % |
| `charge <V>` | the sequencer charges to V and stops ARM; prints "reached V in ms", then VCAP every 250 ms for 3 s (the dump) |
| `pulse <V>` | the sequencer charges to V and fires; prints "result r: before, after, HIT peak", then the dump |
| `ilock <V>` | the sequencer charges to V; halfway, while ARM still runs, it sends one raw FIRE edge, then prints the lowest store reading in the next 200 ms and "pass" or "fail" (T6) |
| `hold <V> [s]` | the sequencer charges to V and keeps it there, topping up, for s seconds (default 20, up to 60); prints VCAP and the top-ups each second, then the dump (T7) |
| `run` | ARM with no voltage target, up to 60 s (the OV-cut test); prints VCAP each second, then the peak. Stops by itself above 365 V, the collar's 1 J limit on 15 µF (#132), and says the cut failed |
| `fire` | one raw FIRE edge, at once. With the store charged and ARM off this fires the SCR: use it only on an empty store |
| `stop` or `x` | ARM off now |

Results: 1 fired, 2 misfire, 3 aborted, 4 skipped, 5 timeout (no target in 3 s), 6 overvolt, 7 uncommanded drop, 8 charged
before start, 9 no rise. 5 and 9 end that pulse only (the next command tries again, #131); 6, 7 and 8 latch: "fault r", ARM off.

**Wiring:** five jumper wires from the Wio to J2: GND to "2 GND", pad 09 to "3 ARM", pad 10 to "4 FIRE", pad 02 to
"5 VCAP", pad 29 to "6 HIT". The pads are INFERRED from Seeed's drawing (`pinmap.csv`): check them on the Wio's own pinout
before wiring. Battery on J3. Not J1-1 VBAT: the Wio stays on the laptop's USB (laptop on battery, charger unplugged), and
the Wio's own charged cell sits in its battery jack, because the ARM timing follows the Wio's cell reading (a cell that reads
differently from J3's only charges slower: the 0.8 A cut ends each charger pulse).

**Before the first charge:** battery off J3, type `run`, put the meter's Hz and duty modes on J2 "3 ARM" to "2 GND": expect
about 45 kHz and 7.5 % (the schedule at an empty store, 3.7 V cell). Then `x`. If the meter disagrees, stop: the ARM pin
or the overlay is wrong.

| # | Stage | Do | Measure | Pass |
| --- | --- | --- | --- | --- |
| T0 | 1 | Unpowered, by eye (a loupe or phone camera): R35, the 2 mΩ shunt left of the SCR (Q8) | solder at both ends | a fillet along each end of R35, no end lifted (its land fits the nominal part only, Codex D1). A lifted end: reflow it before any charge |
| T1 | 1 | Unpowered: meter across J3 "1+" to "2-", then P1 (meter +) to J2 "2 GND" | resistance | J3: > 1 kΩ (rising is fine). P1 to J2 pin 2: rising toward ~1.9 MΩ; leads reversed, D4 reads as a diode |
| T2 | 1 | Battery on J3, Wio wired and idle; **wait 5 minutes** (C3 soaks in) | battery current (meter in series with J3) | < 20 µA; higher: note it, don't fail (C3's leakage spec allows up to 500 µA) |
| T3 | 1 | Wio idle 60 s, then the ARM wire pulled 30 s | `vcap`, and the meter on VCAP | < 0.05 V on the meter both times: an idle or open ARM never charges |
| T4 | 1 | `charge 130` | the "reached" line; the 250 ms lines; the meter on J2 "5 VCAP" at the stop | reaches 130 V in under 3 s (no fault 5); meter × 133.8 and the printed V within 5 %; then < 30 V within 2 s (the dump). Write down the time. **fault 9 or stuck near 40 V:** T1's secondary is the other way round: `x`, discharge (handling step 3), move the two 0 Ω links from R200/R201 to R202/R203, repeat T4 |
| T5 | 1 | `pulse 130` | the result line; the 10 Ω warms; one click | result 1 (fired), after < 30 V; nothing else hot. Result 2 (misfire): the SCR side, stop |
| T6 | 1 | `ilock 130` (not `charge` then `fire`: a charge to 130 V ends in well under a second, and a `fire` typed after it lands with ARM off and fires the SCR) | the "FIRE edge at" line; click; the "reached" and "lowest" lines | **no click**, still reaches 130 V, and the line ends "pass": the interlock held FIRE off while ARM ran. A click, "fail" or fault 7: stop (Q6, R30, C8 side) |
| T7 | 1 | `hold 130`; when it prints "pull the battery from J3 now", pull it | the lines; any click | no click; within the charge timeout (3 s unless `cal` set one) it prints result 5 (or 7, or fault 7) and ARM goes off; then < 30 V within 2 s. "held 20 s, no fault" means the battery came out too late or not at all: repeat |
| T4★ | 2 | `run` (no voltage target, 60 s), then `cal <vmax> <timeout>` from what it shows | the per-second lines and the peak | **"STOPPED at … over the 365 V limit": the cut failed, stop.** Otherwise peak 322-345 V (meter 2.36-2.63 V at VCAP): the charger stopped inside the cut's window. **This alone does not prove the cut acted** (Codex #115 C1: a charger that balances its bleed near 333 V gives the same reading); a plateau that sits flat for 30 s or more with the per-second lines not moving is the most a meter shows. **Levels off below 322 V:** the charger can't outrun the bleed (T1's winding capacitance): record the plateau. Record the peak and the seconds to it: the collar's `vmax_mv` goes a margin below it and its 3 s timeout is checked against it (owner 2026-12-11) |
| T5★ | 2 | `pulse 312` (or a margin under T4★'s peak) | as T5 | as T5 |
| T7★ | 2 | `charge 312`, no fire | the 250 ms lines | < 30 V within 2 s |

The earlier draft's "OV cut holds" test is T4★ here, and its brown-out test is T8.

A fail stops the bring-up: discharge (handling sheet, step 3), write what was seen in `../LESSONS.md`, and don't go on
to the next test. Results go in `../STATE.md` as the bring-up record for v1.

Not covered by this plan (owner's choice): pulse shape, energy delivered into 500 Ω, secondary voltage, transformer
behaviour. Those are the physical blockers in `../CANDIDATE.md`; they need other gear and a transformer that exists.

**When a T2 exists (stage 3, not this plan; `../audit/FINDINGS-B-math-claude-2026-12-12.md` M1, M2):** the secondary end
in phase with P1 goes to S2, the other to electrode 1. First pulse into a 400 Ω load: HIT must read well above 150 mV;
~0 on every pulse means the secondary is reversed, so swap its two leads. Then read HIT on 400 Ω, 1 kΩ and 3.3 kΩ with
the 0.1 Ω shunt and with a 0.33 Ω spare in its place: the 0.1 Ω one may read "not seen" above ~1-2 kΩ (inferred).

What a pass here shows: **this board, driven by the collar firmware** (commit and build recorded with the results, and
the load). T7 pulls the board's battery while the Wio stays on USB, so it does not show the Wio dropping ARM on a real
brown-out of a shared cell. Delivered output stays separate evidence.

**v1 notes:** ARM runs on a Wio NFC pin (pad 09) up to ~500 kHz; Nordic calls those low-frequency pins (AUDIT F-B7). The
"before the first charge" frequency check and T4's charge time catch it; the fallback is a Grove pin and an overlay change.
C6 and C6B sit on the back, 24.5 and 20 mm tall: rest the board on a spacer or the caps, not on the parts on top.
