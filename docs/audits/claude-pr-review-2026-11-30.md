# Review of Codex's pull requests #15-#44 (Claude, 2026-11-30)

Against `main` at `8beecff`. All 30 were open. Nothing was merged, commented on or deployed. Verdict: **working code
that mostly follows the plan; fix five things before it goes live.**

## Method and results
- Read the diffs, then merged every branch in a throwaway clone: **no conflicts**.
- Merged tree: firmware 40 tests, 0 failed. Python **70 passed, 1 failed** (71, phone-browser tests included). The
  failure, `test_fence_delivery_pipeline` (websocket teardown), also happens on `main`: 1 of 25 repeats there, 2 of 25
  on the merged tree.
- Throwaway probes for rollback, oversubscription, setting limits and memory. Nothing touched the VPS database.
- Access rules: every ranch route resolves the ranch before using it; no cross-ranch path found. No browser-settable
  value reaches the firmware's pulse limits.

## Fix before deploy
| # | Problem | How it was shown | Suggested fix |
|---|---|---|---|
| 1 | **Rollback trap** (#17, `db.py` `migrate_live`). The old engine sees an empty ranch after the move to `ranch_live`; the new engine then fails at start with `DuplicateTable` | Old schema, 30 collars, new engine, old engine (0 collars), new engine (fails) | Handle `public` tables beside `ranch_live` with a clear stop or a merge; write and rehearse a reverse migration; dump first |
| 2 | **Third visitor** (#18, `sandbox_runner.py`). Slots go to the two most recently polled ranches, so three browsers swap places continually | 75 s at 10x: 2 browsers, 2 simulator loads, 643-700 ranch s each; 3 browsers, **18 loads**, 389-497 ranch s | Minimum time in a slot and a visible queue; raise `--max-awake` after measuring on the VPS |
| 3 | **Zero values crash** (#19, `sandbox_settings.py`): `cows.forage_pull`, `cows.memory_half_life_d`, `gps.tau_s`, `gps.bad_every_h` raise `ZeroDivisionError`. Any session error is permanent until reset | 300 accepted extreme values, each alone on the demo preset for 15 sim minutes; these four failed | Exclude 0; retry with backoff (sandbox-scope §5.4) |
| 4 | **Expiry** (#17, `sandbox.py`): `expires_at` and the cookie are set at creation and never extended | Code | Extend both on visits (scope: deleted after 14 days unvisited) |
| 5 | **Deploy gaps**: `install.sh` keeps an existing nginx site and doesn't enable the sandbox service. The database move runs on any deploy, sandbox on or off | Code; Codex's audit notes the first part too | Apply the nginx changes deliberately; one documented step to start the worker |

## Smaller
- Staged moves (#20) send each fence with warnings auto-accepted, including cows outside the new fence. One silent collar
  stalls a move until someone stops it.
- The research collector (#24-#26) can roll back ranch work on a research SQL error until #27 and #40 are in: merge together.
- All sandboxes run inside one process (scope: one child each), so a native crash stops all of them until restart.
- #39 steps the runner once with 6 cows per ranch. It is a smoke test, not a load measurement.
- The new nginx caps (40 requests/s, 24 connections) are shared by all visitors; a few busy clients could slow everyone
  (not tested).
- Differs from sandbox-scope: 2 awake (8), sleep after 5 min (30), 5 new per address per day (3), 32 total; every
  settings change resets and clears history; no ranch-file export.
- Memory has room: two 50-cow ranches peaked at 89 MiB (106 MiB on a 5 km pasture) against a 320 MiB cap, on the laptop.
- `features.md`, `README.md` and `engine.md` are mostly not updated for the new features.

## Against the plan
| Plan | In the PRs |
|---|---|
| `/mine`, browser id, schema per ranch, live view only (#65, #67, #76) | done |
| All settings (#82, replaces #68) | done; owner confirmed 2026-11-30 |
| Walking the herd (#75) | not built; ordered moves between saved fences instead |
| Believable cows (#77) | not touched |
| Commercial app research (#74) | not done |
| Not planned | research data collection, Android wrapper prep, collar repair note |

## Merging
- One combined branch from #17-#20 and #22-#44, the five fixes on it, one merge. Stack: #17 → #18 → #19 → #20 → #22 →
  #23 → #24 → #25 → #26; then #27 → #40, #28 → #33 → #36, #30 → #31 → #39, and the rest on #26.
- #15 is a hardware note: fine to keep. #16 is a separate local simulator page that the hosted sandbox replaces: close.
- #21 replaces `HANDOFF.md` and drops open items, verify steps and the do-not-re-raise list: don't take that file. Its
  audit docs can be copied over.
- Expect small doc conflicts with `main` (`PLAN.md`, `decisions.md`, `IDEAS.md`, `docs/README.md`).
- Set commit authors to the GitHub noreply identity on the combined branch.
