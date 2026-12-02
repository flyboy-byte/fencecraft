# Audit: the independent cattle simulator (PR #46) and the cow plan (PR #47)

Claude, 2026-11-30, on Codex's PR #46 (head `07bee92`) and PR #47 (head `6375e28`). The owner asked for the audit
and said Codex's work is good and should be used. Treat this as one model checking another, not as proof.

## Verdict

Sound. No bug found that affects cow behaviour, checkpoints or the live ranch. Two small viewer problems were fixed on
the branch (`1f65ca2`). Merge both PRs. Nothing deploys: the live ranch still runs the legacy runner.

## What was checked

| Check | Result |
|---|---|
| Full test suite on `6375e28` (main checkout, Postgres container, built firmware) | **186 passed, 8 skipped** |
| Same suite from a fresh worktree without `firmware/build` | 184 passed, 1 failed (`test_fence_delivery_pipeline`: needs the built firmware; passes in the main checkout). Environment, not the PR |
| `tests/test_simulation.py` after the fixes | 18 passed; both new tests fail without the fix |
| Speed, 30 cows, one core, laptop | bare `Simulation.step`: **~836×** real time; viewer `Run` with its per-minute saves: **~785×** |
| Read: `simulation.py`, `cows.py`, `score.py`, herd/calf/weather changes, the collar example | see findings |
| #97 (no cow destinations) | holds: the only inputs are `audio()` and `pulse()`; `step()` takes no target |

## Findings

| # | Where | Finding | Severity | Status |
|---|---|---|---|---|
| F1 | `cows.py` viewer | The Origin check compares Origin with Host, both of which a DNS-rebinding page controls. A web page could pause, change speed or save. Nothing else is reachable | low | **fixed** `1f65ca2`: on loopback, the Host must be a loopback name |
| F2 | `cows.py` resume | After a hard stop (kill, power loss) `observations.jsonl` holds rows past the last checkpoint; resuming wrote them again | low | **fixed** `1f65ca2`: resume drops rows after the checkpoint |
| F3 | viewer speed | Speed accepts up to 1000×, but 30 cows run at ~800× on this laptop. Above that the viewer runs at the machine's top speed while showing the asked-for number | nit | open: show the measured rate |
| F4 | `score.py` | A and C are scored through `calibrate.py`'s own loop, not through `Simulation`. Same `Herd`, `Pasture` and hourly regrowth, so the cows are the same model; but a change made only in `Simulation` would not show in A/C | note | open: run A/C through `Simulation` when next touched |
| F5 | legacy runner | `Herd.save()` now also saves the herd's clock, timers, centre and RNG. The live sim's next restart after a deploy loads an old save without these and falls back as before (`_social()`); later restarts continue exactly | note | no action; the first restart after deploy is the one to watch |
| F6 | map water | Water marks drawn in the app are labels; the cows drink only from the scenario's trough(s). Codex found this | gap | open (gap.md) |

## Baseline scoreboard

Running at merge time (`opsim.score --sets A C --seeds 1 2 3`, 60 adults, 7 days); result goes in PLAN.md §7 when done.
