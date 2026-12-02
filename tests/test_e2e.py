"""The whole chain as separate programs: simulated ranch -> base agent -> engine -> Postgres.

The agent is killed and restarted, the base radio rebooted and the engine restarted mid-run (a deploy), the last
while the owner is due to move the fence. Afterwards every collar must be running the owner's fence, and every event
the radio heard must be in the database exactly once.
"""
from __future__ import annotations

import csv
import json
import os
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from opsim.native import find_lib

ROOT = Path(__file__).resolve().parents[1]


def _lib() -> Path | None:  # the same discovery as every other native test, OPSIM_LIB included (Codex #65 C1)
    try:
        return Path(find_lib())
    except FileNotFoundError:
        return None


LIB = _lib()
COWS, SPEED, DAYS = 10, 120, 0.25  # 6 sim hours in 3 minutes


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.mark.skipif(LIB is None, reason="build the firmware simulator first (sim/README.md)")
def test_sim_agent_engine(fresh_db, tmp_path):
    api, radio = free_port(), free_port()
    url = f"http://127.0.0.1:{api}"
    env = {**os.environ, "OP_DB": fresh_db, "OP_PASSWORD": "ranch-password", "OP_AGENT_TOKEN": "agent-token-123",
           "OP_PORT": str(api), "OP_TICK_S": "2", "OPSIM_LIB": str(LIB)}
    procs: dict[str, subprocess.Popen] = {}

    def start(name, *args):
        log = open(tmp_path / f"{name}.log", "a")
        procs[name] = subprocess.Popen([sys.executable, "-m", *args], cwd=ROOT, env=env, stdout=log,
                                       stderr=subprocess.STDOUT)

    def engine():
        start("engine", "engine.main")
        deadline = time.monotonic() + 60
        while True:
            try:
                httpx.get(url + "/healthz", timeout=2).raise_for_status()
                return
            except httpx.HTTPError:
                assert time.monotonic() < deadline, (tmp_path / "engine.log").read_text()
                time.sleep(0.3)

    def agent():
        start("agent", "base_agent.main", "--radio", f"tcp://127.0.0.1:{radio}", "--engine", url, "--db",
              str(tmp_path / "agent.db"))

    out = tmp_path / "run"
    try:
        engine()
        agent()
        start("sim", "opsim.run", "--cows", str(COWS), "--days", str(DAYS), "--out", str(out), "--base-port",
              str(radio), "--engine", url, "--speed", str(SPEED), "--plan", "shift", "--move-days", "0.08",
              "--base-reboot", "3.0", "--track-s", "0", "--seed", "3")

        def sim_hours():
            try:
                return json.loads((out / "live.json").read_text())["stats"]["sim_h"]
            except (OSError, ValueError, KeyError):
                return 0.0

        def wait_for(h):
            end = time.monotonic() + 240
            while sim_hours() < h and procs["sim"].poll() is None:
                assert time.monotonic() < end
                time.sleep(0.5)

        wait_for(1.2)
        procs["agent"].kill()  # pulled the plug
        procs["agent"].wait()
        wait_for(2.2)
        agent()
        wait_for(3.5)
        procs["engine"].terminate()  # a deploy: the sim and the agent carry on
        procs["engine"].wait(timeout=30)
        wait_for(4.2)  # the owner's second move falls due at about 3.8 h
        assert procs["sim"].poll() is None and procs["agent"].poll() is None
        engine()
        assert procs["sim"].wait(timeout=240) == 0, (tmp_path / "sim.log").read_text()[-3000:]
        time.sleep(3)  # the last upload
        summary = json.loads((out / "summary.json").read_text())
        heard = {(1000 + int(r["cow"]), int(r["seq"]), r["name"]): int(r["rx_s"])
                 for r in csv.DictReader(open(out / "events.csv"))}

        token = httpx.post(url + "/api/login", json={"password": "ranch-password"}).json()["token"]
        with httpx.Client(base_url=url, headers={"Authorization": f"Bearer {token}"}) as c:
            state = c.get("/api/state").json()
            events = c.get("/api/events?limit=1000").json()
            fences = c.get("/api/fences").json()
        import psycopg
        with psycopg.connect(fresh_db, options="-c search_path=ranch_live,public") as db:
            rows = db.execute("SELECT collar_id, seq, name FROM event").fetchall()
            dup = db.execute("SELECT count(*) FROM (SELECT 1 FROM event GROUP BY collar_id, seq, code, collar_time "
                             "HAVING count(*)>1) d").fetchone()[0]
            reports = db.execute("SELECT count(*) FROM report").fetchone()[0]
            confirmed = db.execute("SELECT last_seq FROM base_station").fetchone()[0]

        print(f"{len(heard)} events heard, {len(rows)} stored, {reports} reports, {confirmed} messages, "
              f"{len(fences)} fences, delivery {state['fence']['delivery']}, soft {summary['soft']}")
        assert not summary["violations"]
        assert len(state["collars"]) == COWS
        assert [m["kind"] for m in state["marks"]] == ["water"]  # the sim marked its trough, once
        # Still heard well after the radio restarted at hour 3 (its counters came back from the agent).
        t0 = datetime.fromisoformat(summary["args"]["start"]).replace(tzinfo=timezone.utc).timestamp()
        assert all(x["last_rx"] > t0 + 5 * 3600 for x in state["collars"]), [x["last_rx"] - t0 for x in state["collars"]]
        assert summary["radio"]["base_rx_replay"] < 20
        assert len(fences) >= 3  # the owner's moves went through the API
        # Every collar runs a fence the engine made, and all but the newest move reached everyone.
        versions = {x["version"] for x in fences}
        assert all(x["fence_running"] in versions for x in state["collars"])
        assert min(x["fence_running"] for x in state["collars"]) >= max(versions) - 1
        assert dup == 0 and len(events) == len(rows)
        # Events heard while the agent was down were never ACKed, so the collars sent them again. Anything first heard
        # in the last half hour may still be on its way.
        stored = {(a, b, c) for a, b, c in rows}
        end = DAYS * 86400
        missing = {k for k, t in heard.items() if t < end - 1800} - stored
        assert not missing, missing
        assert reports > COWS * 20
        assert "Traceback" not in (tmp_path / "engine.log").read_text()
        assert "Traceback" not in (tmp_path / "agent.log").read_text()
        owner = [line for line in (tmp_path / "sim.log").read_text().splitlines() if line.startswith("engine:")]
        assert owner, "the engine was never away when the owner needed it"
        assert all("Connection refused" in line for line in owner), owner  # waited and sent again, never refused
    finally:
        for p in procs.values():
            if p.poll() is None:
                p.terminate()
        for p in procs.values():
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.kill()
