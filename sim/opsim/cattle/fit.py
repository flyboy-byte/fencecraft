"""Fit the cows to real cattle (sim/docs/cow-model.md §4E): run several settings at once and score each against the real
measures.

    python -m opsim.cattle.fit --real runs/data/cper/real_trm.json \
        --try "" --try "step_mps=0.4" --try "step_mps=0.4 station_sd=0.3"

Each --try is a space-separated list of cow settings. Runs go in parallel, one per core. Fitting uses short runs
at 1 s steps; check the winner with `realdata compare` over the full week.
"""
from __future__ import annotations

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .realdata import measures, simulate

MDT_MINUS_SOLAR_H = 1  # CPER clocks run about an hour ahead of solar time


def hour_corr(real: dict, sim: dict) -> float:
    r = np.array(real["graze_by_hour"])
    s = np.roll(np.array(sim["graze_by_hour"]), MDT_MINUS_SOLAR_H)
    return float(np.corrcoef(r, s)[0, 1])


def score(real: dict, sim: dict) -> dict:
    """The §4E rows: value, pass. E7 needs 6+ days per animal; short fitting runs leave it out."""
    rk, sk = real["km_day"], sim["km_day"]
    rows = {
        "E1 km/day": (sk["median"], abs(sk["median"] / rk["median"] - 1) <= 0.15),
        "E2 p10": (sk["p10"], abs(sk["p10"] / rk["p10"] - 1) <= 0.25),
        "E2 p90": (sk["p90"], abs(sk["p90"] / rk["p90"] - 1) <= 0.25),
        "E3 graze h": (sim["graze_h"]["median"], abs(sim["graze_h"]["median"] - real["graze_h"]["median"]) <= 1.0),
        "E4 step graze": (sim["step_graze_m"]["median"],
                          abs(sim["step_graze_m"]["median"] / real["step_graze_m"]["median"] - 1) <= 0.25),
        "E5 step rest": (sim["step_rest_m"]["median"], 1 <= sim["step_rest_m"]["median"] <= 4),
        "E6 spread": (sim["animal_spread"], 0.12 <= sim["animal_spread"] <= 0.30),
        "E8 hours": (hour_corr(real, sim), hour_corr(real, sim) >= 0.8),
    }
    if not math.isnan(sim.get("repeat", float("nan"))):
        rows["E7 repeat"] = (sim["repeat"], sim["repeat"] >= 0.4)
    return rows


def loss(real: dict, sim: dict) -> float:
    """One number to rank tries by: misses in units of their band."""
    rk, sk = real["km_day"], sim["km_day"]
    return float(abs(math.log(sk["median"] / rk["median"])) / 0.15 + abs(math.log(sk["p90"] / rk["p90"])) / 0.25
                 + abs(math.log(sk["p10"] / rk["p10"])) / 0.25
                 + abs(sim["graze_h"]["median"] - real["graze_h"]["median"]) / 1.0
                 + abs(math.log(sim["step_graze_m"]["median"] / real["step_graze_m"]["median"])) / 0.25
                 + max(0.0, 0.12 - sim["animal_spread"], sim["animal_spread"] - 0.30) / 0.05
                 + max(0.0, 0.8 - hour_corr(real, sim)) / 0.1)


def _one(args):
    settings, cattle, cows, days, seed, dt, size = args
    tracks = simulate(cattle, cows, days, seed, "plains", settings, dt, size)
    return " ".join(settings), {(f"{seed}-{k[0]}", k[1]): v for k, v in tracks.items()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--real", default="runs/data/cper/real_trm.json")
    ap.add_argument("--try", dest="tries", action="append", default=[])
    ap.add_argument("--cattle", default="yearlings")
    ap.add_argument("--cows", type=int, default=40)
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--dt", type=int, default=1,
                    help="the model is fitted and run at 1 s; larger steps change what the cows do (F6)")
    ap.add_argument("--seeds", type=int, default=3, help="seeds per try, pooled")
    ap.add_argument("--size", default="1160,1160", help="pasture W,H, m (CPER pastures are about 135 ha)")
    ap.add_argument("--out", help="append results here (jsonl)")
    a = ap.parse_args(argv)
    real = json.loads(Path(a.real).read_text())
    size = tuple(float(v) for v in a.size.split(","))
    tries = a.tries or [""]
    jobs = [(t.split(), a.cattle, a.cows, a.days, a.seed + k, a.dt, size) for t in tries for k in range(a.seeds)]
    with ProcessPoolExecutor(max_workers=min(len(jobs), 12)) as ex:
        pooled = {}
        for key, tracks in ex.map(_one, jobs):  # seeds of one try are pooled, like many real herd-weeks
            pooled.setdefault(key, {}).update(tracks)
    results = [(t.split(), measures(pooled[" ".join(t.split())])) for t in tries]
    print("   real  " + " ".join(f"{100 * v:.0f}" for v in real["graze_by_hour"]))
    for settings, sim in sorted(results, key=lambda r: loss(real, r[1])):
        rows = score(real, sim)
        passed = sum(ok for _, ok in rows.values())
        print(f"loss {loss(real, sim):6.2f}  pass {passed}/{len(rows)}  {' '.join(settings) or '(defaults)'}")
        print("   " + "  ".join(f"{k.split()[0]}{'' if ok else '!'}={v:.2f}" for k, (v, ok) in rows.items()))
        print(f"   km grazing {sim['km_graze']:.2f} (real {real['km_graze']:.2f}), not grazing {sim['km_rest']:.2f}"
              f" (real {real['km_rest']:.2f})")
        sh = np.roll(np.array(sim["graze_by_hour"]), MDT_MINUS_SOLAR_H)
        print("   hours " + " ".join(f"{100 * v:.0f}" for v in sh))
        if a.out:
            with open(a.out, "a") as f:
                f.write(json.dumps({"settings": settings, "seed": a.seed, "seeds": a.seeds, "days": a.days, "dt": a.dt, "size": a.size,
                                    "loss": loss(real, sim), "sim": sim}) + "\n")


if __name__ == "__main__":
    main()
