"""Timed state survives losing the simulator process and resuming its ranch."""
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

from fastapi.testclient import TestClient
import httpx
import pytest

from engine.api import create_app
from engine.config import Settings
from engine.db import SANDBOX_HEARTBEAT_S
from opsim.native import find_lib

MINE = {"X-Ranch": "mine"}
ROOT = Path(__file__).resolve().parents[1]
RECTANGLE = [[-104.95, 34.30], [-104.948, 34.30], [-104.948, 34.302], [-104.95, 34.302]]


def wait_for(check, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if value := check():
            return value
        time.sleep(.1)
    pytest.fail("sandbox did not reach the expected state")


def test_runner_loss_freezes_fence_schedule_and_reconnect_restores_it(fresh_db, tmp_path):
    try:
        lib = find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        public=True, sandbox=True, tick_s=3600)
    app = create_app(settings)
    env = {**os.environ, "OP_DB": fresh_db, "OP_SANDBOX": "1", "OPSIM_LIB": lib,
           "OP_SANDBOX_PRESETS": str(ROOT / "sim" / "ranches")}
    worker = None

    with TestClient(app) as client, (tmp_path / "runner.log").open("w") as log:
        assert client.post("/api/sandbox", json={}).status_code == 201
        assert client.post("/api/sandbox/reset", json={"overrides": {"run": {"speed": 60, "cows": 6}}}).status_code == 200

        def run_worker():
            return subprocess.Popen([sys.executable, "-m", "engine.sandbox_runner", "--runs", str(tmp_path / "runs"),
                                     "--min-disk-mib", "1", "--min-memory-mib", "1"],
                                    cwd=ROOT, env=env, stdout=log, stderr=log)

        def status_with_clock(expected):
            status = client.get("/api/sandbox").json()
            return status if status["clock"]["status"] == expected else None

        def state():
            return client.get("/api/state", headers=MINE).json()

        body = {"inclusion": RECTANGLE, "name": "Next pasture", "delay_s": 240, "accept_warnings": True}
        try:
            worker = run_worker()
            wait_for(lambda: status_with_clock("ready"))
            assert client.post("/api/sandbox/clock", json={"paused": True, "speed": 15}).status_code == 200
            wait_for(lambda: client.get("/api/sandbox").json()["state"] == "paused")
            scheduled = client.post("/api/fences", headers=MINE, json=body)
            assert scheduled.status_code == 200, scheduled.text
            next_version = scheduled.json()["version"]
            assert state()["fence"]["next"]["version"] == next_version
            skip = client.post("/api/sandbox/clock", json={"skip_s": 360})
            assert skip.status_code == 200
            target = skip.json()["skip_to"]
            wait_for(lambda: client.get("/api/sandbox").json()["state"] == "fast_forwarding")

            worker.kill()
            worker.wait(timeout=5)
            stopped = state()["ranch_time"]
            stale = wait_for(lambda: status_with_clock("stale"), seconds=SANDBOX_HEARTBEAT_S + 5)
            assert stale["clock"]["last_ranch_time"] == stopped
            assert stale["skip_to"] == target
            assert state()["ranch_time"] == stopped
            assert state()["fence"]["next"]["version"] == next_version
            assert client.post("/api/fences", headers=MINE, json=body).status_code == 409
            assert client.post("/api/sandbox/clock", json={"skip_s": 60}).status_code == 409
            assert client.post("/api/move", headers=MINE, json={"inclusion": RECTANGLE}).status_code == 409
            assert client.post("/api/fences/validate", headers=MINE, json=body).status_code == 200

            worker = run_worker()
            recovered = wait_for(lambda: status_with_clock("ready"))
            assert recovered["clock"]["last_ranch_time"] >= stopped
            wait_for(lambda: state()["fence"]["current"]["version"] == next_version)
            wait_for(lambda: client.get("/api/sandbox").json()["state"] == "paused")
            settled = client.get("/api/sandbox").json()
            assert settled["speed"] == 15 and settled["skip_to"] is None
            assert state()["ranch_time"] == target
        finally:
            if worker and worker.poll() is None:
                worker.terminate()
                worker.wait(timeout=10)


def test_empty_sandbox_can_save_fences_without_a_runner(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, tick_s=3600)
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/sandbox", json={"preset": "empty"}).status_code == 201
        saved = client.post("/api/fences", headers=MINE, json={"inclusion": RECTANGLE, "accept_warnings": True})
        assert saved.status_code == 200
        assert client.get("/api/sandbox").json()["clock"]["status"] == "waiting"


def test_phone_fence_draft_survives_runner_loss(fresh_db, tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    chromium = shutil.which("chromium")
    if chromium is None:
        pytest.skip("install Chromium for the phone-width sandbox check")
    try:
        lib = find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = {**os.environ, "OP_DB": fresh_db, "OP_PASSWORD": "ranch-password", "OP_AGENT_TOKEN": "agent-token",
           "OP_HOST": "127.0.0.1", "OP_PORT": str(port), "OP_PUBLIC": "1", "OP_SANDBOX": "1", "OPSIM_LIB": lib,
           "OP_APP_DIR": str(ROOT / "app" / "web"), "OP_SANDBOX_PRESETS": str(ROOT / "sim" / "ranches")}
    with (tmp_path / "app.log").open("w") as log:
        def launch(module, *args):
            return subprocess.Popen([sys.executable, "-m", module, *args], cwd=ROOT, env=env, stdout=log, stderr=log)

        def run_worker():
            return launch("engine.sandbox_runner", "--runs", str(tmp_path / "ranches"),
                          "--min-disk-mib", "1", "--min-memory-mib", "1")

        def healthy():
            try:
                return httpx.get(f"{url}/healthz", timeout=2).is_success
            except httpx.HTTPError:
                return False

        engine = launch("engine.main")
        worker = None
        try:
            wait_for(healthy)
            worker = run_worker()
            with playwright.sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=chromium, args=["--enable-unsafe-swiftshader"])
                page = browser.new_page(viewport={"width": 390, "height": 850})
                page.add_init_script('localStorage.setItem("seen-help", "1"); localStorage.setItem("background", "none")')
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(url)
                page.get_by_role("link", name="Make your own ranch").click()
                page.get_by_role("button", name="Start this ranch").click()
                banner = page.locator("#sandbox-status")
                playwright.expect(banner).to_contain_text("Running", timeout=15000)
                page.get_by_role("button", name="Fence", exact=True).click()
                page.get_by_text("Advanced: send a fence straight to the collars").click()
                page.get_by_role("button", name="Edit the herd's fence").click()
                send = page.get_by_role("button", name="Send to collars")
                playwright.expect(send).to_be_enabled()
                worker.kill()
                worker.wait(timeout=5)
                playwright.expect(banner).to_contain_text("Simulator disconnected", timeout=15000)
                playwright.expect(send).to_be_disabled()
                playwright.expect(page.get_by_text("You can still edit this draft.", exact=False)).to_be_visible()
                worker = run_worker()
                playwright.expect(banner).to_contain_text("Running", timeout=15000)
                playwright.expect(send).to_be_enabled()
                assert not errors
        finally:
            for process in (worker, engine):
                if process and process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)
