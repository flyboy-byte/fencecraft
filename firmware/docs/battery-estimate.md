# Collar battery life: a paper estimate

Status: **PROPOSED** (Claude, 2026-12-01), from specs and datasheet-class figures only. **Nothing here is measured**; test
T3 in [phase1-bench-plan.md](phase1-bench-plan.md) (INA219 logging at 1, 5 and 15 minute fix intervals) replaces every
current below. Owner asked for specs and speculation, not a bench run (2026-12-01).

Reference design: the one in [electrical-architecture.md](electrical-architecture.md): one protected 18650
(~3000 mAh, 80 % usable), nRF52840 class MCU, SX1262 at +22 dBm, a GNSS receiver that is switched off between fixes,
0.5 W panel. The board is the Wio Tracker L1 (#101, owner, 2026-12-01); its datasheet currents go
into `Parts` in `tools/battery_budget.py` and this page is regenerated: `python tools/battery_budget.py`.

## Result
| GPS fix every | Near a fence | Cues / pulses a day | Use mAh/day | Days with no sun |
|---|---|---|---|---|
| 15 min | 1 h | 20 / 5 | 39 | 61 |
| 5 min | 1 h | 20 / 5 | 46 | 52 |
| 1 min | 1 h | 20 / 5 | 86 | 28 |
| 5 min | 3 h | 40 / 20 | 102 | 24 |
| 1 min | 3 h | 40 / 20 | 142 | 17 |
| 5 min | 0 h | 0 / 0 | 17 | 140 |

Where one typical day goes (5 min fixes, 1 h near fences, 20 cues, 5 pulses):

| Item | mAh | Share |
|---|---|---|
| sleep | 1.2 | 3 % |
| gps routine | 10.0 | 22 % |
| gps near fences | 25.0 | 55 % |
| mcu | 6.7 | 15 % |
| lora tx | 0.4 | 1 % |
| lora rx + accel | 0.6 | 1 % |
| buzzer | 1.7 | 4 % |
| pulses | 0.3 | 1 % |

Solar against that use (0.5 W panel, 50 % real-world):

| Weather | Sun hours | Solar mAh/day | Covers a typical day | Covers a busy day (3 h near, 40 cues) |
|---|---|---|---|---|
| Clear summer | 5.0 | 338 | 7.4x | 3.3x |
| Mixed | 4.0 | 195 | 4.2x | 1.9x |
| Clear winter | 2.5 | 169 | 3.7x | 1.7x |
| Overcast winter | 2.0 | 41 | 0.9x | 0.4x |


## Reading
- **GPS decides the battery.** Near-fence 1 Hz tracking is 55 % of a typical day and routine fixes another 22 %; the
  radio, buzzer and pulses together are about 7 %. The firmware's GPS policy (how long it tracks near a line, how often
  it wakes otherwise) matters more than any part choice, as electrical-architecture §3 says.
- **With no sun, 17-60 days**, longer the less the GPS runs. A collar that tracked at 1 Hz for 3 hours a day would last
  about 17 days.
- **Solar covers it, except a long overcast winter.** Clear days give 3-7x the use; an overcast winter day gives about
  what a typical day uses (0.9x) and well under a busy one (0.4x). A run of grey weeks near fences would drain it slowly:
  a 2400 mAh reserve against a ~25 mAh/day shortfall lasts months, but a herd that is pulsed and tracked a lot would
  not. T4 (a week outdoors with a real panel) is what settles it.
- **The firmware simulator's currents differ** (sleep 12 µA, TX 95 mA, buzzer 18 mA, `firmware/sim/sim.cpp`) but give the
  same picture (`--sim`: 37-139 mAh/day): GPS dominates in both.

## Levers, if a measurement comes out worse (proposals)
1. Track at 1 Hz only while a cow is inside the warning zone, and back off to every 30-60 s once she is well clear.
2. Lengthen routine fixes when the herd is lying down (accelerometer says still).
3. Sleep the GPS between fixes only when the hot-start window still holds (~2 h of ephemeris): a fix every 15 min stays
   hot; every 4 h would be a cold fix of 30 s or more and costs more.
4. Panel size: ask T4 before ordering; 0.5 W is a guess.

## GPS mode 1 in the ranch-year report (2026-12-05)
`tools/ranch_year.py --ranch sim/ranches/nm-dry-cows.toml --set gnss_mode=0|1` (600 x 400 m, 40 dry cows, 4 seasons x
4 counted days, seed 1, same commit). Currents are datasheet-class (INF) until a board is measured. Outputs:
`runs/ranch-year-gnss-{0,1}-2026-12-05.txt` on the owner's laptop.

| Season | Net mAh/cow/day, mode 0 (worst) | mode 1 (worst) | Inside 0 / 1 | Pulses/cow/day 0 / 1 | Escapes 0 / 1 |
|---|---|---|---|---|---|
| winter | 242.5 (301.5) | 99.3 (147.7) | 0.987 / 0.9996 | 1.07 / 1.62 | 1 / 4 |
| spring | 82.5 (195.0) | -52.4 (28.5) | 0.997 / 0.993 | 1.54 / 1.66 | 0 / 2 |
| summer | 137.8 (244.5) | -32.6 (39.0) | 0.9997 / 0.997 | 1.30 / 1.43 | 0 / 0 |
| autumn | 146.1 (255.0) | -8.7 (66.0) | 0.962 / 0.9997 | 1.43 / 1.84 | 2 / 3 |

Negative: the panel more than covers the day. Worst collar from full in winter: **8 days (mode 0) → 16 days (mode 1)**.
A year per head: 9,805 → 11,035 sound cues and **488 → 597 pulses (+22 %)**; escapes in the samples 3 → 9.

**Against the expectation written first (O28):** the saving is bigger than expected (60 % in winter, net charging
the rest of the year), and the worst winter collar lands at the top of the expected 12-16 days. Not as expected:
pulses rose 22 % and escapes 3 → 9, where under 1 point of change was expected. Likely why (INF, not checked): with a fix
only every 10 s or more in the outer band, a cow walking in is first seen deeper in the zone, so more warnings run to
a pulse. One seed; escapes are few. Firmware default stays mode 0 (#33, owner's call: Q13).

Checked: not a dead-battery effect. No collar fell below 45 % in mode 0 (lowest 0.448) and none was in SAFE at the end
of any season. **Seed 2 (rule written first: 10 % or more extra pulses again means the effect is real):**

| Seed 2 | Mode 0 | Mode 1 |
|---|---|---|
| Worst winter collar from full | 9 days | 20 days |
| Net mAh/cow/day, winter / spring / summer / autumn | 207 / 72 / 20 / 102 | 84 / -49 / -39 / -22 |
| Pulses a head a year | 408 | 447 (+9.6 %) |
| Escapes in the samples | 5 | 9 |
| Worst season inside | 0.943 | 0.963 |

Verdict over two seeds: **the battery gain holds** (winter worst collar doubles: 8 → 16 and 9 → 20 days). **Extra pulses:
not established** (+22 % on seed 1, +9.6 % on seed 2, just under the bar). **Escapes rose on both seeds** (3 → 9, 5 → 9;
8 → 18 in all), small counts. Inside is mixed. Q13 stays the owner's call.

## Not covered
Cold-weather capacity loss (Li-ion loses a lot below 0 °C and the charge is gated to 0-45 °C by design), self-discharge,
the collar's own bad-battery behaviour, battery ageing over a grazing season, and any real board's quiescent current.
