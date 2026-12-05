"""tools/trial_jobs.py: a trial never loses a finished run, and a rerun carries on (2026-12-04)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from trial_jobs import job_name, run_jobs  # noqa: E402


def worker(s: dict) -> dict:
    with open(s["calls"], "a") as f:
        f.write(f"{s['seed']}\n")
    if s["seed"] == int(Path(s["flaky"]).read_text() or -1):
        raise RuntimeError(f"seed {s['seed']} broke")
    return {"seed": s["seed"], "value": s["seed"] * 10}


def test_a_failure_keeps_the_others_and_a_rerun_carries_on(tmp_path):
    calls, flaky = tmp_path / "calls", tmp_path / "flaky"
    flaky.write_text("2")
    jobs = [{"seed": s, "calls": str(calls), "flaky": str(flaky)} for s in (1, 2, 3)]
    out = tmp_path / "out"
    got = run_jobs(out, jobs, worker, workers=2)
    assert sorted(r["seed"] for r in got) == [1, 3] and all(r["code"] for r in got)
    saved = json.loads((out / "results.json").read_text())
    assert any("error" in r and "seed 2 broke" in r["error"] for r in saved)
    assert (out / "failed" / f"{job_name(jobs[1])}.json").exists()

    flaky.write_text("")  # fixed: only the failed run goes again
    calls.write_text("")
    got = run_jobs(out, jobs, worker, workers=2)
    assert calls.read_text().split() == ["2"]
    assert [r["seed"] for r in got] == [1, 2, 3]
    assert not any("error" in r for r in json.loads((out / "results.json").read_text()))
    assert not list((out / "failed").glob("*.json"))

    calls.write_text("")  # a changed setting is a new run, never an old result
    changed = [j | {"extra": 1} for j in jobs[:1]]
    run_jobs(out, changed, worker, workers=1)
    assert calls.read_text().split() == ["1"]

    calls.write_text("")
    run_jobs(out, jobs, worker, workers=2, fresh=True)
    assert sorted(calls.read_text().split()) == ["1", "2", "3"]


def test_an_edited_input_file_or_a_new_library_is_a_new_job(tmp_path, monkeypatch):
    """Codex #68 P1: the same ranch path edited from 40 to 300 cows kept the old result."""
    import trial_jobs

    ranch, calls = tmp_path / "r.toml", tmp_path / "calls"
    ranch.write_text("cows = 40\n")
    jobs = [{"seed": 1, "ranch": str(ranch), "calls": str(calls), "flaky": str(tmp_path / "none")}]
    (tmp_path / "none").write_text("")
    out = tmp_path / "out"
    first = run_jobs(out, jobs, worker, workers=1)
    assert first[0]["inputs"] == {str(ranch): trial_jobs._file_hash(ranch)} and first[0]["binary"]
    calls.write_text("")
    run_jobs(out, jobs, worker, workers=1)
    assert calls.read_text() == ""  # unchanged: kept
    ranch.write_text("cows = 300\n")
    run_jobs(out, jobs, worker, workers=1)
    assert calls.read_text().split() == ["1"]  # same path, new content: run again
    calls.write_text("")
    monkeypatch.setattr(trial_jobs, "binary_id", lambda: "rebuilt")
    run_jobs(out, jobs, worker, workers=1)
    assert calls.read_text().split() == ["1"]  # a rebuilt simulator: run again


def test_python_only_revision_change_invalidates_cached_results(tmp_path, monkeypatch):
    import trial_jobs

    calls = tmp_path / "calls"
    flaky = tmp_path / "flaky"
    flaky.write_text("")
    out = tmp_path / "out"
    jobs = [{"seed": 1, "calls": str(calls), "flaky": str(flaky)}]
    monkeypatch.setattr(trial_jobs, "code_version", lambda: "initial")
    first = run_jobs(out, jobs, worker, workers=1)[0]
    monkeypatch.setattr(trial_jobs, "code_version", lambda: "python-change")
    second = run_jobs(out, jobs, worker, workers=1)[0]
    assert calls.read_text().split() == ["1", "1"]
    assert first["job"] != second["job"]
    assert (out / "done" / f"{first['job']}.json").is_file()
