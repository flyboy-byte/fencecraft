# Movement strategies (#54): information, nothing decided

Status 2026-11-26. Owner: "Don't lock anything in." Decision #54 stays OPEN. This page collects what's been tried so
far, to work on more later. All results come from the simulator, whose cow numbers are mostly guesses
(docs/sim/cow-model.md). Read them as comparisons between strategies on the same herd, not predictions.

**Every table here was made with the first cow model** (before 2026-11-27, #57). Not rerun with the second yet.

## The question
How does the collar decide a cow is moving, and moving toward the line? It matters three ways: a cow that creeps out
while grazing should be warned; a cow that stopped or turned back must not be pulsed; and GPS use is most of the battery.

## Owner's thinking (2026-11-26)
- A grazing cow isn't running. If cows move faster it's as a group.
- 5 or 10 minutes between decisive decisions, using continuous GPS in between to see movement and direction.
- Test different strategies in the simulator: "that's what the sim is for."

## Claude's note on that (a proposal, not a decision)
5-10 minutes fits away from the fence (firmware already uses 5-minute fixes there). Near the line it's too slow: the
warning zone is ~15 m and a grazing cow covers 30-60 m in that time. So: slow cadence far away, continuous GPS and
quick decisions near the line.

## Strategies
| Name | How it judges movement | State |
|---|---|---|
| doppler (current firmware) | GNSS speed above 0.3 m/s, heading mostly toward the line, 2 fixes to confirm | Default. Misses slow grazing creep |
| track | Distance actually moved toward the line over a window (45 s, 3 m), while the accelerometer says moving; turning back clears it within 10 s | Built (`--motion track`). Worse in the first comparison |
| doppler + audio-only creep | doppler as now; a slow creep seen over a longer window gets the sound only, never a pulse | Idea, not built |
| Accelerometer-led | Use the accelerometer to tell grazing, walking and standing, GPS only for where | Idea; needs real accelerometer data |
| Far-away cadence 5-10 min | Owner's cadence away from the fence | Already how the firmware runs far from the line |

## First comparison (100 cows, 4 days, same herd per row pair)
| Herd | Strategy | Warnings/cow/day | Pulses/cow/day | Pulses on a cow turning back | Min out with no warning/cow/day |
|---|---|---|---|---|---|
| careful | doppler | 10 | 0.14 | 3 | 0.04 |
| careful | track | 70 | 2.3 | 205 | 0.04 |
| pushy | doppler | 25 | 0.29 | 4 | 0.38 |
| pushy | track | 77 | 2.6 | 201 | 0.53 |
| poorly trained | doppler | 33 | 0.57 | 10 | 0.62 |
| poorly trained | track | 81 | 2.7 | 228 | 0.16 |

No safety violations in any run. Raw tables: `runs/compare/table.md` after a run (not in git).

## How to run more
```sh
.venv/bin/python -m opsim.compare --cows 100 --days 4 --seeds 3 \
  old="--motion doppler" new="--motion track --set track_window_s=60 --set track_dist_m=4" \
  old-pushy="--motion doppler --cow memory_avoid=0.5 --cow forage_pull=8"
```
