# Guided moves: closing the fence in behind the herd (#100, 2026-12-01)

Owner asked for "area shrinking to guide cows". Built as a Move herd mode (`server/engine/guide.py`, wired in
`moves.py`): the opened fence (old paddock + lane + new paddock) is sent as usual, then its back edge closes in
toward the new paddock in steps until only the new paddock is left. Cows choose their own way (#97): only the enclosure
changes. Rules (PROPOSED, Claude): the back stays the warning zone + 15 m behind the rearmost cow's latest fix; no step
without a fix from the latest report for every cow; at most one step per two reports; a step must gain 10 m; it never
passes water that is only in the old ground until the move's share of the herd (9 in 10) is across; >3 pulses in a
report holds; >8 pulses in a report or any escape gives up (the opened fence goes back, the move finishes as an
ordinary one, an alert says so).

## Trials (`tools/herd_move_trial.py --modes open guide`, 30 simulated cows, two 7.8 ha paddocks, a trough in each, move asked at 7 am)
| Version | Seeds | Result |
|---|---|---|
| v1: 5 m behind the last cow; back recorded before the fence was sent | 1-3 | never stepped: a corner bug made the first step fail and the bookkeeping then blocked every later one ("1 steps") |
| v2: bugs fixed, 5 m margin | 2 | 7 steps, 6.5 h; **2 cows outside a new fence, 1 escape, 11 pulses in one report**: fixes are up to a report old and the fence lands a report later |
| v3: zone + 15 m margin, latest-report fixes | 1-3 | seeds 2-3 good (22 and 10 pulses); **seed 1: back closed past the old trough on a hot afternoon, several escapes, 482 pulses** |
| **v4 (built): + old-water rule + give-up valve** | 1-3 | done 12.3 / 10.5 / 6.2 h; pulses 12 / 17 / 3; warnings 241 / 490 / 133; no cow loose, no escape |
| Open move, same window (1 day) | 1-3 | done 12.0 / 7.2 / 6.2 h; pulses 18 / 19 / 9; warnings 265 / 378 / 190; no cow loose, no escape |

Reading: with the safeguards, guiding is as safe as opening the way in these runs, with somewhat fewer pulses, and no
faster (one seed slower). Its real use is that cows can't drift back once the back has passed them. Three seeds of a
cow model never fitted to moves: a direction, not a claim about real cattle. Results: `runs/herd-move-guide*/`,
`runs/herd-move-open1/`.
