# Cows and world-engine audit

Reviewed **2026-12-02**, Codex, runtime at **`14e3cbe`** (runtime changes through `6934f08`).
PR base includes the later docs-only `445e23e`; these runtime files are unchanged there.
All four findings below are **REPRODUCED**; fixes and priorities are **PROPOSED (Codex)**.
This is a separate audit from PR #56's collar/base recovery findings. It changes only this report and the audit index.

The aim is the owner's ranch engine that runs collars: cows choose their movement, physical ground constrains every
animal, cue learning records what actually happened, and a saved world still describes the same ranch. These findings
call for strengthening those shared systems, not steering cows toward requested paddocks or removing editable worlds.
No live ranch, model parameters, acceptance bands or runtime files were changed. A separate full-audit brief appeared
in the shared checkout; it was left untouched, and this PR was prepared in an isolated worktree.

## C1 — [P1] Calves pass through solid physical fences

**Where:** `sim/opsim/cattle/calves.py:74–92`; compare the adult collision path at
`sim/opsim/cattle/movement.py:218–230`.
**Evidence: REPRODUCED in a full one-second `Simulation.step()` with a controlled starting scene.**

Calves compute their next position and clip it to the outer rectangle. They never check `Pasture.walls()` or the
physical fence/gate crossing system. Adults do. This is a physical wire, not the virtual boundary that uncollared
calves are deliberately free to cross.

With a solid wall at x=300, a mother at (310,200) and her hungry calf at (299.5,200), one ordinary world tick takes the
calf to **(300.3924,199.8834)**. `Pasture.crossing` identifies that actual movement as crossing wall 0. The route does
not touch a wall endpoint, so this is independent of C2.

**Why it matters:** physical paddock separation can be bypassed by calves. Their mothers' calf-seeking and cue
motivation then operate on an impossible separation. A collar trial using pairs may therefore test the wrong world.
This probe establishes the failure, not how often it happens in an unmodified herd.

**Proposed repair/check:** run calves through the same physical movement/collision constraints as adults, while
retaining calf-specific following, nursing and roaming. Test a closed wall, a shut gate and an open gate with pairs.
Do not add virtual-fence knowledge or collars to calves to repair a physical-world defect.

## C2 — [P2] Touching wall pieces and exact contact create false openings

**Where:** `sim/opsim/world.py:94–106` (`crossing`), `sim/opsim/world.py:108–113` (`route`),
`sim/opsim/cattle/movement.py:222–227`.
**Evidence: REPRODUCED in the collision primitive and the actual adult movement system.**

Intersection uses strict sign products (`<0`) on both segments. Touching an endpoint or starting/ending directly on
wire is treated as no intersection. A continuous wall becomes passable merely by splitting it into two touching
pieces. The path planner also uses the same result and can choose a straight route through the joint.

| Scene / movement | Result |
|---|---|
| One wall (300,0)–(300,400); path (299,200)–(301,200) | wall 0 detected |
| Same wall split at (300,200); identical path | no wall detected |
| Path lands on wire, then starts from wire on the next tick | neither segment is blocked |
| Adult walking east from (299.5,200), one wall | stays at x=299.5 |
| Same adult movement, two touching wall pieces | moves to x=300.25 |

The adult comparison fixes random draws to make the same proposed movement in both worlds; it is not a claim about
the natural frequency of exact endpoint hits. Snapped/quantized world geometry makes these cases worth testing explicitly.

**Proposed repair/check:** define robust contact and shared-endpoint semantics for solid wire and use them in both
routing and movement. Require segmentation invariance: splitting solid wire must not change containment. Preserve
real open-gate gaps and the ability to move along/away from a wall; changing every comparison to `<=0` blindly can
introduce a different stuck-on-the-wall defect.

## C3 — [P2] A failed beep response is recorded as successful learning

**Where:** `sim/opsim/cattle/learning.py:94–106`.
**Evidence: REPRODUCED through `Herd.hear_audio()` with forced failing random draws and otherwise default parameters.**

The rising-sound retry sets `cue_open=False` whether or not `_answer` succeeded. When the sound ends without a pulse,
`worked = over & ~cue_pulsed & ~cue_open` therefore labels even an unanswered retry as success. The following comment
explicitly describes this reinforcement as learning that stopping worked, but the cow never answered.

For one default cow, force both response draws to 0.999999. After seven seconds of sound, no response is pending,
`stop_left=0`, and `away_left=0`. End the sound without a pulse. Association nevertheless rises from
**0.8912613954 to 0.8923487814**. No body steps, parameter retuning or pulses are needed for this state-machine probe.

**Why it matters:** learned cue response can improve from an event the model itself says the animal did not answer.
That contaminates interpretation of learning/training and collar trials. This does not establish the size of the
week-long score effect or explain the already documented B/G misses.

**Proposed repair/check:** keep "retry exhausted" separate from "answered/stopped successfully". Credit reinforcement
only for the intended completed response. Cover first-answer success, retry success, both failures, sound ending
before a scheduled response, and a pulse. Keep the existing biological bands frozen; fix the bookkeeping before
using fitting to compensate for it.

## E1 — [P1] Engine checkpoints lose edited physical-world components

**Where:** `sim/opsim/state.py:21–28`, `sim/opsim/state.py:54–65`,
`sim/opsim/simulation.py:400–409`; the correct resolved-config control is
`sim/opsim/simulation.py:359–366`. Map water changes the live part at `sim/opsim/run.py:277–291`.
**Evidence: REPRODUCED with the native `Runner`, its save/resume path, and the viewer's `Simulation.from_ranch`.**

The engine saves `asdict(runner.world.scenario)`, the original configuration, rather than the current physical-world
components. `world.arrays()` holds grass and animal arrays, not live fence/trough/shade definitions. World-edit APIs
change the actual `Pasture` without changing that original scenario. Both viewer import and worker reconstruction
therefore build the original world again. A matching cow-model version does not repair the missing components.

The probe adds a map trough through the actual `use_map_water` path, a wire fence through `world.add_fence`, and shade
through `world.add_place`. It saves once and compares both serializers:

| Path | Water points | Physical fence pieces | Shade clumps |
|---|---:|---:|---:|
| Running engine before save | 2 | 1 | 4 |
| Viewer opened from engine `state.npz` | 1 | 0 | 3 |
| Worker resumed from engine `state.npz` | 1 | 0 | 3 |
| Control: standalone `Simulation.save/load` | 2 | 1 | 4 |

**Why it matters:** a "same world" replay can omit water and physical barriers, changing animal behaviour and what the
collars are tested against. The shaded-memory arrays can also have a different shape and be skipped by the herd
restore. This is world-component persistence, distinct from the documented loss of native firmware/radio RAM.

**Scope:** wire/shade edits here use the supported world API, not a claim that today's ranch app already exposes
those physical-edit controls. Sandbox map-water marks still live in the database and can re-sync into a resumed worker
later; the exported viewer has no such database sync. Thus this is not a claim that every map trough is permanently
lost from a live sandbox.

**Proposed repair/check:** checkpoint the resolved current world/component state through one shared serializer,
reuse the standalone path's existing resolution logic, and restore it before constructing dependent animal arrays.
Round-trip runtime additions, removals and gate state through both world-only and collar-engine paths. Preserve a
separate record of initial scenario inputs if useful; they must not substitute for the current ranch.

## Reproduce

Run from the repository root with the existing dev environment. Save the two blocks below as `/tmp/cow_world_probe.py`
and `/tmp/engine_world_probe.py`, then run:

```sh
.venv/bin/python /tmp/cow_world_probe.py
cmake --build firmware/build
.venv/bin/python /tmp/engine_world_probe.py
```

`cow_world_probe.py` (C1–C3, NumPy/core only):

```python
import numpy as np
from opsim.simulation import Scenario,Simulation
from opsim.cattle import movement
from opsim.cattle import herd as H
from opsim.cattle.calves import C_SEEK

# Physical wire, unlike a virtual line, applies to calves too.
s=Simulation(Scenario(cows=1,cattle='pairs',seed=1,pasture={'fences':[[300,0,300,400,0]]}))
h=s.herd;c=h.calves
h.x[:]=310;h.y[:]=200;c.x[:]=299.5;c.y[:]=200;c.activity[:]=C_SEEK;c.hungry[:]=1.1;c.left[:]=600
before=(float(c.x[0]),float(c.y[0]));s.step()
print('calf through wall',before,'->',(float(c.x[0]),float(c.y[0])),'wall crossed',int(s.pasture.crossing(*before,c.x[0],c.y[0])))
assert before[0]<300<c.x[0]

# Same continuous wall, either one piece or two touching pieces.
single=Simulation(Scenario(cows=1,pasture={'fences':[[300,0,300,400,0]]})).pasture
split=Simulation(Scenario(cows=1,pasture={'fences':[[300,0,300,200,0],[300,200,300,400,0]]})).pasture
print('wall crossing single vs split',int(single.crossing(299,200,301,200)),int(split.crossing(299,200,301,200)))
print('landing then leaving wall',int(single.crossing(299,200,300,200)),int(single.crossing(300,200,301,200)))
assert single.crossing(299,200,301,200)>=0 and split.crossing(299,200,301,200)<0

class StraightDraws:
    def random(self,size=None):return np.full(size,0.999999)
    def normal(self,loc=0,scale=1,size=None):return np.full(size,loc)
for pieces in ([[300,0,300,400,0]], [[300,0,300,200,0],[300,200,300,400,0]]):
    s=Simulation(Scenario(cows=1,cattle='dry',pasture={'fences':pieces}))
    h=s.herd;h.rng=StraightDraws()
    h.x[:]=299.5;h.y[:]=200;h.h[:]=0;h.tx[:]=350;h.ty[:]=200
    h.activity[:]=H.WALK;h.goal[:]=H.TO_PATCH;h.walk_left[:]=600;h.bout_left[:]=600
    h.pace[:]=1;h.stop_left[:]=0;h.away_left[:]=0
    movement.update(h,1,s.weather.sample(s.now))
    print('adult end x with',len(pieces),'wall pieces',float(h.x[0]))
    assert (h.x[0]>300)==(len(pieces)==2)

# A failed response to the first beep and the rising-sound retry must not be credited as successful stopping.
s=Simulation(Scenario(cows=1,cattle='dry',seed=1));h=s.herd
class FailedDraws:
    def random(self,size=None):return np.full(size,0.999999)
h.rng=FailedDraws()
before=float(h.assoc[0])
for _ in range(7):h.hear_audio(np.array([True]),10)
assert h.react_in[0]<0 and h.stop_left[0]==0 and h.away_left[0]==0
h.hear_audio(np.array([False]),10)
print('unanswered beep association',before,'->',float(h.assoc[0]))
assert h.assoc[0]>before
```

`engine_world_probe.py` (E1, host-built native collar library, temporary synthetic run):

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from opsim import state
from opsim.run import Runner,parse_args
from opsim.simulation import Simulation

with TemporaryDirectory(prefix='fencecraft-world-audit-') as out:
    a=parse_args(['--cows','2','--cattle','dry','--plan','static','--track-s','0','--out',out])
    r=Runner(a)
    again=None
    try:
        # Use the actual ranch-map trough synchronization path, then the world's supported editing API.
        r.backend.map_water=[r.pasture.to_lonlat(500,200)]
        r.use_map_water()
        r.world.add_fence(300,1,300,399,0)
        r.world.add_place('shade',450,100)
        r.step(0)
        def parts(w):return {'water':len(w.pasture.waters),'wire':len(w.pasture.fences),'shade':len(w.pasture.shade)}
        state.save(r)
        seen=Simulation.from_ranch(Path(out)/state.FILE)
        print('engine before',parts(r.world),'viewer from engine save',parts(seen))
        # Control: the standalone serializer resolves current components correctly.
        r.world.save(Path(out)/'world.npz')
        direct=Simulation.load(Path(out)/'world.npz')
        print('standalone save control',parts(direct))
        a.resume=True
        again=Runner(a)
        print('worker resume',parts(again.world))
        assert parts(r.world)=={'water':2,'wire':1,'shade':4}
        assert parts(seen)==parts(again.world)=={'water':1,'wire':0,'shade':3}
        assert parts(direct)==parts(r.world)
    finally:
        if again:again.sim.close()
        r.sim.close()
```

## Comparison with Claude's audit

Read [Claude's full audit](claude-full-audit-2026-12-02.md) **after** the four findings and reproduction scripts above
were written and run, preserving the independent read.

- **Agrees:** Claude's item 16 notes calves walking through real fences. C1 independently reproduces it in a full
  world tick and identifies the separate calf movement path. Its restore/shape warning is also consistent with E1,
  though E1 specifically proves that the engine serializes stale component definitions.
- **New detail/findings:** C2's wall-segmentation/contact leak and C3's false cue-learning credit are not in that
  report. E1 adds the side-by-side engine/viewer/standalone round-trip counterexample.
- **Scope clarification:** the standalone serializer passes the control. This does not refute its exact save/load
  checks; the failing path is the engine checkpoint after world edits. No independent verdict is claimed here on
  Claude's phone walkthrough, nearest-trough hypothesis or complete behavioural scoreboard.

## Checks and limits

- Re-ran both complete probes above, including the full cow-world tick, adult movement control, cue-response
  mechanism and native checkpoint paths. The engine probe closes both native instances and removes its scratch.
- Existing checks: **12 one-world tests passed in 19.04 s**; **3 selected standalone checkpoint/edit tests passed
  in 24.13 s** (30 deselected). Those existing checks pass despite these failures because the engine checkpoint
  tests use the initial world and the edit round-trip test uses the separate standalone serializer.
- Synthetic fixtures and deterministic/controlled draws only. No live visitor data, live ranch edits, Docker,
  hardware, new biological fitting, full multi-seed realism sweep or full Python suite used for this report.
- No claim that all cow behaviour is unrealistic or that collars should drive cows toward a target. Suggested
  implementation order: shared physical constraints (C1/C2), current-world persistence (E1), then honest cue-response
  learning (C3), with the existing collar/behaviour regression gates retained. Priorities remain proposals.
