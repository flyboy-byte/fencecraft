# Fence version lifetime and protected groups

**2026-12-02 · Codex · PROPOSAL.** Baseline `04bc6f541b930a1f81f6e18362802f84a170460a`.
Audit only: no runtime changes, migration, deployment or live-ranch edits.

## Finding V1 — Medium, conditional on 16-bit version reuse

The server deliberately wraps fence versions through 1–65535. When it reuses a number, it deletes the previous fence **and every per-collar assignment referring to that number**, even if the old fence still protects a separate group. A group can therefore lose its independent enclosure because the main herd has generated enough other fence versions. A collar still reporting the old version can also be counted as running the new fence with different geometry.

This is a longevity/correctness defect with a conditional trigger, not evidence of a current live failure. The boundary was seeded synthetically; no claim is made about how quickly a normal ranch reaches it. Accelerated simulation does not remove the need to handle the finite version namespace correctly.

## Evidence and reproduction result

**REPRODUCED:** one API/database probe on an isolated PostgreSQL 16 + PostGIS test cluster. The probe passed while asserting the faulty baseline. Existing engine/audit checks on this same source baseline had **34 passed** in the observation-recovery audit; they were not rerun for this report. No physical board or radio, complete 65,535-command soak or performance test was run. Test data was synthetic and the cluster was stopped afterward.

Setup and trigger:

1. Main herd holds West; assign one cow to a separate group and send East as its own fence, version 2. A STATUS confirms version 2.
2. Create another herd fence, then seed that latest row at version 65535 with correctly re-encoded version-65535 frames. This is a controlled wrap-boundary fixture, not evidence of thousands of naturally executed updates.
3. Create two normal herd fences through the existing path: they allocate versions 1 and then 2. No command asked to remove the group or give it West.

Observed immediately after creating the new version 2, **without another collar report**:

```text
group_id: 1                  # group membership survives
own_fence: null               # its protected assignment was deleted
reported_version: 2           # still the OLD East fence report
new_herd_version: 2           # now identifies West geometry
replacement_is_west: true
herd delivery: target=10, running=1, waiting=9
```

The previously separate cow is now included as a herd target, and its old report contributes the one “running” confirmation. The server's desired-downlink model falls back to the newest herd fence when the private assignment is gone. This is enough to show loss of group isolation and a false delivery interpretation at the engine boundary; the probe does **not** establish how a physical cow then moves.

## Source chain

- `server/engine/fences.py:222–223`: allocates `last.version % 65535 + 1` without checking live ownership of that number.
- `server/engine/fences.py:242–244`: deletes deliveries, fence record and all private assignments matching the reused version.
- `server/engine/fences.py:250–252`: normally preserves group assignments when a herd fence changes, but that preservation happens after the unconditional version-collision deletion.
- `server/engine/fences.py:306–335`: each collar's desired target is its private assignment, otherwise the newest herd fence.
- `server/engine/fences.py:341–351`: targets are derived from remaining assignments and “running” compares the short version number alone.
- `server/engine/schema.sql:60–72,84–89`: fence version is the database primary key as well as the 16-bit wire identity; a separate sequence preserves ordering but not immutable fence identity.

Deleting the old row can also remove historical geometry associated with that short number. That consequence follows from source; historical playback after a full wrap was not separately reproduced here. Keep it distinct from the two observed current-state failures.

## Proposed direction

Preserve groups and independent fences. Do not solve the collision by dropping group membership, resetting the whole ranch or silently sending all groups the new herd fence.

1. Allocate a wire token that is not still live in a current/private/pending/undelivered fence or plausibly held by an offline collar. At minimum, a live group assignment must prevent reuse. If no safe token is available, return an explicit exhaustion condition rather than mutate another enclosure.
2. Separate immutable engine fence identity/history from the finite on-air version. Retain the generation/creation and geometry identity needed to interpret acknowledgements and reports across reuse.
3. Do not treat an old same-number report as confirmation of a newly issued geometry. Determine what evidence the existing protocol can provide and where a protocol extension or conservative unknown state is required. Timestamp checks alone need a declared clock-confidence policy.
4. Record any reclamation policy and compatibility/migration consequences before implementing it. Old offline collars and queued acknowledgements matter; checking only the current main-herd row is insufficient.

This does not require adopting OpenCollar or changing compile-time pulse limits. Its integration relevance is that a generic engine should preserve full device-native identity and map it deliberately, rather than assume a short version number is a globally immutable object ID.

## Acceptance checks for an adopted repair

- The reproduced group remains assigned East across the allocator boundary; a new main-herd fence cannot delete or reinterpret it.
- A new fence with the same wire token cannot be marked applied solely from a report/ACK for the older geometry.
- Cover current main herd, separate groups, staged fences, temporarily off-fence collars, long-offline collars and queued old acknowledgements.
- Historical events still resolve to the geometry in force at their time, or explicitly report unavailable/ambiguous history.
- Duplicate/retried requests remain idempotent under the chosen command contract; concurrent allocators cannot select the same unsafe token.
- Exhaustion fails visibly without changing active assignments. Include native-radio/firmware tests before claiming end-to-end wrap correctness.

## Reproduction code

Use the pinned source and an isolated admin test database through `OP_TEST_DB`. Save this temporarily as `tests/test_version_audit_probe.py` and run with `sim:tools:server:base` on `PYTHONPATH`. The direct SQL update is solely the documented wrap-boundary fixture; the two collision-triggering fences use the normal creation function. Assertions intentionally describe current defects.

```python
"""Synthetic wrap-boundary audit, not a 65,535-command longevity run."""
import json
from opcodec import FenceSpec
from test_herd_move import ranch, COWS, OLD, NEW


def test_wire_version_wrap_removes_a_still_active_group_assignment(ranch):
    cow=COWS[-1]
    east=ranch.post('paddocks',{'name':'East','inclusion':NEW},expect=201)
    group=ranch.post('groups',{'name':'Stay in East','collars':[cow]},expect=201)
    sent=ranch.post(f"paddocks/{east['id']}/send",{'group_id':group['id'],'accept_warnings':True})
    assert sent['version']==2
    ranch.obey();ranch.report()
    assert ranch.runs[cow]==2
    v3=ranch.make_fence(OLD)
    assert v3==3
    with ranch.db() as conn:
        old=conn.execute('SELECT * FROM fence WHERE version=3').fetchone()
        spec=FenceSpec(65535,old['rings'][0],old['rings'][1:],old['zone_width_m'],old['active_from'])
        frames=[[t,p.hex()] for t,p in spec.downlink_frames()]
        # Seed a valid last fence at the version boundary; do not make 65,532 redundant requests.
        conn.execute('UPDATE fence SET version=65535, frames=%s WHERE version=3',(json.dumps(frames),))
        protected=conn.execute('SELECT version FROM collar_fence WHERE collar_id=%s',(cow,)).fetchone()
        assert protected['version']==2
    assert ranch.make_fence(OLD)==1
    assert ranch.make_fence(OLD)==2
    st=ranch.c.get('/api/state',headers=ranch.h).json()
    col=next(c for c in st['collars'] if c['id']==cow)
    with ranch.db() as conn:
        geometry=conn.execute('SELECT rings FROM fence WHERE version=2').fetchone()['rings']
    print('VERSION_WRAP',json.dumps({'group_id':col['group_id'],'own_fence':col['own_fence'],
          'reported_version':col['fence_running'],'new_herd_version':st['fence']['current']['version'],
          'delivery':st['fence']['delivery'],'replacement_is_west':geometry[0]==OLD}))
    assert col['group_id']==group['id'] and col['own_fence'] is None
    assert col['fence_running']==2 and st['fence']['delivery']['running']==1
    assert st['fence']['delivery']['target']==len(COWS)
    assert geometry[0]==OLD
```
