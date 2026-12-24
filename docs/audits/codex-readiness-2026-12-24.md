**Verdict (INFERRED)** Fencecraft is ready for bench validation, but the evidence does not support relying on it for unattended cattle containment or grazing.

# Codex readiness review, 2026-12-24

**Commit** `8bd40a9733c638a807e97d57b6eeaceecfa98d0a` · **Reviewer** Codex (GPT-6) · **Time** Across sessions, duration untracked

## Coverage

| Area | Evidence and limits |
|---|---|
| Ranch software | **RAN** Checked merged PRs, GitHub job results and five public demo files. No fresh release or full local suite for this review. |
| Planner | **RAN** Reanalysed the saved #205 simulations against the original layout. **READ** Checked the independent rerun report. |
| Physical product | **READ** Reviewed project status, safety rules and relevant firmware. **UNCHECKED** No board, animal, electrical safety or independent rancher tests in this review. |

## Findings

### F1. Physical readiness still depends on measurements

**RISK · READ** [PLAN.md:39–85](../../PLAN.md#next-in-order) and [hardware/stimulus/STATE.md:3–7](../../hardware/stimulus/STATE.md)
record the Wio and T096 in hand and five pulse boards ordered. The last manufacturing update describes bare-board electrical testing and assembly in progress.
**UNCHECKED** Shipment, assembled-board performance, fault response, enclosure retention and actual radio range need physical evidence.
[SPEC.md:87–96](../../SPEC.md#7-safety-and-welfare-rules) and `PLAN.md:151–154` leave cue behaviour and the interpretation of the exposure limit open.

**READ** `PLAN.md:122–127` estimates about 380 mAh/day for GPS alone in one small paddock versus 203 mAh/day of solar input.
The planner uses a two-zone area estimate (`server/engine/planner.py:126`). Firmware also considers motion, heading, cue state and GNSS mode
(`firmware/common/src/collar.cpp:182–197`). The estimate cannot establish battery life for a particular ranch.

**INFERRED** Prioritize the no-pulse tracker bench work and OW-35 fault guide. Record useful fixes, current and range under representative conditions.
Revisit field readiness with measured power margins, documented equipment safety results, resolved welfare limits and supervised field evidence.
The assumption here is that the rancher needs the collar to work without continuous human intervention.

### F2. A finished rotation can leave the herd on shared ground

**RISK · RAN** [#205](https://github.com/flyboy-byte/fencecraft/pull/205) substantially reduced simulated cues.
The engine finished every revised rotation. At the ten-hour check on the second move, all 54 cow observations were on shared ground.
Only two had been sampled on exclusive destination ground at any point during that move.

| Measure | Original | Revised |
|---|---:|---:|
| Completed rotations, all nine seeds | 7/9 | 9/9 |
| Warnings, seven matched rotations | 13,855 | 417 |
| Pulses, seven matched rotations | 436 | 32 |
| Slowest engine completion, matched | 8 h 48 min | 1 h 58 min |
| Shared at ten hours, matched | 87/126 | 117/126 |
| Exclusive destination at ten hours, matched | 37/126 | 9/126 |
| Ever sampled on exclusive destination, matched | 63/126 | 69/126 |

**RAN** Revised layout, all nine seeds, six simulated cows per seed. Each cow contributes once per row.

| Move | Shared at ten hours | Exclusive destination at ten hours | Ever sampled on exclusive destination |
|---|---:|---:|---:|
| West to middle | 46 | 8 | 53 |
| Middle to east | 54 | 0 | 2 |
| East to west | 49 | 5 | 27 |

**READ** [Trial record, lines 121–166](../../server/docs/ranch-planner.md#water-lane-rotation-trial) reports six additional revised runs,
including three with 20 cows. All finished and every cow ended the second leg on the lane.

**INFERRED** The 97% warning and 93% pulse reductions apply to the seven matched runs. The new lane changed both width and length.
Occupancy alone cannot establish crowding density. A one-minute position sample can miss short visits and cannot establish grazing.
This matters if the goal is to use fresh forage. The first move alone shows why checking only the endpoint can mislead.

**Proposal** Run OW-5 piece 4 before changing movement rules. Compare equivalent layouts with and without a lane using matched seeds and herd sizes.
Record time to first grazing on exclusive ground, fraction of the herd grazing there, time on the lane, warnings and pulses.
Keep cows that never graze there in the denominator. Comparable sustained grazing across layouts would weaken the concern.
Physical fences and gates remain a separate routing question (`server/docs/ranch-planner.md:116–118`).

#### Reproducing F2

**RAN** With the host simulator and a disposable PostGIS server selected by `OP_TEST_DB`, the original trial used the following command
on `e81e943` and the #205 layout. Save their JSON lines as `old.jsonl` and `new.jsonl` respectively.

```sh
python tools/planner_move_trial.py --loop --cows 6 --after-min 600 --seeds 1 2 3 4 5 6 7 8 9
```

Run this with Python 3 in the directory containing both files. Seeds 4 and 9 stalled on the original layout.
Including partial rotations in the cue comparison would undercount the original exposure.

```python
import json

def load(path):
    with open(path) as source:
        rows = [json.loads(line) for line in source]
    runs = {r["seed"]: r for r in rows}
    assert len(rows) == 9 and set(runs) == set(range(1, 10))
    return runs

old, new = load("old.jsonl"), load("new.jsonl")
paired = [s for s in old if old[s]["outcome"] == new[s]["outcome"] == "complete"]
assert len(paired) == 7 and all(r["outcome"] == "complete" for r in new.values())

def locations(legs):
    return (sum(l["end"]["shared"] for l in legs),
            sum(l["end"]["target_only"] for l in legs),
            sum(l["observed_on_target_only"] for l in legs))

for runs in (old, new):
    legs = [leg for s in paired for leg in runs[s]["legs"]]
    print(sum(l["audio"] for l in legs), sum(l["pulses"] for l in legs),
          max(l["checkpoints"]["engine_complete"]["elapsed_s"] for l in legs),
          *locations(legs))
for i in range(3):
    print(*locations([r["legs"][i] for r in new.values()]))
```

Output in warnings, pulses, seconds and the three location columns above, followed by locations for each revised move.

```text
13855 436 31680 87 37 63
417 32 7080 117 9 69
46 8 53
54 0 2
49 5 27
```

### F3. A collar inside the fence may no longer be on the animal

**RISK · READ** `firmware/common/include/op/proto.hpp:79` defines `EV_COLLAR_OFF`.
[Collar fit scope, line 7](../../firmware/docs/collar-fit-scope.md) and `PLAN.md:95–96` describe the missing firmware event.
A stationary collar can look like a resting cow. Fresh GPS alone cannot resolve that ambiguity.

**Proposal** Keep OW-22 open until an end-to-end test distinguishes a detached collar from normal rest and delivers an alert.
Also exercise base recovery after a hang and a communications outage before trusting remote alerts (`PLAN.md:119–121`, OW-23).

### F4. Installation and recovery have evidence. Upgrades still need a rehearsal

**NOTE · READ** `docs/outside-work.md:173–174` and `app/web/ui.js:218–232` cover the practice database separation, stale and missing GPS handling,
spare collar exclusion, credential failure handling and restore safeguards. See [#203](https://github.com/flyboy-byte/fencecraft/pull/203)
and [#204](https://github.com/flyboy-byte/fencecraft/pull/204).

**RAN** Checked [main CI](https://github.com/flyboy-byte/fencecraft/actions/runs/51478704004) with
`gh run view 51478704004 --json headSha,jobs --jq '[.headSha,(.jobs[]|[.name,.conclusion])]'`.

```text
["8bd40a9733c638a807e97d57b6eeaceecfa98d0a",["install (ubuntu-latest)","success"],["install (ubuntu-24.04-arm)","success"],["test","success"],["restore","success"]]
```

**RAN** Compared SHA-256 output from `git show 8bd40a9:app/web/$f | sha256sum` and
`curl -fsS "https://demo.fencecraft.flyboybyte.com/$f" | sha256sum` for `index.html`, `app.js`, `ui.js`, `planner.js` and `sw.js`.
All five pairs matched on the review date. Both copies of `planner.js` returned the following line.

```text
fb7cbfdc1c5930baa88c1d23a4065d6f210d6295a2c91edfd19c6bab7ef4727a  -
```

**UNCHECKED** Confirm the backend revision against the server deployment receipt (`PLAN.md:18`).
Rehearse upgrading a populated older ranch and verify retained data and active fences (OW-38, `docs/outside-work.md:65`).
Before sharing access with ranch hands, test separate permissions and revocation (OW-29, `docs/outside-work.md:33`).
Independent rancher walkthroughs remain outstanding in the reviewed plan (`PLAN.md:45–50,84–85`).

## Triage

| Finding | Status | Where it went / why |
|---|---|---|
| F1 Physical readiness | taken | PLAN "Next" 1-3, in that order. Wio and T096 are in hand; the fault finder (#208) and pairing rehearsal (#211) are merged |
| F2 Destination grazing | taken | OW-5 piece 4, #207 measuring now |
| F3 Detached collar | taken | OW-22, #209 in trial; the frozen base is done (#212) |
| F4 Deployment and upgrades | done | #210 upgrade, #213 logins with an every-route check. Rancher walkthroughs stay with the owner |
