"""A deploy restarts the engine; the simulated collars must keep running unless what they run has changed."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VPS = ROOT / "deploy" / "vps"


def unit_values(unit, key):
    return [v for line in (VPS / unit).read_text().splitlines() if line.startswith(key + "=")
            for v in line.split("=", 1)[1].split()]


@pytest.mark.parametrize("unit", ["open-pasture-sim.service", "open-pasture-agent.service"])
def test_restarting_the_engine_does_not_restart_the_ranch(unit):
    for key in ("Requires", "BindsTo", "PartOf"):  # each one passes an engine restart on
        assert "open-pasture-engine.service" not in unit_values(unit, key)
    assert "open-pasture-engine.service" in unit_values(unit, "After")


def sim_hash(code):
    return subprocess.run(["sh", str(code / "deploy/vps/sim-hash.sh"), str(code)], capture_output=True, text=True,
                          check=True).stdout


@pytest.fixture
def code(tmp_path):
    for part in ("sim/opsim", "sim/ranches", "firmware/common", "firmware/sim", "tools/opcodec", "server/engine",
                 "base/agent", "app/web", "deploy/vps"):
        shutil.copytree(ROOT / part, tmp_path / part, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("pyproject.toml", "firmware/CMakeLists.txt"):
        shutil.copy(ROOT / name, tmp_path / name)
    return tmp_path


@pytest.mark.parametrize("path", [
    "sim/opsim/run.py", "sim/ranches/demo.toml", "tools/opcodec/__init__.py", "firmware/CMakeLists.txt",
    "pyproject.toml", "deploy/vps/open-pasture-sim.service"])
def test_the_sim_restarts_when_what_it_runs_changes(code, path):
    before = sim_hash(code)
    with open(code / path, "a") as f:
        f.write("\n# changed\n")
    assert sim_hash(code) != before


@pytest.mark.parametrize("path", [
    "server/engine/db.py", "server/engine/schema.sql", "base/agent/core.py", "app/web/app.js",
    "deploy/vps/open-pasture-engine.service"])
def test_the_sim_keeps_running_through_other_changes(code, path):
    before = sim_hash(code)
    with open(code / path, "a") as f:
        f.write("\n# changed\n")
    (code / "sim/opsim/__pycache__").mkdir()
    (code / "sim/opsim/__pycache__/run.cpython-312.pyc").write_bytes(b"cache")
    assert sim_hash(code) == before


def test_the_installer_uses_that_hash():
    assert "sim-hash.sh" in (VPS / "install.sh").read_text()
