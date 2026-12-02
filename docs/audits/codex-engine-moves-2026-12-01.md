# Unified ranch engine and guided-move audit

Reviewed **2026-12-01**, Codex, against `main` at `b1dde70` (also the live release at the check).
All findings and remedies below are **PROPOSED (Codex)**. No runtime changes, ranch edits, deployment or direction changes were made.

## Follow-up (2026-12-01)
The owner asked to keep building toward the ranch engine. The three findings now have implementation and regression
checks: guided moves preserve connected geometry and polygon membership, wait for final fence delivery, and worker
checkpoints retain native physical battery state independently of firmware flash. The original findings and baseline
reproduction blocks below are retained as history; use the new tests on the repaired build. Validation/deployment
status lives in PLAN.md and HANDOFF.md. Repairs deployed **2026-12-02** as `6934f08`; the original
three-seed gate passed with no loose cows or escapes and pulses 34/31/30.

## Findings

### 1. [P1] Guided completion does not establish that cows are in the destination

**Evidence:** `server/engine/guide.py:242–246`, `server/engine/moves.py:326–330`.
**Confidence: reproduced, high.**

The final-step condition only compares the rearmost projected position against the destination's minimum projection
on the move axis. Passing that plane does not mean being inside the destination polygon. A cow can be beside the
new paddock, still inside another arm of the opened fence, and satisfy this condition. Keep-outs create the same
class of problem. `most_across` constrains the old-water rule, not this final condition.

In the reproduction below, eight cows have fresh stationary fixes at x=600 m. Seven are at y=450 m, inside the
new paddock (x=500–700, y=300–500); one is at y=50 m, inside the opened fence but outside the destination.
`guide.step()` returns `{'final': True}`. The caller then sends the destination to everyone and records the move
as complete immediately. No actual fence delivery is needed for that recorded completion.

**Consequence:** an automatic move can leave a cow outside and say she was guided in. The firmware's moved-onto-animal
safety rule remains relevant: an outside cow may be uncued rather than compelled back in. This is a containment and
completion-reporting defect, not evidence that the firmware's pulse safeguards failed.

**Proposed check/fix:** require destination-polygon membership with the intended safety margin and observation
confidence before final closure; then distinguish sending the final fence from confirmed delivery/completion.
Exercise side lobes, bent lanes and destination keep-outs. Do not change cow destinations to make the test pass.

### 2. [P1] Intermediate cuts silently discard occupied disconnected ground

**Evidence:** `server/engine/guide.py:116–118`, `server/engine/guide.py:255`,
`server/engine/moves.py:331–338`.
**Confidence: reproduced, high.**

Cutting a connected concave enclosure can leave several polygons. `_cut()` keeps only the largest by area. It does
not check whether a discarded component holds cows, contains destination ground or preserves the required route.
The earlier rear-position calculation protects only the half-plane cut, not this extra geometry deletion.

The reproduction uses a valid eight-corner opened fence with two eastward arms joined at their western ends.
The proposed back line removes that western connection. One cow is safely ahead of the proposed line in the lower
arm, but that entire arm is discarded because the upper arm is larger. The actual `guide.step()` output excludes
her last position. The emitted fence also passes `fences.check()` with the normal 15 m zone and audio scale 10;
ordinary fence validation therefore does not catch this loss.

**Consequence:** an intermediate step can strand a cow despite the stated rule that a step never puts a cow outside.
A three-seed trial using simpler ground does not establish this invariant for accepted drawing shapes.

**Proposed check/fix:** reject or hold a disconnected cut; retain a connected enclosure containing destination,
protected cow positions and necessary routes. Validate the final quantized fence against those constraints after
all cutting/simplification. A test should assert membership, not just valid polygon encoding or progress along an axis.

### 3. [P2] Restart restores the failing-battery fault but replenishes the battery

**Evidence:** `sim/opsim/state.py:19–27`, `sim/opsim/run.py:180–217`,
`firmware/sim/sim.cpp:350–375`, `firmware/sim/sim.cpp:378–386`, `firmware/sim/sim.cpp:518–528`.
**Confidence: reproduced through the native simulator, high.**

The checkpoint saves collar nonvolatile memory, cow/world arrays and fault metadata. Native nonvolatile export
contains the firmware's flash records, not the simulated battery's charge/energy accumulators. Creating the resumed
native collar assigns `soc0`, with fresh `mah_used` and `mah_solar`. The subsequent energy calculation starts from
those fresh values. A service restart is not a physical battery replacement.

With a 30 mA failing-cell leak during ten simulated night minutes, charge was **0.8482114673** before saving and
**0.8499948978** after resume and one tick. The leak remained **30 mA**: fault persistence passes while physical
battery state is lost. The small ten-minute increase demonstrates the reset; longer runs can lose much more history.

**Consequence:** deployments/restarts can postpone low-battery behaviour and invalidate battery-life or fault-duration
comparisons spanning them. Single uninterrupted trials are not shown wrong by this check.

**Proposed check/fix:** persist simulated physical battery state independently of firmware flash; restore it on worker
resume while still allowing an intentional collar-CPU reset. Cover a nearly empty battery and a failing cell across
restart, with charge continuity and low-battery behaviour checked. This need not require exact replay of all firmware RAM.

## Reproduce without Docker or live data

Run each block with `.venv/bin/python` from the repository root (for example save to `/tmp/audit.py`, then run it).
The first uses synthetic geometry and a database stub supplying stationary reports and zero events. It executes the
real geometry, guide and fence-validation functions; it does **not** claim a full database/radio end-to-end trial.
The second requires the existing host-built `libopsim`; all state is in a temporary directory.

### Geometry checks (findings 1–2)

```python
from engine import guide, fences
from shapely.geometry import Point

# metre coordinates translated into real lon/lat; use guide's exact projection.
to, back = guide._frame(-105.,34.)
ring = lambda pts: [back(p) for p in pts]
opened = [ring([(0,0),(700,0),(700,100),(100,100),(100,300),(700,300),(700,500),(0,500)])]
dest = [ring([(500,300),(700,300),(700,500),(500,500)])]
herd = [{'id':1000+i,'lon':back((150,y))[0],'lat':back((150,y))[1],'last_fix':10000} for i,y in enumerate([50]+[450]*7)]
plan = guide.setup(opened,dest,herd)
plan.update(opened_rings=opened,destination=dest,zone_width_m=15,begin=8000,name='test')
fences.check(opened[0],[],15,10)
fences.check(dest[0],[],15,10)
class Result:
    def __init__(self,rows):self.rows=rows
    def fetchall(self):return self.rows
    def fetchone(self):return self.rows[0]
class DB:
    def execute(self,q,args):
        if 'ST_X' in q:
            return Result([{'collar_id':c['id'],'t':t,'lon':c['lon'],'lat':c['lat']} for c in cows for t in (9400,10000)])
        return Result([{'n':0}])
cows = [{**c,'lon':back((600,50 if i==0 else 450))[0]} for i,c in enumerate(herd)]
print('final: cow outside destination:',not guide._poly(dest,to).covers(Point(to((cows[0]['lon'],cows[0]['lat'])))))
print('step result:',guide.step(DB(),plan,10000,cows,600))
plan = guide.setup(opened,dest,herd)
plan.update(opened_rings=opened,destination=dest,zone_width_m=15,begin=8000,name='test')
cows = [{**c,'lon':back((250,50 if i==0 else 450))[0]} for i,c in enumerate(herd)]
out=guide.step(DB(),plan,10000,cows,600)
fences.check(out['rings'][0],out['rings'][1:],out['zone_width_m'],10)
print('actual step drops cow:',not guide._poly(out['rings'],to).covers(Point(to((cows[0]['lon'],cows[0]['lat'])))), 'back_m:',out['back_m'])
```

Expected: `cow outside destination: True`, `step result: {'final': True}` and
`actual step drops cow: True`. Metres printed for the back line are in the plan's destination-origin frame.

### Battery continuity (finding 3)

```python
from tempfile import TemporaryDirectory
from opsim.run import Runner, parse_args
from opsim import state
with TemporaryDirectory(prefix='fc-audit-') as out:
    a=parse_args(['--cows','2','--plan','static','--track-s','0','--start','2026-06-01T03:00:00','--fault','failing_battery:0:0:1','--out',out])
    r=Runner(a)
    r.faults.items[0].start-=30*86400
    for k in range(600):r.step(k)
    before=float(r.sim.out['soc'][1])
    leak_before=float(r.sim.inp['leak_ma'][1])
    state.save(r)
    a.resume=True
    again=Runner(a)
    again.step(0)
    print({'before':before,'after_restart':float(again.sim.out['soc'][1]),'leak_before':leak_before,'leak_after':float(again.sim.inp['leak_ma'][1])})
    r.sim.close();again.sim.close()
```

Expected: `after_restart` rises toward 0.85, while `leak_before` and `leak_after` both remain 30.0.

## Verification and limits

- Read-only release check: live `b1dde70`; engine, sim, agent and sandbox services all active; no open GitHub PRs.
- Existing `tests/test_one_world.py`: **9 passed in 5.90 s**. It checks that faults survive and that a leaking cell drains
  faster, but does not assert battery-charge continuity across restart.
- Both geometry reproductions and the native battery reproduction ran locally and produced the results above.
- No Docker, full database suite, browser flow, ranch-year run or real hardware was used. No visitor data was read or copied.
- Scope: newest engine/move integration and its claims. This is not an exhaustive firmware, security or biological-validity audit.
- Suggested priority: protect geometry/containment first, then battery continuity before using restarted runs for business numbers.
