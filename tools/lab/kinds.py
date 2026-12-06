"""What the lab runs: job kinds. Each kind makes a job spec from (kind, n), builds the command, and judges the result.

A spec is a pure function of its job number n (random.Random(f"{kind}-{n}")), so a job lost to a crash or a restart is
re-made identically, and a result can be reproduced by hand: `python tools/lab/lab.py repro <out> <job id>`.

Every kind returns from `judge()` a dict: {"status": ok|invalid, "metrics": {...}, "flags": [...], "why": [...]}:
- "invalid": the run finished but the numbers can't be trusted (a missing field, NaN, a length that doesn't match what
  was asked). Invalid jobs are kept for a look, never counted in the tables.
- "flags": findings worth reading (a safety violation, containment under 98 %, dropped events, an engine failure).
"""
from __future__ import annotations

import json
import math
import random
import shutil
from pathlib import Path

RANCHES = ["demo", "nm-dry-cows", "live", "gps-poor", "radio-hilly", "cper-yearlings", "collar-heltec-bench"]
SEASONS = ["summer", "hot", "plains", "mild", "wet", "winter"]
FAULTS = ["base_off", "gps_off", "pulse_fault", "muddy_panel", "failing_battery"]
SF = [7, 8, 8, 8, 9, 10]
CATTLE = ["dry", "dry", "pairs", "yearlings", "mixed"]


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


# ------------------------------------------------------------------ sim: the whole ranch simulator, any flags
def sim_spec(rng: random.Random, n: int, **fixed) -> dict:
    cows = rng.choice([10, 10, 20, 50, 50, 100])
    days = rng.choice([0.5, 1, 1, 2, 3, 5]) if cows <= 50 else rng.choice([0.5, 1, 1, 2])
    f = {"ranch": rng.choice(RANCHES), "response": rng.choice(["normal", "normal", "poor"]),
         "motion": rng.choice(["doppler", "doppler", "track"]), "season": rng.choice(SEASONS),
         "cattle": rng.choice(CATTLE), "level": rng.choice([1, 1, 2, 3]), "audio_scale": rng.choice([5, 10, 10, 15, 20]),
         "zone_w": rng.choice([5, 10, 15, 15, 25, 50]), "report_min": rng.choice([5, 10, 10, 15, 30]),
         "plan": rng.choice(["strip", "strip", "shift", "shapes", "static"]),
         "move_days": rng.choice([0.5, 1, 2, 3]), "edits_per_week": rng.choice([0, 3, 3, 7]),
         "gnss_mode": rng.choice([0, 0, 1]), "sf": rng.choice(SF), "sigma_m": rng.choice([0.5, 1.5, 1.5, 3, 6]),
         "tx_dbm_collar": rng.choice([14, 17, 20, 20, 22]), "pl_exp": rng.choice([2.5, 2.9, 2.9, 3.3]),
         "reboots_per_day": rng.choice([0, 0, 0, 0.2, 0.5])}
    if f["ranch"] == "cper-yearlings":
        f["cattle"] = "yearlings"
    faults = []
    if rng.random() < 0.35:
        for _ in range(rng.choice([1, 1, 2, 3])):
            hours = rng.choice([0.5, 1, 3, 6, 0])
            faults.append(f"{rng.choice(FAULTS)}:{round(rng.uniform(1, max(1.5, days * 24 - 2)), 1)}:{hours}:{rng.randrange(cows)}")
    outages = [f"{round(rng.uniform(1, max(1.5, days * 24 - 3)), 1)}:{rng.choice([0.5, 1, 2, 6])}"
               for _ in range(rng.choice([0, 0, 1, 2]))] if days >= 0.5 else []
    reboots = [round(rng.uniform(1, max(1.5, days * 24 - 1)), 1)] if rng.random() < 0.15 else []
    spec = {"kind": "sim", "n": n, "cows": cows, "days": days, "seed": rng.randrange(1, 10**6), "factors": f,
            "faults": faults, "outages": outages, "base_reboots": reboots,
            "cow_perturb": {"seed": rng.randrange(10**6), "count": rng.choice([0, 0, 1, 2, 4]), "lo": 0.7, "hi": 1.3}}
    spec.update(fixed)
    spec["factors"]["faults"] = bool(spec["faults"] or spec["outages"] or spec["base_reboots"] or spec["factors"]["reboots_per_day"])
    return spec


def sim_cmd(job: Path, spec: dict, py: str) -> list[str]:
    return [py, str(Path(__file__).with_name("simjob.py")), str(job / "spec.json")]


def sim_judge(job: Path, spec: dict, rc: int) -> dict:
    out = {"status": "ok", "metrics": {}, "flags": [], "why": []}
    p = job / "out" / "summary.json"
    if not p.exists():
        return {**out, "status": "invalid", "why": [f"no summary.json (exit {rc})"]}
    d = json.loads(p.read_text())
    r = d.get("result", {})
    m = {k: v for k, v in r.items() if _num(v)}
    m["violations_n"] = len(d.get("violations", []))
    m["soft"] = d.get("soft", {})
    cd = spec["cows"] * spec["days"]
    m["cow_days"] = cd
    for k in ("pulses", "audio_cues", "escapes"):
        if _num(r.get(k)):
            m[f"{k}_per_cow_day"] = r[k] / cd
    out["metrics"] = m
    why = []
    for k in ("sim_h", "containment", "pulses", "audio_cues", "escapes", "violations"):
        if not _num(r.get(k)):
            why.append(f"{k} missing or not a number")
    if _num(r.get("sim_h")) and abs(r["sim_h"] - spec["days"] * 24) > 1.01:
        why.append(f"asked {spec['days'] * 24} sim hours, got {r['sim_h']}")
    if _num(r.get("containment")) and not 0 <= r["containment"] <= 1:
        why.append(f"containment {r['containment']} outside 0..1")
    if rc != 0 and m["violations_n"] == 0:
        why.append(f"exit code {rc}")
    if why:
        return {**out, "status": "invalid", "why": why}
    f = out["flags"]
    if m["violations_n"]:
        f.append(f"{m['violations_n']} safety violations")
    if r["containment"] < 0.98:
        f.append(f"containment {r['containment']}")
    for k in ("events_dropped", "stim_faults", "misfires"):
        if r.get(k):
            f.append(f"{k} {r[k]}")
    return out


def sim_clean(job: Path):
    out = job / "out"
    for p in list(out.glob("*.npz")) + list(out.glob("track*.csv")) + list(out.glob("*.log")):
        p.unlink(missing_ok=True)
    for p in out.rglob("*"):
        if p.is_file() and p.stat().st_size > 20_000_000:
            p.unlink()


# ------------------------------------------------------------------ compare: our firmware vs OpenCollar's, same world
def compare_spec(rng: random.Random, n: int, **fixed) -> dict:
    cows = rng.choice([4, 6, 10, 20])
    spec = {"kind": "compare", "n": n, "cows": cows, "seconds": rng.choice([3600, 7200, 21600, 43200]),
            "seed": rng.randrange(1, 10**6), "cattle": rng.choice(["dry", "mixed", "yearlings", "pairs"]),
            "paddock_w": rng.choice([150, 300, 300, 590]), "paddock_h": rng.choice([150, 390, 390]),
            "zone_w": rng.choice([8, 15, 15, 25]), "fence_move": rng.random() < 0.5,
            "gps_gaps": rng.choice([0, 0, 2, 6]), "reboots": rng.choice([0, 0, 1, 3]),
            "factors": {}}
    spec["factors"] = {"cattle": spec["cattle"], "zone_w": spec["zone_w"], "fence_move": spec["fence_move"],
                       "gps_gaps": spec["gps_gaps"], "reboots": spec["reboots"], "paddock_w": spec["paddock_w"]}
    spec.update(fixed)
    return spec


def compare_cmd(job: Path, spec: dict, py: str) -> list[str]:
    return [py, str(Path(__file__).with_name("comparejob.py")), str(job / "spec.json")]


def compare_judge(job: Path, spec: dict, rc: int) -> dict:
    p = job / "result.json"
    if not p.exists():
        return {"status": "invalid", "metrics": {}, "flags": [], "why": [f"no result.json (exit {rc})"]}
    d = json.loads(p.read_text())
    m, flags, why = {}, [], []
    for side in ("fencecraft", "opencollar"):
        s = d.get(side)
        if not s or "error" in s:
            flags.append(f"{side} failed: {(s or {}).get('error', 'no result')[:120]}")
            continue
        for k in ("inside", "escape_events", "audio_cow_s", "pulses"):
            if not _num(s.get(k)):
                why.append(f"{side}.{k} missing")
            else:
                m[f"{side}_{k}"] = s[k]
        m[f"{side}_wall_s"] = s.get("wall_s", 0)
        if _num(s.get("inside")) and s["inside"] < 0.95:
            flags.append(f"{side} inside {s['inside']:.3f}")
    if why:
        return {"status": "invalid", "metrics": m, "flags": flags, "why": why}
    if d.get("trace_sha") and len(set(d["trace_sha"].values())) > 1:
        return {"status": "invalid", "metrics": m, "flags": flags,
                "why": ["the two collars were not fed the same positions: " + str(d["trace_sha"])]}
    return {"status": "ok", "metrics": m, "flags": flags, "why": []}


def compare_clean(job: Path):
    pass


# ------------------------------------------------------------------ engine: ranch -> radio -> base agent -> engine -> db
def engine_spec(rng: random.Random, n: int, **fixed) -> dict:
    spec = {"kind": "engine", "n": n, "cows": rng.choice([20, 50, 100]), "days": rng.choice([1, 1, 2]),
            "seed": rng.randrange(1, 10**6), "plan": rng.choice(["shift", "strip", "static"]),
            "move_days": rng.choice([0.5, 1]), "disrupt": rng.random() < 0.6, "factors": {}}
    spec["factors"] = {"disrupt": spec["disrupt"], "plan": spec["plan"], "cows": spec["cows"]}
    spec.update(fixed)
    return spec


def engine_cmd(job: Path, spec: dict, py: str) -> list[str]:
    c = [py, "tools/soak.py", "run", str(job / "soak"), "--cows", str(spec["cows"]), "--days", str(spec["days"]),
         "--speed", "60", "--seed", str(spec["seed"]), "--plan", spec["plan"], "--move-days", str(spec["move_days"])]
    return c + (["--disrupt"] if spec["disrupt"] else [])


def engine_judge(job: Path, spec: dict, rc: int) -> dict:
    p = job / "soak" / "result.json"
    if not p.exists():
        return {"status": "invalid", "metrics": {}, "flags": [], "why": [f"no result.json (exit {rc})"]}
    d = json.loads(p.read_text())
    m = {k: v for k, v in d.items() if _num(v)}
    return {"status": "ok", "metrics": m, "flags": [f"engine: {x}" for x in d.get("failures", [])], "why": []}


def engine_clean(job: Path):
    for p in (job / "soak").glob("*.csv"):
        p.unlink(missing_ok=True)


# ------------------------------------------------------------------ regression kinds: deterministic checks, run often
def fw_cmd(job: Path, spec: dict, py: str) -> list[str]:
    return ["bash", "-c", "set -eo pipefail; cmake -S firmware -B firmware/build -G Ninja >/dev/null; ninja -C firmware/build >/dev/null; "
            "firmware/build/op_tests | tail -3"]


def fwasan_cmd(job: Path, spec: dict, py: str) -> list[str]:
    b = job / "asan-build"
    return ["bash", "-c", f"set -eo pipefail; cmake -S firmware -B {b} -G Ninja -DCMAKE_BUILD_TYPE=Debug "
            f"-DCMAKE_CXX_FLAGS='-fsanitize=address,undefined -fno-omit-frame-pointer' "
            f"-DCMAKE_C_FLAGS='-fsanitize=address,undefined' >/dev/null; ninja -C {b} >/dev/null; {b}/op_tests | tail -3"]


def native_cmd(job: Path, spec: dict, py: str) -> list[str]:
    return [py, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "native and not db and not browser", "-x"]


def peer_cmd(job: Path, spec: dict, py: str) -> list[str]:
    return [py, "-m", "opsim.peer_replay"]


# What a good run of each regression kind must say; an exit code alone has fooled us once (a pipe hid ASan's failure).
MUST = {"fw": r"\d+ tests, 0 failed checks", "fwasan": r"\d+ tests, 0 failed checks", "native": r"\d+ passed",
        "peer": r'"core_versions"'}
MUST_NOT = {"fwasan": r"runtime error|AddressSanitizer|Assertion|LeakSanitizer", "fw": r"runtime error|Assertion",
            "native": r"\d+ failed|\d+ error"}


def exit_judge(job: Path, spec: dict, rc: int) -> dict:
    import re
    log = (job / "log.txt").read_text(errors="replace") if (job / "log.txt").exists() else ""
    k, flags = spec["kind"], []
    if rc != 0:
        flags.append(f"{k} exit {rc}")
    if k in MUST and not re.search(MUST[k], log):
        flags.append(f"{k}: expected output missing ({MUST[k]})")
    if k in MUST_NOT and (m := re.search(MUST_NOT[k], log)):
        flags.append(f"{k}: {m.group(0)}")
    if flags:
        flags.append(log.strip()[-200:])
    return {"status": "ok", "metrics": {"exit": rc}, "flags": flags, "why": []}


def noop_clean(job: Path):
    shutil.rmtree(job / "asan-build", ignore_errors=True)


def fixed_judge(job, spec, rc):
    return exit_judge(job, spec, rc)


class Kind:
    def __init__(self, name, spec, cmd, judge, clean=noop_clean, weight=0, every=0, timeout=3600, rss_gb=3.0, slots=1,
                 needs=()):
        self.name, self.spec, self.cmd, self.judge, self.clean = name, spec, cmd, judge, clean
        self.weight, self.every, self.timeout, self.rss_gb, self.slots, self.needs = weight, every, timeout, rss_gb, slots, needs


def _plain_spec(name):
    return lambda rng, n, **fixed: {"kind": name, "n": n, "factors": {}, **fixed}


KINDS = {k.name: k for k in [
    Kind("sim", sim_spec, sim_cmd, sim_judge, sim_clean, weight=70, timeout=3 * 3600, rss_gb=3.0),
    Kind("compare", compare_spec, compare_cmd, compare_judge, compare_clean, weight=20, timeout=2 * 3600, rss_gb=2.0,
         needs=("opencollar",)),
    Kind("engine", engine_spec, engine_cmd, engine_judge, engine_clean, weight=10, timeout=3 * 3600, rss_gb=6.0,
         slots=2, needs=("docker",)),
    # regression kinds: scheduled every N jobs, not drawn at random
    Kind("fw", _plain_spec("fw"), fw_cmd, exit_judge, every=30, timeout=900),
    Kind("fwasan", _plain_spec("fwasan"), fwasan_cmd, exit_judge, every=120, timeout=1800),
    Kind("native", _plain_spec("native"), native_cmd, exit_judge, every=60, timeout=1800),
    Kind("peer", _plain_spec("peer"), peer_cmd, exit_judge, every=90, timeout=900, needs=("opencollar",)),
]}


def make_spec(kind: str, n: int, **fixed) -> dict:
    return KINDS[kind].spec(random.Random(f"lab-{kind}-{n}"), n, **fixed)


# the canary: fixed settings, run at start and every so often. Same code => same numbers, to the last digit.
CANARY = {"kind": "sim", "n": 0, "cows": 10, "days": 0.25, "seed": 4242, "faults": [], "outages": [], "base_reboots": [],
          "cow_perturb": {"seed": 1, "count": 0, "lo": 1, "hi": 1},
          "factors": {"ranch": "demo", "response": "normal", "motion": "doppler", "season": "summer", "cattle": "dry",
                      "level": 1, "audio_scale": 10, "zone_w": 15, "report_min": 10, "plan": "strip", "move_days": 2,
                      "edits_per_week": 3, "gnss_mode": 0, "sf": 8, "sigma_m": 1.5, "tx_dbm_collar": 20, "pl_exp": 2.9,
                      "reboots_per_day": 0, "faults": False}}
