# HANDOFF — Fencecraft

Written 2026-11-30 MST. PR #46 implements the independent simulator foundation, head `07bee92`, not deployed.
Active branch `docs/cattle-realism-framework` adds a new documentation PR, distinct from #47, as the owner explicitly
requested. It defines the required realism/evidence standard and validation process. Based on #47 while that PR
remains open, so its review shows only the framework additions. No animal/runtime code or deployment change.
Cow-development plan opened as PR #47 (stacked on #46). Read docs/sim/cow-development.md; proposed execution order
remains PLAN.md §7. The subsequent sandbox gap inspection is complete: the original opened fence has a connected
route, verified with the real firmware geometry (136 sample points, minimum margin 25.25 m versus 15 m warning
zone). All collars were running the intended opened fence. User was editing the ranch throughout, so move-state
snapshots do not establish one unchanged trial or a causal explanation for crossing time. A separate verified
integration mismatch remains: added map water marks are annotations; the demo scenario still has only its original
modeled trough at local (40,200). No ranch state or cow movement was changed during this inspection. #97 applies.

## Built on this PR (not deployed)

Read PLAN.md §7 and [standalone guide](docs/sim/standalone.md). Decision #96 is CHOSEN (owner); #97 prohibits
steering cows toward the app's destination. The PR implements:
- NumPy-only `Simulation`/`Scenario`, physical enclosure/resources/weather and its own one-second clock.
- Separate `pip install ./sim` distribution (GPL license included), `opsim-cows` batch/real local viewer and truth output.
- Exact world checkpoints: resolved settings, adult/calf RNGs, timers and cached social geometry; strict version/source/
  NumPy checks and partial-state refusal. Earlier Herd arrays remain best-effort compatible with the legacy runner.
- Scenario-owned custom weather (same-seed custom scenarios used to overwrite each other).
- A/C/E scoreboard with fixed bands, seeds, source/config provenance and regression comparison; engineering smoke profile.
- Optional actual native-collar example: the same world supplies ideal GPS, receives only audio/pulse cues; six collars
  report and download fence 1. No engine/database required. Legacy full GPS/power/engine integration stays separate.
- Documentation and real viewer screenshots under docs/sim/images. No parameter fitting or direct cow destinations.

## Verification

Final focused command: `.venv/bin/python -m pytest -q tests/test_simulation.py tests/test_score.py
 tests/test_simulation_firmware.py tests/test_ranchfile.py tests/test_world.py
 -k 'not summer_day and not cut_off and not calves_stay'`: **33 passed**.
`opsim.score --smoke` (three seeds, with comparison): **6/6** engineering checks.
Built wheel and verified GPL license/NumPy-only metadata. Installed into a fresh venv and exercised with imports of
Fencecraft dependencies blocked; exact resume passed. Actual installed viewer exercised over real local HTTP in
Chromium, phone/desktop, pause/resume/speed/cow inspection/save, no JavaScript errors; screenshots inspected.
Python compile, JS syntax and static checks passed. Local artifacts: ignored `runs/standalone-pr46/`.
Full A/C evaluation and longer world-test selection were interrupted on owner's wrap-up request. No new full scores
or completed full-suite claim. A 15/20 and E 6/9 remain historical; C classes still need their full recorded baseline.

## What remains

PLAN.md §7: finish a full baseline before changing behaviour; then explain/fix behavioural misses with evidence.
Do not repeatedly tune on held-out CARM. Independent data/rancher review, richer world, general physical gates/barriers
and broad realism validation remain open. The independent checkpoint does not make legacy firmware/radio restart exact.

## Live deployment context (separate completed task)

Land fix live at `1bce301`, deployed 2026-12-01 03:42 UTC; all four native systemd services active, 30 live collars on
fence v5. Owner's sandbox verified with expanded land and same running dif2/opened fence 2. No cow steering (#97).
See docs/scope/sim-land-scope.md for backups/rollback. VPS backups never leave the VPS; pre-land database backup
retention through 2026-12-31; earlier dumps through 2026-12-30. This PR has not been installed on the VPS.
