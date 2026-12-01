# Collar battery life: a paper estimate

Status: **PROPOSED** (Claude, 2026-12-01), from specs and datasheet-class figures only. **Nothing here is measured**; test
T3 in [phase1-bench-plan.md](phase1-bench-plan.md) (INA219 logging at 1, 5 and 15 minute fix intervals) replaces every
current below. Owner asked for specs and speculation, not a bench run (2026-12-01).

Reference design: the one in [electrical-architecture.md](../design/electrical-architecture.md): one protected 18650
(~3000 mAh, 80 % usable), nRF52840 class MCU, SX1262 at +22 dBm, a GNSS receiver that is switched off between fixes,
0.5 W panel. **The board itself is still OPEN** (decisions #19, #51): if the board is settled, its datasheet currents go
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

## Not covered
Cold-weather capacity loss (Li-ion loses a lot below 0 °C and the charge is gated to 0-45 °C by design), self-discharge,
the collar's own bad-battery behaviour, battery ageing over a grazing season, and any real board's quiescent current.
