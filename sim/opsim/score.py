"""Record reproducible collar-free cow scores, without fitting or changing any target bands."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import tempfile
from types import SimpleNamespace

import numpy as np

from .simulation import Scenario, Simulation


def provenance():
    source = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    for path in sorted(source.rglob("*.py")):
        digest.update(str(path.relative_to(source)).encode())
        digest.update(path.read_bytes())
    root = source.parents[1]
    commit, dirty = None, None
    if (root / ".git").exists():
        commit = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
        ).strip()
        dirty = bool(
            subprocess.check_output(
                ["git", "-C", str(root), "status", "--porcelain"], text=True
            ).strip()
        )
    return {
        "commit": commit,
        "dirty": dirty,
        "source_sha256": digest.hexdigest(),
        "python": platform.python_version(),
        "numpy": np.__version__,
    }


def clean(value):
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, np.generic):
        return clean(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def smoke(seed):
    """Engineering checks only; this profile never reports A/C/E realism scores."""
    sim = Simulation(Scenario(cows=6, cattle="pairs", seed=seed))
    sim.step(301)
    with tempfile.TemporaryDirectory() as out:
        sim.save(Path(out) / "world.npz")
        other = Simulation.load(Path(out) / "world.npz")
    sim.step(61)
    other.step(61)
    same = all(
        np.array_equal(v, other.herd.save()[k]) for k, v in sim.herd.save().items()
    )
    p = sim.pasture
    animals = sim.observe()["cows"] + sim.observe()["calves"]
    bounded = all(
        p.x_min <= a["x"] <= p.x_max and p.y_min <= a["y"] <= p.y_max for a in animals
    )
    return [
        (
            "SMOKE enclosure",
            "All adults and calves in physical enclosure",
            int(bounded),
            1,
            1,
            bounded,
        ),
        ("SMOKE continuation", "Exact checkpoint continuation", int(same), 1, 1, same),
    ]


def evaluate(a, seed, real):
    from .cattle import calibrate

    rows = []
    options = SimpleNamespace(
        cows=a.cows, days=a.days, short_days=a.short_days, seed=seed, cow=a.cow
    )
    raw = {}
    if "A" in a.sets:
        rows += calibrate.behaviour(options)
        raw["A"] = options.raw
    if "C" in a.sets:
        rows += calibrate.classes(options)
        raw["C"] = options.raw_classes
    if "E" in a.sets:
        from .cattle.realdata import simulate, measures
        from .cattle.fit import score

        result = measures(
            simulate(
                "yearlings",
                a.cows,
                a.days,
                seed,
                "plains",
                a.cow,
                dt=1,
                size=(1160, 1160),
            )
        )
        raw["E"] = result
        for label, (value, passed) in score(real, result).items():
            rows.append(
                (
                    label,
                    "CPER comparison; fixed bands in cow-model §4E",
                    value,
                    None,
                    None,
                    passed,
                )
            )
        if not any(row[0].startswith("E7") for row in rows):
            rows.append(
                (
                    "E7 repeat",
                    "Insufficient days for distance rank repeatability",
                    None,
                    None,
                    None,
                    False,
                )
            )
    return rows, raw


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--smoke",
        action="store_true",
        help="fast engineering checks, not animal realism validation",
    )
    p.add_argument("--sets", nargs="+", choices=["A", "C", "E"], default=["A", "C"])
    p.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    p.add_argument("--cows", type=int, default=60)
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--short-days", type=int, default=3)
    p.add_argument("--cow", action="append", default=[])
    p.add_argument(
        "--real",
        type=Path,
        help="explicit CPER reference JSON; use fitting data for routine regression checks",
    )
    p.add_argument("--out", type=Path)
    p.add_argument(
        "--compare",
        type=Path,
        help="previous score.json with identical evaluation configuration",
    )
    a = p.parse_args(argv)
    if (
        a.days < 1
        or a.short_days < 1
        or not 2 <= a.cows <= 500
        or not a.seeds
        or len(set(a.seeds)) != len(a.seeds)
    ):
        p.error("use positive days, 2–500 cows and distinct seeds")
    if any(not 0 <= s < 2**32 for s in a.seeds):
        p.error("invalid seed")
    if not a.smoke and "E" in a.sets and a.real is None:
        p.error("E requires an explicit --real reference JSON")
    if not a.smoke and "A" in a.sets and a.days < 2:
        p.error("A repeatability requires at least two scored days")
    real = json.loads(a.real.read_text()) if a.real and not a.smoke else None
    source = provenance()
    config = {
        "profile": "smoke" if a.smoke else "full",
        "sets": [] if a.smoke else sorted(set(a.sets)),
        "seeds": a.seeds,
        "cows": 6 if a.smoke else a.cows,
        "days": None if a.smoke else a.days,
        "short_days": None if a.smoke else a.short_days,
        "cow": [] if a.smoke else a.cow,
        "real_sha256": hashlib.sha256(a.real.read_bytes()).hexdigest()
        if real
        else None,
    }
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = (
        a.out or Path("runs/score") / f"{(source['commit'] or 'installed')[:8]}-{stamp}"
    )
    if (out / "score.json").exists():
        p.error("score already exists: choose another output directory")
    previous = json.loads(a.compare.read_text()) if a.compare else None
    if previous and previous["configuration"] != config:
        p.error("previous evaluation has a different configuration")
    out.mkdir(parents=True, exist_ok=True)
    result = {
        "format": 1,
        "created_at": stamp,
        "provenance": source,
        "configuration": config,
        "reference": str(a.real) if real else None,
        "rows": [],
        "raw": {},
    }
    for seed in a.seeds:
        print(f"Scoring seed {seed} ({config['profile']})", flush=True)
        rows, raw = (smoke(seed), {}) if a.smoke else evaluate(a, seed, real)
        result["rows"] += [
            {
                "seed": seed,
                "id": r[0],
                "measure": r[1],
                "value": r[2],
                "low": r[3],
                "high": r[4],
                "pass": bool(r[5]),
            }
            for r in rows
        ]
        result["raw"][str(seed)] = raw
    if previous:
        before = {(r["seed"], r["id"]): r for r in previous["rows"]}
        if set(before) != {(r["seed"], r["id"]) for r in result["rows"]}:
            p.error("previous evaluation has a different target set")
        result["comparison"] = [
            {
                "seed": r["seed"],
                "id": r["id"],
                "before": before[(r["seed"], r["id"])]["value"],
                "after": r["value"],
                "was_pass": before[(r["seed"], r["id"])]["pass"],
                "pass": r["pass"],
            }
            for r in result["rows"]
        ]
    result = clean(result)
    (out / "score.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    passed = sum(r["pass"] for r in result["rows"])
    lines = [
        f"# Cow scoreboard — {config['profile']}",
        "",
        "Engineering smoke checks only; no animal realism conclusion."
        if a.smoke
        else "Fixed existing target bands; misses remain visible. No parameter fitting performed.",
        "",
        f"Commit: {source['commit'] or 'installed package'}; dirty: {source['dirty']}; source SHA256: {source['source_sha256']}",
        "",
        "| Seed | Check | Value | Outcome |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {r['seed']} | {r['id']} | {r['value']} | {'pass' if r['pass'] else 'MISS'} |"
        for r in result["rows"]
    ]
    if previous:
        lines += [
            "",
            "| Seed | Check | Before | After | Change |",
            "|---|---|---|---|---|",
        ]
        lines += [
            f"| {r['seed']} | {r['id']} | {r['before']} | {r['after']} | "
            + (
                "REGRESSION"
                if r["was_pass"] and not r["pass"]
                else "improved"
                if r["pass"] and not r["was_pass"]
                else "same verdict"
            )
            + " |"
            for r in result["comparison"]
        ]
    lines += ["", f"{passed} of {len(result['rows'])} pass."]
    (out / "score.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)
    print(out, flush=True)
    return 0 if passed == len(result["rows"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
