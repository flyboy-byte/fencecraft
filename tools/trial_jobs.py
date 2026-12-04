"""Run a trial's jobs so that nothing finished is ever lost (2026-12-04, after a crash lost a whole v7 trial).

Each job's result is written to `<out>/done/<name>.json` the moment it finishes. A job that raises is written to
`<out>/failed/<name>.json` with its error, and the others carry on. Started again with the same `--out`, a job whose
result is already in `done/` is kept, not run again; failed and missing ones run. `results.json` holds every result so
far after each job. A job's name comes from its settings, so a changed setting is a new job, never a stale result.
A changed code is not a changed setting: each result records the commit it ran on, and a rerun says which kept results
came from other code (use a new --out or --fresh when the change matters to them).

    results = run_jobs(out, jobs, worker, workers=4)   # jobs: list of settings dicts; worker(settings) -> dict
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

NAME_KEYS = ("mode", "guide_version", "grazed", "water", "seed")  # readable part of the name, when present


def job_name(settings: dict) -> str:
    """Readable and unique: the main settings, then a hash of all of them."""
    s = {k: v for k, v in settings.items() if k != "work"}
    head = "-".join(f"{k[0]}{s[k]}" for k in NAME_KEYS if k in s and s[k] is not None)
    digest = hashlib.sha256(json.dumps(s, sort_keys=True, default=str).encode()).hexdigest()[:10]
    return f"{head}-{digest}" if head else digest


def code_version() -> str:
    """The commit the trial runs on, with "+changes" when the working tree differs from it."""
    root = Path(__file__).resolve().parents[1]
    try:
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True).stdout.strip()
        return head + ("+changes" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _write(path: Path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, default=str))
    tmp.replace(path)


def run_jobs(out: Path, jobs: list[dict], worker, workers: int = 4, fresh: bool = False) -> list[dict]:
    """Run what isn't done yet; return every result (done ones from disk first). `fresh` forgets earlier results."""
    done_dir, failed_dir = out / "done", out / "failed"
    done_dir.mkdir(parents=True, exist_ok=True)
    failed_dir.mkdir(parents=True, exist_ok=True)
    named = {job_name(j): j for j in jobs}
    if fresh:
        for f in [*done_dir.glob("*.json"), *failed_dir.glob("*.json")]:
            f.unlink()
    results = {}
    for name in named:
        f = done_dir / f"{name}.json"
        if f.exists():
            results[name] = json.loads(f.read_text())
    todo = [n for n in named if n not in results]
    code = code_version()
    if results:
        print(f"kept {len(results)} finished run(s) from {done_dir}; running {len(todo)}", flush=True)
        other = sorted(n for n, r in results.items() if r.get("code") != code)
        if other:
            print(f"note: {len(other)} kept run(s) ran on other code than {code}: {', '.join(other)}", flush=True)

    def save_all():
        failed = [json.loads(f.read_text()) for f in sorted(failed_dir.glob("*.json")) if f.stem in named
                  and f.stem not in results]
        _write(out / "results.json", [results[n] for n in named if n in results] + failed)

    if todo:
        with ProcessPoolExecutor(workers) as pool:
            futures = {pool.submit(worker, named[n]): n for n in todo}
            for fut in as_completed(futures):
                name = futures[fut]
                try:
                    results[name] = fut.result() | {"job": name, "code": code}
                    _write(done_dir / f"{name}.json", results[name])
                    (failed_dir / f"{name}.json").unlink(missing_ok=True)
                except Exception as e:  # noqa: BLE001 - recorded with its traceback, and the others go on
                    _write(failed_dir / f"{name}.json", {"job": name, "settings": named[name],
                                                         "error": f"{type(e).__name__}: {e}",
                                                         "traceback": traceback.format_exc()})
                    print(f"run {name} failed: {type(e).__name__}: {e}", flush=True)
                save_all()
    save_all()
    return [results[n] for n in named if n in results]
