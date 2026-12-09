# Lessons — Open Pasture pulse board

Every mistake caught on this board, with when and what caught it. At bring-up and after each order, propose the ones
that would help any board as a line for the `pcb-design` skill (see its "Lessons back to the skill" section).

| Date | Stage | What went wrong or nearly did | What caught it | General? | Sent to skill |
| --- | --- | --- | --- | --- | --- |
| 2026-12-08 | Parts | v0's charger (LT3750) was picked from a stock snapshot on 2026-11-26; live stock 12 days later: 3 | Live stock check at sprint planning | Yes: check live stock at the parts stage and again before release, not only when picking | No |
| 2026-12-08 | Schematic | FIRE driver (emitter follower fed from the FIRE edge through 10 nF) decays in ~100 µs and sags under load: 9 Marx opto LEDs got ~10 mA for tens of µs (MOC3052 needs 12.5 mA at -40 °C for >= 100 µs); SCR gate ~31 mA cold vs 2 × 24 mA. Hidden because marx_trigger.py drove the optos from ideal 5 V sources and system.py's SCR fired on gate voltage with no gate junction | Reading the rendered datasheet temperature and pulse-width curves against the real driver, part by part | Yes: check every trigger path's current at the cold, low-battery corner from the real driver with the load's junction modelled; a sim that drives a stage from an ideal source says nothing about the stage that drives it | No |

## 2026-12-08: the delivery shunt was bypassed in the netlist (A and F)
`gen_sch.py` put the output transformer's S2 and electrode 2 both on net E2, with the 0.1 Ω shunt hanging off E2 through
a 0 Ω link. The pulse current would never flow through the shunt, so HIT (pulse delivered) would always read 0 and every
pulse would log as a misfire. The system sim wired it correctly (load to ground, secondary end through the shunt), so
every sim passed while the netlist was wrong. Caught by tracing the secondary current loop by hand before layout.
Lesson: the self-check tests connectivity, not current paths; trace each high-current loop pad to pad against the sim
netlist before layout.
