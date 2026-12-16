"""Every herd move in a pull of the ranches, as data for tuning the guide: one row per move, one per fence step.

    tools/vps-pull.sh                                   # live demo + every sandbox -> runs/vps/<stamp>/
    python tools/ranch_moves.py runs/vps/<stamp>        # -> moves.csv, steps.csv, moves.jsonl there, and a summary

moves.csv   how long each move took, how many cows got there, and what it cost in warnings, pulses and escapes
steps.csv   each fence sent during a move: ground taken away, and the warnings and pulses while it was the newest
moves.jsonl the engine's whole plan (way, rings, waters, back line) with those numbers, to rebuild a case in the simulator

From collar reports, so a position is what the collar believed, every report interval, not where the cow truly was. The
cows are simulated: use this to find cases and compare guide versions on the same model, not as evidence about cattle.
Warnings per cow-hour are compared with the 24 h before the move on the same ranch.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Polygon

csv.field_size_limit(1 << 30)
HOUR = 3600


def epoch(text):
    return datetime.fromisoformat(text + ":00" if text[-3] in "+-" else text).timestamp()


def table(path, *numbers):
    """The time column, the collar ids and the named number columns (nan if blank) of a pulled CSV, as arrays."""
    rows = list(csv.DictReader(open(path)))
    out = {"t": np.array([epoch(r["time"]) for r in rows]), "collar": np.array([int(r["collar_id"]) for r in rows])}
    for n in numbers:
        out[n] = np.array([float(r[n]) if r[n] else np.nan for r in rows])
    if rows and "name" in rows[0]:
        out["name"] = np.array([r["name"] for r in rows])
    return out


def poly(rings):
    return Polygon(rings[0], rings[1:])


def hectares(shape):
    if shape.is_empty:
        return 0.0
    k = 111320.0
    return shape.area * k * k * math.cos(math.radians(shape.centroid.y)) / 1e4


def cost(rep, ev, cows, a, b):
    """Warnings, pulses and escapes in [a, b) and the warning rate."""
    r, e = (rep["t"] >= a) & (rep["t"] < b), (ev["t"] >= a) & (ev["t"] < b)
    warned, who = rep["warnings"][r], rep["collar"][r]
    warn = int(warned.sum())
    hours = max((b - a) / HOUR, 1e-9)
    top = max((warned[who == c].sum() for c in np.unique(who)), default=0)
    return {"warnings": warn, "warn_per_cow_h": round(warn / cows / hours, 2),
            "top_cow_share": round(float(top) / warn, 2) if warn else 0.0,
            "pulses": int((ev["name"][e] == "PULSE").sum()), "escapes": int((ev["name"][e] == "ESCAPE").sum())}


def ranch(folder: Path, label: str):
    meta = {r["key"]: json.loads(r["value"]) for r in csv.DictReader(open(folder / "meta.csv"))}
    plans = list(meta.get("herd_move_log") or [])
    now = meta.get("herd_move")
    if now and now.get("state") == "running":
        plans.append(now)
    if not plans:
        return [], []
    rep = table(folder / "report.csv", "lat", "lon", "warnings")
    ev = table(folder / "event.csv")
    fences = [dict(r, rings=json.loads(r["rings"]), at=int(float(r["created_ranch"])))
              for r in csv.DictReader(open(folder / "fence.csv"))]
    end_of_data, cows = float(rep["t"].max()), len(np.unique(rep["collar"]))
    moves, steps = [], []
    for k, p in enumerate(plans):
        a = p["started"]
        b = p["ended"] if p.get("ended") else end_of_data
        begun = p.get("begin") or a
        dest = poly(p["destination"])
        r = (rep["t"] >= a) & (rep["t"] <= b) & ~np.isnan(rep["lat"])
        t, who = rep["t"][r], rep["collar"][r]
        inside = shapely.contains_xy(dest, rep["lon"][r], rep["lat"][r])
        first = sorted(t[(who == c) & inside & (t >= begun)].min() for c in np.unique(who[inside & (t >= begun)]))
        last = sum(bool(inside[who == c][-1]) for c in np.unique(who))  # reports are in time order
        reach = lambda q: round((first[math.ceil(q * cows) - 1] - begun) / HOUR, 2) if len(first) >= math.ceil(q * cows) else None  # noqa: E731
        way = p.get("way") or []
        length = sum(math.dist(x, y) for x, y in zip(way, way[1:]))
        before = cost(rep, ev, cows, a - 24 * HOUR, a)
        c = cost(rep, ev, cows, a, b)
        row = {"ranch": label, "move": k + 1, "to": p.get("name"), "v": p.get("v"), "mode": p.get("mode"),
               "state": p.get("state"), "stage": p.get("stage"), "started": int(a), "hours": round((b - a) / HOUR, 1),
               "cows": cows, "ended_inside": last, "h_to_half": reach(.5), "h_to_90pct": reach(.9),
               "steps": p.get("steps"), "way_m": round(length), "bends": max(0, len(way) - 2),
               "opened_ha": round(hectares(poly(p["opened_rings"])), 1) if p.get("opened_rings") else None,
               "dest_ha": round(hectares(dest), 1), **c, "before_warn_per_cow_h": before["warn_per_cow_h"],
               "cut_short": bool((b - a) < HOUR or b < begun), "reason": p.get("reason")}
        moves.append((row, p))
        sent = [f for f in fences if a <= f["at"] <= b]
        for i, f in enumerate(sent):
            stop = sent[i + 1]["at"] if i + 1 < len(sent) else b
            if stop <= f["at"]:
                continue
            area = poly(f["rings"])
            prev = poly(sent[i - 1]["rings"]) if i else None
            steps.append({"ranch": label, "move": k + 1, "step": i, "fence": f["version"], "name": f["name"],
                          "at": f["at"], "hour_of_day_utc": round(f["at"] % 86400 / HOUR, 1),
                          "hours": round((stop - f["at"]) / HOUR, 2), "area_ha": round(hectares(area), 2),
                          "taken_ha": round(hectares(prev.difference(area)), 2) if prev else None,
                          **cost(rep, ev, cows, f["at"], stop)})
    return moves, steps


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pull", type=Path)
    a = ap.parse_args()
    moves, steps = [], []
    for folder, label in [(a.pull, "live")] + [(d, d.name) for d in sorted((a.pull / "ranches").glob("*"))]:
        m, s = ranch(folder, label)
        moves += m
        steps += s
    if not moves:
        sys.exit("no herd moves in this pull")
    for name, rows in (("moves.csv", [r for r, _ in moves]), ("steps.csv", steps)):
        with open(a.pull / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else [])
            w.writeheader()
            w.writerows(rows)
    with open(a.pull / "moves.jsonl", "w") as f:
        for r, p in moves:
            f.write(json.dumps({**r, "plan": p}, default=lambda o: o.item() if isinstance(o, np.generic) else str(o)) + "\n")
    cols = ["ranch", "move", "to", "v", "state", "stage", "hours", "cows", "ended_inside", "h_to_half", "h_to_90pct", "steps", "way_m",
            "bends", "warn_per_cow_h", "before_warn_per_cow_h", "pulses", "escapes", "cut_short"]
    print(" | ".join(cols))
    for r, _ in moves:
        print(" | ".join(str(r[c])[-18:] for c in cols))
    print("\nWhy each move ended:")
    for (state, why), n in Counter((r["state"], r["reason"]) for r, _ in moves).most_common():
        print(f"  {n} x {state}: {why}")


if __name__ == "__main__":
    main()
