"""Compare matching whole rotations from planner_move_trial.py JSON lines on stdin."""
import json
import sys
from statistics import median

LANE = "West to east with water lane"
STRIPS = "West to east"


def report(records, cows):
    runs = {(r["layout"], r["seed"]): r for r in records if r["cows"] == cows}
    if len(runs) != sum(r["cows"] == cows for r in records):
        raise ValueError("duplicate layout and seed")
    seeds = sorted({seed for _, seed in runs})
    if set(runs) != {(layout, seed) for layout in (LANE, STRIPS) for seed in seeds}:
        raise ValueError("missing control or lane run")
    if any(r["planned_steps"] != 3 or r["before_s"] != 1800 for r in runs.values()) or len({r["after_s"] for r in runs.values()}) != 1:
        raise ValueError("expected three legs of one length after 30 minutes on the source")
    paired = [seed for seed in seeds if all(runs[layout, seed]["outcome"] == "complete" for layout in (LANE, STRIPS))]
    print(f"{cows} cows, seeds {seeds}, completed both {paired}")
    for layout in (LANE, STRIPS):
        group = [runs[layout, seed] for seed in seeds]
        print(layout, "stops (seed, step)", [(r["seed"], r["stopped_step"]) for r in group if r["stopped_step"]])
        for run in group:
            for leg in run["legs"]:
                if leg["outcome"] == "refused":
                    print("refused", run["seed"], leg["step"], leg["reason"])
        summarize("all", group, cows)
        if paired:
            summarize("matched", [runs[layout, seed] for seed in paired], cows)


def summarize(label, group, cows):
    legs = [leg for run in group for leg in run["legs"]]
    print(label, "warnings/pulses", sum(leg.get("audio", 0) for leg in legs),
          sum(leg.get("pulses", 0) for leg in legs))
    for step in (1, 2, 3):
        attempted = [leg for leg in legs if leg["step"] == step]
        samples = [leg["post_completion"] for leg in attempted if "engine_complete" in leg.get("checkpoints", {})]
        print(step, "planned", len(group), "reached", len(attempted), "finished", len(samples))
        if not samples:
            continue
        total = cows * sum(s["samples"] for s in samples)
        first = [t for s in samples for t in s["first_s"] if t is not None]
        sustained = [t for s in samples for t in s["tenth_consecutive_s"] if t is not None]

        def percent(key):
            return round(100 * sum(s[key] for s in samples) / total, 1)

        print("cow-legs", cows * len(samples), "first", len(first),
              "median min among observed", median(first) / 60 if first else "none",
              "sustained", len(sustained), "shared %", percent("shared_cow_samples"),
              "feeding %", percent("grazing_cow_samples"),
              "median follow-up min", median(s["samples"] - 1 for s in samples))
        for day in range(max(len(s.get("days", [])) for s in samples)):  # each day: cow samples, on shared, fed there, fed on new
            got = [s["days"][day] for s in samples if len(s["days"]) > day]
            n, shared, _, fed = (sum(d[i] for d in got) for i in range(4))
            print("  day", day + 1, "shared %", round(100 * shared / n, 1), "feeding on new %", round(100 * fed / n, 1))


if __name__ == "__main__":
    records = [json.loads(line) for line in sys.stdin if line.strip()]
    for cows in sorted({r["cows"] for r in records}):
        report(records, cows)
