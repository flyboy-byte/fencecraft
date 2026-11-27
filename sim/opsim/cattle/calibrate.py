"""Check the herd against the behaviour targets in docs/cow-model.md §4A (no virtual fence, no firmware).

    python -m opsim.cattle.calibrate [--cows 60] [--days 7] [--seed 1] [--json out.json]

Prints one line per target: measured value, the pass range, PASS / MISS / n/a. A target the model has no way to produce
(it has no lying/standing split, no rumination, no weather) is n/a, not a pass. Change targets only with a dated line in
docs/cow-model.md §10.
"""
from __future__ import annotations

import argparse
import json
import math
import time

import numpy as np

from opsim.world import GRAZE, REST, WALK, Herd, Pasture, local_hour

T0 = 1780318800  # same start as tests/test_world.py (early June, ~13:00 UTC)


def run(n: int, days: int, seed: int, temp_offset: float = 0.0) -> dict:
    pasture = Pasture()
    herd = Herd(n, pasture, np.random.default_rng(seed), (5, 5, pasture.width - 5, pasture.height - 5))
    idx = np.arange(n)
    steps = days * 86400
    tot = np.zeros((n, 3))                        # seconds per state
    by_hour = np.zeros((24, 3))
    dist_day = np.zeros((n, days))
    win_path, win_graze = np.zeros(n), np.ones(n, dtype=bool)
    graze_windows = graze_ok = 0
    cnt600 = np.zeros((n, 3))
    last_xy = np.stack([herd.x, herd.y], 1)
    step_by_state = [[], [], []]
    prev_drink = np.zeros(n)
    visits = np.zeros(n)
    visit_hours = []
    nn = [[], []]                                 # nearest neighbour: grazing cows, resting cows
    same = []
    night_graze = night_all = 0.0
    for t in range(steps):
        hour = local_hour(T0 + t, pasture.origin_lon)
        if t % 3600 == 0:
            pasture.regrow(3600)
        herd.step(1.0, hour, 24 + temp_offset + 10 * math.cos(2 * math.pi * (hour - 15) / 24))
        st = herd.state
        tot[idx, st] += 1
        by_hour[int(hour)] += np.bincount(st, minlength=3)
        dist_day[:, t // 86400] += herd.speed
        win_path += herd.speed
        win_graze &= st == GRAZE
        cnt600[idx, st] += 1
        started = (herd.drinking > 0) & (prev_drink == 0)
        if started.any():
            visits += started
            visit_hours += [hour] * int(started.sum())
        prev_drink = herd.drinking.copy()
        if hour >= 21 or hour < 5:
            night_all += n
            night_graze += (st == GRAZE).sum()
        if (t + 1) % 300 == 0:
            ok = win_graze
            m_per_min = win_path[ok] / 5.0
            graze_windows += int(ok.sum())
            graze_ok += int(((m_per_min >= 2.3) & (m_per_min <= 25)).sum())
            win_path[:], win_graze[:] = 0.0, True
        if (t + 1) % 600 == 0:
            xy = np.stack([herd.x, herd.y], 1)
            disp = np.hypot(*(xy - last_xy).T)
            last_xy = xy
            major = cnt600.argmax(1)
            share = cnt600.max(1) / 600.0
            for s in range(3):
                sel = (major == s) & (share > 0.9)
                step_by_state[s] += disp[sel].tolist()
            cnt600[:] = 0
            d = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
            np.fill_diagonal(d, np.inf)
            near = d.min(1)
            nn[0] += near[st == GRAZE].tolist()
            nn[1] += near[st == REST].tolist()
            same.append(np.mean(np.bincount(st, minlength=3)[st]) / n)
    return dict(n=n, days=days, tot=tot, by_hour=by_hour, dist_day=dist_day, graze_windows=graze_windows,
                graze_ok=graze_ok, step_by_state=step_by_state, visits=visits, visit_hours=visit_hours, nn=nn,
                same=same, night_share=night_graze / max(night_all, 1))


def rank_corr(a: np.ndarray, b: np.ndarray) -> float:
    ra, rb = a.argsort().argsort(), b.argsort().argsort()
    return float(np.corrcoef(ra, rb)[0, 1])


def evaluate(r: dict) -> list[tuple[str, str, float | None, str, str]]:
    n, days = r["n"], r["days"]
    h = r["tot"] / 3600.0 / days
    per_cow_day = r["dist_day"] / 1000.0
    share = r["by_hour"][:, GRAZE] / r["by_hour"].sum(1)
    dd = share[[5, 6, 7, 17, 18, 19]].mean() / share[[11, 12, 13]].mean()
    med = [float(np.median(x)) if x else float("nan") for x in r["step_by_state"]]
    vh = np.array(r["visit_hours"]) if r["visit_hours"] else np.array([])
    day_vis = float(np.median(r["visits"] / days))
    daytime = float(((vh >= 6) & (vh < 19)).mean() * 100) if vh.size else float("nan")
    half = max(days // 2, 1)
    rho = rank_corr(r["dist_day"][:, :half].sum(1), r["dist_day"][:, half:].sum(1)) if days >= 2 else float("nan")
    nn_g, nn_r = np.mean(r["nn"][0]), np.mean(r["nn"][1])
    rows = [
        ("A1", "grazing h/day", float(h[:, GRAZE].mean()), "8.3-12.5", "range"),
        ("A2", "lying+standing h/day", float(h[:, REST].mean()), "9-13", "range"),
        ("A3", "lying h/day", None, "8.5-12", "no lying state"),
        ("A4", "lying bouts/day", None, "7-15", "no lying state"),
        ("A5", "median lying bout, min", None, "35-100", "no lying state"),
        ("A6", "rumination h/day", None, "5-9", "no rumination"),
        ("A7", "walking h/day", float(h[:, WALK].mean()), "0.7-3.3", "range"),
        ("A8", "distance km/day (median cow)", float(np.median(per_cow_day.mean(1))), "3.5-7.5", "range"),
        ("A9", "grazing windows at 2.3-25 m/min, %", 100 * r["graze_ok"] / max(r["graze_windows"], 1), "80-100", "range"),
        ("A10a", "median 10-min step, resting, m", med[REST], "<8", "lt"),
        ("A10b", "median 10-min step, grazing, m", med[GRAZE], "10-45", "range"),
        ("A10c", "median 10-min step, walking, m", med[WALK], ">60", "gt"),
        ("A11", "drinking visits/cow/day", day_vis, "1-3.5", "range"),
        ("A12", "visits 06-19 h, %", daytime, "70-100", "range"),
        ("A13", "grazing dawn+dusk / midday", float(dd), ">=1.5", "ge"),
        ("A14", "night grazing share, hot vs mild", None, "higher", "temperature only drives shade"),
        ("A15", "lying, wet windy vs dry", None, "lower", "no weather"),
        ("A16", "nearest neighbour, grazing / resting", float(nn_g / nn_r), ">1.1", "gt"),
        ("A17", "mean share of herd in same activity", float(np.mean(r["same"])), ">=0.55", "ge"),
        ("A18", "rank corr of distance, first vs second half", rho, ">=0.4", "ge"),
    ]
    bounds = {"A1": (8.3, 12.5), "A2": (9, 13), "A7": (0.7, 3.3), "A8": (3.5, 7.5), "A9": (80, 100),
              "A10b": (10, 45), "A11": (1, 3.5), "A12": (70, 100)}
    out = []
    for key, name, val, rule, kind in rows:
        if val is None:
            out.append((key, name, None, rule, f"n/a ({kind})"))
            continue
        if key in bounds:
            lo, hi = bounds[key]
            ok = lo <= val <= hi
        elif key == "A10a":
            ok = val < 8
        elif key == "A10c":
            ok = val > 60
        elif key == "A13":
            ok = val >= 1.5
        elif key == "A16":
            ok = val > 1.1
        elif key == "A17":
            ok = val >= 0.55
        else:
            ok = val >= 0.4
        out.append((key, name, val, rule, "PASS" if ok and not math.isnan(val) else "MISS"))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cows", type=int, default=60)
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    t = time.monotonic()
    rows = evaluate(run(a.cows, a.days, a.seed))
    for key, name, val, rule, verdict in rows:
        v = "   -  " if val is None else f"{val:6.2f}"
        print(f"{key:5} {name:46} {v}  want {rule:9} {verdict}")
    c = {k: sum(1 for r in rows if r[4].startswith(k)) for k in ("PASS", "MISS", "n/a")}
    print(f"\n{c['PASS']} pass, {c['MISS']} miss, {c['n/a']} not modelled  ({time.monotonic() - t:.0f} s, "
          f"{a.cows} cows, {a.days} days, seed {a.seed})")
    if a.json:
        json.dump([dict(id=r[0], measure=r[1], value=r[2], want=r[3], verdict=r[4]) for r in rows], open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
