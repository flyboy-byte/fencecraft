"""Each successful backup must remain its own recoverable snapshot, even within the same second."""
import os
import shutil
import subprocess
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from test_engine import T0, Feed, app, login, square  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("docker"), reason="Docker required for matching PostgreSQL clients")
def test_same_second_backups_keep_separate_restorable_snapshots(app, postgres, tmp_path):
    real_docker = shutil.which("docker")
    if subprocess.run([real_docker, "info"], capture_output=True).returncode:
        pytest.skip("Docker unavailable for matching PostgreSQL clients")
    headers, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0))
    assert app.post("/api/collars/1000", headers=headers, json={"name": "Daisy", "notes": "first snapshot"}).status_code == 200
    pad = app.post("/api/paddocks", headers=headers,
                   json={"name": "North", "inclusion": square()}).json()["id"]
    version = app.post(f"/api/paddocks/{pad}/send", headers=headers,
                       json={"accept_warnings": True}).json()["version"]
    tools = tmp_path / "bin"
    tools.mkdir()
    # Replace only the Compose transport. Use real PostgreSQL clients from the same image as the test server.
    docker = tools / "docker"
    docker.write_text("#!/usr/bin/env python3\nimport os\n"
                      "binary = os.environ['TEST_DOCKER_BINARY']\n"
                      "os.execv(binary, [binary, 'run', '--rm', '--network', 'host', 'openpasture-db', "
                      "'pg_dump', '-Fc', '--dbname', os.environ['TEST_BACKUP_DSN']])\n")
    docker.chmod(0o755)
    date = tools / "date"
    date.write_text("#!/bin/sh\nprintf '20261212-000000\\n'\n")
    date.chmod(0o755)
    env = {**os.environ, "PATH": f"{tools}:{os.environ['PATH']}", "TEST_BACKUP_DSN": app.settings.db, "TEST_DOCKER_BINARY": real_docker}
    folder = tmp_path / "backups"

    def backup():
        result = subprocess.run([str(ROOT / "deploy/backup.sh"), str(folder)], env=env,
                                check=True, capture_output=True, text=True)
        return Path(result.stdout.strip())

    first = backup()
    assert app.post("/api/collars/1000", headers=headers, json={"notes": "second snapshot"}).status_code == 200
    second = backup()
    assert first != second, "the later backup overwrote the earlier recovery copy"
    assert first.exists() and second.exists()
    assert first.stat().st_mode & 0o777 == second.stat().st_mode & 0o777 == 0o600
    assert not list(folder.glob("*.part"))
    with second.open("rb") as dump:
        subprocess.run([real_docker, "run", "--rm", "-i", "openpasture-db", "pg_restore", "--list"],
                       stdin=dump, check=True, capture_output=True)

    restored = "restore_" + uuid.uuid4().hex[:10]
    with psycopg.connect(postgres, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(restored)))
        try:
            dsn = make_conninfo(postgres, dbname=restored)
            with first.open("rb") as dump:
                subprocess.run([real_docker, "run", "--rm", "--network", "host", "-i", "openpasture-db", "pg_restore",
                                "--exit-on-error", "--no-owner", "--no-acl", "--dbname", dsn],
                               stdin=dump, check=True, capture_output=True)
            with psycopg.connect(dsn) as conn:
                assert conn.execute("SELECT name, notes FROM ranch_live.collar WHERE id=1000").fetchone() == ("Daisy", "first snapshot")
                assert conn.execute("SELECT paddock_id FROM ranch_live.fence WHERE version=%s", (version,)).fetchone() == (pad,)
                assert conn.execute("SELECT name FROM ranch_live.paddock WHERE id=%s", (pad,)).fetchone() == ("North",)
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(restored)))


def test_failed_dump_removes_partial_file_without_touching_existing_backup(tmp_path):
    tools, folder = tmp_path / "bin", tmp_path / "backups"
    tools.mkdir()
    folder.mkdir()
    good = folder / "existing.dump"
    good.write_bytes(b"earlier complete snapshot")
    docker = tools / "docker"
    docker.write_text("#!/bin/sh\nprintf 'incomplete dump'\nexit 9\n")
    docker.chmod(0o755)
    result = subprocess.run([str(ROOT / "deploy/backup.sh"), str(folder)],
                            env={**os.environ, "PATH": f"{tools}:{os.environ['PATH']}"}, capture_output=True)
    assert result.returncode != 0
    assert good.read_bytes() == b"earlier complete snapshot"
    assert list(folder.glob("*.dump")) == [good]
    assert not list(folder.glob("*.part"))


def test_vps_backup_block_uses_private_unique_files_and_never_runs_install(tmp_path):
    tools, folder = tmp_path / "bin", tmp_path / "backups"
    tools.mkdir()
    folder.mkdir()
    # Only the backup prefix is exercised. Never evaluate the real env-file command or install/services block.
    sudo = tools / "sudo"
    sudo.write_text("""#!/usr/bin/env python3
import os, sys
from pathlib import Path
if sys.argv[1:3] == ['-u', 'pasture']:
    import time
    folder = Path(os.environ['TEST_BACKUP_FOLDER'])
    end = time.monotonic() + 2
    while not (parts := list(folder.glob('*.part'))):
        if time.monotonic() > end:
            sys.exit(10)
        time.sleep(.01)
    if any(p.stat().st_mode & 0o777 != 0o600 for p in parts):
        sys.exit(11)
    if os.environ.get('TEST_DUMP_FAIL'):
        sys.exit(12)
    sys.stdout.write('synthetic archive bytes')
else:
    os.execvp(sys.argv[1], sys.argv[1:])
""")
    sudo.chmod(0o755)
    for name, body in (("date", "printf '20261212T000000Z\\n'"), ("pg_restore", "exit 0")):
        path = tools / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)
    source = (ROOT / "deploy/vps/ship.sh").read_text()
    prefix = source.split("<<'REMOTE'\n", 1)[1].split("bash ~/open-pasture/deploy/vps/install.sh", 1)[0]
    script = "umask 022\n" + prefix.replace("/var/backups/open-pasture", str(folder))
    env = {**os.environ, "PATH": f"{tools}:{os.environ['PATH']}", "TEST_BACKUP_FOLDER": str(folder)}
    for _ in range(2):
        result = subprocess.run(["bash", "-s", "--", "test-commit", "fixture"], input=script,
                                env=env, text=True, capture_output=True)
        assert result.returncode == 0, f"backup prefix exited {result.returncode}: {result.stderr}"
    dumps = list(folder.glob("*.dump"))
    assert len(dumps) == 2
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in dumps)
    assert not list(folder.glob("*.part"))

    failed = subprocess.run(["bash", "-s", "--", "test-commit", "fixture"], input=script,
                            env={**env, "TEST_DUMP_FAIL": "1"}, text=True, capture_output=True)
    assert failed.returncode != 0
    assert len(list(folder.glob("*.dump"))) == 2
    assert not list(folder.glob("*.part"))
