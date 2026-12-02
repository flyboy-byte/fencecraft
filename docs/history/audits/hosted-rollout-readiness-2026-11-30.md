# Hosted simulation rollout readiness

Review date 2026-11-30. This covers the simulated live ranch and browser-owned sandboxes. Treat the first
cutover as a monitored run. Widen access after the staging checks pass.

## Merge and install

1. Review the hosted stack from #17 through #26, then use the parent order in the
   [PR review guide](codex-pr-review.md). Include the [installed-engine path fix](https://github.com/flyboy-byte/fencecraft/pull/44) before trying Advanced settings
   and reset. The hub PR is #26. The three after-#26 dependency chains are listed in the guide.
2. Record the exact deploy SHA and build its wheel and native library before the cutover. The installer updates
   the release directory in place. Keep the prior release available and deploy from a clean checkout of the
   selected SHA. Confirm the engine and worker both have `OP_SANDBOX_PRESETS=/opt/open-pasture/sim/ranches` and
   `OPSIM_ROOT=/opt/open-pasture`. The worker also needs the compiled `OPSIM_LIB`. Check that the service
   account can read the web files, presets, firmware source and library.
3. Review the effective HTTPS Nginx block. `install.sh` preserves an existing site file, so the new limits and
   Android association location require review and application to that block. Validate the effective configuration
   before reloading. Verify the app sees the intended client IPs through the actual proxy chain.
4. Plan the sandbox worker start explicitly. The installer installs its unit and enables only the older live
   services. Apply the selected flags to the shared environment file, reload units after changing definitions
   and restart the engine and sandbox worker on the same revision. Stage on loopback or behind access control.
   `OP_PUBLIC=0` makes the live ranch owner-only and can coexist with reachable sandbox routes.
5. Start with research collection flags off. Enable them separately on a known simulated ranch after an owner
   export and restore check. Set `OP_BUILD_ID` to the deployed revision when collecting observations.
   Android signing and real-device testing are separate from the first monitored web run.

## Backup and rollback

Make a private pre-cutover database dump and rehearse restoring it into a separate database. Record the live
collar count, latest timestamps and fence version, report partition inventory, and the base agent's store ID and
acknowledged sequence. Preserve the matching release, units, Nginx configuration, and a consistent copy of the
simulator and agent state. If taking file copies, quiesce their writers and preserve any SQLite sidecars together.
Record how to handle telemetry accepted after the backup. Restoring an older database can move its acknowledgment
cursor behind the agent's durable outbox.

The engine migrates the live tables from `public` to `ranch_live` during startup, including when the sandbox
feature is off. Rolling back across that boundary requires a rehearsed database restore or a reviewed reverse
migration. Pair the restored database with the old release and matching agent/simulator state. Check live data and
resume ingest in the planned order. HTTP `/healthz` checks database connectivity. Compare collar, fence, report,
and ingest cursor data before declaring rollback complete.

For a sandbox-only incident, protect the shared ranch first. Keep the migrated engine and use an access-controlled
maintenance window or gate the sandbox routes at the edge before stopping its worker. Switching only
`OP_SANDBOX=0` while keeping `OP_PUBLIC=1` permits the old anonymous live editing behavior. Verify the desired
viewer and editor rules after any flag changes.

## Canary checks and stop conditions

| Check | Pass for the monitored rollout |
| --- | --- |
| Live data | The same collar IDs and fence version appear after migration. A new report arrives and the agent cursor advances. Local `/healthz` stays healthy. |
| Browser isolation | Two browser profiles perform preset creation, Advanced settings, reset, pause, and a short fast-forward. The shared live ranch stays view-only for anonymous viewers when sandbox is enabled. |
| Worker budget | The owner endpoint `/api/operations/sandbox` shows a fresh capacity report. At two active sandboxes, measure live latency, worker RSS, restarts, and database growth. Use a third browser to observe eviction and wait behavior before opening broadly. |
| Recovery | Stop one worker during a planned test, confirm the app shows stale data, and verify retry. The staged hold and fast-forward completion tests cover their targeted failure cases. Checkpoint and database clock reconciliation across an arbitrary crash remains open. |
| Research | When collection is enabled, opt in one browser, withdraw another, export as owner, and restore the archive privately. Record the deployment build and identify missing hours before analyzing results. |

Pause rollout for missing live records, stuck ingest, repeated worker restarts, stale capacity, or sustained
degradation versus the pre-cutover measurement. The local test results and remaining staging work are recorded
in the PR review guide.

## Local evidence

- The combined stack passed 70 Python regression tests, followed by the six-hour simulated ranch, agent, engine
  and Postgres end-to-end test in a separate run on the tree including #44. All 40 native firmware tests passed.
- The wheel was built from a clean archive and used outside the source checkout. Advanced settings failed
  without the service paths. With the two paths from #44 set, Advanced settings and reset worked and two
  50-cow sandboxes advanced at 60×. The worker's local peak RSS was about 74 MiB during this short test.
  The VPS service limits and sustained behavior still need staging.
- A synthetic pre-upgrade PostGIS backup restored successfully. The packaged migration preserved the collar,
  report partition, active fence, ingest cursor, and clock under an ordinary DB owner. A separate rollback
  restore retained the legacy layout. Repeat with a protected copy of the actual VPS database.
- The rendered Nginx template passed syntax validation. The installer and transfer scripts passed shell syntax
  checks. The integrated commit range passed a credential-pattern scan.
  The workspace blocked systemd validation at `/run/systemd`. Verify the effective TLS site and service units on
  staging.
