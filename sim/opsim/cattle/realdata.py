"""Real cattle against simulated cattle, measured the same way (docs/cow-audit-2026-11-27.md §3-§4).

    python -m opsim.cattle.realdata summary runs/data/cper/CARM.csv runs/data/cper/TRM.csv
    python -m opsim.cattle.realdata compare --cattle yearlings --days 7

`summary` reads USDA CPER steer collars (Colorado shortgrass, 2014-2018, public domain: GPS every 5 minutes, a grazing
flag from the activity sensor) and writes the measures to runs/data/cper/real.json. `compare` runs simulated cattle,
samples them like those collars (a fix every 5 minutes, with GPS error) and prints both side by side.

Not the same animals or place: yearling steers on big shortgrass pastures, not cows in New Mexico, and the real grazing
flag is itself an estimate. Read the comparison as "plausible against real cattle", not "right".
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

FIX_S = 300
MAX_STEP_M = 450
REAL_JSON = Path("runs/data/cper/real.json")


# ---------------------------------------------------------------- measures, shared by real and simulated tracks
def measures(tracks: dict) -> dict:
    """tracks: animal-day key -> dict of arrays t (unix s), x, y (m), graze (0/1), herd (group key), all at 5-min
    fixes. Days with fewer than 90 % of their fixes are left out."""
    days = []
    by_hour = np.zeros((24, 2))
    steps = {"graze": [], "rest": []}
    per_animal = defaultdict(list)
    for (animal, day), tr in tracks.items():
        if len(tr["t"]) < 0.9 * 86400 / FIX_S:
            continue
        step = np.hypot(np.diff(tr["x"]), np.diff(tr["y"]))
        gap = np.diff(tr["t"])
        # Steps over 450 m in 5 min (1.5 m/s held) are GPS jumps or the herd trucked to a new pasture, not grazing.
        ok = (gap > 0.5 * FIX_S) & (gap < 1.5 * FIX_S) & (step < MAX_STEP_M)
        g = tr["graze"][1:][ok].astype(bool)
        steps["graze"] += list(step[ok][g])
        steps["rest"] += list(step[ok][~g])
        km = float(step[ok].sum()) / 1000.0 * (86400 / FIX_S) / max(ok.sum(), 1)  # per full day
        graze_h = float(tr["graze"].mean()) * 24
        days.append((km, graze_h))
        per_animal[animal].append((day, km))
        hours = ((tr["t"] % 86400) / 3600 + tr["lon_h"]) % 24
        np.add.at(by_hour, (hours.astype(int), tr["graze"].astype(int)), 1)
    if not days:
        return {}
    km, graze_h = np.array(days).T
    # Same animal, first half of its days against the second half: are the far walkers always the same ones?
    first, second = [], []
    for animal, v in per_animal.items():
        if len(v) >= 6:
            v = [k for _, k in sorted(v)]
            first.append(np.mean(v[: len(v) // 2]))
            second.append(np.mean(v[len(v) // 2:]))
    rank = (lambda a: np.argsort(np.argsort(a)))  # noqa: E731
    repeat = float(np.corrcoef(rank(first), rank(second))[0, 1]) if len(first) >= 5 else float("nan")
    animal_means = np.array([np.mean([k for _, k in v]) for v in per_animal.values()])
    share = by_hour[:, 1] / np.maximum(by_hour.sum(axis=1), 1)
    q = lambda v, p: float(np.percentile(v, p)) if len(v) else float("nan")  # noqa: E731
    return {
        "animal_days": len(days), "animals": len(per_animal),
        "km_day": {"median": q(km, 50), "p10": q(km, 10), "p90": q(km, 90)},
        "graze_h": {"median": q(graze_h, 50), "p10": q(graze_h, 10), "p90": q(graze_h, 90)},
        "step_graze_m": {"median": q(steps["graze"], 50), "p90": q(steps["graze"], 90)},
        "step_rest_m": {"median": q(steps["rest"], 50), "p90": q(steps["rest"], 90)},
        "animal_spread": float(animal_means.std() / animal_means.mean()) if len(animal_means) > 2 else float("nan"),
        "repeat": repeat,
        "graze_by_hour": [round(float(s), 3) for s in share],
    }


# ---------------------------------------------------------------- the real data
def load_cper(paths) -> dict:
    tracks = defaultdict(lambda: {"t": [], "lat": [], "lon": [], "graze": []})
    for path in paths:
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                try:
                    t = datetime.strptime(r["Date_Time"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                    lat, lon, g = float(r["Latitude"]), float(r["Longitude"]), int(r["GrazingAct"])
                except (ValueError, KeyError):
                    continue
                if not (30 < lat < 50 and -115 < lon < -95):
                    continue
                # Times are local (Mountain); a day runs midnight to midnight there.
                key = (r["Steer_ID"], t.date().isoformat())
                tr = tracks[key]
                tr["t"].append(t.timestamp())
                tr["lat"].append(lat)
                tr["lon"].append(lon)
                tr["graze"].append(g)
    out = {}
    for key, tr in tracks.items():
        lat, lon = np.array(tr["lat"]), np.array(tr["lon"])
        m = 6371008.8 * math.pi / 180
        order = np.argsort(tr["t"])
        out[key] = {"t": np.array(tr["t"])[order], "x": ((lon - lon.mean()) * m * math.cos(math.radians(lat.mean())))[order],
                    "y": ((lat - lat.mean()) * m)[order], "graze": np.array(tr["graze"])[order], "lon_h": 0.0}
    return out


# ---------------------------------------------------------------- simulated cattle, sampled like the collars
def simulate(cattle: str, cows: int, days: int, seed: int, season: str, cow: list[str]) -> dict:
    from ..world import GpsModel, Pasture
    from .herd import GRAZE, Herd
    from .params import Params
    from .weather import Weather
    par = Params()
    for s in cow:
        par.set(s)
    pasture = Pasture()
    herd = Herd(cows, pasture, np.random.default_rng(seed), (5, 5, 595, 395), params=par, cattle=cattle)
    weather = Weather(seed, pasture.origin_lat, pasture.origin_lon, season)
    gps = GpsModel(cows, np.random.default_rng(seed + 100))
    t0 = 1780318800
    local = pasture.origin_lon / 15.0  # hours from UTC to solar time
    tracks = defaultdict(lambda: {"t": [], "x": [], "y": [], "graze": []})
    grazed = np.zeros(cows)
    for k in range((days + 1) * 86400):
        t = t0 + k
        if k % 3600 == 0:
            pasture.regrow(3600)
        herd.step(1.0, weather.sample(t))
        mx, my, *_ = gps.sample(herd.x, herd.y, herd.speed, herd.h, 1.0, herd.head_jitter(), herd.gps_penalty())
        grazed += herd.activity == GRAZE
        if k < 86400 or k % FIX_S:
            continue
        day = int((t / 3600 + local) // 24)
        for i in range(cows):
            tr = tracks[(i, day)]
            tr["t"].append(t)
            tr["x"].append(mx[i])
            tr["y"].append(my[i])
            tr["graze"].append(1 if grazed[i] > FIX_S / 2 else 0)  # like the collar: mostly grazing in the 5 min
        grazed[:] = 0
    return {k: {**{f: np.array(v[f]) for f in ("t", "x", "y", "graze")}, "lon_h": local} for k, v in tracks.items()}


def table(real: dict, sim: dict) -> str:
    rows = [("Distance km/day (median)", "km_day", "median"), ("  10th-90th percentile", "km_day", "p10-p90"),
            ("Grazing h/day (median)", "graze_h", "median"), ("  10th-90th percentile", "graze_h", "p10-p90"),
            ("5-min step grazing, m (median)", "step_graze_m", "median"),
            ("5-min step resting, m (median)", "step_rest_m", "median"),
            ("Spread between animals (CV of km/day)", "animal_spread", None),
            ("Same animals walk far (rank correlation)", "repeat", None)]

    def cell(d, key, sub):
        v = d.get(key)
        if v is None:
            return "-"
        if sub is None:
            return f"{v:.2f}"
        if sub == "p10-p90":
            return f"{v['p10']:.1f}-{v['p90']:.1f}"
        return f"{v[sub]:.1f}"
    lines = ["| Measure | Real steers (CPER) | Sim |", "|---|---|---|"]
    lines += [f"| {name} | {cell(real, k, s)} | {cell(sim, k, s)} |" for name, k, s in rows]
    lines.append(f"| Animal-days | {real.get('animal_days')} | {sim.get('animal_days')} |")
    rh, sh = real.get("graze_by_hour", []), sim.get("graze_by_hour", [])
    if rh and sh:
        lines += ["", "Share grazing by local hour (real / sim):", "",
                  " ".join(f"{h:02d}:{100 * a:.0f}/{100 * b:.0f}" for h, (a, b) in enumerate(zip(rh, sh)))]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("summary")
    s.add_argument("files", nargs="+")
    s.add_argument("--out", default=str(REAL_JSON))
    c = sub.add_parser("compare")
    c.add_argument("--real", default=str(REAL_JSON))
    c.add_argument("--cattle", default="yearlings")
    c.add_argument("--cows", type=int, default=40)
    c.add_argument("--days", type=int, default=7)
    c.add_argument("--seed", type=int, default=1)
    c.add_argument("--weather", default="summer")
    c.add_argument("--cow", action="append", default=[])
    c.add_argument("--out", help="write the sim measures here (json)")
    a = ap.parse_args(argv)
    if a.cmd == "summary":
        m = measures(load_cper(a.files))
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(m, indent=1))
        print(json.dumps({k: v for k, v in m.items() if k != "graze_by_hour"}, indent=1))
        return
    real = json.loads(Path(a.real).read_text())
    sim = measures(simulate(a.cattle, a.cows, a.days, a.seed, a.weather, a.cow))
    if a.out:
        Path(a.out).write_text(json.dumps(sim, indent=1))
    print(table(real, sim))


if __name__ == "__main__":
    main()
