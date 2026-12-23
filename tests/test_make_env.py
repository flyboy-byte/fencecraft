"""Exercise the first-ranch setup script without using a real ranch's credentials."""
import os
import shutil
import subprocess
from pathlib import Path


def test_make_env_retry(tmp_path):
    script = tmp_path / "make-env.sh"
    shutil.copy(Path(__file__).parents[1] / "deploy" / script.name, script)
    config = tmp_path / ".env"
    tools = tmp_path / "bin"
    tools.mkdir()
    for command in ("dirname", "cat", "ln", "mktemp", "rm"):
        (tools / command).symlink_to(shutil.which(command))

    def run(path):
        return subprocess.run([script], env={**os.environ, "PATH": str(path)}, capture_output=True, text=True)

    absent = run(tools)
    assert absent.returncode and "Python 3" in absent.stderr
    assert not config.exists()
    python = tools / "python3"
    for failure in ("exit 1", "exit 0"):
        python.write_text(f"#!/bin/sh\n{failure}\n")
        python.chmod(0o755)
        assert run(tools).returncode
        assert not config.exists()

    assert run(os.environ["PATH"]).returncode == 0
    original = config.read_text()
    values = dict(line.split("=", 1) for line in original.splitlines() if line.startswith("OP_"))
    keys = ["OP_PASSWORD", "OP_AGENT_TOKEN", "OP_SECRET", "OP_DB_PASSWORD"]
    assert all(values[key] for key in keys)
    assert config.stat().st_mode & 0o777 == 0o600
    assert run(os.environ["PATH"]).returncode
    assert config.read_text() == original
