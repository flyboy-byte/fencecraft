#!/usr/bin/env python3
"""Our collar and OpenCollar's core in the same simulated paddock, over several seeds.

    python tools/compare_collars.py                      # 12 seeds, ample and grazed-down paddock
    python tools/compare_collars.py --seeds 2 --hours 1  # a quick check

Needs their pinned checkout once (`python -m opsim.opencollar --clone`). Each seed is one `tools/lab/comparejob.py`
job: three arms (ours, ours with the pulse off, theirs), the same land, cattle and starting positions. Results and a
`summary.json` go to runs/compare-collars/<name>/. What the comparison does and doesn't cover: sim/docs/opencollar.md.
"""
import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIDES = ("fencecraft", "fencecraft-audio", "opencollar")
KEYS = ("inside", "escape_events", "far_out_cow_s", "audio_cow_s", "pulses")


def job(out: Path, spec: dict) -> dict:
    d = out / f"graze{spec['grazed_inside']}-seed{spec['seed']}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "spec.json").write_text(json.dumps(spec, indent=1))
    if not (d / "result.json").exists():
        subprocess.run([sys.executable, str(ROOT / "tools/lab/comparejob.py"), str(d / "spec.json")], check=True)
    return spec | {"result": json.loads((d / "result.json").read_text())}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", type=int, default=12)
    ap.add_argument("--hours", type=float, default=6)
    ap.add_argument("--cows", type=int, default=20)
    ap.add_argument("--grazed", type=float, nargs="+", default=[1.0, 0.4], help="grass left inside, 1 = untouched")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--name", default=time.strftime("%Y-%m-%d"))
    a = ap.parse_args()
    out = ROOT / "runs" / "compare-collars" / a.name
    base = {"cows": a.cows, "seconds": int(a.hours * 3600), "cattle": "mixed", "paddock_w": 300, "paddock_h": 390,
            "zone_w": 15, "fence_move": False, "gps_gaps": 0, "reboots": 0}
    specs = [base | {"seed": s, "grazed_inside": g} for g in a.grazed for s in range(1, a.seeds + 1)]
    with ThreadPoolExecutor(a.jobs) as pool:
        done = list(pool.map(lambda s: job(out, s), specs))
    summary = {"settings": base, "seeds": a.seeds, "by_grazed_inside": {}}
    for g in a.grazed:
        rows = [d["result"] for d in done if d["grazed_inside"] == g]
        bad = [f"{s}: {r[s]['error']}" for r in rows for s in SIDES if "error" in r[s]]
        if bad:
            sys.exit("a side failed: " + bad[0])
        summary["by_grazed_inside"][g] = {s: {k: sum(r[s][k] for r in rows) / len(rows) for k in KEYS} for s in SIDES}
        print(f"\ngrass inside {g}, mean of {len(rows)} runs")
        print(f"{'':18}" + "".join(f"{k:>15}" for k in KEYS))
        for s in SIDES:
            m = summary["by_grazed_inside"][g][s]
            print(f"{s:18}" + "".join(f"{m[k]:15.4f}" if k == "inside" else f"{m[k]:15.1f}" for k in KEYS))
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(f"\n{out / 'summary.json'}")


if __name__ == "__main__":
    main()
