"""Run strategies side by side on the same herd, weather and fence moves, then print one table to decide from.

    python -m opsim.compare --cows 100 --days 3 doppler="--motion doppler" track="--motion track" \\
        track60="--motion track --set track_window_s=60"

Every variant gets the same seed, so differences come from the setting, not luck. Add --seeds 3 to repeat with other
herds. Results: runs/compare/<name>-s<seed>/ and runs/compare/table.md.
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

COLS = [("safety_violations", "Safety violations"), ("containment", "Inside fence"),
        ("silent_out_min_per_cow_day", "Out with no warning, min/cow/day"), ("audio_per_cow_day", "Warnings/cow/day"),
        ("pulses_per_cow_day", "Pulses/cow/day"), ("pulse_per_warning", "Pulses per warning (studies ~0.05)"),
        ("pulse_on_cow_heading_in", "Pulses on a cow already turning back"), ("escapes", "Escapes")]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cows", type=int, default=100)
    ap.add_argument("--days", type=float, default=3)
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--out", default="runs/compare")
    ap.add_argument("variants", nargs="+", metavar='NAME="opsim.run args"')
    a = ap.parse_args(argv)
    out = Path(a.out)
    jobs = []
    for v in a.variants:
        name, _, args = v.partition("=")
        for seed in range(1, a.seeds + 1):
            d = out / f"{name}-s{seed}"
            cmd = [sys.executable, "-m", "opsim.run", "--cows", str(a.cows), "--days", str(a.days), "--seed", str(seed),
                   "--keep-going", "--track-s", "0", "--out", str(d), *shlex.split(args)]
            jobs.append((name, seed, d, cmd))
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda j: subprocess.run(j[3], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT), jobs))
    rows = {}
    for name, seed, d, _ in jobs:
        try:
            dec = json.loads((d / "summary.json").read_text())["decision"]
        except (OSError, KeyError, ValueError):
            dec = None
        rows.setdefault(name, []).append(dec)
    lines = ["| Strategy | " + " | ".join(c[1] for c in COLS) + " |", "|---" * (len(COLS) + 1) + "|"]
    for name, decs in rows.items():
        ok = [x for x in decs if x]
        if not ok:
            lines.append(f"| {name} | run failed: see {out}/{name}-s1/log |")
            continue
        cells = []
        for k, _ in COLS:
            vals = [x[k] for x in ok]
            mean = sum(vals) / len(vals)
            cells.append(f"{mean:.4g}" + (f" ({min(vals):.3g}-{max(vals):.3g})" if len(vals) > 1 else ""))
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    table = "\n".join(lines)
    out.mkdir(parents=True, exist_ok=True)
    (out / "table.md").write_text(f"{a.cows} cows x {a.days} days, {a.seeds} seed(s)\n\n{table}\n")
    print(table)


if __name__ == "__main__":
    main()
