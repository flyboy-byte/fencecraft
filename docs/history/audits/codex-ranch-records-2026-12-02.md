# Ranch records: attribution, stale trends and failed health reads

**2026-12-02 · Codex · PROPOSALS.** Baseline `04bc6f541b930a1f81f6e18362802f84a170460a`.
Owner asked for more audits, not implementation. No runtime, database schema, deployment or live scene changes.

## Assessment

Paddock history, device-life estimates and the printable report are useful features already built. Three reproduced cases show their output can exceed the evidence: attributing another group's pulse to the main herd's paddock, making a stale battery trend improve as time passes, and declaring every battery healthy after the health request fails.

These are reporting/inference defects, not proof the underlying collar delivered a wrong cue. Keep groups, records and reports; make scope, age and unavailable data visible. Neither these summaries nor the simulator establish measured pasture outcomes or hardware battery life.

## Method

- Two synthetic HTTP/API probes on a separate PostgreSQL 16 + PostGIS test cluster: **2 passed**, intentionally asserting the faulty baseline.
- A pure Node module fixture called the actual `weeklyReport()` using synthetic fetch responses and an in-memory document sink: reproduced the false healthy statement. **No browser** was opened or automated.
- Existing paddock/history/history-promotion tests: **12 passed, 1 skipped** (browser history check). Existing JavaScript snapping suite: **3 passed**. These checks establish the baseline; they do not cover all reporting behavior.
- The test environment emitted a dependency deprecation warning. No full suite or physical device run. All records were synthetic; production DB and visitor data were not read or copied. Test cluster stopped after the audit.
- Related work: [PR59](https://github.com/flyboy-byte/fencecraft/pull/59) covers rancher workflow gaps and stale learning text; [PR60](https://github.com/flyboy-byte/fencecraft/pull/60) covers event/report recovery. Findings below concern different derived outputs.

## G1 — Medium: one paddock's history includes a different group's interventions

**Sources:** `server/engine/paddocks.py:97–115,131–143`; `server/engine/groups.py:88–101`.

**REPRODUCED:** saved Home as the main herd's current paddock, created East, assigned one animal to a separate group, and sent that group East's fence. The group cow reported the requested fence (version 2) running and a location inside East. A PULSE event also carried a position in East. Home's history nevertheless counted **1 pulse** during its stay; East showed **status=never, stays=0**.

`detail()` counts all PULSE events and warning deltas in the stay's time span, without filtering by animal, group, location or fence. `stays()` only follows herd fences, excluding group-specific paddock use. Thus a useful main-herd fence timeline is displayed as if it were a complete account of paddock use and interventions. Source comments do say “herd”; that limited scope needs to be explicit in the product rather than silently mixed with whole-ranch counts.

**Proposal:** decide and label the record's scope. For per-paddock interventions, attribute observations using historical animal/fence/group identity and event position where available; unknown location remains unattributed rather than assigned by wall-clock coincidence. Retain a separate whole-ranch total. For occupancy/rest, account for multiple groups or clearly identify the current main-herd-only estimate; a group's assignment alone is not proof it is physically grazing there.

Do not merely filter by today's group membership: moving a collar between groups must not rewrite old history. Missing pulse location is not evidence of the main herd's paddock. Warnings derived over a reporting interval may straddle a move, so exact spatial attribution is not always available.

**Check a repair:** two groups in two paddocks with overlapping times; only East has an intervention; group changes and collar swaps later; missing position; fence change inside an interval. Totals reconcile without duplicate attribution, and uncertainty stays explicit. The reproduced cow was hand-played through the API, not a hardware demonstration.

## G2 — Medium: stale data makes battery life look longer without a new measurement

**Source:** `server/engine/api.py:1013–1035`.

**REPRODUCED:** collar 1000 reports 80% at T0 and 60% one day later. Health computes about **−20 percentage points/day, 3 days left**. Another collar reports a day later, advancing ranch time. Collar 1000 sends nothing; its battery and `last_rx` are unchanged. Health now computes about **−10 points/day, 6 days left**.

The numerator still uses collar 1000's latest observed battery, but the denominator uses **current ranch time**, not the timestamp of that latest battery observation. Silence therefore dilutes the measured drain and improves the forecast. This is separate from the earlier battery-checkpoint repair: the stored readings do not change here.

**Proposal:** estimate the slope from timestamped observations of the same device; return the observation interval and age. Do not extend the interval with an unmeasured period. Mark a stale forecast as stale/unknown according to its declared policy. If projecting charge to “now”, label that as a projection and carry uncertainty; do not present the old reading as a current measurement. Solar cycles and sparse or short windows already limit this simple slope estimate.

**Check a repair:** advancing another animal or the clock cannot improve this collar's observed drain slope. A delayed reading may legitimately revise it. Test charging, night/day cycles, gaps, fewer than a day's observations and a completely missing current battery. This audit does not prescribe a new numeric staleness threshold or claim a validated physical battery model.

## G3 — Medium: a failed health request prints an affirmative healthy conclusion

**Source:** `app/web/report.js:11–12,29,53`.

**REPRODUCED/module-level:** the state contains a collar at **5% battery**; `fleet/health` throws a synthetic unavailable-endpoint error while the other report reads succeed. The report catches that failure as `null`, turns it into an empty low-battery list and prints:

> None: every battery is holding.

This is neither a confirmed empty attention list nor evidence all batteries are holding. The same fallback conflates missing battery/trend fields with reassuring values (`batt ?? 100`, `days_left ?? 99`). The probe establishes the failed-request case; it does not claim every missing field necessarily indicates a bad battery.

**Proposal:** the report can still be useful with partial data, but show “Battery health unavailable” and the known source age/coverage. Retain any explicit low-battery observations already available, label their age, and do not invent healthy defaults for missing values. Keep report generation resilient without converting a failure into a success claim.

**Check a repair:** health read fails, health returns partial collars, battery is null, trend is unknown, and all readings are known and acceptable. Only the last can produce an affirmative all-clear under the documented criteria. Validate the final report text, not just successful HTTP status.

## Suggested action order

1. G3: distinguish unavailable health from an all-clear in the printed artifact.
2. G2: bound device forecasts to their actual observation interval and age.
3. G1: give paddock records a deliberate main-herd / group / whole-ranch attribution model before calling them evidence of grazing outcomes.

No implementation decisions were made by this audit. These proposals preserve the features' intended usefulness to a rancher.

## Reproduction: synthetic API probes

Use an isolated admin database via `OP_TEST_DB`; no production DB and no Docker were used for these checks. In the pinned checkout, temporarily save this as `tests/test_records_audit_probe.py` and run it through pytest with `sim:tools:server:base` on `PYTHONPATH`. Assertions intentionally describe the current defects.

```python
"""Audit probes: intentionally assert current reporting defects, not desired behavior."""
import json
from test_engine import app, Feed, login, T0
from test_herd_move import ranch, OLD, NEW, COWS, LAT, LON


def test_stale_battery_trend_uses_ranch_now_instead_of_last_sample(app):
    h=login(app);feed=Feed(app)
    feed.send(feed.status(1000,T0,batt=80),feed.status(1000,T0+86400,batt=60))
    before=next(c for c in app.get('/api/fleet/health',headers=h).json()['collars'] if c['id']==1000)
    feed.send(feed.status(1001,T0+2*86400,batt=90))  # another collar advances the ranch, not collar 1000
    after=next(c for c in app.get('/api/fleet/health',headers=h).json()['collars'] if c['id']==1000)
    print('STALE_BATTERY',json.dumps({'before':before,'after':after}))
    assert abs(before['per_day']+20)<0.01 and abs(after['per_day']+10)<0.01
    assert abs(before['days_left']-3)<0.01 and abs(after['days_left']-6)<0.01


def test_other_group_pulse_is_attributed_to_main_herd_paddock(ranch):
    home=ranch.post('paddocks',{'name':'Home','inclusion':OLD,'herd_fence':True},expect=201)
    east=ranch.post('paddocks',{'name':'East','inclusion':NEW},expect=201)
    cow=COWS[-1]
    group=ranch.post('groups',{'name':'Separate cattle','collars':[cow]},expect=201)
    sent=ranch.post(f"paddocks/{east['id']}/send",{'group_id':group['id'],'accept_warnings':True})
    ranch.walk([cow]);ranch.obey();ranch.report()
    state=ranch.c.get('/api/state',headers=ranch.h).json()
    observed=next(c for c in state['collars'] if c['id']==cow)
    assert observed['fence_running']==sent['version']
    assert abs(observed['lon']-(LON+.0045))<1e-7
    event=ranch.feed.event(cow,ranch.t+30,3,901)
    # East, inside her group's actual paddock, not the main herd's Home.
    import struct
    event['payload']=struct.pack('<IBBHii',ranch.t+30,3,0,901,
                                 round((LAT+.0015)*1e7),round((LON+.0045)*1e7)).hex()
    ranch.feed.send(event)
    detail=ranch.c.get(f"/api/paddocks/{home['id']}",headers=ranch.h).json()
    east_detail=ranch.c.get(f"/api/paddocks/{east['id']}",headers=ranch.h).json()
    print('GROUP_PULSE_ATTRIBUTION',json.dumps({'home_pulses':sum(s['pulses'] for s in detail['history']),
          'east_status':east_detail['status'],'east_stays':east_detail['stays'],
          'group_running':observed['fence_running'],'group_requested':sent['version']}))
    assert sum(s['pulses'] for s in detail['history'])==1
    assert east_detail['status']=='never' and east_detail['stays']==0
```

## Reproduction: report failure fixture

Save as `report-probe.mjs` outside the repository and run `node /path/to/report-probe.mjs` from the pinned repo root. This executes a JavaScript module with an in-memory output sink, not a phone/browser test.

```javascript
// Pure module fixture: synthetic fetch results and an in-memory document sink, no browser.
import {pathToFileURL} from 'node:url';
globalThis.location={pathname:'/'};
const {weeklyReport}=await import(pathToFileURL(`${process.cwd()}/app/web/report.js`).href);
let html='';
globalThis.window={open:()=>({document:{write:s=>{html=s;},open:()=>{},close:()=>{}}})};
globalThis.fetch=async (path)=>{
 if(path==='/api/fleet/health') throw new Error('synthetic unavailable health endpoint');
 const data=path.includes('stats/hourly')?{hours:[]}:[];
 return {status:200,ok:true,json:async()=>data};
};
await weeklyReport({state:{ranch_time:1780000800,collars:[{id:1000,batt:5}],paddocks:[]}});
console.log(JSON.stringify({health_request_failed:true,known_battery_pct:5,
 report_claims_every_battery_holding:html.includes('None: every battery is holding.')}));
if(!html.includes('None: every battery is holding.')) throw new Error('baseline behavior changed');
```
