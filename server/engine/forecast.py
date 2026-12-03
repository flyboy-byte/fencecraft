"""Where each cow is likely to be a report from now: the simulator's cow model run forward from what collars report
(owner, 2026-12-02: the push fence shrinks "based on projected and cow behavior engine and their history").

It sees only what a real ranch would: last fixes, headings from past fixes, minutes since each was near water, the
fence and the water marks. Never the simulator's truth. What it can't know it guesses (grass is taken as even, weather
as the summer generator, shade as none), so it is one voice beside the trend, not the answer. Returns {} if the
simulator package isn't installed.
"""
from __future__ import annotations

import math

SAMPLES = 2
MAX_S = 600  # never look further ahead than this: the model's guesses pile up
PAD_M = 50.0


def forecast(cows: list[dict], area_xy: list[tuple], water_xy: list[tuple], seconds: int, now: int,
             lat: float, lon: float) -> dict:
    """cows: {"id", "x", "y", "vx", "vy", "dry_min"} in the plan's metre frame, like area_xy (the opened fence's outline)
    and water_xy. {id: [(x, y), ...]}, one end position per sample."""
    try:
        import numpy as np
        from opsim.cattle import Herd, Weather
        from opsim.world import Pasture
    except ImportError:
        return {}
    if not cows:
        return {}
    x0, y0 = min(p[0] for p in area_xy) - PAD_M, min(p[1] for p in area_xy) - PAD_M
    w, h = max(p[0] for p in area_xy) + PAD_M - x0, max(p[1] for p in area_xy) + PAD_M - y0
    troughs = [(x - x0, y - y0) for x, y in water_xy] or [(w / 2, h / 2)]
    env = Weather(1, lat, lon, "summer").sample(now)
    out: dict = {c["id"]: [] for c in cows}
    for k in range(SAMPLES):
        pasture = Pasture(width=w, height=h, water=troughs[0], more_water=tuple(troughs[1:]), shade=((w / 2, h / 2),))
        rng = np.random.default_rng((now, k))
        herd = Herd(len(cows), pasture, rng, (0.0, 0.0, w, h))
        herd.x = np.array([c["x"] - x0 for c in cows])
        herd.y = np.array([c["y"] - y0 for c in cows])
        herd.h = np.array([math.atan2(c["vy"], c["vx"]) if c["vx"] or c["vy"] else rng.uniform(-math.pi, math.pi)
                           for c in cows])
        herd.water_owed = np.array([herd.par.thirst_trip_l * min(1.5, c["dry_min"] / 360.0) for c in cows])
        for _ in range(min(seconds, MAX_S)):
            herd.step(1.0, env)
        for i, c in enumerate(cows):
            out[c["id"]].append((float(herd.x[i]) + x0, float(herd.y[i]) + y0))
    return out
