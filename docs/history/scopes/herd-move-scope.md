# Walking the herd to a new paddock (scope and design, 2026-11-30)

Status: **built and live (2026-11-30); the way of doing it is PROPOSED (Claude, #87, #89)**. Building this feature is
the owner's choice (#75). They asked for it to be scoped and planned, then built and deployed as proposed (2026-11-30);
the choices have not been agreed one by one. Background:
[commercial-app-screens](../../research/commercial-app-screens.md) §5. Order lives in [ROADMAP.md](../../../ROADMAP.md) (then PLAN §3).
Checked against the code at `33fd433`.

## 1. In short
**Open, wait, close behind each cow.** The fence opens to take in the new paddock. Once 9 in 10 of the herd are
across, each cow that has arrived gets the new fence; the rest get it when they arrive. Nobody is pushed, nobody is pulsed for
a fence moving, and nobody is left loose.

## 2. Ways considered
| Way | Who | Problem for us |
|---|---|---|
| **Open, wait, close per cow** (proposed) | Halter beef closes after most cross; Nofence arms each animal on arrival | New engine work: different cows on different fences for a while |
| Open, wait, close all at once | — | Anyone not across is outside the new fence: loose and silent until she walks in |
| Switch to the new fence at once | Nofence | Everyone is loose until she arrives |
| Creeping back fence | eShepherd, early access | Our collar goes silent for a cow the line steps past, so it cannot push. Pushing would mean changing safety rule #34, and many fence downloads |

## 3. What the rancher does
1. Fence tab → **Move herd**.
2. Draw the new paddock, or pick a saved one. If it doesn't touch the current one, draw a lane between them.
3. Preview: both paddocks, acres, who is where, "no water inside" if so. Pick a start time (now, tonight, tomorrow).
4. Watch: **"18 of 30 across"**, cows coloured across or not, a list of those still to go.
5. It finishes by itself. Buttons: **Close now** (says how many would be left loose) and **Cancel** (everyone gets the
   opened fence; no cow ends up outside).

## 4. How it works
| Stage | Engine | Collar (no change) |
|---|---|---|
| Open | Join current paddock, lane and destination into one shape (one ring, at most 64 corners, 8 keep-outs); send it as the herd fence two report intervals ahead | Switches on its own clock; everyone is inside |
| Wait | Each report: a cow is **across** when her position is inside the destination by the zone width plus 5 m | Cues as usual at the outer line |
| Close | Starts when **9 of 10** are across (a setting). The destination fence is made once; each across cow is assigned it, later cows as they arrive | Takes the new fence at her next report. If she has wandered back by then: no cues until 5 m inside (the built-in "outside when switched on" rule) |
| Done | When every active collar runs it, it becomes the herd fence and the assignments are cleared | |

Radio cost: every collar gets two fence downloads (open and close), the same as two ordinary fence changes, because
fences are already sent collar by collar.

### When things go wrong
| Case | Behaviour (proposed) |
|---|---|
| Some never cross | After 24 h an alert names them; the move keeps waiting. It never closes on them by itself |
| A collar is silent or flat | It keeps its stored fence, is listed, and doesn't block the others from closing |
| Base station or radio down | Collars keep their fences; the move pauses |
| Someone sends a different fence | The move stops and the new fence goes to everyone, as the staged move does today |
| No water in the destination | Warn before starting. Closing behind cows cuts them off from the old water |
| Cows with calves | Calves have no collar. The preview says to check calves are across before relying on the closed fence |

Safety rules #30-#35 are untouched.

## 5. Tried in the simulator (2026-11-30)
30 simulated cows, real collar firmware, two 7.8 ha paddocks side by side, a trough in each, 2 days in the first, move
at 7 am, decisions every 10 minutes from the collars' own reports. 4 runs per row. "Loose" = cow-hours outside any
working fence.

"Warnings, pulses" are the whole herd's per day over the 2 days after the move, 4-run average; the day before the move
(in one paddock, half the room) had 439 and 31.5.

| Way | Old paddock | All 30 across, hours | Loose, cow-hours | Warnings, pulses |
|---|---|---|---|---|
| Switch at once | grazed down | 0.3 · 0.8 · 2.8 · 10.2 | 7 · 12 · 70 · **300** | 290, 19.0 |
| Open, close all at 9 in 10 | grazed down | 0.3 · 0.8 · 2.0 · 3.2 | 0 · 0 · 0 · 0 | 264, 18.6 |
| Open, close all at 9 in 10 | not grazed | 1.3 · 3.7 · 4.7 · 8.5 | 0.2 to 0.3 each | **240, 18.4** |
| Open, close each on arrival | grazed down | 0.3 · 0.8 · 2.0 · 2.8 | not measured | 265, 21.2 |
| Open, close each on arrival | not grazed | 1.2 · 2.2 · 4.3 · 7.0 | 0.3 · 1.0 · 2.5 · 2.5 | 302, 20.9 |
| Open, close each from 2 in 3 | grazed down | 0.3 · 0.8 · 2.0 · 3.2 | 0 · 0 · 0 · 0 | 263, 18.4 |
| Open, close each from 2 in 3 | not grazed | 1.3 · 3.8 · 4.7 · 8.8 | 0 · 0 · 0 · 0 | 290, 21.4 |

No safety violations in any run. A creeping back fence was also run (grazed down): the herd crossed in under 2 hours,
before the line reached it, so it says nothing about creeping.

**What it shows**
- Switching at once is the risk: in the worst run the whole herd was loose for 10 hours.
- Closing cow by cow early left nobody loose from 2 in 3, but where the old paddock was still good it drew more
  warnings than closing together (290 against 240 a day, higher in all 4 pairs). The likely cause, not checked, is
  splitting the herd.
- So the default is **9 in 10, then cow by cow**: the timing of the low-warning rows with nobody forced off the opened
  fence. **That exact mix was not run**; step H2 checks it.

**How much to trust it:** little for timing. The cow model was never fitted to paddock moves, the simulated herd goes
in one bunch, the paddocks are small and adjacent, and 4 runs is few. It does show the mechanism works with the real
firmware, and what switching at once risks. Script and results: `runs/herd-move-2026-11-30/` (git-ignored, laptop
only); step H2 puts a repeatable version under `tests/` or `tools/`. In the script the fence is sent per collar by the
sim's stand-in backend, so the engine in step H1 is not yet exercised.

## 5a. Run again through the real engine (2026-11-30)
The mix proposed above, now as built: real firmware, base agent, engine and database. `python tools/herd_move_trial.py
--seeds 1 2 3 4 --grazed 0.25 1`, with 1 day before the move: 30 dry cows, two 7.8 ha paddocks, a trough in each, the
move asked for at 7 am, the engine taking its turn every simulated minute, 2 days watched afterwards. Hours count from
the opened fence switching on. "Warnings, pulses" are the herd's per day: the day before the move, then the two after.

| Old paddock | Seed | Closing from, h | Finished, h | Outside her fence from a close | Escapes | Warnings, pulses before → after |
|---|---|---|---|---|---|---|
| grazed to a quarter | 1 | 0.7 | 1.2 | none | 0 | 301, 23 → 357, 30 |
| grazed to a quarter | 2 | 9.8 | 10.3 | none | 0 | 288, 21 → 332, 19 |
| grazed to a quarter | 3 | 0.7 | 1.0 | none | 0 | 361, 26 → 328, 22 |
| grazed to a quarter | 4 | 11.5 | 11.8 | none | 0 | 419, 29 → 280, 17 |
| not grazed | 1 | 24.0 | 24.5 | **1 cow, 4 min** | 0 | 301, 23 → 336, 24 |
| not grazed | 2 | 12.3 | 12.8 | none | 0 | 288, 21 → 258, 13 |
| not grazed | 3 | 24.7 | 24.8 | none | 0 | 361, 26 → 265, 15 |
| not grazed | 4 | 25.2 | 25.5 | none | 1 (about a minute, 10 h after finishing) | 419, 29 → 279, 17 |

- All 8 finished with every cow in the new paddock. **No safety violations.**
- "Nobody loose from a close" was **not quite met**: in one run one cow had wandered back when her new fence arrived,
  got no cues (as designed), and was inside it 4 minutes later. One close in 240.
- The one escape came 10 hours after its move had finished (hour 35.5 against 25.5), on the new paddock's fence: not
  caused by closing. Found by running the two runs with a cow outside again (`--seeds 4 1 --grazed 1`); both repeated
  the same hours, and the trial now records each such moment (`incidents`).
- With the old paddock not grazed the herd mostly took about a day: in 3 of 8 runs the 24 h alert would have fired.
- Little to trust for timing, as above: the cows were never fitted to paddock moves.

## 6. Build
H1 built and deployed 2026-11-30; H2-H3 built and deployed 2026-11-30 (as built: [engine.md](../../../server/docs/engine.md)). Added to the plan while building:
`fence.herd`, so a fence for some cows never counts as the herd's. The "done when" is met by
`tests/test_collar_fences.py`, one test of it through the real firmware and simulated radio.

| Step | Work | Size | Done when |
|---|---|---|---|
| H0 | Groundwork and paddock facts ([app-gaps](app-gaps-scope.md) §0-§2): sandbox upgrades, area, water marks | S-M | see there |
| H1 | **Per-collar fences.** `collar_fence` table (collar → fence version, empty = herd fence); `desired_downlinks`, delivery counts, "not on every collar" alert, `/api/state` use it; each pulse's "fence then" comes from that collar's reports, not the herd's newest fence | M | two collars hold two fences through the simulated radio; one-fence ranches behave as before |
| H2 | **Move engine** in `moves.py`: shape joining, stages, alerts; advanced by the engine's jobs (live ranch) and the sandbox runner; replaces the 2-6 fence staged move | M | sim runs: everyone across, zero loose from a close, zero safety violations; cancel and a silent collar tested |
| H3 | **App:** Move herd flow, progress, map colours, history shows the destination during a move | M | phone-width test of make, watch, cancel |
| H4 | **Demo moves itself** this way instead of the daily strip jump, on the live ranch | S | a week on the live ranch, checked with `vps-pull` |

Later, if wanted: a chain of moves on a schedule; per-group moves ([app-gaps](app-gaps-scope.md) §6).

Code touched: `server/engine/{moves,fences,api,alerts,ingest,schema.sql,db}.py`, `sandbox_runner.py`,
`app/web/{fence,map,playback,views}.js`, `sim/opsim/scenario.py` (H4), `deploy/vps/rollback-live.sql`.

## 7. Choices that are the owner's (default used unless they say otherwise)
| Choice | Default |
|---|---|
| Open, wait, close per cow | yes |
| Start closing when | 9 of 10 across |
| Cows that never cross | alert after 24 h, keep waiting |
| The staged move in the sandbox | replaced by Move herd |
| "On a schedule" (#75) | a start time; chains of moves later |
