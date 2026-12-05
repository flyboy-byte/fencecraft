"""ship.sh's steps on the box, with the box stubbed out: a dead service or a silent base is not a deploy."""
import os
import subprocess
from pathlib import Path

import pytest

SHIP = Path(__file__).resolve().parents[1] / "deploy" / "vps" / "ship.sh"


@pytest.mark.parametrize("dead,online,ok", [("", "true", True), ("agent", "true", False), ("", "false", False)])
def test_a_deploy_is_logged_only_when_it_works(tmp_path, dead, online, ok):
    body = SHIP.read_text().split("<<'REMOTE'\n", 1)[1].split("\nREMOTE", 1)[0]
    stubs, home = tmp_path / "bin", tmp_path / "home"
    (home / "open-pasture/deploy/vps").mkdir(parents=True)
    (home / "security").mkdir()
    (home / "open-pasture/deploy/vps/install.sh").write_text("echo RESULT installed\n")
    stubs.mkdir()
    for name, script in {
        "sudo": f'echo "$@" >> {tmp_path}/sudo.log; case "$1" in tee) cat >/dev/null;; stat) echo 1;; esac',
        "cat": 'case "$1" in /opt/*) echo abc1234;; *) exec /bin/cat "$@";; esac',
        "systemctl": f'case "$*" in *is-active*{dead or "nothing"}*) exit 3;; esac',
        "curl": f'echo \'{{"base": {{"online": {online}}}}}\'',
        "sleep": ":",
    }.items():
        (stubs / name).write_text("#!/bin/sh\n" + script + "\n")
        (stubs / name).chmod(0o755)
    env = {**os.environ, "HOME": str(home), "PATH": f"{stubs}:{os.environ['PATH']}"}
    run = subprocess.run(["bash", "-s", "--", "abc1234", "note"], input=body, text=True, env=env, capture_output=True)
    assert (run.returncode == 0) is ok, run.stderr
    assert (home / "security/hardening-log.md").exists() is ok
    assert ("tail -n +4" in (tmp_path / "sudo.log").read_text()) is ok  # old copies are pruned only after success
