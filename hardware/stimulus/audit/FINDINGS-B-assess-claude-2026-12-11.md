**Verdict: no new order-killer found. Two firmware constants (charge target and timeout) are tuned to the sim, not the board, and can latch a good collar into SAFE; both are firmware-set, so they wait for bring-up numbers, not a new order.**

Claude, 2026-12-11, at f13f3c1 (after Codex PRs #111-#114). **Self-review, not independent** (Claude wrote most of what it checks). Owner asked for a
readiness and board audit while Codex runs `review/PROMPT-assess-v1-2026-12-11.md` on its own. Evidence tags: RAN / READ / CALCULATED / INFERRED.

## Checked and holding
| Item | How | Result |
|---|---|---|
| ARM edge crosses U1's threshold at a full cell | READ Diodes 74LVC1G17 datasheet (`datasheets/C151394_…pdf`, electrical table): VT+ max 2.00 V at 3 V, 2.74 V at 4.5 V; CALCULATED ~2.6 V at 4.2 V | a 3.3 V edge clears it by ≥ 0.56 V (ESP32 and Wio high drive) |
| ACIN goes ~3.3 V below ground at each ARM fall (1 nF coupling) | READ netlist: D1 BAT54 cathode on ACIN | clamped by the Schottky, not by U1's input (U1 IIK −50 mA abs max) |
| U1 on-time cap from the RC (C4 1 nF, R1 2.2 k) vs the firmware's high time | CALCULATED: ACIN decays to VT− in 2.2 µs × ln(3.3/VT−): 1.27-2.2 µs at a 4.2 V cell; ton to the 0.8 A cut 1.11 µs there; 1.55 µs vs 2.05-3.1 µs at 3.0 V | the 0.8 A cut ends each pulse before the RC does, except a worst-case VT− at 4.5 V VCC (1.16 vs 1.25 µs: ~0.74 A peak, ~85 % energy per cycle). Not a failure |
| FIRE timing vs the board's window | READ `collar.cpp` wake: 20 ms ticks while PULSING; `ARM_OFF_SETTLE_MS` 80 | FIRE at ~80-100 ms after ARM stops, inside ~1 ms to ~140 ms (−40 °C) / ~250 ms (25 °C) |
| Collar VCAP scaling and ADC | READ overlay and `board_hal.cpp`: ×133.8 = (4 × 2.74 M + 82.5 k)/82.5 k; gain 1/6 on 0.6 V = 3.6 V FS; 40 µs acquisition | 442 V fault reads 3.30 V, in range; 40 µs suits 82.5 k (INFERRED from Nordic's acquisition table, not re-read) |
| Bench laptop grounding | READ `bench-drive-a.md` | laptop on its own battery, charger unplugged: already there |
| T1 (unpowered) ~1.9 MΩ figure | CALCULATED 1/(1/11.0 + 1/11.04 + 1/9.96 + 1/4.0) MΩ = 1.88 MΩ | holds |

## A1 · RISK (integration) · The collar's 312 V target can sit above what its own ADC sees at the OV cut
**READ:** `stim.cpp` CHARGING leaves only when `v >= target_mv_`, else `CHARGE_TIMEOUT_MS` (3 s) latches `STIM_FAULT_TIMEOUT`;
a latched stimulus fault makes the collar SAFE until reboot. `main.cpp` provisions `vmax_mv = 312000`. The OV cut is 322-345 V.
**CALCULATED:** nominal margin 333/312 = 6.7 %; worst case 322/312 = 3.2 %. The reading's error is the divider (1 % parts: ~±2 %)
plus the nRF SAADC gain error at 1/6 (a few %, INFERRED: not re-read from Nordic's spec). A collar that reads ~3-5 % low on a board
whose cut sits low never sees 312 V: every pulse ends in TIMEOUT and the collar goes SAFE. A good board, a good collar, no pulses.
**Smallest fix (PROPOSED):** set `vmax_mv` per collar from bring-up (T4★'s cut, or plateau, minus a margin, compared by meter), or add a
per-collar VCAP calibration from T4's meter-vs-ADC reading. Not a board change.

## A2 · RISK (integration) · The 3 s charge timeout assumes the sim's charger
**READ:** `limits.hpp` `CHARGE_TIMEOUT_MS = 3000`, compile-time. **CALCULATED/sim:** 0.73 J to 312 V at 15 µF; ~1.9-2.1 s at 8 pF and a
3.7 V cell; at 20 pF the charger's output near 300 V falls to ~115-165 mW (sim, this session) and a 3.0 V cell lengthens each cycle
~25 %, so > 3 s is plausible. A timeout latches SAFE.
**Smallest fix (PROPOSED):** take the real charge time from T4★ (the sketch prints it) and set the timeout from it, or lower `vmax_mv`.
Changing a hard limit is the owner's call.

## A3 · NOTE · The overshoot wait outlasts the board's FIRE window
**READ:** SETTLE waits up to `OVERSHOOT_DRAIN_MS` (600 ms) for an overshoot over 15 V to drain into band, then fires. The board refuses
FIRE once the dump starts (~140 ms at −40 °C, ~250 ms at 25 °C; audit E11-2/E1). Any overshoot that needs the dump to drain ends as a
MISFIRE (which now spends the budget, PR #113). Near 312 V the schedule's per-cycle step is small, so this needs a > 15 V overshoot
(INFERRED: rare). **Proposal:** skip the pulse (STIM_SKIPPED_BAND) instead of waiting past ~120 ms.

## A4 · BUG (docs), fixed here · `pinmap.csv` was the pre-Wio placeholder
It said MCU "TBD", named VCAP_SENSE (the net is VCAP_ADC) and had no HIT row, though the project rule is that pin assignments live
only there. Now: ARM P0.09 / pad 09, FIRE P0.10 / pad 10, VCAP P0.02 AIN0 / pad 02, HIT P0.29 AIN5 / pad 29, all INFERRED from
Seeed's drawing as the overlay says. `checks/pinmap.py check` flags only the headers it would generate in `firmware/`, which stays
empty on this board by rule.

## A5 · NOTE, fixed here · bring-up wording
T5 still said 150 V (the stop is 140 V since BP4). T4★ had no line for a charger that levels off below the OV cut (row 8's 40 pF
case), so a good board could read as a failed OV cut: now it records the plateau, which sets `vmax_mv`.

## Not checked
Copper by eye beyond renders; part datasheets not already read (Codex is doing that pass); Wio pad positions (need a Wio); Nordic's
SAADC gain-error figure and acquisition table (A1 and the ADC row lean on them).

## Triage
| Finding | Status |
|---|---|
| A1 | owner 2026-12-11: set `vmax_mv` per collar at bring-up, a margin below T4★'s cut or plateau |
| A2 | owner 2026-12-11: keep 3 s until T4★ measures the charge time, then set it with a dated why |
| A3 | owner 2026-12-11: no change (not adding more safety logic now) |
| A4 | fixed (pinmap.csv) |
| A5 | fixed (bringup-v1.md) |
