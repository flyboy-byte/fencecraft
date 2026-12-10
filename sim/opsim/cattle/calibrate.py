"""Check the cow model against the targets fixed in sim/docs/cow-model.md §4. A miss is reported as a miss.

    python -m opsim.cattle.calibrate                 # behaviour (A1-A18), no collars, a few minutes
    python -m opsim.cattle.calibrate --fence         # also the virtual fence (B1-B6): full firmware runs
    python -m opsim.cattle.calibrate --classes --skip-behaviour [--fence-classes]    # cattle classes (C1-C7, D1-D2)
    python -m opsim.cattle.calibrate --cow walk_mps=0.9 --seed 4

Writes <out>/results.md and results.json. Exit code 1 if anything misses.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ..world import Pasture
from .herd import DRINK, GRAZE, LIE, LIE_CHEW, STAND_CHEW, WALK, Herd
from .calves import C_NURSE
from .params import Params
from .weather import Weather

T0 = 1780318800  # 2026-06-01 13:00 UTC
CLASS = np.array([0, 0, 1, 1, 2, 3, 3])


def observe(season: str, days: int, cows: int, seed: int, cow: list[str], cattle: str = "dry") -> dict:
    """Run a herd with no collars on the open pasture and measure it. The first day is thrown away."""
    par = Params()
    for s in cow:
        par.set(s)
    pasture = Pasture()
    herd = Herd(cows, pasture, np.random.default_rng(seed), (5, 5, 595, 395), params=par, cattle=cattle)
    calf_lying = 0
    calf_apart: list[float] = []
    start_water = start_bouts = None
    weather = Weather(seed, pasture.origin_lat, pasture.origin_lon, season)
    total = (days + 1) * 86400
    act = np.zeros((days, cows, 7))           # seconds
    dist = np.zeros((days, cows))
    by_hour = np.zeros((24, 7))
    graze_night = graze_all = 0
    dawn_dusk = np.zeros(2)
    midday = np.zeros(2)
    lie_start = np.full(cows, -1)
    bouts: list[float] = []
    bout_count = 0
    visits, day_visits = 0, 0
    last_drink = np.full(cows, -10_000)
    step_len = {"lie": [], "graze": [], "walk": []}
    graze_windows = []
    win_xy5 = win_xy10 = None
    win_act5, win_act10 = np.zeros((cows, 7)), np.zeros((cows, 7))
    nn = {"graze": [], "rest": []}
    sync = []
    for k in range(total):
        t = T0 + k
        env = weather.sample(t)
        if k % 3600 == 0:
            pasture.regrow(3600)
        herd.step(1.0, env)
        a = herd.activity
        lying = (a == LIE) | (a == LIE_CHEW)
        d = k // 86400 - 1
        if d < 0:
            lie_start[:] = np.where(lying, k, -1)
            win_xy5 = win_xy10 = (herd.x.copy(), herd.y.copy())
            continue
        if start_water is None:
            start_water, start_bouts = herd.drunk_l.copy(), herd.calves.bouts.copy()
        calves = herd.calves
        if calves.m:
            calf_lying += calves.lying().sum()
            if k % 60 == 0:
                calf_apart += list(herd.calf_apart()[0][calves.dam][calves.activity != C_NURSE])
        rows = np.arange(cows)
        act[d, rows, a] += 1
        dist[d] += herd.speed
        by_hour[int(env.hour)] += np.bincount(a, minlength=7)
        grazing = a == GRAZE
        graze_all += grazing.sum()
        graze_night += grazing.sum() if env.night else 0
        if env.sunrise <= env.hour < env.sunrise + 3 or env.sunset - 3 <= env.hour < env.sunset:
            dawn_dusk += (grazing.sum(), cows)
        if 11 <= env.hour < 14:
            midday += (grazing.sum(), cows)
        # Lying bouts.
        started = lying & (lie_start < 0)
        ended = ~lying & (lie_start >= 0)
        bout_count += started.sum()
        bouts += list((k - lie_start[ended]) / 60.0)
        lie_start[started] = k
        lie_start[ended] = -1
        # Drinking visits: a new one after half an hour away.
        drinking = a == DRINK
        new = drinking & (k - last_drink > 1800)
        visits += new.sum()
        day_visits += new.sum() if 6 <= env.hour < 19 else 0
        last_drink[drinking] = k
        win_act5[rows, a] += 1
        win_act10[rows, a] += 1
        if k % 300 == 299:
            moved = np.hypot(herd.x - win_xy5[0], herd.y - win_xy5[1]) / 5.0
            graze_windows += list(moved[win_act5[:, GRAZE] >= 270])
            win_xy5, win_act5[:] = (herd.x.copy(), herd.y.copy()), 0
        if k % 600 == 599:
            moved = np.hypot(herd.x - win_xy10[0], herd.y - win_xy10[1])
            step_len["lie"] += list(moved[win_act10[:, LIE] + win_act10[:, LIE_CHEW] >= 540])
            step_len["graze"] += list(moved[win_act10[:, GRAZE] >= 540])
            step_len["walk"] += list(moved[win_act10[:, WALK] >= 360])
            win_xy10, win_act10[:] = (herd.x.copy(), herd.y.copy()), 0
        if k % 60 == 0:
            nn["graze"] += list(herd.nn[grazing])
            nn["rest"] += list(herd.nn[lying])
            sync.append(np.bincount(CLASS[a], minlength=4).max() / cows)

    hours = act.mean(axis=(0, 1)) / 3600.0
    half = days // 2
    if half:
        def rank(v):
            return np.argsort(np.argsort(v)).astype(float)
        repeat = float(np.corrcoef(rank(dist[:half].sum(0)), rank(dist[half:].sum(0)))[0, 1])
    else:
        repeat = float("nan")
    med = lambda v: float(np.median(v)) if len(v) else float("nan")  # noqa: E731
    moving = np.asarray(graze_windows)
    return {
        "season": season, "cattle": cattle,
        "water_l": float((herd.drunk_l - start_water).mean()) / days,
        "calf_bouts": float((herd.calves.bouts - start_bouts).mean()) / days if herd.calves.m else float("nan"),
        "calf_lie_h": calf_lying / max(herd.calves.m, 1) / 3600 / days if herd.calves.m else float("nan"),
        "calf_apart_m": med(calf_apart),
        "graze_h": hours[GRAZE], "nonactive_h": hours[:4].sum(), "lie_h": hours[LIE] + hours[LIE_CHEW],
        "lie_bouts": bout_count / (cows * days), "lie_bout_min": med(bouts),
        "rum_h": hours[LIE_CHEW] + hours[STAND_CHEW], "walk_h": hours[WALK], "drink_h": hours[DRINK],
        "km": float(np.median(dist.mean(axis=0))) / 1000.0,
        "graze_band_pct": 100 * float(((moving >= 2.34) & (moving <= 25)).mean()) if len(moving) else float("nan"),
        "step_lie": med(step_len["lie"]), "step_graze": med(step_len["graze"]), "step_walk": med(step_len["walk"]),
        "visits": visits / (cows * days), "visit_day_pct": 100 * day_visits / max(visits, 1),
        "dawn_dusk_over_midday": (dawn_dusk[0] / dawn_dusk[1]) / max(midday[0] / midday[1], 1e-9),
        "night_graze_share": graze_night / max(graze_all, 1),
        "nn_ratio": float(np.mean(nn["graze"]) / np.mean(nn["rest"])) if nn["graze"] and nn["rest"] else float("nan"),
        "synchrony": float(np.mean(sync)), "repeat": repeat,
        "by_hour": (by_hour / by_hour.sum(axis=1, keepdims=True)).round(3).tolist(),
    }


# id, what, key, low, high
TARGETS = [
    ("A1", "Grazing h/day", "graze_h", 8.3, 12.5), ("A2", "Lying + standing h/day", "nonactive_h", 9, 13),
    ("A3", "Lying h/day", "lie_h", 8.5, 12), ("A4", "Lying bouts/day", "lie_bouts", 7, 15),
    ("A5", "Median lying bout, min", "lie_bout_min", 35, 100), ("A6", "Rumination h/day", "rum_h", 5, 9),
    ("A7", "Walking h/day", "walk_h", 0.7, 3.3), ("A8", "Distance km/day", "km", 3.5, 7.5),
    ("A9", "Grazing windows at 2.3-25 m/min, %", "graze_band_pct", 80, 100),
    ("A10a", "10-min step lying, m", "step_lie", 0, 8), ("A10b", "10-min step grazing, m", "step_graze", 10, 45),
    ("A10c", "10-min step walking, m", "step_walk", 60, 1e9),
    ("A11", "Drinking visits/day", "visits", 1, 3.5), ("A12", "Visits 06-19 h, %", "visit_day_pct", 70, 100),
    ("A13", "Grazing, dawn+dusk over midday", "dawn_dusk_over_midday", 1.5, 1e9),
    ("A16", "Nearest neighbour, grazing / resting", "nn_ratio", 1.1, 1e9),
    ("A17", "Herd in the same activity", "synchrony", 0.55, 1),
    ("A18", "Distance rank repeats", "repeat", 0.4, 1),
]


def _cached(out: Path, fn, *args):
    """fn(*args), kept in out/cache: a rerun with the same --out and settings reuses it (2026-12-04)."""
    key = hashlib.sha256(json.dumps([fn.__name__, args], default=str).encode()).hexdigest()[:16]
    f = out / "cache" / f"{fn.__name__}-{key}.json"
    if f.exists():
        return json.loads(f.read_text())
    got = fn(*args)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(got, default=float))
    tmp.replace(f)
    return got


def _run_sims(cmds: dict, workers: int = 6):
    """Full-firmware runs {key: (run dir, command)}. A dir that already finished the same command is kept; each new
    one is marked finished as it ends, and a failure doesn't stop the others (all failures are reported at the end).
    So a rerun with the same --out carries on where a crash or a stop left off."""
    def finished(d, c):
        f = d / "finished.json"
        return f.exists() and (d / "summary.json").exists() and json.loads(f.read_text()) == c[1:]

    todo = {k: (d, c) for k, (d, c) in cmds.items() if not finished(d, c)}
    if len(todo) < len(cmds):
        print(f"kept {len(cmds) - len(todo)} finished run(s)", flush=True)
    failed = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {k: pool.submit(subprocess.run, c, capture_output=True) for k, (_, c) in todo.items()}
        for k, j in jobs.items():
            r = j.result()
            if r.returncode in (0, 2):
                d, c = todo[k]
                (d / "finished.json").write_text(json.dumps(c[1:]))
            else:
                failed.append(f"run {k} failed: {r.stderr.decode()[-2000:]}")
    if failed:
        sys.exit("\n".join(failed))


def behaviour(a) -> list[tuple]:
    runs = [("summer", a.days), ("hot", a.short_days), ("mild", a.short_days), ("wet", a.short_days)]
    with ProcessPoolExecutor(max_workers=len(runs)) as pool:
        jobs = {s: pool.submit(_cached, Path(a.out), observe, s, d, a.cows, a.seed, a.cow) for s, d in runs}
        got = {s: j.result() for s, j in jobs.items()}
    main = got["summer"]
    rows = [(i, name, main[key], lo, hi, lo <= main[key] <= hi) for i, name, key, lo, hi in TARGETS]
    hot, mild, wet = got["hot"], got["mild"], got["wet"]
    rows.insert(15, ("A14", "Night share of grazing, hot (mild: %.2f)" % mild["night_graze_share"],
                     hot["night_graze_share"], mild["night_graze_share"], 1,
                     hot["night_graze_share"] > mild["night_graze_share"]))
    rows.insert(16, ("A15", "Lying h, wet and windy (mild: %.1f)" % mild["lie_h"], wet["lie_h"], 0, mild["lie_h"],
                     wet["lie_h"] < mild["lie_h"]))
    a.raw = got
    return rows


def classes(a) -> list[tuple]:
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs = {c: pool.submit(_cached, Path(a.out), observe, "summer", a.short_days, a.cows, a.seed, a.cow, c)
                for c in ("dry", "pairs", "yearlings")}
        got = {c: j.result() for c, j in jobs.items()}
    a.raw_classes = got
    dry, pairs, young = got["dry"], got["pairs"], got["yearlings"]
    graze = pairs["graze_h"] - dry["graze_h"]
    water = pairs["water_l"] / dry["water_l"]
    km = pairs["km"] / dry["km"]
    lie = pairs["calf_lie_h"] / pairs["lie_h"]
    return [("C1", "Grazing h, with calves minus dry", graze, 0.5, 1e9, graze >= 0.5),
            ("C2", "Water, with calves over dry", water, 1.25, 1e9, water >= 1.25),
            ("C3", "Distance, with calves over dry", km, 0, 1.0, km < 1.0),
            ("C4", "Yearlings grazing h/day", young["graze_h"], 7, 12.5, 7 <= young["graze_h"] <= 12.5),
            ("C5", "Calf suckling bouts/day", pairs["calf_bouts"], 3, 9, 3 <= pairs["calf_bouts"] <= 9),
            ("C6", "Calf lying over cow lying", lie, 1.0, 1e9, lie >= 1.0),
            ("C7", "Calf median m from dam", pairs["calf_apart_m"], 2, 60, 2 <= pairs["calf_apart_m"] <= 60)]


def fence_classes(a) -> list[tuple]:
    out = Path(a.out)
    cmds = {(c, seed): [sys.executable, "-m", "opsim.run", "--cows", "30", "--days", "5", "--seed", str(seed), "--plan",
                        "static", "--cattle", c, "--keep-going", "--track-s", "0", "--out", str(out / f"{c}-s{seed}"),
                        *[x for s in a.cow for x in ("--cow", s)]]
            for c in ("dry", "pairs") for seed in (1, 2, 3)}
    _run_sims({k: (out / f"{k[0]}-s{k[1]}", c) for k, c in cmds.items()})
    s = {(c, seed): json.loads((out / f"{c}-s{seed}" / "summary.json").read_text()) for c, seed in cmds}
    inside = {c: float(np.mean([s[(c, n)]["by_kind"][c]["containment"] for n in (1, 2, 3)])) for c in ("dry", "pairs")}
    a.fence_class_detail = {f"{c}-s{n}": s[(c, n)]["by_kind"] for c, n in cmds}
    r = inside["pairs"] / inside["dry"]
    violations = sum(x["decision"]["safety_violations"] for x in s.values())
    return [("D1", f"Time inside, with calves over dry (dry {inside['dry']:.4f})", r, 0, 1.0, r < 1.0),
            ("D2", "Time inside, cows with calves", inside["pairs"], 0.8, 1, inside["pairs"] >= 0.8),
            ("B6", "Safety rule violations", float(violations), 0, 0, violations == 0)]


def fence_runs(a) -> list[tuple]:
    out = Path(a.out)
    cmds = {}
    for seed in a.fence_seeds:
        for plan, days in (("static", 7), ("shift", 7)):
            d = out / f"{plan}-s{seed}"
            cmds[(plan, seed)] = (d, [sys.executable, "-m", "opsim.run", "--cows", "40", "--days", str(days), "--seed",
                                      str(seed), "--plan", plan, "--keep-going", "--track-s", "3600", "--out", str(d),
                                      *[x for s in a.cow for x in ("--cow", s)]])
    _run_sims(cmds)
    s = {k: json.loads((d / "summary.json").read_text()) for k, (d, _) in cmds.items()}
    ratio, decline, inside, spread, settle, violations, ratio_fall, near_line = [], [], [], [], [], 0, [], []
    for seed in a.fence_seeds:
        run = s[("static", seed)]
        late = run["daily"][2:]
        ratio.append(sum(x["pulses_per_cow_day"] for x in late) / max(sum(x["audio_per_cow_day"] for x in late), 1e-9))
        first = np.mean([x["audio_per_cow_day"] for x in run["daily"][:2]])
        decline.append(np.mean([x["audio_per_cow_day"] for x in run["daily"][4:7]]) / max(first, 1e-9))
        ppw = lambda d: sum(x["pulses_per_cow_day"] for x in d) / max(sum(x["audio_per_cow_day"] for x in d), 1e-9)  # noqa: E731
        ratio_fall.append(ppw(run["daily"][4:7]) / max(ppw(run["daily"][:2]), 1e-9))
        inside.append(run["decision"]["containment"])
        last, xs = {}, []
        for line in (cmds[("static", seed)][0] / "track.csv").read_text().splitlines()[1:]:
            f = line.split(",")
            last[f[1]] = int(float(f[17]))
            xs.append(float(f[2]))
        # G1: use of the 25 m inside the virtual east edge (x = 305; the other sides are the pasture's own fence)
        # over that strip's share of the paddock (300 m wide). Real cattle by a physical fence: 1.37 (CPER).
        xs = np.array(xs)
        near_line.append(float(((xs > 280) & (xs <= 305)).mean() / (25 / 300)))
        v = np.sort(np.array(list(last.values()), dtype=float))
        spread.append(v[-len(v) // 10:].mean() / max(np.median(v), 1))
        settle += [r["hours_to_settle"] for r in s[("shift", seed)]["relearn"]]
    violations = sum(r["decision"]["safety_violations"] for r in s.values())
    known = [h for h in settle if h is not None]
    never = len(settle) - len(known)
    worst = float(np.median([h if h is not None else 999 for h in settle])) if settle else float("nan")
    a.fence_detail = {"pulse_per_warning": ratio, "warnings_late_over_early": decline, "containment": inside,
                      "top_tenth_over_median": spread, "hours_to_settle": settle, "violations": violations}
    m = lambda v: float(np.mean(v))  # noqa: E731
    return [("B1", "Pulses per warning, days 3-7", m(ratio), 0.025, 0.09, 0.025 <= m(ratio) <= 0.09),
            ("B2", "Warnings, days 5-7 over days 1-2", m(decline), 0.5, 1.3, 0.5 <= m(decline) <= 1.3),
            ("B3", "Time inside the fence", m(inside), 0.99, 1, m(inside) >= 0.99),
            ("B4", "Top tenth of cows over the median", m(spread), 1.8, 1e9, m(spread) >= 1.8),
            ("B5", f"Hours to settle after a move, median ({never} of {len(settle)} not settled)", worst, 0, 96,
             worst <= 96),
            ("B6", "Safety rule violations", float(violations), 0, 0, violations == 0),
            ("B7", "Pulses per warning, days 5-7 over days 1-2", m(ratio_fall), 0, 1.0, m(ratio_fall) < 1.0),
            ("G1", "Use of 25 m inside the virtual line over its area share", m(near_line), 0.3, 1.5,
             0.3 <= m(near_line) <= 1.5)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cows", type=int, default=60)
    ap.add_argument("--days", type=int, default=7, help="summer run for A1-A13, A16-A18")
    ap.add_argument("--short-days", type=int, default=3, help="hot, mild and wet runs for A14-A15")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--cow", action="append", default=[], metavar="NAME=VALUE")
    ap.add_argument("--fence", action="store_true", help="also B1-B6 (needs a firmware build)")
    ap.add_argument("--fence-seeds", type=int, nargs="+", default=None,
                    help="seeds of the fence runs (B, G1): fit on some, score once on the others (F8). "
                         "Default: --seed, --seed+1, --seed+2 (1 2 3 for seed 1). Before 2026-12-10 the default was always "
                         "1 2 3, so --seed 2 and --seed 3 re-ran the same fence runs")
    ap.add_argument("--skip-behaviour", action="store_true")
    ap.add_argument("--classes", action="store_true", help="cattle classes C1-C7")
    ap.add_argument("--fence-classes", action="store_true", help="D1-D2: dry cows against pairs behind the fence")
    ap.add_argument("--out", default="runs/calibrate")
    a = ap.parse_args(argv)
    if a.fence_seeds is None:
        a.fence_seeds = [a.seed, a.seed + 1, a.seed + 2]
    Path(a.out).mkdir(parents=True, exist_ok=True)
    rows = [] if a.skip_behaviour else behaviour(a)
    if a.fence:
        rows += fence_runs(a)
    if a.classes:
        rows += classes(a)
    if a.fence_classes:
        rows += fence_classes(a)

    def band(lo, hi):
        return f"≥ {lo:g}" if hi >= 1e9 else f"{lo:.3g}-{hi:.3g}"

    lines = ["| # | Measure | Result | Pass if | |", "|---|---|---|---|---|"]
    lines += [f"| {i} | {name} | {value:.3g} | {band(lo, hi)} | {'pass' if ok else '**MISS**'} |"
              for i, name, value, lo, hi, ok in rows]
    fence = f", fence seeds {' '.join(map(str, a.fence_seeds))}" if a.fence else ""
    text = "\n".join(lines) + f"\n\n{sum(r[5] for r in rows)} of {len(rows)} pass (seed {a.seed}{fence}).\n"
    (Path(a.out) / "results.md").write_text(text)
    (Path(a.out) / "results.json").write_text(json.dumps(
        {"rows": [list(r) for r in rows], "behaviour": getattr(a, "raw", None),
         "fence": getattr(a, "fence_detail", None), "classes": getattr(a, "raw_classes", None),
         "fence_classes": getattr(a, "fence_class_detail", None)}, indent=1, default=float))
    print(text)
    sys.exit(0 if all(r[5] for r in rows) else 1)


if __name__ == "__main__":
    main()
