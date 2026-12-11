# Observation recovery: present alerts and incomplete histories

**2026-12-02 · Codex · PROPOSALS.** Audited `04bc6f541b930a1f81f6e18362802f84a170460a`.
Owner correction: audits only; no implementation or deployment. This extends PR59's evidence-trust review with database-backed reproductions, rather than repeating its UI wording findings.

## Verdict and intent

The engine preserves reports and events, but some derived claims depend on their arrival order or silently assume event history is complete. That can leave an escaped cow without an alert, raise an already-historical escape as current, inflate warning totals after backfill, or classify a cow as learned while her reported pulses are still missing from the event table.

Keep store-and-forward, detailed event history, learning summaries and alerts. The proposed repair direction is to reconcile current state and evidence completeness while retaining historical records. Deleting recovery/history features would defeat their purpose.

## Evidence

- **REPRODUCED:** four synthetic HTTP/API probes against a separate PostgreSQL 16 + PostGIS cluster, owned by the SSH user, listening on a separate test port. No production database or visitor records used.
- **Baseline verification:** existing `tests/test_engine.py` + `tests/test_audit_2026_12_02.py`: **34 passed**. Audit probes: **4 passed**, asserting the defects observed below, not desired behavior. A dependency deprecation warning appeared; no failing baseline test was hidden.
- No firmware image, physical radio, phone/browser or field trial was run for this audit. The out-of-order report case is a crafted ingest input; its production frequency and radio-level reachability were not measured. Historical event delivery and missing event records are explicit store-and-forward conditions, not evidence of an actual live escape.
- Only this report and the docs index are committed. Test code is included below for reproduction, not installed into the runtime.

## O1 — High: current escape alerts are not reconciled with latest collar state

**Sources:** `server/engine/alerts.py:106–133`, `server/engine/ingest.py:60–70,73–99`.

Two directions of the same state/history mismatch were reproduced:

1. Send a fresh STATUS with state 3 (ESCAPED). `/api/state` shows state 3, but `/api/alerts` contains **zero open escape alerts**. `on_status()` says it catches a missing escape event, but only clears alerts; it does not raise one for an escaped status. Until the ESCAPE event arrives, the alert/push path has no escape to send.
2. First send a newer inside STATUS at `T0+1200`, then an older ESCAPE event at `T0+100`, received at `T0+1202`. The event remains valid historical information. The engine nevertheless opens **one current escape alert** while `/api/state` still says inside with `last_status=T0+1200`. The old event bypasses reconciliation with that newer status. A later STATUS can clear it, but a false current notification may already have been sent.

**Observed:** `fresh escaped -> state=3, alerts=0`; `historical escape -> state=0, alerts=1`.

**Proposal:** preserve all events, but derive current escape attention from the newest relevant state evidence and event times. A current escaped STATUS must produce attention without waiting for a historical event; an older event must not overwrite newer recovery evidence. Apply the same ordering discipline to RETURN and outside-on-activation, with idempotent alert/push behavior. Do not discard the old escape from history or dismiss an event merely because it arrived late.

**Check a fix:** all event/status arrival permutations for escape→return→escape; missing event followed by escaped STATUS; delayed historical escape after inside STATUS; duplicate batches; no duplicate push and no suppression of a genuinely newer escape. Treat unsupported clock confidence separately rather than comparing untrusted timestamps as exact.

## O2 — Medium: inserting a historical report double-counts warning deltas

**Sources:** `server/engine/ingest.py:45–61`; warning consumers in `server/engine/learning.py:23–25` and `server/engine/api.py:441–445,783–807`.

Send cumulative audio counters 0 at T0 and 20 at T0+1200. The derived warning total is correctly **20**. Then ingest a previously unseen middle report: counter 10 at T0+600, with a later receipt time. The engine inserts a new delta of 10 against the predecessor but never adjusts the existing successor's delta of 20. The total becomes **30**, while the latest raw counter is still **20**.

The latest collar row is deliberately protected from older STATUS data, but `return` occurs **after** the historical report was inserted, so it does not protect aggregate warning counts. This is not a duplicate report: all three timestamps are distinct.

**Reachability limit:** this reproduction exercises the accepted ingest contract with reordered source timestamps. The ordinary single-base outbox preserves receive sequence; this audit did not demonstrate that a current physical radio generates this order. Do not claim a live frequency or broader multibase support from this probe.

**Proposal:** compute interval deltas from ordered samples at query/materialization time, or repair predecessor/successor intervals transactionally whenever backfill is accepted. Preserve raw counters and history. Handle day rollover and actual counter resets explicitly; do not solve the sum by dropping every late report.

**Check a fix:** all arrival orders of counter samples 0/10/20 sum to 20; duplicates remain idempotent; midnight rollover, reboot/reset, missing first sample and concurrent insertion do not invent warnings. Recheck learning, daily statistics and exported counts, not just the latest map row.

## O3 — High: pending pulse history is treated as evidence of sound-only success

**Sources:** `server/engine/learning.py:26–41`, `server/engine/api.py:441–453`; incoming counters/queue recorded in `server/engine/ingest.py:54–67`. Firmware exposes `pulse_today` and event queue depth in STATUS; event delivery has separate retry timing (`firmware/common/src/collar.cpp:398–409`).

Send a baseline STATUS, then one showing 25 warnings, **5 pulses today**, and **5 queued events**. Do not deliver those PULSE events yet. The API simultaneously reports:

```text
pulse_today = 5
pulses_24h = 0
learning.status = learned
learning.pulses_7d = 0
learning.answered_7d = 25
learning.turns_back = 100
```

After the five historical PULSE events arrive, with no new warning observations, the verdict changes to `learning`, with 5 pulses and `turns_back=80`. The pending interval had enough reported pulses to contradict a sound-only-success claim, yet incomplete event history was treated as zero.

PR59 already identified the heuristic's wording and lack of evidence age. This finding is a separate data-completeness trigger: fresh STATUS counters disagree with the event-derived evidence, and the model does not flag it. A list of exact pulse locations can legitimately await events; an affirmative readiness claim must not assume those missing records mean no pulse occurred.

**Proposal:** expose evidence completeness and count provenance. Reconcile available cumulative counters with event totals over compatible windows, flag pending/inconsistent history, and withhold affirmative learning/sound-only claims while relevant evidence is missing. Keep counter-based totals and event-based locations separate; do not simply add them together and double-count after recovery. Queue depth alone does not prove which event kinds are missing, and daily counters alone cannot reconstruct an exact seven-day history.

**Check a fix:** the reproduced backlog case stays “history incomplete” until reconciled; later event arrival does not double-count; midnight/reboot and exhausted queues remain explicit unknowns. Audio-only peer firmware must not qualify through zero pulses either. No claim here that an event-count ratio directly measures observed turnbacks.

## Recommended audit-to-fix order

1. O1: current escape attention reconciled independently of event arrival order.
2. O3: evidence completeness before an affirmative learning claim.
3. O2: deterministic aggregate deltas under accepted backfill, with actual transport reachability characterized.

These are proposals for the existing features. The user requested audits, so none of these repairs was implemented or deployed.

## Reproduction

Use the pinned checkout and a development environment. Supply an **isolated admin test database** through `OP_TEST_DB`; without it the normal pytest fixture may use Docker, which was not used here. Save the following temporarily as `tests/test_observation_audit_probe.py`, then run:

```sh
PYTHONPATH=sim:tools:server:base python -m pytest tests/test_observation_audit_probe.py -q -s
python -m pytest tests/test_engine.py tests/test_audit_2026_12_02.py -q
```

The assertions below intentionally describe the faulty baseline. Convert them into desired-behavior regression tests when a repair is adopted.

```python
"""Audit probes: assert observed baseline defects, not desired production behavior."""
import json
from test_engine import app, Feed, login, T0
from opcodec import Status


def open_escapes(client, headers):
    return [a for a in client.get('/api/alerts',headers=headers).json()
            if a['type']=='escape' and not a['cleared']]


def test_fresh_escaped_status_without_event(app):
    h=login(app); feed=Feed(app)
    feed.send(feed.status(1000,T0,state=3,fence=1))
    c=app.get('/api/state',headers=h).json()['collars'][0]
    found=open_escapes(app,h)
    print('FRESH_ESCAPED',json.dumps({'state':c['state'],'escape_alerts':len(found)}))
    assert c['state']==3 and len(found)==0


def test_late_historical_escape_after_current_inside_status(app):
    h=login(app); feed=Feed(app)
    feed.send(feed.status(1000,T0+1200,state=0,fence=1))
    event=feed.event(1000,T0+100,1,77)  # actual ESCAPE event, heard after the newer status
    event['rx_time']=T0+1202
    feed.send(event)
    c=app.get('/api/state',headers=h).json()['collars'][0]
    found=open_escapes(app,h)
    print('HISTORICAL_ESCAPE',json.dumps({'state':c['state'],'last_status':c['last_status'],
                                         'escape_alerts':len(found)}))
    assert c['state']==0 and len(found)==1


def test_late_report_inflates_warnings(app):
    h=login(app); feed=Feed(app)
    feed.send(feed.status(1000,T0,audio=0),feed.status(1000,T0+1200,audio=20))
    before=app.get('/api/state',headers=h).json()['collars'][0]['warnings_24h']
    late=feed.status(1000,T0+600,audio=10); late['rx_time']=T0+1202
    feed.send(late)
    c=app.get('/api/state',headers=h).json()['collars'][0]
    print('BACKFILLED_WARNINGS',json.dumps({'before':before,'after':c['warnings_24h'],
                                           'counter':c['audio_today']}))
    assert before==20 and c['warnings_24h']==30 and c['audio_today']==20


def test_reported_pulses_missing_events_still_pass_learning(app):
    h=login(app); feed=Feed(app)
    first=feed.status(1000,T0,audio=0,pulses=0)
    pending=feed.status(1000,T0+600,audio=25,pulses=5)
    status=Status.decode(bytes.fromhex(pending['payload']));status.evq_depth=5
    pending['payload']=status.encode().hex()
    feed.send(first,pending)
    c=app.get('/api/state',headers=h).json()['collars'][0]
    print('MISSING_PULSE_EVENTS',json.dumps({'reported_pulses_today':c['pulse_today'],
          'shown_pulses_24h':c['pulses_24h'],'learning':c['learning']}))
    assert c['pulse_today']==5 and c['pulses_24h']==0 and c['learning']['status']=='learned'

    events=[feed.event(1000,T0+100+k,3,100+k) for k in range(5)]
    for k,event in enumerate(events): event['rx_time']=T0+602+k
    feed.send(*events)
    after=app.get('/api/state',headers=h).json()['collars'][0]['learning']
    print('AFTER_EVENT_BACKFILL',json.dumps(after))
    assert after['status']=='learning' and after['pulses_7d']==5
```
