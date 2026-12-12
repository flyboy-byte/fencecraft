On an identical synthetic approach and retreat, the shipped walk replay produced zero simulated pulses with the phone's motion setting and one with the Wio's setting. A successful phone walk cannot yet establish how the physical collar will classify that turn.

Codex, main `2a34940`. Used Node and the committed WebAssembly. Read field-recording, replay, board boot and ranch GPS code. Synthetic observations below are deterministic software counterexamples. No animal, receiver, survey, radio or energized hardware was involved.

### F1 · RISK · The motion estimator can change the outcome on the very turn the product asks for

**Addressed 2026-12-12 (Claude).** The walk page now records and boots motion mode 1, as the Wio does; replays keep the mode each recording names. Which estimator suits cattle stays open with cue behaviour (#135).

**RAN / READ.** `app/web/walk/walk.js:164` records and boots motion mode 0. The Wio boots mode 1 at `firmware/collar/src/main.cpp:138`. These select different heading estimators at `firmware/common/src/collar.cpp:226`. Both use the same core. With the runs below, mode 0 gave one warning, 9 s of tone and zero simulated pulses. Mode 1 gave two warnings, 13 s of tone and one simulated pulse. The supplied true path turned 2 m inside the eastern edge. These counts cover the entire replay, including its 30 s tail. They do not identify which estimator is better for cattle.

Reproduce from the repository root with Python 3 and Node:

```sh
python - <<'PY'
import json, math
from pathlib import Path
m = 180 / (math.pi * 6371008.8)
points = [[a*m,b*m] for a,b in [(-50,-50),(-50,50),(50,50),(50,-50)]]
for turn in (34,40,44,48,55,65):
    fixes = [dict(t=1000+t*1000, timeS=1765000000+t, lat=0,
                  lon=min(t,2*turn-t)*m, accuracy=3, speed=1,
                  heading=90 if t<=turn else 270) for t in range(100)]
    for mode in (0,1):
        walk = dict(motionMode=mode, fixes=fixes, motion=[f["t"] for f in fixes],
                    fence=dict(zoneM=10,points=points))
        Path(f"/tmp/fc-walk-{turn}-{mode}.json").write_text(json.dumps(walk))
PY
for mode in 0 1; do node tools/walk_replay.mjs /tmp/fc-walk-48-$mode.json; done
```

The sweep makes the sensitivity inspectable. In order of turnaround x = 34, 40, 44, 48, 55 and 65 m, simulated pulse totals were 0/0, 0/0, 0/0, 0/1, 1/1 and 2/2 (phone/Wio setting). No random noise. It is an abrupt reversal with idealized velocity, deliberately suitable for regression. Mode 1 on this phone fixture still has phone-generated inputs.

**Proposal.** Preserve the original mode on every walk. Alongside the original replay, compare the intended board configuration and identify the first differing state, heading and timestamp. Use repeatable near-line turns on the tracker to decide whether the difference occurs on the board. This uses the existing replay without asking Claude to retune either estimator.

### F2 · BUG · A noise-free 30 m walk is reported as stationary GPS scatter

**RAN.** `app/web/walk/collar.js:114` computes distances from the fixes' own median, then calls a track standing when its rounded 95th percentile is under 25 m. `app/web/walk/walk.js:203` turns this into advice about a warning-zone width. Apply the following from the repo root:

```sh
node --input-type=module <<'JS'
import {evidence} from "./app/web/walk/collar.js";
const m = 180/(Math.PI*6371008.8);
for (const xs of [Array(31).fill(8), Array.from({length:31},(_,i)=>i),
                  Array(31).fill(3), Array(31).fill(-3)]) {
  const fixes = xs.map((x,i)=>({lon:x*m,lat:0,t:i*1000,accuracy:3}));
  const e = evidence({fixes,fence:{points:[[-50*m,0],[50*m,0],[50*m,100*m],[-50*m,100*m]]}});
  console.log(e.standing,e.cep95M,e.line95M);
}
JS
```

Outputs (standing, scatter95, nearest-line95): `true 0 8`, `true 15 29`, `true 0 3`, `true 0 3`. A stationary receiver consistently 8 m east of its true post can have zero scatter. Perfect fixes on a 30 m walk produce 15 m of “scatter”. Three metres on either side of the line produces the same line statistic. Whether a stationary animal is warned also depends on heading and motion gates.

**Proposal.** Ask the operator to identify a stationary interval, a parallel pass on a known side, or a crossing. Preserve that context. For a stationary interval show repeatability. For a parallel pass show signed residual to the selected edge and the operator's measured offset from it. A photo-tapped edge can have a registration offset of its own. Record reference provenance before interpreting the remainder as GPS error. Keep existing unlabelled recordings usable for firmware replay.

### F3 · RISK · A simulated “bad GPS” episode and a phone accuracy radius exercise different quality gates

**READ.** `sim/opsim/world.py:220` draws bad-episode HDOP in [2.2,5.0) and 4–6 satellites. An ordinary valid draw in that band can keep the good-fix clock fresh under the <5 rule while failing the <2 pulse-grade rule (`firmware/common/src/collar.cpp:218,348`). Dropouts exercise another branch. The phone maps its radius to both HDOP and satellite count from the same scalar (`app/web/walk/collar.js:11`). For example, a reported 5 m gives HDOP 2, nine satellites, and fails the strict <2 check. Neither observation determines real Wio HDOP, satellites or lateral bias.

**Proposal.** On the first tracker walk, retain the native receiver quality fields and independent reference-side labels alongside the phone recording. Compare the time spent with fresh but lower-grade fixes, time with no fresh fix, and time with good-looking fixes on the wrong side of the reference. A single percentile across the three conditions cannot tell the team which subsystem to change.

### Triage

F1–F3 open for owner review. Decisions #54 and #122 remain the baseline for interpreting these results.
