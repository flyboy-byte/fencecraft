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
- Expect small doc conflicts with `main` (`PLAN.md`, `decisions.md`, `docs/history/ideas-to-2026-12-01.md`, `docs/README.md`).
- Set commit authors to the GitHub noreply identity on the combined branch.

## Closed 2026-11-30
The owner: "Close the prs if they are still open". All 30 were still open and all were the repository owner's account;
each was closed with a one-line comment saying where its work went. **No branch was deleted**, so every head below can
still be read (`git fetch origin pull/<n>/head`). GitHub shows them as closed, not merged, because `11b7463` squashed
them together.

Check made before closing: for each pull request, how many of the non-blank lines it added (against its own base) are
present in the same file at `11b7463`. Under 100 % is expected where a later pull request in the stack, one of the five
fixes above or a document merge rewrote a line; this counts lines, it does not prove behaviour. Behaviour was checked
by the tests and rehearsal before the deploy.

| PR | Title | Head | What happened | Added lines found in `11b7463` |
|---|---|---|---|---|
| #15 | Assess a repairable Fencecraft collar | `aa68e9ec4` | in `main` (`11b7463`) | 8 of 8 |
| #16 | Add an interactive fence-move sandbox | `0581c87ae` | **not merged**: the hosted sandbox replaced it | 9 of 160 |
| #17 | Add hosted sandbox ranch isolation and lifecycle | `cc31cbbd5` | in `main` (`11b7463`) | 338 of 371 |
| #18 | Run browser-owned sandboxes in the ranch app | `7938c58e9` | in `main` (`11b7463`) | 459 of 538 |
| #19 | Add sandbox settings, fast-forward, and move preview | `cc62be99e` | in `main` (`11b7463`) | 586 of 617 |
| #20 | Show ranch priorities and stage sandbox fence moves | `bda7b912b` | in `main` (`11b7463`) | 382 of 416 |
| #21 | Hand off the open Fencecraft PRs for review | `8872fd8b6` | audit documents taken; its `HANDOFF.md` not used | 247 of 273 |
| #22 | Hold sandbox time when the simulator stops reporting | `2ea4894f9` | in `main` (`11b7463`) | 225 of 230 |
| #23 | Protect the live ranch from sandbox resource pressure | `fb09cf538` | in `main` (`11b7463`) | 205 of 223 |
| #24 | Collect bounded opt-in demo research data | `1b87259fd` | in `main` (`11b7463`) | 265 of 279 |
| #25 | Bound demo request state and scope PWA and TWA rollout | `1fba6f50b` | in `main` (`11b7463`) | 213 of 240 |
| #26 | Preserve longitudinal demo research in a resumable archive | `60556cec3` | in `main` (`11b7463`) | 171 of 173 |
| #27 | Keep ranch operations running when research SQL fails | `7718efcad` | in `main` (`11b7463`) | 33 of 36 |
| #28 | Keep slow ranch refreshes from overlapping | `6cd75d6a5` | in `main` (`11b7463`) | 81 of 84 |
| #29 | Expose owner-only sandbox capacity and worker freshness | `1a9bc5d1e` | in `main` (`11b7463`) | 50 of 50 |
| #30 | Reclaim expired sandbox storage during quiet periods | `df52cc1f8` | in `main` (`11b7463`) | 63 of 64 |
| #31 | Reserve simulator slots for ranches with cattle | `8d9c8ebb7` | in `main` (`11b7463`) | 39 of 40 |
| #32 | Check research archives and report gaps by source | `da73944fa` | in `main` (`11b7463`) | 89 of 89 |
| #33 | Recover the ranch app from stalled data reads | `68e7dea06` | in `main` (`11b7463`) | 75 of 80 |
| #34 | Reserve database capacity during ranch CSV downloads | `f4231f4f3` | in `main` (`11b7463`) | 94 of 94 |
| #35 | Honor inherited memory limits before running sandboxes | `cc1317a3e` | in `main` (`11b7463`) | 59 of 59 |
| #36 | Show ranch snapshot freshness while reconnecting | `e5ff418f0` | in `main` (`11b7463`) | 40 of 40 |
| #37 | Record stable scenario provenance for demo research | `0ec59d49b` | in `main` (`11b7463`) | 34 of 34 |
| #38 | Prepare Digital Asset Links for the Android wrapper | `452ff7dcc` | in `main` (`11b7463`) | 63 of 63 |
| #39 | Verify live ingest alongside two fast sandboxes | `4a1eaf65f` | in `main` (`11b7463`) | 65 of 65 |
| #40 | Bound research queries so ranch operations can proceed | `410170530` | in `main` (`11b7463`) | 44 of 44 |
| #41 | Bound the report partition lookup cache | `37ed91b04` | in `main` (`11b7463`) | 36 of 37 |
| #42 | Start staged fence holds after collar confirmation | `3f9a0afc8` | in `main` (`11b7463`) | 40 of 40 |
| #43 | Keep fast-forward pending until the completed clock is durable | `9eede4e39` | in `main` (`11b7463`) | 25 of 25 |
| #44 | Fix sandbox settings in the packaged VPS engine | `fa8aedc6a` | in `main` (`11b7463`) | 2 of 6 |
