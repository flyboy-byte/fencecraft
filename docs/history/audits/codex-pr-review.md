# Review guide for the open Fencecraft PRs

Snapshot 2026-11-29. The implementation and assessment PRs below were open. `main` was at `8beecff`. The listed
heads are what this guide describes. Check GitHub for newer commits before giving a verdict. Local verification
shows specific flows work. The rollout and product questions still need review.

## What the owner asked for

- Use the full ranch app for cattle, with a map, herd, fences, and alerts. Use Monil and other commercial systems as
  workflow references. A rancher should be able to spot which animals need attention and which collars are behind.
- Keep the regular ranch focused on operational controls. The browser-owned sandbox adds simulator controls and
  modeled herd behavior. Include the entire simulator catalog behind a usable Advanced screen. Decision #82 in #19
  supersedes the earlier shortlist in #68.
- Keep the real-time live demo accessible. Anonymous visitors watch it once sandbox mode is enabled. The live
  owner retains operator access. Each sandbox has separate data and a clock, with no signup required.
- Use the sim as the proving ground for cattle. Hardware remains paused. Account sharing, guided herd movement,
  and field validation remain open.
- Preserve research evidence over time. Track modeled herd and collar outcomes separately from actions taken by
  visitors. Verify the public app stays usable under load or worker loss. Review the PWA for mobile distribution
  and prepare the Android Trusted Web Activity release path.

## Review in this order

| PR and head | Scope | Review first |
| --- | --- | --- |
| [#17 · Hosted sandbox foundation](https://github.com/flyboy-byte/fencecraft/pull/17/files) `cc31cbb` | Moves legacy live tables and monthly partitions into `ranch_live`. Adds cookie-owned schemas and lifecycle APIs. | Review `server/engine/db.py` and `sandbox.py`. Check migration and rollback against a restored real backup. The schema move runs at engine startup even if `OP_SANDBOX` is off. Look for direct SQL tools that still assume live data is in `public`. |
| [#18 · Sandbox runner and full app](https://github.com/flyboy-byte/fencecraft/pull/18/files) `7938c58` | Opens `/mine` in the full app and connects the native simulator, base agent outbox, and engine. Adds pause, speed, sleep/wake, and reset. | Review `server/engine/sandbox_runner.py`. The current runner is a separate process that hosts multiple native simulations in that process. Review abrupt crash recovery and resource use before enabling it for outsiders. |
| [#19 · Operator controls and settings](https://github.com/flyboy-byte/fencecraft/pull/19/files) `cc62be9` | Adds settings, fast-forward, a move preview using collar fixes, and a separate view of modeled behavior. The second commit is the dedicated settings screen. | Review `sandbox_settings.py` and `app/web/sandbox-settings.js`. Check representative values in every section, plus conflict and resource limits. All 150 settings are listed. Hosted cattle profile and raw truth-track output are fixed, and other hosted values are bounded. Applying overrides resets the ranch and clears its history. |
| [#20 · Ranch overview and staged moves](https://github.com/flyboy-byte/fencecraft/pull/20/files) `bda7b91` | Adds map shortcuts to animal issues and per-collar fence readiness. Runs ordered stages of two to six saved fences in the sandbox. | Review `server/engine/moves.py` and `app/web/fence.js`. Test a slow collar, stop and manual override, and pause or recover with a stage already issued. Activation confirms collar state. The operator still checks animal locations. |
| [#22 · Sandbox runner recovery](https://github.com/flyboy-byte/fencecraft/pull/22/files) `2ea4894` | Holds the sandbox clock at the last completed step when the runner is unavailable. Shows stale state, preserves drafts, and gates time-based commands. | Review `server/engine/db.py`, `sandbox.py`, and `tests/test_sandbox_recovery.py`. The test kills the worker during 60× fast-forward with a fence pending and verifies restart, activation, and restoration of the prior pause and speed. |
| [#23 · Sandbox capacity guard](https://github.com/flyboy-byte/fencecraft/pull/23/files) `fb09cf5` | Checks disk and memory headroom, pauses sandbox work, and adds systemd and Nginx limits. | Review `server/engine/resources.py` and `deploy/vps/`. Measure live ingest and database performance during two 60× runs. |
| [#24 · Demo research collection](https://github.com/flyboy-byte/fencecraft/pull/24/files) `1b87259` | Opt-in sandbox observations, separately gated simulated live observations, and daily action counts. Owner-only read API and 90-day server retention. | Review `server/engine/research.py`. Exercise the disclosure, withdrawal, preservation of missing samples, and access controls. |
| [#25 · Security and mobile rollout](https://github.com/flyboy-byte/fencecraft/pull/25/files) `1fba6f5` | Bounds app rate-limit state. Adds offline app entry and scopes trusted origin access and Android app signing. | Review `app/web/sw.js`, the origin settings, and `deploy/docs/demo-operations.md`. Check real clients behind the edge and PWA installs on real devices. |
| [#26 · Research archive](https://github.com/flyboy-byte/fencecraft/pull/26/files) `60556ce` | Orders observation commits for the cursor and adds a resumable private SQLite archive. | Try `tools/research-export.py` against staging, stop an export midway, resume, and restore the private archive. |
| [#16 · Local simulator sandbox](https://github.com/flyboy-byte/fencecraft/pull/16/files) `0581c87` | Standalone `opsim.ui` scenario runs, timed fence moves and deterministic initial outage. Includes a fix for the old simulator page's JavaScript syntax. | Decide whether to keep it as an engineering tool. It has no hosted browser ownership. A merge-tree check against #20 reported no conflicts. Combined behavior has not been tested. |
| [#15 · Repairable collar assessment](https://github.com/flyboy-byte/fencecraft/pull/15/files) `aa68e9e` | Docs-only recommendation for field-swappable modules and an inert cattle mockup. The stimulus board is a separate decision. | Treat the Wio Tracker L1 Lite and the carrier as candidates. The PR does not establish hardware performance or change the current pause. |

The hosted PRs are stacked in table order from #17 through #26. #17 targets `main` and each subsequent hosted PR
targets the previous hosted PR's branch. Verify each child still compares against its intended parent after merging.
A squash merge can require rebasing a child before retargeting it. Keep the parent branch until its child is retargeted.

## Follow-up PRs based on #26

The following diffs are intentionally small. Merge each against its listed parent. Keep the children on their current
parent until that parent lands. After a squash merge, rebase the child onto the target and inspect its diff before
retargeting. Use `git rebase --onto <new-target> <old-parent-tip> <child-branch>` on a local review copy. A plain merge of the paths below was checked in a disposable local branch.

| PR and head | Parent | Intent and entry point |
| --- | --- | --- |
| [#27](https://github.com/flyboy-byte/fencecraft/pull/27/files) `7718efc` | #26 | Confine optional research SQL failures to savepoints. Review `server/engine/research.py`. |
| [#28](https://github.com/flyboy-byte/fencecraft/pull/28/files) `6cd75d6` | #26 | Share one active main refresh per browser tab. Review `app/web/app.js` and the delayed-response test. |
| [#29](https://github.com/flyboy-byte/fencecraft/pull/29/files) `1a9bc5d` | #26 | Give owners aggregate capacity and worker freshness at `GET /api/operations/sandbox`. |
| [#30](https://github.com/flyboy-byte/fencecraft/pull/30/files) `df52cc1` | #26 | Reclaim expired sandbox schemas in small batches through engine maintenance. |
| [#31](https://github.com/flyboy-byte/fencecraft/pull/31/files) `8d9c8eb` | #30 | Keep Empty ranches out of the native worker's active slots. |
| [#32](https://github.com/flyboy-byte/fencecraft/pull/32/files) `da73944` | #26 | Check a private SQLite archive and report gaps within runs with `tools/research-coverage.py`. |
| [#33](https://github.com/flyboy-byte/fencecraft/pull/33/files) `68e7dea` | #28 | Release reads after 12 seconds. Preserve the behavior of writes and downloads. |
| [#34](https://github.com/flyboy-byte/fencecraft/pull/34/files) `f4231f4` | #26 | Bound CSV streams independently of normal dashboard use. Verify the disconnect path in `tests/test_csv_budget.py`. |
| [#35](https://github.com/flyboy-byte/fencecraft/pull/35/files) `cc1317a` | #26 | Account for inherited cgroup memory limits before allowing sandbox work. |
| [#36](https://github.com/flyboy-byte/fencecraft/pull/36/files) `e5ff418` | #33 | Show when the browser received its last ranch snapshot while reconnecting. |
| [#37](https://github.com/flyboy-byte/fencecraft/pull/37/files) `0ec59d4` | #26 | Export scenario start and a settings fingerprint with research observations. |
| [#38](https://github.com/flyboy-byte/fencecraft/pull/38/files) `452ff7d` | #26 | Generate Android Digital Asset Links from real signing inputs and serve the file through Nginx. |
| [#39](https://github.com/flyboy-byte/fencecraft/pull/39/files) `4a1eaf6` | #31 | Exercise live ingest alongside two native 60× sandboxes using `tests/test_demo_workload.py`. |
| [#40](https://github.com/flyboy-byte/fencecraft/pull/40/files) `4101705` | #27 | Bound research SQL waits independently from ordinary ranch queries. |
| [#41](https://github.com/flyboy-byte/fencecraft/pull/41/files) `37ed91b` | #26 | Bound cached schema/month lookups across repeated sandbox resets. |
| [#42](https://github.com/flyboy-byte/fencecraft/pull/42/files) `3f9a0af` | #26 | Start the full stage hold after all active collars confirm. |
| [#43](https://github.com/flyboy-byte/fencecraft/pull/43/files) `9eede4e` | #26 | Preserve the requested fast-forward target if the finishing sync fails. |
| [#44](https://github.com/flyboy-byte/fencecraft/pull/44/files) `fa8aedc` | #26 | Wire the presets and firmware catalog into the installed engine unit. |

The dependent paths are **#27 → #40**, **#28 → #33 → #36**, and **#30 → #31 → #39**. The rest target #26
directly. For a combined local review, use a scratch checkout and merge the leaves:

```sh
git fetch origin
git switch -c review/fencecraft-demo origin/codex/demo-research-archive
for branch in research-sql-budget sandbox-operator-status hosted-demo-workload-check \
  research-archive-coverage ranch-snapshot-status csv-export-capacity sandbox-cgroup-headroom \
  research-scenario-provenance twa-asset-links partition-cache-budget \
  staged-move-confirmed-hold fast-forward-completion installed-engine-presets
do
  git merge --no-edit "origin/codex/$branch" || break
done
```

The 18 follow-up PRs merge cleanly in the order above. The full 69-test Python suite passed on the combined
#27–#40 tree, including the live-path simulation and cattle behavior. A separate combined run including #41
passed 64 tests with the slower end-to-end and cattle-model suites excluded. The final CSV follow-up declared the
existing cancellation dependency and added coverage of both ASGI disconnect versions. Both cases passed on the
tree through #41. All 40 native firmware tests passed. With #42 and #43 included, four staged move, runner,
and workload tests passed on the combined tree. The [integration audit](demo-integration-audit-2026-11-29.md)
records the remaining checkpoint, scheduling, staging, and research gaps.

The [cutover readiness checklist](hosted-rollout-readiness-2026-11-30.md) includes the packaged install rehearsal,
database migration and rollback checks, and the remaining VPS gates. Include #44 before testing the installed app.

The checks below use a disposable Postgres database, a native simulator and, for phone behavior, system Chromium.
The PRs leave VPS deployment, edge verification, sustained workload measurements, and signed Android validation
as distinct staging and release tasks.

## Reproduce the tests

Use a clean checkout of `origin/codex/demo-research-archive` for the combined app. Use Docker or a disposable Postgres
admin DSN in `OP_TEST_DB` for the database tests. The tests create and drop temporary databases.

```sh
git fetch origin
git switch --detach origin/codex/demo-research-archive
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
cmake -S firmware -B firmware/build -G Ninja
cmake --build firmware/build
firmware/build/op_tests
.venv/bin/pytest -q tests/test_sandbox.py tests/test_sandbox_runner.py tests/test_staged_moves.py \
  tests/test_engine.py tests/test_agent.py tests/test_ranchfile.py tests/test_fence_fixtures.py tests/test_e2e.py \
  tests/test_sandbox_recovery.py tests/test_world.py tests/test_sandbox_resources.py \
  tests/test_demo_research.py tests/test_public_limits.py tests/test_pwa.py tests/test_research_export.py
```

`test_e2e.py` runs a six-hour simulation in about three wall-clock minutes and checks live-path reconnection,
ingest and fence delivery. `test_sandbox_runner.py` exercises native collar activation, isolated reads and writes,
settings, fast-forward, pause, sleep/wake and deletion. `test_staged_moves.py` checks stage gating in Postgres,
including the hold time, manual override and completion. It uses controlled collar confirmations. The full staged
sequence through lossy simulated radio is still worth exercising in a soak. At the #22 snapshot, 41 selected Python
regression tests passed, including the six-hour live-path simulation and the worker recovery tests. The five
cattle behavior tests, phone-width recovery test, and 40 native firmware tests also passed in separate runs.
The later PRs added focused tests for the capacity guard, owner-only exports, retention, archive rollback and resume,
and offline recovery at 390 px. At the #26 head, 49 repository tests passed in one run. A separate local pipeline smoke used a browser opt-in, the native sandbox runner, the owner API, and two exports into the same
archive. The longer E2E and cattle suites passed in the preceding run. That run hit the production low-disk
guard in one runner workflow test, which #26 now runs with a test-specific budget. The rendered Nginx template
passed local syntax validation.

### Phone review

Use a fresh local PostGIS database. Set `OP_DB`, `OP_PASSWORD`, and `OP_AGENT_TOKEN` to local test values.
Run the two commands from the same checkout in separate terminals with the same `OP_DB`.

```sh
OP_PUBLIC=1 OP_SANDBOX=1 .venv/bin/python -m engine.main
OP_SANDBOX=1 .venv/bin/python -m engine.sandbox_runner
```

The runner needs the compiled `libopsim.so` and `sim/ranches`. For a wheel install, point `OP_SANDBOX_PRESETS`
to the preset directory, `OPSIM_ROOT` to the source tree, `OPSIM_LIB` to the compiled library, and `OP_APP_DIR`
to `app/web`.

1. In a clean browser at phone width, open the live app. Follow **Make your own ranch** to `/mine` and start a cattle
   preset. Keep another browser open to check that it gets its own start form.
2. Open **Ranch → Advanced settings**. Change a walking setting and apply it with a reset. Verify the saved
   override. Try **Custom only**, **Use preset**, and cancel. Check the regular ranch for ordinary operator controls.
3. Schedule a new fence. Make sure the preview distinguishes inside, outside, and stale fixes. Use the map
   overview to reach the pending collars and the animals that need attention without hunting for the right tab.
4. In the sandbox, use two previously saved fences to start a staged move. Check that the next stage waits for
   collar confirmations. Try fast-forward and see that the prior speed and pause preference return. Try stopping
   a plan after a stage was sent. The sent stage stays scheduled.
5. Have a cattle operator try the workflow without prompting. Ask which animal they would check before the move.

Codex ran Chromium smoke checks at 390 px against local services for browser ownership, Advanced settings,
fast-forward, ranch overview shortcuts, and starting and stopping a staged move. These were local smoke checks. An additional phone-width check killed the worker while a fence draft was open and
verified that it stayed editable while Send was disabled until the runner reconnected. That test is now in
`tests/test_sandbox_recovery.py`. It runs when system Chromium and the optional Python package `playwright`
are installed. No rancher has been observed using the new flow.

## Questions before rollout

1. **Migration and rollback.** Back up the live database and test a restore in isolation. Compare counts, report
   partitions, live agent progress, and current fence versions before and after startup on the copy. Review the
   rollback procedure before bringing an older engine back. A clean P1 test database is only part of that evidence.
2. **Crash recovery.** #22 addresses the unbounded clock extrapolation found at #20. The pending-fence and
   fast-forward crash test covers one local kill and restart. Check checkpoint consistency, durable outbox replay
   during a database outage, repeated restarts, and loss of the worker during each staged-switch phase under load.
3. **Concurrency and isolation.** Measure CPU, memory, storage growth and app latency with several active ranches at
   60×, including a busy live ranch. Exercise parallel browsers, interrupted reset, credential loss, and expiry.
   The runner defaults to two awake ranches. Validate the systemd unit and perform a sustained VPS staging soak.
4. **Public edge and phones.** Verify the origin only accepts intended ingress and the app sees the real client
   address behind the edge. Check PWA install and upgrades on Android and iOS. The TWA package and signed Digital
   Asset Links depend on the release domain and signing identity.
5. **Longitudinal research.** Confirm consent and archive retention wording before enabling collection. Export,
   interrupt, and resume on staging. Restore a private archive and inspect gaps, build changes, and sample coverage.
   Keep operator usage and simulated herd behavior distinct when drawing conclusions.
6. **Product fit.** Real cattle field results remain unverified. Before funding separate hardware, find out whether
   operators value rehearsing a move and recognizing a late collar, and whether OpenCollar can meet their requirements.
   Integration is a proposal. The owner has not decided to replace Fencecraft's collar path.

[Monil move workflow](https://www.monil.com/us/support/moving-animals-between-virtual-fences) ·
[Halter scheduling](https://www.halterhq.com/en-us/features/virtual-fencing) ·
[OpenPasture software and simulator](https://github.com/open-pasture/openpasture) ·
[OpenCollar hardware](https://github.com/open-pasture/opencollar)
