"""A throwaway Postgres + PostGIS for the engine tests.

Uses OP_TEST_DB (an admin connection URL) if set; otherwise starts a container from deploy/db.Dockerfile and removes it
afterwards. Tests that need it are skipped when neither is available.
"""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "openpasture-db"
NATIVE_FILES = {"test_demo_workload.py", "test_one_world.py", "test_collar_fences.py", "test_herd_move_sim.py",
                "test_e2e.py", "test_sandbox_recovery.py", "test_sandbox_runner.py", "test_simulation_firmware.py"}


BROWSER_FILES = {"test_pwa.py", "test_marks_phone.py", "test_herd_move_phone.py"}


def pytest_collection_modifyitems(config, items):
    """Tag each test with the layers it needs, so a fast loop can leave them out and the release check can insist
    they ran (F26). A file that loads the firmware library is `native`; a test using the database fixture is `db`."""
    for item in items:
        if {"fresh_db", "postgres"} & set(getattr(item, "fixturenames", ())):  # includes fixtures that use them
            item.add_marker(pytest.mark.db)
        if item.path.name in NATIVE_FILES:
            item.add_marker(pytest.mark.native)
        if item.name.startswith("test_phone_") or item.path.name in BROWSER_FILES:  # Playwright + Chromium
            item.add_marker(pytest.mark.browser)


def docker(*args, **kw):
    return subprocess.run(["docker", *args], capture_output=True, text=True, **kw)


@pytest.fixture(scope="session")
def postgres():
    import psycopg
    url = os.environ.get("OP_TEST_DB")
    name = None
    if not url:
        if not shutil.which("docker") or docker("info").returncode:
            pytest.skip("no OP_TEST_DB and no docker")
        if docker("image", "inspect", IMAGE).returncode:
            built = docker("build", "-q", "-t", IMAGE, "-f", str(ROOT / "deploy/db.Dockerfile"), str(ROOT / "deploy"))
            if built.returncode:
                pytest.skip(f"couldn't build the database image: {built.stderr[-300:]}")
        name = f"openpasture-test-{uuid.uuid4().hex[:8]}"
        with socket.socket() as sock:  # a free port; the host network needs no docker port forwarding
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        run = docker("run", "-d", "--rm", "--name", name, "--network", "host", "-e", "POSTGRES_PASSWORD=test",
                     "--tmpfs", "/var/lib/postgresql/data", IMAGE, "-p", str(port), "-c", "listen_addresses=127.0.0.1")
        assert run.returncode == 0, run.stderr
        url = f"postgresql://postgres:test@127.0.0.1:{port}/postgres"
    try:
        deadline = time.monotonic() + 60
        while True:
            try:
                with psycopg.connect(url, connect_timeout=2) as c:
                    c.execute("SELECT 1")
                break
            except psycopg.OperationalError:
                assert time.monotonic() < deadline, "Postgres did not start"
                time.sleep(0.5)
        yield url
    finally:
        if name:
            docker("rm", "-f", name)


@pytest.fixture
def fresh_db(postgres):
    """The URL of a new, empty database."""
    import psycopg
    from psycopg.conninfo import make_conninfo
    name = f"t_{uuid.uuid4().hex[:10]}"
    with psycopg.connect(postgres, autocommit=True) as c:
        c.execute(f"CREATE DATABASE {name}")
    yield make_conninfo(postgres, dbname=name)
    with psycopg.connect(postgres, autocommit=True) as c:
        c.execute(f"DROP DATABASE {name} WITH (FORCE)")
