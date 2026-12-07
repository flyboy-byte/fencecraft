#!/usr/bin/env python3
"""Turn a real GPS log of a stationary receiver into the simulator's [gps] settings.

    python tools/gps_fit.py LOG.gpx [--truth LAT,LON] [--label "beside the east fence, trees to the north"]
    python tools/gps_fit.py LOG.csv        # columns: time (ISO 8601 or epoch s), lat, lon (any order, with a header)

Why: GPS error near the fence line is the largest effect the lab has measured (about 3x the escapes at 6 m against 3 m
or better) and the sim's GPS numbers are assumptions. This replaces them with what a receiver actually did: leave a
phone or board still for 2 hours or more (a full day is better) at a fixed point next to a real fence, under the sky the
cattle would see; log 1 fix a second if the app allows (GPSLogger, Android: GPX or CSV).

Without --truth the mean position is taken as the truth, which hides any constant bias (the slow error then looks a bit
smaller than it is); with a surveyed point it is exact. Prints what it found and a [gps] block for a ranch override file.
Fits (sim/opsim/ gps model): sigma_m slow error (1 sd per axis), tau_s how long it wanders, white_m fix-to-fix noise,
bad_every_h / bad_factor geometry spells, drop_every_h dropouts.
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def _t(s: str) -> float:
    try:
        return float(s)
    except ValueError:
        return datetime.fromisoformat(s.strip().replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()


def load(path: Path) -> np.ndarray:
    """-> array of (t, lat, lon), sorted by time."""
    rows = []
    if path.suffix.lower() == ".gpx":
        for el in ET.parse(path).iter():
            if el.tag.split("}")[-1] == "trkpt":
                t = next((c.text for c in el if c.tag.split("}")[-1] == "time"), None)
                if t:
                    rows.append((_t(t), float(el.get("lat")), float(el.get("lon"))))
    else:
        with open(path, newline="") as f:
            rd = csv.DictReader(f)
            keys = {k.lower().strip(): k for k in rd.fieldnames or []}
            tk = next((keys[k] for k in keys if k in ("time", "timestamp", "utc", "datetime", "date")), None)
            la = next((keys[k] for k in keys if k in ("lat", "latitude")), None)
            lo = next((keys[k] for k in keys if k in ("lon", "lng", "long", "longitude")), None)
            if not (tk and la and lo):
                sys.exit(f"{path}: need a header with time, lat and lon columns (found {list(keys)})")
            for r in rd:
                try:
                    rows.append((_t(r[tk]), float(r[la]), float(r[lo])))
                except (ValueError, TypeError):
                    continue
    if len(rows) < 600:
        sys.exit(f"only {len(rows)} fixes: log at least a few thousand (2 hours at 1 Hz is 7200)")
    a = np.array(sorted(rows))
    return a


def fit(a: np.ndarray, truth: tuple[float, float] | None = None) -> dict:
    t, lat, lon = a[:, 0], a[:, 1], a[:, 2]
    lat0, lon0 = truth if truth else (float(np.mean(lat)), float(np.mean(lon)))
    y = (lat - lat0) * 111_320.0
    x = (lon - lon0) * 111_320.0 * math.cos(math.radians(lat0))
    dt = np.diff(t)
    step = float(np.median(dt))
    span_h = (t[-1] - t[0]) / 3600
    gap = dt > max(5 * step, 5.0)
    lost_s = float(dt[gap].sum() - gap.sum() * step)
    # resample on a regular grid (nearest earlier fix), so the autocorrelation and the moving average are in seconds
    grid = np.arange(t[0], t[-1], step)
    idx = np.clip(np.searchsorted(t, grid, side="right") - 1, 0, len(t) - 1)
    gx, gy = x[idx], y[idx]
    r = np.hypot(gx, gy)
    w = max(3, int(round(30 / step)))  # 30 s moving average = the slow part
    k = np.ones(w) / w
    sx, sy = np.convolve(gx, k, "same"), np.convolve(gy, k, "same")
    slow_sd = float(np.sqrt((np.var(sx) + np.var(sy)) / 2))
    white = float(np.sqrt((np.var(gx - sx) + np.var(gy - sy)) / 2))

    def tau(s):
        s = s - s.mean()
        v = float(np.dot(s, s))
        if v == 0:
            return float("nan")
        for lag in range(1, min(len(s) // 3, int(1800 / step))):
            if np.dot(s[:-lag], s[lag:]) / v < 1 / math.e:
                return lag * step
        return float("nan")
    taus = [v for v in (tau(sx), tau(sy)) if v == v]
    med = float(np.median(r))
    bad = r > 2.0 * max(med, 0.5)
    spells = int(np.sum(np.diff(bad.astype(int)) == 1))
    bad_factor = float(np.median(r[bad]) / max(med, 0.1)) if bad.any() else float("nan")
    return {"fixes": int(len(t)), "hours": round(span_h, 2), "interval_s": round(step, 2),
            "radial_p50_m": round(med, 2), "radial_p95_m": round(float(np.percentile(r, 95)), 2), "radial_max_m": round(float(r.max()), 2),
            "sigma_m": round(max(slow_sd, 0.05), 2), "white_m": round(max(white, 0.05), 2),
            "tau_s": round(float(np.mean(taus)), 0) if taus else None,
            "bad_every_h": round(span_h / spells, 1) if spells else None, "bad_factor": round(bad_factor, 1) if bad_factor == bad_factor else None,
            "drop_every_h": round(span_h / int(gap.sum()), 1) if gap.sum() else None, "lost_share": round(lost_s / (t[-1] - t[0]), 4),
            "used_truth": bool(truth)}


def toml(f: dict) -> str:
    out = ["[gps]  # fitted by tools/gps_fit.py from a real log; replace the ranch file's values with these"]
    for k in ("sigma_m", "tau_s", "white_m", "bad_every_h", "bad_factor", "drop_every_h"):
        if f.get(k) is not None:
            out.append(f"{k} = {f[k]}")
        else:
            out.append(f"# {k}: not seen in this log (keep the ranch file's value)")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log")
    ap.add_argument("--truth", help="surveyed LAT,LON of the point")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    truth = tuple(float(v) for v in a.truth.split(",")) if a.truth else None
    f = fit(load(Path(a.log)), truth)
    print(f"{a.label or a.log}: {f['fixes']} fixes over {f['hours']} h, one every {f['interval_s']} s; "
          f"error median {f['radial_p50_m']} m, 95% {f['radial_p95_m']} m, worst {f['radial_max_m']} m"
          + ("" if f["used_truth"] else " (against the log's own mean: constant bias hidden)"))
    print(toml(f))


if __name__ == "__main__":
    main()
