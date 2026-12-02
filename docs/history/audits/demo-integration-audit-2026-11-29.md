# Hosted demo integration audit

Reviewed the combined hosted branches through #41. The checks used repository code and disposable local
services. The shared ranch is the continuous simulated baseline. Browser-owned sandboxes are for rehearsing
operations and comparing configured scenarios. Keep the demo useful to ranchers while preserving enough
provenance to interpret data collected over time.

## Findings

| Priority | Finding and evidence | Change or next verification |
| --- | --- | --- |
| High | **Staged holds could expire before confirmation.** `server/engine/moves.py` computed eligibility when a stage was sent. A sufficiently late collar could confirm and trigger the next stage in the same tick. | [#42](https://github.com/flyboy-byte/fencecraft/pull/42) starts the hold at complete confirmation and restarts it after a confirmation is lost. The database test covers late and lost confirmation. |
| High | **Fast-forward could report completion before the clock was committed.** `Session.tick` in `server/engine/sandbox_runner.py` cleared the target before its call to `sync`. | [#43](https://github.com/flyboy-byte/fencecraft/pull/43) keeps the target pending until the runner saves the boundary and publishes the completed clock. The fault test rejects the final sync and checks the retry. |
| High | **Checkpoint time and observation time are separate.** `sim/opsim/state.py` persists the herd, grass, collar flash, and fence metadata. The checkpoint has no explicit simulation timestamp. The runner initializes the new process from the clock in Postgres. Checkpoint and clock writes can succeed on opposite sides of a crash. GPS and runner random generators are also recreated from seed on startup. | Define the checkpoint time and how the runner reconciles it with the database clock. Test kill points on both sides of a checkpoint, outbox replay, and whether any segment can be treated as a continuous experimental run after restart. |
| Medium | **Oversubscription can repeatedly evict a useful session.** The worker picks the latest browser activity after fast-forward priority. Each eviction checkpoints and closes a session. Two-slot verification used two ranches. | On staging, run three active browsers with two slots and measure checkpoint rate, run continuity, and wait time. If idle timeouts alone are insufficient, try bounded residency and a visible waiting state with a fairness test. |
| Medium | **An upgrade has two manual activation steps.** `deploy/vps/install.sh` only creates the Nginx site if absent. The sandbox service is installed with the other units and enabled separately from the live stack. | Record the effective HTTPS config and actual systemd unit state in staging. Verify /mine reaches a worker, validate per-site limits and forwarded addresses, and test rollback before inviting visitors. Decide whether to automate the staged upgrade once the effective config is known. |
| Medium | **Research coverage can miss run boundaries or restarts.** The archive checker counts gaps between first and last samples. It cannot measure expected time before opt-in, after withdrawal, or across a restart that left no unobserved ranch hour. Browser action totals also have no per-visitor denominator. | Before comparing scenario outcomes, retain start, stop and restart markers with the archive. Report observed hours and distinguish simulated outcomes from counts of actions. For usability, collect consenting operator observations separately. |

## Sequence for staging

1. Restore a copy of the live database and rehearse startup and rollback with the new schema.
2. Confirm the effective Nginx and systemd configuration, and check the two-slot worker with three browsers
   while live ingest continues. Record live latency, worker restarts, and checkpoint writes.
3. Exercise the two timing fixes with late confirmations and an interrupted sync. Test crash recovery on both
   sides of the checkpoint. Keep timing conclusions from that experiment with the implementation PR.
4. Run the owner export on a schedule, restore a copy, and inspect coverage. Document which samples belong
   to recoveries or incomplete runs. Validate installs and reconnect on real Android and iOS devices.

Reviewed source areas include `server/engine/moves.py`, `server/engine/sandbox_runner.py`,
`sim/opsim/state.py`, `deploy/vps/install.sh`, and the archive tooling. The
[PR review guide](codex-pr-review.md) identifies the exact bases and test commands.
