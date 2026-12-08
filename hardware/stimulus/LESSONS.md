# Lessons — Open Pasture pulse board

Every mistake caught on this board, with when and what caught it. At bring-up and after each order, propose the ones
that would help any board as a line for the `pcb-design` skill (see its "Lessons back to the skill" section).

| Date | Stage | What went wrong or nearly did | What caught it | General? | Sent to skill |
| --- | --- | --- | --- | --- | --- |
| 2026-12-08 | Parts | v0's charger (LT3750) was picked from a stock snapshot on 2026-11-26; live stock 12 days later: 3 | Live stock check at sprint planning | Yes: check live stock at the parts stage and again before release, not only when picking | No |

## 2026-12-08: a drive stage checked only against an ideal load
- **What:** the FIRE emitter follower's base was the FIRE edge through 10 nF, so its output decayed in ~100 µs and
  sagged under load. Nine opto LEDs (Marx) would have got ~10 mA for tens of µs; the MOC3052 needs 12.5 mA at -40 °C
  for >= 100 µs. The SCR gate got ~31 mA cold against 2 × 24 mA.
- **Why it hid:** `sim/marx_trigger.py` drove the optos from ideal 5 V sources; `sim/system.py`'s SCR fired on gate
  *voltage* through a 1 kΩ gate model with no junction, so gate current was never real.
- **What caught it:** reading the datasheet temperature and pulse-width curves (rendered and looked at) against the
  actual drive circuit, part by part.
- **Rule:** every trigger path gets its current checked at the cold, low-battery corner, from the real driver, with the
  load's junction modelled. A sim that drives a stage from an ideal source says nothing about the stage that drives it.
