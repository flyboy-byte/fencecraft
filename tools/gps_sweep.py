"""G1: the same herd and fence at several GPS errors, so "is better GPS worth paying for" has numbers behind it.

    .venv/bin/python tools/gps_sweep.py --out runs/gps-sweep-YYYY-MM-DD            # the 2026-12-04 G1 set (~40 min)
    .venv/bin/python tools/gps_sweep.py --layouts strip --sigmas 1 3 --seeds 1 --days 1 --out runs/x   # a quick look

Each case is one simulator run (static paddock, flush against the west, south and north margins) with the GPS model's
slow error set to `sigma` m per axis (`[gps] sigma_m`; other GPS settings as the ranch file has them). Per case it
writes `res.json`; at the end `manifest.json` (commit, settings, every case) and `summary.md` (means and seed ranges).

Measured per case, beside the simulator's own decision numbers (Codex #74 asked for realised error, not only sigma):
- warnings per cow per day, and those given while the cow was truly more than 15 m / 18 m inside the line;
- the GPS error the run actually produced: radial p50 / p95, and for fixes within 20 m of the line the signed error
  across it (p95 of its size, and the share of fixes put on the wrong side of the line).
Write the expected result down before a run (CLAUDE.md, pre-registration): the 2026-12-04 one is in
docs/research/gps-and-gallagher-parity-2026-12-04.md.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIDTH = {"open": 300.0, "strip": 60.0}
NORTH = 395.0  # the box runs y 5..395


def one(layout: str, sigma: float, seed: int, cows: int, days: float, out: str) -> dict:
    sys.path.insert(0, str(ROOT / "sim"))
    import numpy as np
    from opsim import run, scenario
    w = WIDTH[layout]
    scenario.FencePlan.box = lambda self: (5.0, 5.0, 5.0 + w, NORTH)
    a = run.parse_args(["--plan", "static", "--cows", str(cows), "--days", str(days), "--seed", str(seed), "--out", out,
                        "--keep-going", "--track-s", "0"])
    a.gps_kw = {**a.gps_kw, "sigma_m": sigma}
    r = run.Runner(a)
    depth = lambda x, y: np.minimum.reduce([x - 5, 5 + w - x, y - 5, NORTH - y])  # noqa: E731  metres inside the line
    st = {"last": None, "prev": None, "cues": 0, "deep15": 0, "deep18": 0, "n": 0, "radial": [], "across": [], "flipped": 0}
    orig = r.gps.sample

    def sample(x, y, *args, **kw):
        cues = np.array(r.sim.out["audio_cues"], dtype=np.int64)
        if st["last"] is not None:
            d = np.clip(cues - st["last"], 0, None)
            deep = depth(*st["prev"])
            st["cues"] += int(d.sum())
            st["deep15"] += int(d[deep > 15].sum())
            st["deep18"] += int(d[deep > 18].sum())
        st["last"], st["prev"] = cues.copy(), (np.array(x), np.array(y))
        got = orig(x, y, *args, **kw)
        st["n"] += 1
        if st["n"] % 30 == 0:  # a sample of the error every 30 s keeps memory small
            mx, my, valid = got[0], got[1], got[-1]
            true_d, seen_d = depth(np.asarray(x), np.asarray(y)), depth(mx, my)
            st["radial"].extend(np.hypot(mx - x, my - y)[valid].tolist())
            near = valid & (np.abs(true_d) < 20)
            st["across"].extend((seen_d - true_d)[near].tolist())
            st["flipped"] += int((near & (np.sign(seen_d) != np.sign(true_d))).sum())
        return got

    r.gps.sample = sample
    r.run()
    r.sim.close()
    s = json.loads((Path(out) / "summary.json").read_text())
    cow_days = cows * days
    radial, across = np.array(st["radial"]), np.array(st["across"])
    res = {"layout": layout, "sigma": sigma, "seed": seed, **s["decision"],
           "warnings_per_cow_day": st["cues"] / cow_days, "deep15_per_cow_day": st["deep15"] / cow_days,
           "deep18_per_cow_day": st["deep18"] / cow_days,
           "radial_p50_m": float(np.percentile(radial, 50)) if len(radial) else None,
           "radial_p95_m": float(np.percentile(radial, 95)) if len(radial) else None,
           "across_p95_m": float(np.percentile(np.abs(across), 95)) if len(across) else None,
           # fixes within 20 m of the line that put her on the wrong side of it
           "wrong_side_share": st["flipped"] / len(across) if len(across) else None}
    (Path(out) / "res.json").write_text(json.dumps(res, indent=1))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--layouts", nargs="+", default=["open", "strip"], choices=sorted(WIDTH))
    ap.add_argument("--sigmas", nargs="+", type=float, default=[0.8, 1.5, 2.1, 3.0])
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--cows", type=int, default=40)
    ap.add_argument("--days", type=float, default=3.0)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--out", required=True, help="a folder under runs/ (not /tmp: it is small on this laptop)")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cases = [(lay, sg, sd) for lay in a.layouts for sg in a.sigmas for sd in a.seeds]
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    with ProcessPoolExecutor(a.jobs) as pool:
        futures = {pool.submit(one, lay, sg, sd, a.cows, a.days, str(out / f"{lay}-{sg}-{sd}")): (lay, sg, sd)
                   for lay, sg, sd in cases}
        results = [f.result() for f in futures]
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    manifest = {"commit": commit, "cows": a.cows, "days": a.days, "zone_w": 15, "plan": "static",
                "widths_m": {k: WIDTH[k] for k in a.layouts}, "cases": results}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    keys = ["warnings_per_cow_day", "deep18_per_cow_day", "pulses_per_cow_day", "escapes", "containment",
            "radial_p50_m", "radial_p95_m", "across_p95_m"]
    lines = ["| layout | sigma | " + " | ".join(keys) + " |", "|" + "---|" * (len(keys) + 2)]
    for lay in a.layouts:
        for sg in a.sigmas:
            rs = [r for r in results if r["layout"] == lay and r["sigma"] == sg]
            cell = lambda k: (f"{sum(r[k] for r in rs) / len(rs):.3g} [{min(r[k] for r in rs):.3g}-{max(r[k] for r in rs):.3g}]"  # noqa: E731
                              if all(r[k] is not None for r in rs) else "–")
            lines.append(f"| {lay} | {sg} | " + " | ".join(cell(k) for k in keys) + " |")
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
