"""tools/overnight.py: the plumbing (resume, failure folders, report) with fake jobs, and the calibrate fence-seed default."""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("overnight", ROOT / "tools" / "overnight.py")
ov = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ov)


def ns(out, **kw):
    return argparse.Namespace(out=str(out), workers=2, snapshot=False, **kw)


def test_jobs_are_resumable_and_failures_keep_their_folder(tmp_path):
    run = ov.Run(ns(tmp_path), "ablation")
    ok = {"id": "a", "cmd": [sys.executable, "-c", "print(1)"], "timeout_s": 30, "meta": {"arm": "x"}}
    bad = {"id": "b", "cmd": [sys.executable, "-c", "import sys; print('boom'); sys.exit(3)"], "timeout_s": 30}
    run.go([ok, bad])
    recs = {r["id"]: r for r in ov.records(tmp_path)}
    assert recs["a"]["rc"] == 0 and "kept" not in recs["a"]
    assert recs["b"]["rc"] == 3 and "boom" in (Path(recs["b"]["kept"]) / "log.txt").read_text()
    assert json.loads((tmp_path / "jobs" / "b" / "job.json").read_text())["cmd"][0] == sys.executable
    again = ov.Run(ns(tmp_path), "ablation")
    again.go([ok, bad])
    assert len(ov.records(tmp_path)) == 2  # nothing ran twice


def test_a_timeout_is_a_result(tmp_path):
    run = ov.Run(ns(tmp_path), "ablation")
    run.go([{"id": "t", "cmd": [sys.executable, "-c", "import time; time.sleep(30)"], "timeout_s": 1}])
    assert ov.records(tmp_path)[0]["rc"] == -9


def test_ablation_report_pairs_by_seed(tmp_path):
    run = ov.Run(ns(tmp_path), "ablation")
    rows = []
    for s in (1, 2):
        for arm in ov.ARMS:
            rows.append({"id": f"{arm}{s}", "rc": 0, "arm": arm, "seed": s, "containment": 0.9 if arm == "alone" else 1.0,
                         "escapes": 4, "pulses": 1, "audio_cues": 2, "violations": 0})
    rows.append({"id": "bad", "rc": 0, "arm": "both", "seed": 3, "status": "invalid", "why": "no summary.json", "kept": "x"})
    (run.dir / "results.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    ov.report(argparse.Namespace(dir=str(run.dir)))
    text = (run.dir / "report.md").read_text()
    assert "2 seeds completed every arm" in text and "| alone | 0.9" in text and "no summary.json" in text


def test_calibrate_fence_seeds_follow_seed(monkeypatch, tmp_path):
    sys.path.insert(0, str(ROOT / "sim"))
    from opsim.cattle import calibrate
    seen = []

    def fake(a):
        seen.append(a.fence_seeds)
        return [("B3", "x", 1.0, 0, 1, True)]
    monkeypatch.setattr(calibrate, "fence_runs", fake)
    for argv in (["--skip-behaviour", "--fence"], ["--skip-behaviour", "--fence", "--seed", "2"],
                 ["--skip-behaviour", "--fence", "--seed", "2", "--fence-seeds", "9"]):
        try:
            calibrate.main(argv + ["--out", str(tmp_path / str(len(seen)))])
        except SystemExit:
            pass
    assert seen == [[1, 2, 3], [2, 3, 4], [9]]
