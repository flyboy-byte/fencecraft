#!/usr/bin/env python3
"""Overnight experiments: plain scripts that run unattended, cost no AI tokens, and leave evidence for a later read.

    tools/overnight.py bench                       # 10 min: speed and memory at 1..12 workers; run this first
    tools/overnight.py ablation --seeds 24         # which layer first breaks containment (see below)
    tools/overnight.py sensitivity --seeds 4       # which cow settings move herd behaviour at all
    tools/overnight.py stepcheck --seeds 6         # do cows act the same at 1 s and 5 s steps (the fast-forward)
    tools/overnight.py report runs/overnight/<dir> # tables + the folders of failed or flagged jobs

Every command takes --out (default runs/overnight/<command>-<date>), --workers (default: physical cores - 1, from
`bench`), --snapshot (run from a frozen copy of HEAD so you can keep editing the repo while it runs), and is
**resumable**: run the same command with the same --out and it skips finished jobs. Each job is its own process with a
timeout; a crash is a result, not the end. Nothing here edits code, touches git, or reaches the network.

What each one is for (the reasoning is in docs/research/overnight-compute-2026-12-10.md):
  ablation     Same herd, seed and grazed-down paddock, six arms: cows alone (no collars) -> collars with clean GPS and
               clean radio -> real GPS error only -> real radio only -> both -> both with battery-saving GPS. The first arm where containment drops, or
               pulses and warnings jump, is the layer that creates the problem. Many seeds say whether that is
               systematic. Does not include the engine/database/app layer (needs the ranch stack: tools/live_ranch_trial.py).
  sensitivity  One-at-a-time, +-40 % on every positive float in cattle/params.py, common seeds. Says which settings are
               dead (nothing moves) and which few drive distance, grazing and spread. It measures the model's sensitivity,
               not whether the model is right.
  stepcheck    opsim.cattle.stepcheck on more seeds than its default, at 1 s and 5 s.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime
import json
import math
import os
import platform
import resource
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GPS_KEYS = ("sigma_m", "tau_s", "white_m", "bad_every_h", "bad_factor", "drop_every_h")
CLEAN_GPS = {"sigma_m": 0.05, "tau_s": 120.0, "white_m": 0.0, "bad_every_h": 1e9, "bad_factor": 1.0, "drop_every_h": 1e9}
CLEAN_RADIO = ["shadow_db=0", "pl_exp=2.0"]  # free-space path loss, no shadowing; collisions and duty cycle stay
BOX = (5.0, 5.0, 305.0, 395.0)  # the static paddock of `opsim.run --plan static` on the default pasture (FencePlan.box)


# ---------------------------------------------------------------- plumbing
def physical_cores() -> int:
    try:
        out = subprocess.run(["lscpu", "-p=core,socket"], capture_output=True, text=True).stdout
        n = len({ln for ln in out.splitlines() if ln and not ln.startswith("#")})
        return max(1, n)
    except Exception:
        return max(1, (os.cpu_count() or 2) // 2)


def git(*a) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout.strip()
    except Exception:
        return ""


class Run:
    """One output folder: manifest, an append-only results.jsonl, a folder per job."""

    def __init__(self, a, name: str):
        stamp = datetime.date.today().isoformat()
        self.dir = Path(a.out or ROOT / "runs" / "overnight" / f"{name}-{stamp}")
        self.dir.mkdir(parents=True, exist_ok=True)
        self.code = ROOT
        self.lib = os.environ.get("OPSIM_LIB")
        if a.snapshot:
            self.code = self.dir / "code"
            if not self.code.exists():
                self.code.mkdir()
                tar = subprocess.run(["git", "-C", str(ROOT), "archive", "HEAD", "sim", "tools", "firmware"], capture_output=True)  # firmware: ranchfile reads sim.cpp
                subprocess.run(["tar", "-x", "-C", str(self.code)], input=tar.stdout, check=True)
                src = Path(self.lib) if self.lib else ROOT / "firmware/build/sim/libopsim.so"
                if src.exists():
                    shutil.copy(src, self.code / "libopsim.so")
            if (self.code / "libopsim.so").exists():
                self.lib = str(self.code / "libopsim.so")
        self.env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(self.code / "sim"), str(self.code / "tools")])}
        if self.lib:
            self.env["OPSIM_LIB"] = self.lib
        self.workers = a.workers or max(1, physical_cores() - 1)
        self.results = self.dir / "results.jsonl"
        self.done = {json.loads(x)["id"] for x in self.results.read_text().splitlines() if x} if self.results.exists() else set()
        man = self.dir / "manifest.json"
        if not man.exists():
            import numpy
            man.write_text(json.dumps({
                "command": name, "argv": sys.argv, "started": datetime.datetime.now().isoformat(timespec="seconds"),
                "commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain", "--", "sim", "tools", "firmware")),
                "snapshot": bool(a.snapshot), "workers": self.workers, "cpu_count": os.cpu_count(),
                "python": platform.python_version(), "numpy": numpy.__version__, "machine": platform.machine(),
                "opsim_lib": self.lib}, indent=1))

    def go(self, jobs: list[dict]):
        """jobs: {id, cmd(list), timeout_s, [cwd]}. Runs the ones not done; appends one record each as it ends."""
        todo = [j for j in jobs if j["id"] not in self.done]
        print(f"{len(jobs)} jobs, {len(jobs) - len(todo)} already done, {len(todo)} to run on {self.workers} workers -> {self.dir}", flush=True)
        t0, n = time.time(), 0

        def one(j):
            d = self.dir / "jobs" / j["id"]
            d.mkdir(parents=True, exist_ok=True)
            (d / "job.json").write_text(json.dumps({k: v for k, v in j.items() if k != "post"}, indent=1, default=str))
            t = time.time()
            try:
                p = subprocess.run(j["cmd"], capture_output=True, text=True, env=self.env, cwd=j.get("cwd", self.code),
                                   timeout=j["timeout_s"])
                rc, out, err = p.returncode, p.stdout, p.stderr
            except subprocess.TimeoutExpired as e:
                rc, out, err = -9, str(e.stdout or ""), f"timed out after {j['timeout_s']} s"
            rec = {"id": j["id"], "rc": rc, "wall_s": round(time.time() - t, 1), **j.get("meta", {})}
            rec.update(j["post"](d, out, err, rc) if j.get("post") else {})
            if rec.get("status", "ok") != "ok" or rc != 0:
                (d / "log.txt").write_text((out + "\n----\n" + err)[-40000:])
                rec["kept"] = str(d)
            return rec

        with ThreadPoolExecutor(max_workers=self.workers) as pool, self.results.open("a") as f:
            for rec in pool.map(one, todo):
                f.write(json.dumps(rec, default=str) + "\n")
                f.flush()
                n += 1
                if n % 10 == 0 or n == len(todo):
                    el = time.time() - t0
                    print(f"  {n}/{len(todo)} done, {el / 60:.0f} min, ~{el / n * (len(todo) - n) / 60:.0f} min left", flush=True)


def records(dirpath: Path) -> list[dict]:
    return [json.loads(x) for x in (dirpath / "results.jsonl").read_text().splitlines() if x]


def me() -> list[str]:
    return [sys.executable, str(Path(__file__).resolve())]


# ---------------------------------------------------------------- ablation
ARMS = ("alone", "clean", "gps", "radio", "both", "saver")  # saver = both + battery-saving GPS (gnss_mode 1)


def ablation_jobs(a, run: Run) -> list[dict]:
    jobs = []
    for seed in range(1, a.seeds + 1):
        for arm in ARMS:
            jid = f"abl-{arm}-s{seed}"
            meta = {"kind": "ablation", "arm": arm, "seed": seed}
            if arm == "alone":
                cmd = me() + ["_alone", json.dumps({"seed": seed, "cows": a.cows, "days": a.days, "grazed": a.grazed_inside})]
                jobs.append({"id": jid, "cmd": cmd, "timeout_s": 3 * 3600, "meta": meta, "post": post_json})
                continue
            d = run.dir / "jobs" / jid
            d.mkdir(parents=True, exist_ok=True)
            gps = CLEAN_GPS if arm in ("clean", "radio") else {}
            (d / "ranch.toml").write_text("[gps]\n" + "".join(f"{k} = {v}\n" for k, v in gps.items()))
            cmd = [sys.executable, "-m", "opsim.run", "--ranch", str(d / "ranch.toml"), "--cows", str(a.cows), "--days", str(a.days),
                   "--seed", str(seed), "--plan", "static", "--grazed-inside", str(a.grazed_inside), "--keep-going", "--speed", "0",
                   "--track-s", "0", "--out", str(d / "out")]
            if arm in ("clean", "gps"):
                for s in CLEAN_RADIO:
                    cmd += ["--set", s]
            # gnss_mode 0 = continuous GPS near the line, 1 = battery saving (sleeps between fixes). Stated in every arm, so
            # a changed firmware default can't move the ladder. PR 82: with saving on, 4 escapes against 0 in 4 days.
            cmd += ["--set", f"gnss_mode={1 if arm == 'saver' else 0}"]
            jobs.append({"id": jid, "cmd": cmd, "timeout_s": 6 * 3600, "meta": meta, "post": post_sim})
    return jobs


def post_json(d, out, err, rc):
    try:
        return json.loads(out.strip().splitlines()[-1])
    except Exception:
        return {"status": "invalid", "why": f"no JSON result (exit {rc}): {err[-300:]}"}


def post_sim(d, out, err, rc):
    p = d / "out" / "summary.json"
    for f in list((d / "out").glob("*.npz")) + list((d / "out").glob("track*.csv")):
        f.unlink(missing_ok=True)
    if not p.exists():
        return {"status": "invalid", "why": f"no summary.json (exit {rc})"}
    s = json.loads(p.read_text())
    r = s["result"]
    keys = ("containment", "escapes", "pulses", "audio_cues", "violations", "events_dropped", "stim_faults", "soc_min", "sim_h")
    rec = {k: r.get(k) for k in keys}
    why = [f"{k} missing" for k in keys[:5] if not isinstance(r.get(k), (int, float))]
    if why:
        return {**rec, "status": "invalid", "why": "; ".join(why)}
    if r.get("violations"):
        rec["status"] = "flag"
        rec["why"] = f"{r['violations']} safety violations"
    elif r["containment"] < 0.98:
        rec["status"] = "flag"
        rec["why"] = f"containment {r['containment']}"
    return rec


def alone_metrics(spec: dict) -> dict:
    """Cows with no collars on the same grazed-down paddock, fenced at BOX: how hard do they lean on a line nobody guards?"""
    import numpy as np
    from opsim.run import graze_inside
    from opsim.scenario import rect
    from opsim.simulation import Scenario, Simulation
    x0, y0, x1, y1 = BOX
    # The same herd as the integrated arms: Runner draws its cows from SeedSequence(seed).spawn(5)[0] and starts them in the
    # Simulation's default box (west third). Plain default_rng(seed) would be a different herd under the same seed number.
    herd_rng = np.random.default_rng(np.random.SeedSequence(spec["seed"]).spawn(5)[0])
    w = Simulation(Scenario(cows=spec["cows"], cattle="dry", seed=spec["seed"], cow_params=spec.get("cow_params", {})), rng=herd_rng)
    if spec["grazed"] < 1:
        graze_inside(w.pasture, [rect(*BOX)], spec["grazed"])
    n, secs = spec["cows"], int(spec["days"] * 86400)
    inside = total = escapes = exits = 0
    was = np.ones(n, bool)
    was_far = np.zeros(n, bool)
    zone3 = 45.0  # the collar calls it an escape after 3 warning zones (zone 15 m); count the same thing here
    for _ in range(secs):
        w.step(1)
        x, y = w.herd.x, w.herd.y
        ins = (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)
        far = (x < x0 - zone3) | (x > x1 + zone3) | (y < y0 - zone3) | (y > y1 + zone3)
        inside += int(ins.sum())
        total += n
        exits += int((was & ~ins).sum())
        escapes += int((far & ~was_far).sum())
        was, was_far = ins, far
    cd = n * secs / 86400
    return {"containment": round(inside / total, 5), "escapes": escapes, "line_exits": exits,
            "exits_per_cow_day": exits / cd, "far_per_cow_day": escapes / cd, "pulses": 0, "audio_cues": 0, "violations": 0}


def run_alone(spec: dict):
    print(json.dumps(alone_metrics(spec)))


# ---------------------------------------------------------------- sensitivity
def sens_jobs(a, run: Run) -> list[dict]:
    sys.path.insert(0, str(ROOT / "sim"))
    from opsim.cattle import Params
    base = Params()
    names = [f.name for f in dataclasses.fields(Params) if isinstance(getattr(base, f.name), float) and getattr(base, f.name) > 0]
    if a.only:
        names = [x for x in names if x in a.only]
    jobs = []
    for seed in range(1, a.seeds + 1):
        for name, f in [(None, 1.0)] + [(n, f) for n in names for f in (1 - a.size, 1 + a.size)]:
            val = None if name is None else getattr(base, name) * f
            jid = f"sens-base-s{seed}" if name is None else f"sens-{name}-x{f:.2f}-s{seed}"
            spec = {"seed": seed, "cows": a.cows, "days": a.days, "dt": a.dt, "pressure_days": a.pressure_days, "grazed": a.grazed_inside,
                    "cow": [] if name is None else [f"{name}={val:.6g}"]}
            jobs.append({"id": jid, "cmd": me() + ["_sens", json.dumps(spec)], "timeout_s": 4 * 3600, "post": post_json,
                         "meta": {"kind": "sens", "param": name or "base", "factor": f, "seed": seed}})
    return jobs


def run_sens(spec: dict):
    from opsim.cattle.realdata import measures, simulate
    m = measures(simulate("dry", spec["cows"], spec["days"], spec["seed"], "plains", spec["cow"], spec["dt"]))
    out = {"km_day": m["km_day"]["median"], "km_day_p90": m["km_day"]["p90"], "graze_h": m["graze_h"]["median"],
           "step_graze_m": m["step_graze_m"]["median"], "km_rest": m["km_rest"], "animal_spread": m["animal_spread"],
           "graze_by_hour": m["graze_by_hour"]}
    if spec.get("pressure_days"):  # what a fence has to hold: line exits of unguarded cows on a grazed-down paddock
        cp = dict(x.split("=") for x in spec["cow"])
        out.update({k: v for k, v in alone_metrics({"seed": spec["seed"], "cows": spec["cows"], "days": spec["pressure_days"],
                                                     "grazed": spec["grazed"], "cow_params": {k: float(v) for k, v in cp.items()}}).items()
                    if k in ("exits_per_cow_day", "far_per_cow_day")})
    print(json.dumps(out, default=float))


# ---------------------------------------------------------------- stepcheck, bench
def stepcheck_jobs(a, run: Run) -> list[dict]:
    return [{"id": f"step-s{s}", "meta": {"kind": "stepcheck", "seed": s}, "timeout_s": 6 * 3600, "post": post_text,
             "cmd": [sys.executable, "-m", "opsim.cattle.stepcheck", "--seeds", str(s), "--days", str(a.days), "--cows", str(a.cows)]}
            for s in range(1, a.seeds + 1)]


def post_text(d, out, err, rc):
    (d / "stdout.txt").write_text(out)
    return {"text": out[-1500:]}


def bench(a):
    """Seconds of sim per second of wall, per worker count, for the two engines; peak memory of one worker."""
    run = Run(a, "bench")
    rows = []
    for engine in ("cows", "ranch"):
        for n in a.workers_list:
            jobs = []
            for i in range(n):
                spec = {"seed": i + 1, "cows": a.cows, "days": a.sim_hours / 24}
                cmd = (me() + ["_alone", json.dumps({**spec, "grazed": 1.0})]) if engine == "cows" else \
                    [sys.executable, "-m", "opsim.run", "--cows", str(a.cows), "--days", str(a.sim_hours / 24), "--seed", str(i + 1),
                     "--plan", "static", "--keep-going", "--speed", "0", "--track-s", "0", "--out", str(run.dir / f"b-{engine}-{n}-{i}")]
                jobs.append({"id": f"b-{engine}-{n}-{i}", "cmd": cmd, "timeout_s": 3600, "post": lambda d, o, e, rc: {}})
            r0 = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
            sub = Run.__new__(Run)
            sub.__dict__.update(run.__dict__)
            sub.workers, sub.done = n, set()
            t = time.time()
            sub.go(jobs)
            wall = time.time() - t
            rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
            cow_days = n * a.cows * a.sim_hours / 24
            rows.append((engine, n, wall, cow_days / wall, max(rss, r0) / 1024))
    base = {e: next(r[3] for r in rows if r[0] == e and r[1] == min(a.workers_list)) for e in ("cows", "ranch")}
    lines = ["| engine | workers | wall s | cow-days/s | per-worker vs 1 | peak child RSS MB |", "|---|---|---|---|---|---|"]
    for e, n, wall, cds, rss in rows:
        lines.append(f"| {e} | {n} | {wall:.0f} | {cds:.2f} | {cds / n / (base[e] / min(a.workers_list)):.0%} | {rss:.0f} |")
    text = "\n".join(lines)
    (run.dir / "bench.md").write_text(text + f"\n\nlogical CPUs {os.cpu_count()}, physical {physical_cores()}.\n")
    print(text)
    print("\nPick the worker count where 'per-worker' is still >= ~70 %. Keep one core free for your own work.")


# ---------------------------------------------------------------- report
def mean_se(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    if not xs:
        return float("nan"), float("nan"), 0
    m = sum(xs) / len(xs)
    sd = (sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) ** 0.5 if len(xs) > 1 else float("nan")
    return m, sd / len(xs) ** 0.5, len(xs)


def report(a):
    d = Path(a.dir)
    recs = records(d)
    man = json.loads((d / "manifest.json").read_text())
    out = [f"# Overnight report: {man['command']}", "", f"commit {man['commit'][:8]}{' (dirty)' if man['dirty'] else ''}, "
           f"{man['workers']} workers, started {man['started']}, {len(recs)} jobs.", ""]
    bad = [r for r in recs if r.get("status", "ok") not in ("ok",) or r["rc"] != 0]
    kind = man["command"]
    if kind == "ablation":
        ok = [r for r in recs if r.get("status", "ok") != "invalid"]
        seeds = sorted({r["seed"] for r in ok if all(any(x["arm"] == arm and x["seed"] == r["seed"] for x in ok) for arm in ARMS)})
        out += [f"{len(seeds)} seeds completed every arm (mean +- standard error across seeds; same seed = same herd and grass "
                "in every arm, but cows answer each arm's cues, so paths diverge).", "",
                "| arm | containment | escapes | pulses | audio cues | violations | lowest charge |", "|---|---|---|---|---|---|---|"]
        for arm in ARMS:
            row = [mean_se([next(r.get(k) for r in ok if r["arm"] == arm and r["seed"] == s) for s in seeds])
                   for k in ("containment", "escapes", "pulses", "audio_cues", "violations", "soc_min")]
            out.append(f"| {arm} | " + " | ".join(f"{m:.4g} +- {e:.2g}" for m, e, _ in row) + " |")
        alone = [r["containment"] for r in ok if r["arm"] == "alone"]
        if alone and sum(alone) / len(alone) >= 0.995:
            out += ["", "**WARNING: no pressure.** Unguarded cows stay inside 99.5 % of the time, so every arm will look perfect and the "
                    "ladder says nothing (the lab's O71 mistake). Rerun with a lower `--grazed-inside`."]
        out += ["", "Reading: `alone` is the pull on the line with nobody guarding it. `clean` is the firmware's own logic. `gps` and "
                "`radio` each add one imperfect layer, `both` is real GPS and radio with continuous GPS near the line, `saver` is `both` with battery-saving GPS (what the demo preset used until 2026-12-10). An escape is the collar's state (3 warning zones out); in `alone` it is counted as 45 m past the line, the same distance. `alone` also records plain line exits in results.jsonl (`line_exits`).", ""]
    elif kind == "sensitivity":
        base = {}
        for r in recs:
            if r.get("param") == "base" and "km_day" in r:
                base[r["seed"]] = r
        keys = tuple(k for k in ("km_day", "km_day_p90", "graze_h", "step_graze_m", "km_rest", "animal_spread", "exits_per_cow_day",
                                 "far_per_cow_day") if any(k in b for b in base.values()))
        noise = {k: (sum((x[k] - sum(b[k] for b in base.values()) / len(base)) ** 2 for x in base.values()) / max(1, len(base) - 1)) ** 0.5
                 for k in keys} if len(base) > 1 else {k: float("nan") for k in keys}
        out += [f"{len(base)} baseline seeds. Seed-to-seed spread of a baseline run (SD): " +
                ", ".join(f"{k} {noise[k]:.3g}" for k in keys) + ".", "",
                "Effect = mean paired change when the setting is moved, in units of that metric's seed spread. "
                "|z| < 1 on every metric: the setting does nothing this test can see (a dead setting, or one this metric can't see).", "",
                "| setting | factor | " + " | ".join(keys) + " | max abs z |", "|---|---|" + "---|" * (len(keys) + 1)]
        rows = []
        by = {}
        for r in recs:
            if r.get("param") not in (None, "base") and "km_day" in r and r["seed"] in base:
                by.setdefault((r["param"], r["factor"]), []).append(r)
        for (p, f), rs in by.items():
            z = {k: (sum(r[k] - base[r["seed"]][k] for r in rs) / len(rs)) / noise[k] if noise[k] else float("nan") for k in keys}
            rows.append((max((abs(v) for v in z.values() if v == v), default=0), p, f, z))
        for mz, p, f, z in sorted(rows, reverse=True):
            out.append(f"| {p} | x{f:.2f} | " + " | ".join(f"{z[k]:+.1f}" for k in keys) + f" | {mz:.1f} |")
        dead = sorted({p for _, p, _, _ in rows} - {p for mz, p, _, _ in rows if mz >= 1})
        out += ["", f"Dead on these metrics ({len(dead)}): " + (", ".join(dead) or "none"), ""]
    elif kind == "stepcheck":
        out += ["Raw stepcheck output per seed (each seed alone is noisy; pool before judging, the target is within 5 %):", ""]
        out += [f"### seed {r['seed']}\n```\n{r.get('text', '')}\n```" for r in sorted(recs, key=lambda r: r["seed"])]
    if bad:
        out += ["## Failed or flagged jobs (folders kept, each has job.json with the exact command and a log)", ""]
        out += [f"- `{r['id']}` {r.get('status', 'rc ' + str(r['rc']))}: {r.get('why', '')} -> `{r.get('kept', '')}`" for r in bad]
    (d / "report.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


# ---------------------------------------------------------------- main
def main():
    if len(sys.argv) > 2 and sys.argv[1] in ("_alone", "_sens"):
        (run_alone if sys.argv[1] == "_alone" else run_sens)(json.loads(sys.argv[2]))
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--out"), p.add_argument("--workers", type=int, help="default: physical cores - 1")
        p.add_argument("--snapshot", action="store_true", help="run from a frozen copy of HEAD under --out/code")

    p = sp.add_parser("bench"); common(p)
    p.add_argument("--workers-list", type=int, nargs="+", default=[1, 2, 4, 6, 8, 12])
    p.add_argument("--cows", type=int, default=30); p.add_argument("--sim-hours", type=float, default=3)
    p = sp.add_parser("ablation"); common(p)
    p.add_argument("--seeds", type=int, default=24); p.add_argument("--cows", type=int, default=50)
    p.add_argument("--days", type=float, default=3); p.add_argument("--grazed-inside", type=float, default=0.4)
    p = sp.add_parser("sensitivity"); common(p)
    p.add_argument("--seeds", type=int, default=4); p.add_argument("--cows", type=int, default=20)
    p.add_argument("--days", type=int, default=3); p.add_argument("--dt", type=int, default=5)
    p.add_argument("--size", type=float, default=0.4, help="move each setting by +-this share"); p.add_argument("--only", nargs="*")
    p.add_argument("--pressure-days", type=float, default=1, help="also run this many days of unguarded cows on a grazed paddock "
                   "(line exits per cow-day); 0 = skip")
    p.add_argument("--grazed-inside", type=float, default=0.4)
    p = sp.add_parser("stepcheck"); common(p)
    p.add_argument("--seeds", type=int, default=6); p.add_argument("--cows", type=int, default=20); p.add_argument("--days", type=int, default=3)
    p = sp.add_parser("report"); p.add_argument("dir")
    a = ap.parse_args()
    if a.cmd == "report":
        return report(a)
    if a.cmd == "bench":
        return bench(a)
    run = Run(a, a.cmd)
    jobs = {"ablation": ablation_jobs, "sensitivity": sens_jobs, "stepcheck": stepcheck_jobs}[a.cmd](a, run)
    run.go(jobs)
    report(argparse.Namespace(dir=str(run.dir)))


if __name__ == "__main__":
    main()
