#!/usr/bin/env python3
"""Sort every finished lab job into one bucket, for an audit. Read-only on the lab's records.

    python tools/lab/triage.py [runs/lab]

Writes <out>/audit/: triaged.csv (one row per job, with its bucket and its pair base conditions), buckets.md
(counts and examples) and SHA256 (the jobs.jsonl these came from). Rules explained in
docs/research/lab-audit-brief-2026-12-07.md.
"""
import collections
import csv
import glob
import hashlib
import json
import pathlib
import sys

BUCKETS = {  # bucket -> (use the numbers?, what it is)
    "clean": ("yes", "finished, judged ok, nothing flagged"),
    "F1-track-pulses-standing": ("yes", "safety monitor: pulse on a standing animal (track motion mode), O64"),
    "F2-short-audio": ("yes", "safety monitor: pulse before the configured audio time; likely config not yet on the collar"),
    "F3-stim-fault": ("yes", "collar reported a stimulus fault; nearly all had pulse_fault injected, O66"),
    "F4-fwasan-abort": ("no", "sanitizer build of the firmware tests aborts, O63"),
    "F5-fuzz-indexerror": ("yes", "decode_fence_blob raises IndexError on bad input, O65"),
    "F6-low-containment": ("yes", "cows spent real time outside; the few informative runs, worth reading"),
    "F7-compare-low-inside": ("check", "compare: an arm kept the herd inside less than the flag line (10% or more)"),
    "flag-other": ("check", "flagged, no bucket"),
    "H1-fence-plan-size": ("no", "harness: fence plan sized for the default paddock"),
    "H2-herdmove-crash": ("no", "the herd-move trial tool crashed at the older commit"),
    "H3-cut-short": ("no", "ran fewer sim hours than asked (first 32 jobs, while the lab was being built)"),
    "H4-fault-args": ("no", "harness: injected fault names a collar the ranch run does not have; run refused"),
    "H5-timeout-killed": ("no", "timed out or killed before a result"),
    "H6-compare-herd-outside": ("no", "compare: an arm had under 10% of cow-time inside; judged ok, but suspect setup"),
    "invalid-other": ("no", "invalid, no bucket"),
}


def violation_kinds(job_dir: pathlib.Path) -> set:
    kinds = set()
    for p in glob.glob(str(job_dir / "**" / "summary.json"), recursive=True):
        try:
            kinds |= {v["kind"] for v in json.load(open(p)).get("violations") or []}
        except (OSError, ValueError):
            pass
    return kinds


def bucket(r: dict, job_dir: pathlib.Path) -> str:
    why, flags, m = " ".join(r.get("why") or []), " ".join(r.get("flags") or []), r.get("metrics") or {}
    if r["status"] != "ok":
        if "default paddock" in why:
            return "H1-fence-plan-size"
        if r["kind"] == "herdmove":
            return "H2-herdmove-crash"
        if why.startswith("asked"):
            return "H3-cut-short"
        if "--fault/--outage" in r.get("tail", ""):
            return "H4-fault-args"
        if "timed out" in why or "timed out" in r.get("tail", "") or "exit -" in why:
            return "H5-timeout-killed"
        return "invalid-other"
    if r["kind"] == "compare" and min(m.get("fencecraft_inside", 1), m.get("opencollar_inside", 1)) < 0.1:
        return "H6-compare-herd-outside"
    if r["kind"] == "fwasan" and flags:
        return "F4-fwasan-abort"
    if r["kind"] == "fuzz" and flags:
        return "F5-fuzz-indexerror"
    if r["kind"] in ("sim", "pair") and "violation" in flags:
        kinds = violation_kinds(job_dir)
        if "pulse_on_standing_animal" in kinds:
            return "F1-track-pulses-standing"
        if kinds == {"pulse_without_full_audio"}:
            return "F2-short-audio"
        return "flag-other"
    if "stim_faults" in flags:
        return "F3-stim-fault"
    if "containment" in flags:
        return "F6-low-containment"
    if r["kind"] == "compare" and flags:
        return "F7-compare-low-inside"
    return "flag-other" if flags else "clean"


def main():
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "runs/lab")
    raw = (out / "jobs.jsonl").read_bytes()
    jobs = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    audit = out / "audit"
    audit.mkdir(exist_ok=True)
    rows, found = [], collections.defaultdict(list)
    for r in jobs:
        job_dir = out / "jobs" / r["id"]
        b = bucket(r, job_dir)
        found[b].append(r)
        base = {}
        if r["kind"] == "pair":  # the base conditions are only in the job's spec, not in jobs.jsonl
            try:
                base = json.loads((job_dir / "spec.json").read_text())["base"]["factors"]
            except (OSError, ValueError, KeyError):
                pass
        rows.append({"bucket": b, "use": BUCKETS[b][0], "kind": r["kind"], "id": r["id"], "status": r["status"],
                     "commit": r["commit"], "flags": " | ".join(r.get("flags") or [])[:200],
                     "why": " | ".join(r.get("why") or [])[:200], "factors": json.dumps(r.get("factors") or {}),
                     "pair_base": json.dumps(base) if base else "", "metrics": json.dumps(r.get("metrics") or {})})
    rows.sort(key=lambda x: (x["bucket"], x["kind"], x["id"]))
    with open(audit / "triaged.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    lines = [f"# {len(jobs)} jobs by bucket", "", "| bucket | jobs | use numbers | what | examples |", "|---|---|---|---|---|"]
    for b, (use, what) in BUCKETS.items():
        if found[b]:
            lines.append(f"| {b} | {len(found[b])} | {use} | {what} | {', '.join(r['id'] for r in found[b][:3])} |")
    (audit / "buckets.md").write_text("\n".join(lines) + "\n")
    (audit / "SHA256").write_text(hashlib.sha256(raw).hexdigest() + "  jobs.jsonl\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
