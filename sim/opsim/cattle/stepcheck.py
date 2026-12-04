"""F6: do the cows do the same at a 1 s and a 5 s step? Runs the same herds at both and compares daily totals.

    python -m opsim.cattle.stepcheck --seeds 1 2 3 --days 3

Done when the pooled rows (all seeds together) are within 5 % (PLAN §4b F6). One seed alone is noisy: the two runs
are the same cows but their random draws differ, and seeds differ by several percent at the same step, so the
"noise" line gives that spread at the first step for comparison. About 4 minutes a seed at 1 s for 3 days.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor

from .realdata import measures, simulate

ROWS = (("km a day", lambda m: m["km_day"]["median"]), ("grazing h a day", lambda m: m["graze_h"]["median"]),
        ("km a day, top tenth", lambda m: m["km_day"]["p90"]))


def _one(args):
    seed, days, dt, cows = args
    return seed, dt, measures(simulate("dry", cows, days, seed, "plains", [], dt))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--days", type=int, default=3)
    ap.add_argument("--cows", type=int, default=20)
    ap.add_argument("--steps", type=int, nargs=2, default=[1, 5])
    a = ap.parse_args(argv)
    jobs = [(s, a.days, dt, a.cows) for s in a.seeds for dt in a.steps]
    with ProcessPoolExecutor(len(jobs)) as pool:
        got = {(s, dt): m for s, dt, m in pool.map(_one, jobs)}
    worst = 0.0
    print(f"{'measure':22} {'pooled':>24} {'seed spread at ' + str(a.steps[0]) + ' s':>18}")
    for name, get in ROWS:
        x = [get(got[(s, a.steps[0])]) for s in a.seeds]
        y = [get(got[(s, a.steps[1])]) for s in a.seeds]
        mx, my = sum(x) / len(x), sum(y) / len(y)
        diff = abs(my / mx - 1) * 100
        worst = max(worst, diff)
        spread = (max(x) - min(x)) / mx * 100
        print(f"{name:22} {mx:7.2f} vs {my:7.2f} {diff:5.1f}% {spread:16.1f}%")
    print(f"worst pooled difference {worst:.1f}% ({'within' if worst <= 5 else 'OUTSIDE'} 5 %)")
    return 0 if worst <= 5 else 1


if __name__ == "__main__":
    raise SystemExit(main())
