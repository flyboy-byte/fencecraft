"""Run a trial's jobs so that nothing finished is ever lost (2026-12-04, after a crash lost a whole v7 trial).

Each job's result is written to `<out>/done/<name>.json` the moment it finishes. A job that raises is written to
`<out>/failed/<name>.json` with its error, and the others carry on. Started again with the same `--out`, a job whose
result is already in `done/` is kept, not run again; failed and missing ones run. `results.json` holds every result so
far after each job. A job's name comes from what it runs on: its settings, the content of the input files they name
(ranch `.toml`, weather `.csv`), the simulator library's bytes, and the source revision. A changed input is a new job.
Each result records those identities; old results stay on disk under their earlier names.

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


INPUT_SUFFIXES = (".toml", ".csv")  # a setting naming one of these is an input: its content is part of the key


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def input_hashes(settings: dict) -> dict:
    """The content of every input file the settings name (in a list too), by path."""
    found = {}

    def visit(v):
        if isinstance(v, str) and v.endswith(INPUT_SUFFIXES) and Path(v).is_file():
            found[v] = _file_hash(Path(v))
        elif isinstance(v, dict):
            for x in v.values():
                visit(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                visit(x)
    for k, v in settings.items():
        if k != "work":
            visit(v)
    return found


def binary_id() -> str:
    """Fingerprint the native library the runs load."""
    try:
        from opsim.native import find_lib
        return _file_hash(Path(find_lib()))
    except (ImportError, FileNotFoundError):
        return "none"


def job_name(settings: dict, *, code: str | None = None, binary: str | None = None,
             inputs: dict | None = None) -> str:
    """Readable and unique: the main settings, then their fingerprint."""
    s = {k: v for k, v in settings.items() if k not in ("work", "_job_name")}
    head = "-".join(f"{k[0]}{s[k]}" for k in NAME_KEYS if k in s and s[k] is not None)
    key = {"settings": s, "inputs": input_hashes(s) if inputs is None else inputs,
           "binary": binary_id() if binary is None else binary, "code": code_version() if code is None else code}
    digest = hashlib.sha256(json.dumps(key, sort_keys=True, default=str).encode()).hexdigest()[:10]
    return f"{head}-{digest}" if head else digest


def code_version() -> str:
    """Identify the source revision and any local changes that can affect a run."""
    root = Path(__file__).resolve().parents[1]
    try:
        git = ["git", "-C", str(root)]
        head = subprocess.check_output([*git, "rev-parse", "HEAD"]).decode().strip()
        diff = subprocess.check_output([*git, "diff", "--binary", "--no-ext-diff", "HEAD"])
        sources = ("sim", "server", "base", "tools", "firmware")
        added = subprocess.check_output([*git, "ls-files", "-z", "--others", "--exclude-standard", "--", *sources])
        if not diff and not added:
            return head
        local = hashlib.sha256(diff)
        for name in sorted(added.decode(errors="surrogateescape").split("\0")[:-1]):
            local.update(name.encode(errors="surrogateescape") + b"\0")
            local.update(bytes.fromhex(_file_hash(root / name)))
        return f"{head}+{local.hexdigest()[:12]}"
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
    code, binary = code_version(), binary_id()
    named, inputs_by_name = {}, {}
    for job in jobs:
        inputs = input_hashes(job)
        name = job_name(job, code=code, binary=binary, inputs=inputs)
        named[name] = job
        inputs_by_name[name] = inputs
    if fresh:
        for f in [*done_dir.glob("*.json"), *failed_dir.glob("*.json")]:
            f.unlink()
    results = {}
    for name in named:
        f = done_dir / f"{name}.json"
        if code != "unknown" and f.exists():
            results[name] = json.loads(f.read_text())
    todo = [n for n in named if n not in results]
    if results:
        print(f"kept {len(results)} finished run(s) from {done_dir}; running {len(todo)}", flush=True)

    def save_all():
        failed = [json.loads(f.read_text()) for f in sorted(failed_dir.glob("*.json")) if f.stem in named
                  and f.stem not in results]
        _write(out / "results.json", [results[n] for n in named if n in results] + failed)

    if todo:
        with ProcessPoolExecutor(workers) as pool:
            futures = {pool.submit(worker, named[n] | {"_job_name": n}): n for n in todo}
            for fut in as_completed(futures):
                name = futures[fut]
                try:
                    result = fut.result()
                    inputs = inputs_by_name[name]
                    if input_hashes(named[name]) != inputs:
                        raise RuntimeError("study inputs changed while the job was running")
                    result |= {"job": name, "code": code, "binary": binary, "inputs": inputs}
                    _write(done_dir / f"{name}.json", result)
                    results[name] = result
                    (failed_dir / f"{name}.json").unlink(missing_ok=True)
                except Exception as e:  # noqa: BLE001 - recorded with its traceback, and the others go on
                    _write(failed_dir / f"{name}.json", {"job": name, "settings": named[name],
                                                         "error": f"{type(e).__name__}: {e}",
                                                         "traceback": traceback.format_exc()})
                    print(f"run {name} failed: {type(e).__name__}: {e}", flush=True)
                save_all()
    save_all()
    return [results[n] for n in named if n in results]
