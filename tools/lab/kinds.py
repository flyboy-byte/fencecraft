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

RANCHES = ["demo", "nm-dry-cows", "live", "gps-poor", "radio-hilly", "cper-yearlings", "collar-heltec-bench", "big-rangeland"]
ORIGINS = ["34.3,-104.95", "35.2,-101.8", "32.0,-102.1", "40.0,-103.5"]  # NM, panhandle, Midland, Colorado plains
SEASONS = ["summer", "hot", "plains", "mild", "wet", "winter"]
STRESS_WEATHER = ["trace:overcast-3d", "trace:cold-no-charge", "trace:hot-clear", "trace:wet-windy"]  # sim/weather/ (made-up, harsh)
BATTERY_WEATHER = ["trace:overcast-3d", "trace:cold-no-charge", "winter", "summer"]
FAULTS = ["base_off", "gps_off", "pulse_fault", "muddy_panel", "failing_battery"]
SF = [7, 8, 8, 8, 9, 10]
BIG_RANCHES = ("big-rangeland", "cper-yearlings")
CATTLE = ["dry", "dry", "pairs", "yearlings", "mixed"]


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


# ------------------------------------------------------------------ sim: the whole ranch simulator, any flags
# motion: track is known-bad (O64), so only 1 in 10 random runs use it, to keep watching
def sim_spec(rng: random.Random, n: int, **fixed) -> dict:
    cows = rng.choice([10, 10, 20, 50, 50, 100])
    days = rng.choice([0.5, 1, 1, 2, 3, 5]) if cows <= 50 else rng.choice([0.5, 1, 1, 2])
    f = {"ranch": rng.choice(RANCHES), "response": rng.choice(["normal", "normal", "poor"]),
         "motion": rng.choice(["doppler"] * 9 + ["track"]), "season": rng.choice(SEASONS + STRESS_WEATHER),
         "cattle": rng.choice(CATTLE), "level": rng.choice([1, 1, 2, 3]), "audio_scale": rng.choice([5, 10, 10, 15, 20]),
         "zone_w": rng.choice([5, 10, 15, 15, 25, 50]), "report_min": rng.choice([5, 10, 10, 15, 30]),
         "plan": rng.choice(["strip", "strip", "shift", "shapes", "static"]),
         "move_days": rng.choice([0.5, 1, 2, 3]), "edits_per_week": rng.choice([0, 3, 3, 7]),
         "gnss_mode": rng.choice([0, 0, 1]), "sf": rng.choice(SF), "sigma_m": rng.choice([0.5, 1.5, 1.5, 3, 6]),
         "tx_dbm_collar": rng.choice([14, 17, 20, 20, 22]), "pl_exp": rng.choice([2.5, 2.9, 2.9, 3.3]),
         "reboots_per_day": rng.choice([0, 0, 0, 0.2, 0.5])}
    if f["ranch"] == "cper-yearlings":
        f["cattle"] = "yearlings"
    if f["ranch"] in BIG_RANCHES:
        f["plan"] = "strip"  # shift/static/shapes build their fence for the default 600 x 400 m paddock, not these
    faults = []
    if rng.random() < 0.35:
        for _ in range(rng.choice([1, 1, 2, 3])):
            hours = rng.choice([0.5, 1, 3, 6, 0])
            faults.append(f"{rng.choice(FAULTS)}:{round(rng.uniform(1, max(1.5, days * 24 - 2)), 1)}:{hours}:{rng.randrange(cows)}")
    outages = [f"{round(rng.uniform(1, max(1.5, days * 24 - 3)), 1)}:{rng.choice([0.5, 1, 2, 6])}"
               for _ in range(rng.choice([0, 0, 1, 2]))] if days >= 0.5 else []
    reboots = [round(rng.uniform(1, max(1.5, days * 24 - 1)), 1)] if rng.random() < 0.15 else []
    r2 = random.Random(f"lab2-sim-{n}")  # the wider settings (2026-12-06) draw from their own stream
    f.update({"batt_mah": r2.choice([1500, 3000, 3000, 5000]), "soc0": r2.choice([0.3, 0.85, 0.85, 1.0]),
              "i_gnss": r2.choice([15, 25, 25, 40]), "bw_hz": r2.choice([125000, 250000, 250000, 500000]),
              "shadow_db": r2.choice([3, 6, 6, 10]), "capture_db": r2.choice([3, 6, 10]),
              "chg_w": r2.choice([0.5, 1, 1, 2]), "cap_meas_sigma": r2.choice([0.02, 0.02, 0.1]),
              "tau_s": r2.choice([30, 120, 300]), "white_m": r2.choice([0.2, 0.5, 1.5]),
              "bad_every_h": r2.choice([2, 6, 6, 24]), "bad_factor": r2.choice([2, 3, 6]),
              "drop_every_h": r2.choice([3, 12, 12, 48]), "origin": r2.choice(ORIGINS),
              "start_month": r2.choice([1, 3, 5, 6, 7, 9, 11]), "biomass0": r2.choice([0.3, 0.6, 1.0, 1.0])})
    if f["ranch"] == "big-rangeland":
        cows, days = r2.choice([10, 20]), r2.choice([0.5, 1, 2])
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
    f0 = spec.get("factors", {})
    if f0.get("ranch") in BIG_RANCHES and f0.get("plan") != "strip":
        return {**out, "status": "invalid", "why": ["harness: this fence plan is sized for the default paddock, not this ranch (herd starts outside it)"]}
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
    daily = [x for x in d.get("daily", []) if _num(x.get("mah_used_per_cow_day")) and x.get("days_covered", 1) >= 0.5]
    if daily:  # directly comparable with firmware/docs/battery-estimate.md (paper: 39-142 mAh/day)
        m["mah_used_per_cow_day"] = round(sum(x["mah_used_per_cow_day"] for x in daily) / len(daily), 1)
        m["mah_solar_per_cow_day"] = round(sum(x.get("mah_solar_per_cow_day", 0) for x in daily) / len(daily), 1)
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
    out["known"] = []
    if m["violations_n"]:
        (out["known"] if f0.get("motion") == "track" else f).append(
            f"{'O64: ' if f0.get('motion') == 'track' else ''}{m['violations_n']} safety violations")
    if r["containment"] < 0.98:
        f.append(f"containment {r['containment']}")
    for k in ("events_dropped", "stim_faults", "misfires"):
        if r.get(k):
            (out["known"] if k == "stim_faults" and r[k] <= 2 else f).append(f"{'O66: ' if k == 'stim_faults' else ''}{k} {r[k]}")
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
    for side in ("fencecraft", "fencecraft-audio", "opencollar"):
        s = d.get(side)
        if not s or "error" in s:
            flags.append(f"{side} failed: {(s or {}).get('error', 'no result')[:120]}")
            continue
        for k in ("inside", "escape_events", "audio_cow_s", "pulses"):
            if not _num(s.get(k)):
                why.append(f"{side}.{k} missing")
            else:
                m[f"{side.replace('-', '_')}_{k}"] = s[k]
        m[f"{side.replace('-', '_')}_wall_s"] = s.get("wall_s", 0)
        if _num(s.get("inside")) and s["inside"] < 0.95 and side != "fencecraft-audio":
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
MUST = {"ocunit": r"herd: all tests passed", "ocpower": r"\"ocpower_ok\"", "pytest": r"\d+ passed", "fuzz": r'"fuzz_ok"', "fw": r"\d+ tests, 0 failed checks", "fwasan": r"\d+ tests, 0 failed checks", "native": r"\d+ passed",
        "peer": r'"core_versions"'}
MUST_NOT = {"ocunit": r"runtime error|ERROR: AddressSanitizer|FAIL|failed", "ocpower": r'"bad": [1-9]', "pytest": r"\d+ failed|\d+ error", "fuzz": r'"unexpected": [1-9]|"slow": [1-9]|"roundtrip_fail": [1-9]', "fwasan": r"runtime error|AddressSanitizer|Assertion|LeakSanitizer", "fw": r"runtime error|Assertion",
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
    known = []
    if k == "fwasan" and flags:
        known, flags = [f"O63: {flags[0]}"], []
    if k == "fuzz" and flags and "IndexError" in log and '"unexpected": 1,' in log:
        known, flags = ["O65: decode_fence_blob IndexError"], []
    if flags:
        flags.append(log.strip()[-200:])
    return {"status": "ok", "metrics": {"exit": rc}, "flags": flags, "why": [], "known": known}


def pytest_cmd(job: Path, spec: dict, py: str) -> list[str]:
    return [py, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not browser"]


def fuzz_spec(rng, n, **fixed):
    return {"kind": "fuzz", "n": n, "seed": rng.randrange(10**9), "iterations": 300000, "factors": {}, **fixed}


def fuzz_cmd(job: Path, spec: dict, py: str) -> list[str]:
    return [py, str(Path(__file__).with_name("fuzzjob.py")), str(job / "spec.json")]


def herdmove_spec(rng, n, **fixed):
    spec = {"kind": "herdmove", "n": n, "seed": rng.randrange(1, 10**5), "cows": rng.choice([20, 30, 50]),
            "grazed": rng.choice([0.25, 0.5, 1.0]), "water": rng.choice(["back", "front"]),
            "mode": rng.choice(["open", "guide"]), "guide_version": rng.choice([6, 7]), "factors": {}}
    spec["factors"] = {k: spec[k] for k in ("cows", "grazed", "water", "mode", "guide_version")}
    spec.update(fixed)
    return spec


def herdmove_cmd(job: Path, spec: dict, py: str) -> list[str]:
    return [py, "tools/herd_move_trial.py", "--seeds", str(spec["seed"]), "--grazed", str(spec["grazed"]), "--cows", str(spec["cows"]),
            "--modes", spec["mode"], "--guide-version", str(spec["guide_version"]), "--water", spec["water"], "--jobs", "1",
            "--out", str(job / "hm"), "--fresh"]


def herdmove_judge(job: Path, spec: dict, rc: int) -> dict:
    p = job / "hm" / "results.json"
    failed = list((job / "hm" / "failed").glob("*.json")) if (job / "hm" / "failed").exists() else []
    if not p.exists() or not json.loads(p.read_text()):
        return {"status": "invalid", "metrics": {}, "flags": [f"{len(failed)} failed trial files"] if failed else [],
                "why": [f"no result (exit {rc})"]}
    r = json.loads(p.read_text())[0]
    if "error" in r:  # the trial itself crashed: not a result
        return {"status": "invalid", "metrics": {}, "flags": [], "why": ["trial raised: " + str(r["error"])[:200]]}
    m = {k: v for k, v in r.items() if _num(v)}
    flags = []
    if r.get("move_state") != "complete":
        flags.append(f"move ended {r.get('move_state')}")
    if r.get("truly_outside_new_at_end"):
        flags.append(f"{r['truly_outside_new_at_end']} cows outside the new fence at the end")
    if r.get("violations"):
        flags.append(f"{r['violations']} safety violations")
    if r.get("loose_longest_min", 0) > 240:
        flags.append(f"a cow loose for {r['loose_longest_min']} min")
    return {"status": "ok", "metrics": m, "flags": flags, "why": []}


def ocpower_spec(rng, n, **fixed):
    return {"kind": "ocpower", "n": n, "seed": rng.randrange(10**6), "trials": 150, "factors": {}, **fixed}


def ocpower_cmd(job: Path, spec: dict, py: str) -> list[str]:
    return [py, str(Path(__file__).with_name("ocjob.py")), str(job / "spec.json")]


def ocunit_cmd(job: Path, spec: dict, py: str) -> list[str]:
    fw = job / "fw"
    return ["bash", "-c", f"set -eo pipefail; cp -r \"$OPENCOLLAR_SRC/firmware\" {fw}; "
            f"ASAN_OPTIONS=detect_leaks=0 make -C {fw}/tests/host CC='cc -fsanitize=address,undefined -fno-omit-frame-pointer' test 2>&1 | tail -30"]


def ocunit_clean(job: Path):
    shutil.rmtree(job / "fw", ignore_errors=True)


PAIR_AXES = {  # axis: (levels, days, cows, extra base settings). The first level is the baseline.
    "gnss_mode": ([0, 1], 3, 30, {}), "motion": (["doppler", "track"], 3, 30, {}), "sigma_m": ([0.5, 1.5, 3, 6], 3, 30, {}),
    "level": ([1, 2, 3], 3, 30, {}), "zone_w": ([5, 15, 25, 50], 3, 30, {}), "response": (["normal", "poor"], 3, 30, {}),
    "batt_mah": ([1500, 3000, 5000], 12, 10, {"i_gnss": 25, "gnss_mode": 1}), "i_gnss": ([15, 25, 40], 12, 10, {"batt_mah": 3000, "gnss_mode": 1}),
    "report_min": ([5, 10, 15, 30], 8, 10, {"gnss_mode": 1}), "sf": ([7, 8, 9, 10], 2, 60, {"report_min": 5}),
    "tx_dbm_collar": ([14, 17, 20, 22], 2, 60, {"report_min": 5}), "pl_exp": ([2.5, 2.9, 3.3], 2, 60, {"report_min": 5}),
    "drop_every_h": ([48, 12, 3], 3, 30, {}), "bad_factor": ([2, 3, 6], 3, 30, {}),
    # how hard the herd pushes the fence: grass left, kind of cattle, how fast the audio escalates, which fence plan
    "biomass0": ([1.0, 0.6, 0.3], 3, 30, {}), "cattle": (["dry", "mixed", "yearlings", "pairs"], 3, 30, {}),
    "audio_scale": ([10, 5, 20], 3, 30, {}), "plan": (["strip", "static", "shift"], 3, 30, {}),
    # the cow's side of the cue: the poor/normal switch was found to change nothing (O69), so vary the real knobs
    "cow_assoc_mean": ([0.9, 0.7, 0.5], 3, 30, {}), "cow_weak_share": ([0.1, 0.3, 0.5], 3, 30, {}),
}
# axes about whether the fence holds animals: run them with hungry cattle, or no setting can show an effect (floor effect, O71)
PRESSURE_AXES = ("sigma_m", "gnss_mode", "zone_w", "level", "response", "audio_scale", "motion", "plan", "cattle", "biomass0",
                 "cow_assoc_mean", "cow_weak_share", "bad_factor", "drop_every_h")
BATTERY_AXES = ("batt_mah", "i_gnss", "report_min")
PAIR_RANCHES = ["demo", "nm-dry-cows", "live", "gps-poor", "radio-hilly", "collar-heltec-bench"]


# level timeout: measured about 6 s per cow-day at load 8, so 25 s per cow-day is margin
def pair_spec(rng, n, **fixed):
    axis = fixed.pop("axis", None) or sorted(PAIR_AXES)[n % len(PAIR_AXES)]  # rotates: every axis gets its turn
    levels, days, cows, extra = PAIR_AXES[axis]
    base = json.loads(json.dumps(CANARY))
    base.update(cows=cows, days=days, seed=rng.randrange(1, 10**6))
    base["factors"].update(extra, ranch=rng.choice(PAIR_RANCHES), season=rng.choice(BATTERY_WEATHER if axis in BATTERY_AXES else SEASONS + STRESS_WEATHER), plan="strip",
                           cattle=rng.choice(["dry", "dry", "mixed"]))
    base["factors"].update({"start_month": rng.choice([1, 4, 7, 10]), "origin": "34.3,-104.95",
                            "biomass0": rng.choice([0.6, 1.0])})
    if axis in PRESSURE_AXES:  # pressure on the fence: the paddock grazed down, fresh grass outside (O71; scaling the
        base["factors"]["grazed_inside"] = rng.choice([0.25, 0.4])  # grass everywhere took the pull away, audit A1)
    spec = {"kind": "pair", "n": n, "axis": axis, "levels": levels, "base": base, "cows": cows, "days": days,
            "level_timeout_s": int(900 + days * cows * 25), "factors": {"axis": axis, "ranch": base["factors"]["ranch"],
                                                                     "season": base["factors"]["season"]}}
    spec.update(fixed)
    return spec


def pair_cmd(job: Path, spec: dict, py: str) -> list[str]:
    return [py, str(Path(__file__).with_name("pairjob.py")), str(job / "spec.json")]


PAIR_METRICS = ("mah_used_per_cow_day", "mah_solar_per_cow_day", "containment", "escapes_per_cow_day", "pulses_per_cow_day", "audio_cues_per_cow_day", "soc_min", "soc_mean",
                "violations_n", "events_dropped", "stim_faults", "safe", "on_latest")


def pair_judge(job: Path, spec: dict, rc: int) -> dict:
    p = job / "result.json"
    if not p.exists():
        return {"status": "invalid", "metrics": {}, "flags": [], "why": [f"no result.json (exit {rc})"]}
    d = json.loads(p.read_text())
    bad = {lv: v["why"] for lv, v in d["levels"].items() if v["status"] != "ok"}
    if bad:
        return {"status": "invalid", "metrics": {}, "flags": [], "why": [f"level {lv}: {w}" for lv, w in list(bad.items())[:3]]}
    m, flags, known = {}, [], []
    for lv, v in d["levels"].items():
        for k in PAIR_METRICS:
            if _num(v["metrics"].get(k)):
                m[f"{k}@{lv}"] = v["metrics"][k]
        for x in v["flags"]:
            if "safety violations" in x and lv == "track" or x.startswith("stim_faults"):
                known.append(f"@{lv}: {x}")
            else:
                flags.append(f"@{lv}: {x}")
    return {"status": "ok", "metrics": m, "flags": flags, "why": [], "known": known}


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
    Kind("sim", sim_spec, sim_cmd, sim_judge, sim_clean, weight=20, timeout=3 * 3600, rss_gb=3.0),
    Kind("pair", pair_spec, pair_cmd, pair_judge, noop_clean, weight=55, timeout=4 * 3600, rss_gb=3.0, slots=2),
    Kind("compare", compare_spec, compare_cmd, compare_judge, compare_clean, weight=12, timeout=2 * 3600, rss_gb=2.0,
         needs=("opencollar",)),
    Kind("engine", engine_spec, engine_cmd, engine_judge, engine_clean, weight=5, timeout=3 * 3600, rss_gb=6.0,
         slots=1, needs=("docker",)),
    Kind("herdmove", herdmove_spec, herdmove_cmd, herdmove_judge, weight=3, timeout=2 * 3600, rss_gb=4.0, slots=1,
         needs=("docker",)),
    # regression kinds: scheduled every N jobs, not drawn at random
    Kind("pytest", _plain_spec("pytest"), pytest_cmd, exit_judge, every=100, timeout=2400, rss_gb=4.0, slots=1, needs=("docker",)),
    Kind("ocpower", ocpower_spec, ocpower_cmd, exit_judge, every=60, timeout=900, needs=("opencollar",)),
    Kind("ocunit", _plain_spec("ocunit"), ocunit_cmd, exit_judge, ocunit_clean, every=150, timeout=1200, needs=("opencollar",)),
    Kind("fuzz", fuzz_spec, fuzz_cmd, exit_judge, every=40, timeout=1200),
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
