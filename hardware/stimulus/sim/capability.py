#!/usr/bin/env python3
"""Capability map: energy each output architecture delivers across animal resistance and hair breakdown voltage.

Data for decisions, not a check and not a choice (owner, 2026-12-08: collect data and reasoning, lock nothing).
Uses the circuit models in sim/output_compare.py, each at its own stint sizing (BLOCKS.md B9):
  XFMR 0.33 J stored, 1:40   MARX 0.16 J stored (10 x 0.33 uF)   CWF 9-stage ladder (~0.15 J)
  DIRECT 3.3 uF (0.16 J)     HYBRID 3.3 uF + 47 nF trigger      SPLIT 0.33 J at +-312 V, 1:20
Sweeps:
  R    resistive animal, no hair: 25, 50, 100, 200, 400, 800, 1600, 3200 ohm (wet skin to dry, INF range; Halter's
       patent text quotes 50-2000 ohm with 400 typical)
  gap  hair gap that strikes above V_bd and holds while > 50 mA flows, then 400 ohm: V_bd 0.3, 0.5, 1, 2, 3, 4, 6 kV.
       V_bd for cattle hair on our electrodes is unmeasured: that is why it is swept.
Model limits: linear transformers (no saturation), ideal switches with a diode drop, guessed parasitics. Numbers are
for comparing architectures with each other, not predictions of a built board.
Usage: python3 sim/capability.py [--only XFMR,MARX]   -> table, sim/out/capability.json
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import output_compare as oc

RS = (25, 50, 100, 200, 400, 800, 1600, 3200)
VBDS = (300, 500, 1000, 2000, 3000, 4000, 6000)
E_STORED = {"XFMR": 0.33, "MARX": 0.16, "SPLIT": 0.33}


def main():
    kinds = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else ["XFMR", "MARX", "CWF", "DIRECT", "HYBRID", "SPLIT"]
    for r in RS:
        oc.LOADS[f"R{r}"] = f"RL out 0 {r}"; oc.RLV[f"R{r}"] = r
    for v in VBDS:
        oc.LOADS[f"G{v}"] = oc.GAP.format(vbd=v); oc.RLV[f"G{v}"] = 400
    res = {}
    for k in kinds:
        oc.E = E_STORED.get(k, 0.33)
        loads = [f"G{v}" for v in VBDS] if "--gaps" in sys.argv else [f"R{r}" for r in RS] + [f"G{v}" for v in VBDS]
        res[k] = dict(json.load(open(os.path.join(oc.OUT, "capability.json"))).get(k, {})) if "--gaps" in sys.argv else {}
        for load in loads:
            m = oc.run(k, load)
            res[k][load] = dict(e=m["eload"], vpk=max(abs(m["vpk"]), abs(m["vmin"])), isw=abs(m["isw"]))
            print(f"{k:>6} {load:>6} {m['eload']:.3f} J", flush=True)
    os.makedirs(oc.OUT, exist_ok=True)
    path = os.path.join(oc.OUT, "capability.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    old.update(res)
    json.dump(old, open(path, "w"), indent=1, default=float)
    print("\nenergy into the animal, J")
    print(f"{'':>7}" + "".join(f"{r:>7}" for r in RS) + " |" + "".join(f"{v/1e3:>6.1f}k" for v in VBDS))
    for k, row in old.items():
        print(f"{k:>7}" + "".join(f"{row[f'R{r}']['e']:7.3f}" for r in RS) + " |" + "".join(f"{row[f'G{v}']['e']:7.3f}" for v in VBDS))


if __name__ == "__main__":
    main()
