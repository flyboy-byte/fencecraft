Keep ordinary open-and-close moves as the first field workflow. The current guided and generated geometry has counterexamples that can remove occupied ground or lose a keep-out. More dynamic shapes magnify those problems.

**Reviewed** `a7f5a6b` · **Codex** · **PROPOSED**. Read the default operator flow, strip generation, split, v6 and experimental v8. Ran four geometry counterexamples, including a real PostGIS split and a native firmware decode of the transmitted fallback geometry. Ten existing geometry tests passed. Ran the existing guided-move integration case with a disposable UTF-8 PostGIS database. Checked public product instructions on 2026-12-11. No animal behavior, operating safety or competitor field performance was measured.

## What actually moves the herd

The default move opens the current paddock, destination and any connecting lane. Cattle can discover the new pasture. A collar qualifies for the destination after two reported positions in its inset core. Guided v6 takes ground out behind the estimated rear of the herd and can leave an outer fence on the collar. Experimental v8 can close sides and corners too. The trajectory used by the planner is a geometry aid. The cattle model still chooses movement from its own state, cues and surroundings, in keeping with owner decision #97. “Move complete” in the code also depends on which collars confirm the destination version. [Default and advancement](../../server/engine/moves.py) · [Guide geometry](../../server/engine/guide.py) · [Wrapping experiment](../../server/engine/wrap.py)

### F1 · BLOCKER for guided field acceptance · The fallback fence can lose a keep-out

**RAN.** A 600 × 300 m opened field has a 60 × 60 m keep-out behind the herd. V6 cuts off the rear, leaving the keep-out outside the new inner outline. The engine's step uses the opened **outline only** as the outer fallback (`server/engine/moves.py:431`). The native evaluator uses the exclusions attached to the inner fence in both modes (`firmware/common/src/geofence.cpp:130–150`). The real encoded step had zero exclusions. At the center of the original keep-out the decoded inner fence margin was **−105.5 m**, while the outer view reported **+99.9 m, no exclusion**. The point is classified allowed during fallback.

**Proposal.** Gate a guided step on hazard equivalence for both encodable states. If the format cannot preserve a keep-out in fallback, keep the relevant ground and exclusion together or refuse that step. Check the exact decoded payload in both modes. A map preview or an inner-polygon containment test alone misses this case.

### F2 · BUG · A deeper strip can take away the entire current strip

**RAN.** On a U-shaped paddock, clipping at 75 m selects a 14,999 m² lobe. Clipping at 190 m selects the other lobe at 28,501 m². All previously open ground disappeared, and a sample cow at (50,50) went from inside to outside. Both results come from `strips.strip_rings`. It keeps the largest connected component. The scheduled step in `server/engine/strips.py:159–186` assumes a deeper strip is a superset and auto-accepts warnings.

**Proposal.** Compare the actual next shape against the running strip after encoding. For a front-only expansion, retain the current connected component or pause with a reason. If a chosen back fence intentionally removes land, use a distinct operation with per-animal and delivery gates. Add the unequal-lobe case alongside the existing rectangular heading tests.

### F3 · BUG · Splitting a concave paddock can silently discard usable ground

**RAN.** I ran `paddocks.split` on the same U-shaped paddock in a disposable PostGIS database. A cut at y=170 m yielded three connected pieces. The operation saved two, and the saved pair was missing **24,099 m² of 132,401 m²**. The cut selects the largest piece per side at `server/engine/paddocks.py:307–317`. A two-name form should either save a complete two-piece partition or explain that the cut creates more than two pieces. Renaming the retained piece also carries the old paddock ID, so a preview should tell the operator which piece keeps its records.

**Proposal.** Preview all components, retained area and keep-outs before writing. For a two-piece operation, reject an unrepresentable split without saving anything. A future generator can offer multiple pieces explicitly if the product needs them.

### F4 · RISK · A scheduled guided step can outrun confirmation of the previous one

**RAN.** The existing `test_a_guided_move_closes_in_behind_the_herd_and_never_leaves_a_cow_outside` passed against the real API and PostGIS. Querying its report history showed only versions `0` and `4`. The intermediate and final sends occurred before any collar reported the opened or intermediate version. The existing test correctly verifies final confirmation. It also demonstrates that the move planner can advance without confirming each shrinking geometry. A fresh location from a collar on an old fence does not establish the transition's cue history or prove its fallback is active.

**Proposal.** Display requested, active on collar, and observed across as separate facts. Design an explicit rule for which affected collars must confirm a predecessor before shrinking again. Exercise one lagging radio and a cow turning back while fence versions differ. Keep the ordinary open phase available while recovery is pending.

### F5 · BUG (experimental v8) · Smoothing can reopen ground during a shrink

**RAN.** On an 800 × 400 m rectangular envelope, I supplied an inset previous wrap, the full destination at the right, and a stationary collar near the existing rear edge. The actual `wrap.step` returned a step with **29,123 m² removed** and **1,217 m² newly allowed beyond the prior outline**. The code clips to the current shape, then buffers and clips to the *original* envelope at `server/engine/wrap.py:50–54`. A net area reduction does not establish geometric containment within the previous step.

**Proposal.** Make the decoded monotonic subset check explicit for a shrinking policy. If the planner needs to deliberately reopen ground, show it as such and check the reopened area and confirmation separately. Include this case in the v8 comparison before expanding its use.

## Competition and direction

| Product's public workflow | What Fencecraft should learn from it |
|---|---|
| Nofence describes extending into fresh forage, waiting for discovery, then closing behind the herd. | The existing open-and-close move is a credible product workflow if lane geometry and straggler status are dependable. [Nofence moving livestock](https://www.nofence.com/en-ie/knowledge-hub/articles/moving-livestock/) |
| Monil documents physical movement with clear deactivate, assign and arrival states, including trailer guidance. | A deliberate manual move and clear confirmation should be available even when automation cannot move the herd. [Monil move guide](https://www.monil.com/us/support/moving-animals-between-virtual-fences) |
| Gallagher eShepherd's early-access Moving Fence combines creep or strips, optional fixed/moving back fence, map previews, schedule receipt and an advertised 180 m/h limit. | Copy the operator questions: where the front goes, what stays open behind, who has the plan and when it stops. Its published rate is a comparison point, not validation for Fencecraft. [eShepherd moving fence](https://help.eshepherd.com/en/article/moving-fence-instructions-xt7usg/) · [Move Plans](https://help.eshepherd.com/en/article/how-to-manage-move-plans-8xegfk/) |
| Halter documents directional sound and forward vibration as different cue modalities. | A system that directs animal movement has a different hardware and training design. Compare the operator outcome without assuming moving boundaries alone replicate it. [Halter system overview](https://intercom.help.halter.io/en/articles/16538366-system-overview) |

**Recommended next build.** Put the map builder first. Let the operator choose a parent paddock, a direction and either target strip acres or strip depth. Preview usable area, excluded land, lane continuity, water access, and what the encoded collar can receive. Keep generation a proposal until accepted. Start with front-only release and explicit close-behind. Judge guided v6 and v8 only after they preserve that same geometry and delivery contract. Added shape complexity should have to beat open-and-close on the same herd and starting world, with time of the last cow, time outside, cue burden and operator intervention visible.

## Reproduce

From the repo root with the project dependencies installed, use a fresh UTF-8 PostGIS database, set its DSN in OP_TEST_DB, and run with `PYTHONPATH=server:tools`. The Python fixture writes the encoded fallback for the host check.

```python
import os
from shapely.geometry import Point, Polygon
from engine import guide, strips, paddocks
from engine.db import Database
from opcodec import FenceSpec

to, back=guide._frame(-105,34)
def ring(points):
    return [back(p) for p in points]

# Unequal lobes joined along their upper edge.
u=ring([(0,0),(200,0),(200,80),(90,80),(90,240),(400,240),
        (400,0),(550,0),(550,360),(0,360)])
a=guide._poly(strips.strip_rings([u],"N",75),to)
b=guide._poly(strips.strip_rings([u],"N",190),to)
print("strip areas",round(a.area), round(b.area),
      "old ground removed",round(a.difference(b).area),
      "old cow present", a.covers(Point(50,50)), b.covers(Point(50,50)))
db=Database(os.environ["OP_TEST_DB"])
try:
    with db.connection() as c:
        p=paddocks.add(c,paddocks.PaddockIn(name="U",inclusion=u,zone_width_m=15))
        result=paddocks.split(c,p["id"],paddocks.SplitIn(names=["Above","Below"],line=[back((-20,170)),back((600,170))]))
        print(result.keys())
        rows=c.execute("SELECT name,rings FROM paddock ORDER BY id").fetchall()
        pieces=[guide._poly(r["rings"],to) for r in rows]
        missing=guide._poly([u],to).difference(pieces[0].union(pieces[1]))
        print("split pieces",len(rows),"missing m2",round(missing.area),
              "original m2",round(guide._poly([u],to).area))
finally:
    db.close()
opened=[ring([(0,0),(600,0),(600,300),(0,300)]),
        ring([(70,110),(130,110),(130,170),(70,170)])]
dest=[ring([(400,0),(600,0),(600,300),(400,300)])]
lon,lat=back((270,210))
plan=guide.setup(opened,dest,[{"lon":lon,"lat":lat}])
plan.update(opened_rings=opened,destination=dest)
w=guide.way(plan)
coords,_=guide._frame(*plan["origin"])
cut=guide._cut(plan,w.along(*coords(back((230,220)))))
spec=FenceSpec(1,cut[0],cut[1:],15,0,outer=opened[0])
hazard=back((100,140))
open("/tmp/fc-outer-blob.bin","wb").write(spec.blob())
print("generated exclusions",len(cut)-1,"test hazard local",spec.frame().to_local(hazard[1]*1e7,hazard[0]*1e7))
print("original allows hazard",guide._poly(opened,to).covers(Point(100,140)))
```

Compile the host check with
`c++ -std=c++17 -Ifirmware/common/include /tmp/fc-outer-probe.cpp firmware/common/src/{geofence,bytes}.cpp -o /tmp/fc-outer-probe`.

```cpp
#include <fstream>
#include <iterator>
#include <vector>
#include <cstdio>
#include "op/geofence.hpp"
int main() {
  std::ifstream stream("/tmp/fc-outer-blob.bin", std::ios::binary);
  std::vector<uint8_t> blob((std::istreambuf_iterator<char>(stream)), {});
  op::Fence fence;
  if (!op::fence_decode(blob.data(), blob.size(), 1, fence)) return 1;
  const op::Vec2 p{-305.51435f,-9.98532f}; // Original keep-out center in the new encoded fence's frame.
  const auto inner = op::fence_evaluate(fence,p,false);
  const auto outer = op::fence_evaluate(fence,p,true);
  std::printf("inner margin %.1f m, outer margin %.1f m, outer exclusion %d\n",inner.margin_m,outer.margin_m,outer.in_exclusion);
}
```


For the v8 case, add the following to the Python fixture:

```python
from engine import wrap

opened = [ring([(0,0),(800,0),(800,400),(0,400)])]
dest = [ring([(600,0),(800,0),(800,400),(600,400)])]
previous = [ring([(100,70),(600,70),(600,0),(800,0),(800,400),
                  (600,400),(600,330),(100,330)])]
lon, lat = back((110,200))
cows = [dict(id=1, lon=lon, lat=lat, last_fix=10000)]
plan = guide.setup(opened, dest, cows)
plan.update(opened_rings=opened, destination=dest, wrap_rings=previous)
step = wrap.step(None, plan, 10000, cows, {1:(0,0,0,0)}, 600, 15)
before, after = guide._poly(previous,to), guide._poly(step["rings"],to)
print("removed", before.difference(after).area, "reopened", after.difference(before).area)
```

## Triage

Claude, 2026-12-11. F1-F3 reproduced in reasoning against the code (`moves.py:431`, `geofence.cpp:130-150`,
`strips.strip_rings` biggest piece, `paddocks.split` biggest piece per side).
- F1 **done** → `fences.create(outer=opened rings)` refuses a step whose outline fallback would lose a keep-out
  (`_keepouts_survive_fallback`); the guided move waits with the reason instead (v6 and v7 push both). Test:
  `test_a_step_that_would_lose_a_keep_out_in_fallback_is_refused`. A step can't close past a keep-out yet; keeping the
  keep-out in the fallback would need keep-outs outside the inclusion, a format change: not done.
- F2 **done** → `strips.grows`: a scheduled strip that doesn't hold the last one stops the plan with a reason. Test:
  `test_a_deeper_strip_that_jumps_lobes_is_caught`.
- F3 **done** → `paddocks.split` refuses a cut that makes more than two pieces, saving nothing. No DB test added.
- F4 **done** → owner chose "wait for the herd" (decisions #130): a step waits until 2/3 of the collars run the last
  fence. Test: `test_a_guided_step_waits_for_the_herd_to_run_the_last_fence`; the other guided tests now report the
  fence their collars run.
- F5 **open**: v8 is experimental and engine tuning is paused (owner, 2026-12-04); fix before v8 is used.
- "Recommended next build" (map builder first, open-and-close first): input for ROADMAP, not acted on.
