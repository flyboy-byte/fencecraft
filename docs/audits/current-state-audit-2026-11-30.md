# Current state audit

Reviewed 2026-11-30 against `main` at `b1aaff4`. Keep the monitored demo running and use current `main` as the base for Step 6. Before opening the sandbox more broadly, measure sustained VPS load with more browsers than worker slots while live ingest continues.

## Release and PR status

- The deployment record lists Step 5 at `4ea31ab`. The read-only public API check returned 30 collars on fence 4, an online base station, zero backlog, and no open alerts. Sandbox mode was enabled. The release SHA comes from the deployment record. [Deployment record](https://github.com/flyboy-byte/fencecraft/commit/b1aaff4)
- The earlier hosted work was largely integrated in `11b7463`. The installed engine now has both paths from #44. GitHub still lists the old PRs as open. A trial merge of the old foundation into this baseline conflicted in eight files. The full old candidate conflicted in 22 files. Reconcile that lineup against current `main` before closing or porting individual changes. [Integration commit](https://github.com/flyboy-byte/fencecraft/commit/11b7463)
- [HANDOFF.md](../../HANDOFF.md) still describes Step 5 as undeployed. Refresh it from the deployment record before following its pre-deploy steps.

## Findings

| Priority | Finding and evidence | Follow-up |
| --- | --- | --- |
| Before Step 6 | **Cancel must supersede a stored destination.** In a disposable simulated-radio test, a collar stored a future destination. Clearing its assignment in Postgres left that fence scheduled. It activated at the original time. The Cancel flow is still planned. | Send a superseding fence and verify the collar result. Add a regression test that runs beyond the original activation time. See [herd-move scope](../history/scopes/herd-move-scope.md). |
| Before the next deploy | **A sandbox can delay live engine startup.** Holding a read lock on a sandbox fence table caused startup to wait in the schema upgrade. Startup waits for the sandbox upgrades to return before the API becomes ready. | Bound the wait for each sandbox and retry blocked upgrades separately from live readiness. Verify the live health check and the blocked sandbox's behavior in a test. See [startup code](https://github.com/flyboy-byte/fencecraft/blob/b1aaff4/server/engine/db.py#L81-L111). |
| Playback accuracy | **Long history can omit a fence transition silently.** A local fixture with 202 fence versions returned 1, 3, 4 and onward. The response did not mark the missing transition, so playback can show the wrong fence for that interval. | Return a coverage marker and show incomplete fence history in the UI. See [history endpoint](https://github.com/flyboy-byte/fencecraft/blob/b1aaff4/server/engine/api.py#L564-L594). |

## Verification

All 133 Python tests and 40 native tests passed on the reviewed baseline. The wheel built from a clean Git archive. The dependency scan found no known advisories in the 28 installed Python runtime packages checked. A credential-pattern scan of the 21 new `main` commits returned no matches. The three findings above came from separate checks against disposable local data. The public health snapshot covers the time of the check. Sustained VPS capacity remains open.
