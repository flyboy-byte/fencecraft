"""The scoreboard records misses and refuses misleading comparisons; it never changes target bands."""

import json
import subprocess
import sys


def test_smoke_has_provenance_and_comparison_but_no_realism_claim(tmp_path):
    base = [sys.executable, "-m", "opsim.score", "--smoke", "--seeds", "2"]
    a, b = tmp_path / "a", tmp_path / "b"
    subprocess.run(base + ["--out", str(a)], check=True, capture_output=True)
    subprocess.run(
        base + ["--out", str(b), "--compare", str(a / "score.json")],
        check=True,
        capture_output=True,
    )
    got = json.loads((b / "score.json").read_text())
    assert got["configuration"]["profile"] == "smoke"
    assert got["provenance"]["source_sha256"]
    assert len(got["comparison"]) == 2 and all(r["pass"] for r in got["rows"])
    assert all(r["id"].startswith("SMOKE") for r in got["rows"])
    assert "no animal realism" in (b / "score.md").read_text()
    wrong = subprocess.run(
        base
        + [
            "--out",
            str(tmp_path / "c"),
            "--compare",
            str(a / "score.json"),
            "--seeds",
            "3",
        ],
        capture_output=True,
    )
    assert wrong.returncode == 2 and b"different configuration" in wrong.stderr
    assert subprocess.run(base + ["--out", str(a)], capture_output=True).returncode == 2


def test_reference_data_is_explicit_and_nonfinite_results_remain_misses():
    from opsim.score import clean

    assert clean({"value": float("nan"), "pass": False}) == {
        "value": None,
        "pass": False,
    }
    result = subprocess.run(
        [sys.executable, "-m", "opsim.score", "--sets", "E"], capture_output=True
    )
    assert result.returncode == 2 and b"explicit --real" in result.stderr
