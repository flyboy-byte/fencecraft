"""Exercise the normal hosted demo paths together against a disposable database."""
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from engine.api import create_app
from engine.config import Settings
from engine.resources import Capacity, ResourceBudget
from engine.sandbox import COOKIE
from engine.sandbox_runner import Supervisor
from opcodec import MT_STATUS, Status
from opsim.native import find_lib

RANCHES = Path(__file__).resolve().parents[1] / "sim" / "ranches"


def test_live_ingest_remains_visible_with_two_fast_sandboxes(fresh_db, tmp_path):
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")

    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        public=True, sandbox=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        browsers = []
        for preset in ("demo", "nm-dry-cows"):
            assert client.post("/api/sandbox", json={"preset": preset}).status_code == 201
            reset = client.post("/api/sandbox/reset", json={"overrides": {"run": {"cows": 6, "speed": 60}}})
            assert reset.status_code == 200, reset.text
            browsers.append({"X-Ranch": "mine", "Cookie": f"{COOKIE}={client.cookies.get(COOKIE)}"})
            client.cookies.clear()

        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        supervisor = Supervisor(app.state.db, settings, RANCHES, tmp_path, limit=2, budget=budget)
        try:
            supervisor.tick()
            assert len(supervisor.sessions) == 2
            starting_times = [client.get("/api/state", headers=headers).json()["ranch_time"] for headers in browsers]
            for headers in browsers:
                clock = client.get("/api/sandbox", headers=headers).json()
                assert clock["state"] == "running" and clock["speed"] == 60

            now = int(time.time())
            payload = Status(now, 340515000, -1068985000, 10, 9, 80, 25, 0, 0, 0, 0, 0, 0, 0, 0, 1)
            body = {"store_id": "workload-test", "stats": {"radio_connected": True}, "items": [{
                "seq": 1, "msg": {"kind": "uplink", "type": MT_STATUS, "collar": 60000, "fc": 1,
                                  "rx_time": now, "payload": payload.encode().hex(), "rssi": -90, "snr": 5},
            }]}
            for session in supervisor.sessions.values():
                session.last_tick -= 1
                session.last_sync = 0

            with ThreadPoolExecutor(max_workers=1) as sender:
                live = sender.submit(client.post, "/api/agent/ingest", json=body,
                                     headers={"Authorization": "Bearer agent-token"})
                supervisor.tick()
                result = live.result(timeout=10)
            assert result.status_code == 200 and result.json()["acked"] == 1
            assert [cow["id"] for cow in client.get("/api/state").json()["collars"]] == [60000]
            for headers, start in zip(browsers, starting_times, strict=True):
                snapshot = client.get("/api/state", headers=headers).json()
                assert snapshot["ranch_time"] > start
                assert all(cow["id"] != 60000 for cow in snapshot["collars"])
        finally:
            supervisor.close()
