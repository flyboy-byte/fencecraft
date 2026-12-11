# Sandbox drill replay after a database rollback

**2026-12-02 · Codex · PROPOSAL.** Audited `7d829df11aab8234b5a2f951815c3c9dc0b17080`.
Audit only: no runtime changes, deployment or live sandbox edits.

## Finding D1 — Medium: one queued random-target drill can affect two collars

**REPRODUCED:** one accepted “block one collar's GPS” request without an explicit collar ID applied to cow/collar index 3. A database failure injected after the drill checkpoint rolled back the queue/completion transaction. Retrying the same pending request applied another GPS fault, now to index 7. The world/checkpoint contained both faults; the database showed **one** completed action and no pending request.

```text
after failed transaction: [3]        # collar 1003
pending DB requests: 1; completed: 0
checkpointed GPS faults: 1
after successful retry: [3, 7]       # collars 1003 and 1007
completed DB actions: 1; pending: 0
```

The first action survives in memory and on disk, while its database completion is rolled back. The next retry chooses a fresh random target because the request has neither a stable operation ID nor a persisted resolved target. This changes the physical failure scenario without a second user request, making a recovery trial unreliable.

## Scope and existing work

This is a concrete replay manifestation of the **already acknowledged** checkpoint/database crash-reconciliation limitation in HANDOFF. It is not a claim that this entire area was previously considered solved.

The earlier fix saves immediately after applying a drill so a later process crash cannot undo an action already marked done. That intent is right and normal-path tests pass. The uncovered boundary is failure **before the enclosing DB transaction commits**, after the independent file write and world mutation. Simply deleting the immediate checkpoint would restore the earlier lost-drill problem.

No cow destination, fence policy or pulse safeguard was changed. The issue is in the simulator's command/recovery semantics, not evidence of a physical collar fault or a production database outage. It can corrupt the test harness's account of which failures were requested and applied.

## Evidence and limits

- Synthetic sandbox created through the real API, 8 cows, seed 1. Actual `Session`, `Runner`, fault timeline and checkpoint path; independently built native library from the pinned source.
- Separate PostgreSQL 16 + PostGIS test cluster; no production DB, real ranch data or visitor records. A monkeypatched `moves.advance` raised `psycopg.OperationalError` at the specific post-checkpoint point to cause the transaction context to roll back. This models the failure boundary; it is not a claim of an observed real disconnect.
- Audit probe: **1 passed**, asserting the faulty baseline. Existing one-world and normal fault-drill checks: **15 passed**. A dependency deprecation warning was emitted. No full suite, phone/browser or hardware run.
- The probe verifies retry within the same live Session, which the worker normally preserves on OperationalError. A complete worker/process restart at this boundary was not separately exercised.
- The checkpoint was inspected after the failed transaction and already held the first GPS fault. File save and DB rollback were therefore both observed, not inferred solely from a source read.
- Test cluster stopped after the audit. Reproduction code is in this report; no probe was added to runtime or the maintained regression suite.

## Source chain

- `server/engine/sandbox.py:279–286`: queues only `{kind, collar_id}`, with `None` meaning choose a random collar later.
- `sim/opsim/run.py:309–318`: each `drill()` call chooses from the current RNG and appends a fresh fault starting at the current world time.
- `server/engine/sandbox_runner.py:178–194`: in one DB transaction, clears the queue, mutates the world, records completion, then writes `state.npz` immediately.
- `server/engine/sandbox_runner.py:195–224`: further jobs, reads and metadata writes still occur before that transaction exits/commits.
- `server/engine/sandbox_runner.py:409–410,464–466`: OperationalError is propagated/handled for retry rather than necessarily discarding the Session. The mutated world does not roll back with PostgreSQL.

The drill lock correctly prevents concurrent enqueue/dequeue loss; it does not make a NumPy checkpoint and a PostgreSQL transaction atomic. Preserve that lock while fixing replay.

## Proposed direction

Treat drill execution as an idempotent durable operation rather than a transaction-local side effect:

1. Give each accepted request an immutable ID; retain its resolved target and effective world time, so retry cannot select a second animal or extend a fault's time window silently.
2. Record which operation IDs the checkpoint has already applied, including enough result data to reconcile the DB completion after rollback. A retry can then acknowledge the same action without reapplying it.
3. Define the checkpoint/DB recovery generation and ordering contract. If an operation is not yet durable, distinguish accepted/pending from applied. An atomic file rename alone does not establish a cross-store transaction.
4. Cover random-target, explicit-target and non-idempotent actions such as resets. Do not solve the issue by suppressing retries, removing drills, or hiding the inconsistency in the completion list.

These are proposals, not a mandated architecture or adopted direction. The user requested audits; no repair was implemented.

## Acceptance checks for a repair

- One request ID produces one target and one effective fault, despite retries after every boundary: dequeue, world mutation, checkpoint write, metadata write, commit and completion publication.
- The reproduced post-checkpoint DB rollback leaves one fault and eventually one completion for the same request ID.
- A distinct second click can still apply a distinct drill; deduplication must not merge intentional repeated actions.
- Random target selection, fault duration, RNG progression and reset accounting stay consistent across retry and full process restart.
- A checkpoint failure before persistence and a DB commit before an acknowledgement are tested separately.
- Normal drill persistence, timed expiry, collar-off/refit idempotency and rollback recovery remain covered. No exact whole-native replay claim follows from these limited gates.

## Reproduction

Use the pinned source, a freshly built native firmware library through `OPSIM_LIB`, and an isolated admin test database through `OP_TEST_DB`. Save this temporarily as `tests/test_drill_rollback_audit_probe.py`, then run pytest with `sim:tools:server:base` on `PYTHONPATH`. No Docker was used. The probe intentionally asserts the defective baseline.

```python
"""Audit probe: one accepted drill replays after its transaction rolls back."""
from pathlib import Path
import json
import numpy as np
import psycopg
import pytest
from fastapi.testclient import TestClient
from engine.api import create_app
from engine.config import Settings
from engine.db import get_meta
from engine.resources import Capacity,ResourceBudget
from engine.sandbox_runner import Supervisor
from engine import moves


def test_drill_applies_twice_after_post_checkpoint_rollback(fresh_db,tmp_path,monkeypatch):
    root=Path(__file__).resolve().parents[1]
    settings=Settings(db=fresh_db,password='ranch-password',agent_token='agent-token',
                      sandbox=True,public=True,tick_s=3600)
    with TestClient(create_app(settings)) as client:
        assert client.post('/api/sandbox',json={'preset':'demo'}).status_code==201
        assert client.post('/api/sandbox/reset',json={'overrides':{'run':{'cows':8,'seed':1}}}).status_code==200
        budget=ResourceBudget(tmp_path,probe=lambda _:Capacity(2048,1024,None,None))
        boss=Supervisor(client.app.state.db,settings,root/'sim/ranches',tmp_path,limit=1,budget=budget)
        try:
            boss.tick();session=next(iter(boss.sessions.values()));runner=session.runner
            assert client.post('/api/sandbox/drill',json={'kind':'gps_off'}).status_code==200
            def lose_transaction(conn):
                raise psycopg.OperationalError('audit: connection failed after drill checkpoint')
            with monkeypatch.context() as fault:
                fault.setattr(moves,'advance',lose_transaction)
                with pytest.raises(psycopg.OperationalError): session.sync(1,False)
            first=[f.collar for f in runner.faults.items if f.kind=='gps_off']
            with session.db.connection() as conn:
                pending=get_meta(conn,'drills');done=get_meta(conn,'drills_done') or []
            with np.load(runner.out/'state.npz') as saved:
                checkpoint=json.loads(saved['meta'].tobytes())
            assert len(first)==1 and len(pending)==1 and len(done)==0
            assert len([f for f in checkpoint['faults'] if f['kind']=='gps_off'])==1
            session.sync(1,False)
            after=[f.collar for f in runner.faults.items if f.kind=='gps_off']
            with session.db.connection() as conn:
                completed=get_meta(conn,'drills_done') or []
                pending_after=get_meta(conn,'drills') or []
            print('DRILL_ROLLBACK',json.dumps({'after_failed_transaction':first,'after_retry':after,
                  'completed_actions':len(completed),'pending_after':len(pending_after)}))
            assert len(after)==2 and len(completed)==1 and not pending_after
            with np.load(runner.out/'state.npz') as saved:
                final_checkpoint=json.loads(saved['meta'].tobytes())
            assert [f['collar'] for f in final_checkpoint['faults'] if f['kind']=='gps_off']==after
        finally:
            boss.close()
```
