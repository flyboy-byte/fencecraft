from pathlib import Path

import psycopg

from fastapi.testclient import TestClient

from engine.api import create_app
from engine.config import Settings
from engine.resources import Capacity, ResourceBudget
from engine.sandbox_runner import Supervisor
from engine.db import ranch_now
from opsim.native import find_lib

import pytest

RANCHES = Path(__file__).resolve().parents[1] / "sim" / "ranches"
MINE = {"X-Ranch": "mine"}


def test_runner_delivers_ranch_fences_and_sleeps(fresh_db, tmp_path, monkeypatch):
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, demo_research=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        assert "Make your own ranch" in client.get("/mine").text
        assert client.post("/api/fences", json={"inclusion": []}).status_code == 403
        created = client.post("/api/sandbox", json={"preset": "demo", "research_opt_in": True})
        assert created.status_code == 201
        editor = client.get("/api/sandbox/settings").json()
        assert sum(map(len, editor["sections"].values())) == 156  # + faults.fault (E3), collar gnss_mode, cows forage_by_intake
        assert editor["sections"]["run"]["species"]["fixed"]
        assert client.post("/api/sandbox/reset", json={"overrides": {"run": {"cows": 1000}}}).status_code == 422
        assert client.post("/api/sandbox/reset", json={
            "overrides": {"run": {"cows": 12, "speed": 15}, "cows": {"walk_mps": 0.8}},
        }).status_code == 200
        assert client.get("/api/sandbox/settings").json()["values"]["run"]["cows"] == 12
        db = app.state.db
        # Exercise runner behavior independently of the CI disk and memory limits.
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(db, settings, RANCHES, tmp_path, limit=2, budget=budget)
        try:
            boss.tick()
            assert len(boss.sessions) == 1
            schema, session = next(iter(boss.sessions.items()))
            assert client.get("/api/sandbox").json()["state"] == "running"
            assert session.runner.herd.n == 12
            assert session.runner.herd.par.walk_mps == 0.8
            assert client.get("/api/fences", headers=MINE).json()[0]["name"] == "Starting paddock"
            troughs = client.get("/api/marks", headers=MINE).json()  # where the simulated cows drink
            assert [(m["kind"], m["name"]) for m in troughs] == [("water", "Trough")]
            x, y = session.runner.pasture.water
            assert (troughs[0]["lon"], troughs[0]["lat"]) == pytest.approx(session.runner.pasture.to_lonlat(x, y))
            assert client.get("/api/marks").json() == []

            # Use simulator time so the test needn't wait for several real reporting intervals.
            def step_until(check, limit=2400):
                for _ in range(limit // 10):
                    for _ in range(10):
                        session.runner.step(session.steps)
                        session.steps += 1
                    session.sync(60, False)
                    if check():
                        return
                pytest.fail("simulated collars did not confirm the fence")

            def reported(version):
                with session.db.connection() as conn:
                    return conn.execute("SELECT 1 FROM collar WHERE fence_running=%s LIMIT 1", (version,)).fetchone()

            step_until(lambda: reported(1))
            with session.db.connection() as conn:
                sample = conn.execute("SELECT scenario FROM public.demo_observation WHERE source='sandbox'").fetchone()["scenario"]
                assert sample["settings_fingerprint"] == session.research_scenario["settings_fingerprint"]
                assert isinstance(sample["start_ranch_time"], int)
                assert "origin" not in sample
            assert session.runner.backend.uplinks
            assert session.runner.backend.status
            assert client.get("/api/state", headers=MINE).json()["collars"]
            assert client.get("/api/state").json()["collars"] == []
            assert client.get("/api/fences").json() == []
            assert client.get("/api/export/fences.geojson", headers=MINE).json()["features"]
            assert client.get("/api/export/fences.geojson").json()["features"] == []

            fence = client.get("/api/fences", headers=MINE).json()[0]
            rings = fence["rings"]
            move = {"inclusion": [[lon + 0.00015, lat] for lon, lat in rings[0]], "exclusions": [],
                    "zone_width_m": fence["zone_width_m"], "name": "Second paddock", "accept_warnings": True}
            preview = client.post("/api/fences/validate", headers=MINE, json={**move, "delay_s": 180})
            assert preview.json()["preview"]["lead_s"] == 180
            updated = client.post("/api/fences", headers=MINE, json=move)
            assert updated.status_code == 200, updated.text
            step_until(lambda: reported(updated.json()["version"]))

            assert client.get("/api/sandbox/movement").json()["animals"] == 12
            assert client.post("/api/sandbox/clock", json={"speed": 15, "paused": True}).status_code == 200
            session.last_sync = 0
            boss.tick()
            assert client.get("/api/sandbox").json()["state"] == "paused"
            with session.db.connection() as conn:
                assert ranch_now(conn) == session.runner.now()

            start = session.runner.now()
            scheduled = client.post("/api/sandbox/clock", json={"skip_s": 15})
            assert scheduled.json()["skip_to"] == start + 15
            session.last_tick -= 1

            def lose_publish(*args, **kwargs):
                raise psycopg.OperationalError("lost simulated sync")

            with monkeypatch.context() as outage:
                outage.setattr(session, "sync", lose_publish)
                with pytest.raises(psycopg.OperationalError, match="lost simulated sync"):
                    boss.tick()
            pending = client.get("/api/sandbox").json()
            assert pending["skip_to"] == scheduled.json()["skip_to"]
            assert pending["clock"]["last_ranch_time"] == start

            from engine import sandbox_runner
            ran = []
            with monkeypatch.context() as jobs:  # Codex #68 P2: a skip that lands in pause still runs the ranch jobs
                real = sandbox_runner.moves.advance
                jobs.setattr(sandbox_runner.moves, "advance", lambda conn: (ran.append(session.runner.now()), real(conn)))
                boss.tick()
            assert ran and ran[-1] == start + 15
            now = client.get("/api/sandbox").json()
            assert now["state"] == "paused" and now["speed"] == 15 and now["skip_to"] is None
            assert session.runner.now() == start + 15

            with db.connection() as conn:
                conn.execute("UPDATE public.sandbox SET last_seen=now()-interval '6 minutes'")
            boss.tick()  # nobody watching for 6 minutes: it keeps running (owner, 2026-12-01), it no longer sleeps
            assert schema in boss.sessions
            assert client.get("/api/sandbox").json()["state"] != "sleeping"
            assert client.get("/api/fences", headers=MINE).json()[0]["name"] == "Second paddock"

            assert client.delete("/api/sandbox").status_code == 204
            boss.next_cleanup = 0
            boss.tick()
            assert not boss.sessions
            assert not (tmp_path / schema).exists()
        finally:
            boss.close()


def test_empty_ranch_leaves_the_runner_slot_for_cattle(fresh_db, tmp_path):
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        cattle = client.post("/api/sandbox", json={"preset": "demo"})
        assert cattle.status_code == 201
        client.cookies.clear()
        empty = client.post("/api/sandbox", json={"preset": "empty"})
        assert empty.status_code == 201 and empty.json()["state"] == "empty"

        db = app.state.db
        with db.connection() as conn:
            rows = {row["preset"]: row["schema_name"] for row in
                    conn.execute("SELECT preset, schema_name FROM public.sandbox")}
            conn.execute("UPDATE public.sandbox SET last_seen=now()-interval '1 minute' WHERE preset='demo'")
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        supervisor = Supervisor(db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            supervisor.tick()
            assert list(supervisor.sessions) == [rows["demo"]]
            assert client.get("/api/sandbox").json()["state"] == "empty"
        finally:
            supervisor.close()


def test_the_simulated_rotation_stops_once_the_visitor_fences_the_herd(fresh_db, tmp_path):
    # Audit 2026-11-30 S4: the rotation replaced a visitor's new paddock right after their move.
    from engine.db import VISITOR_FENCED, set_meta
    from engine.sandbox_runner import RanchCommands
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.post("/api/sandbox", json={"preset": "demo"}).status_code == 201
        assert client.post("/api/sandbox/reset", json={"overrides": {"run": {"cows": 4}}}).status_code == 200
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            ring = client.get("/api/fences", headers=MINE).json()[0]["rings"][0]
            rotation = RanchCommands(session.db)
            rotation.seeding = False
            body = {"inclusion": ring, "exclusions": [], "zone_width_m": 15, "active_from": None}
            first = rotation.post("/api/fences", body)["version"]
            assert rotation.post("/api/fences", body)["version"] == first + 1  # the rotation runs
            with session.db.connection() as conn:
                set_meta(conn, VISITOR_FENCED, True)
            assert rotation.post("/api/fences", body)["version"] == first + 1  # held: nothing new is made
        finally:
            boss.close()


def test_water_drawn_on_the_map_is_a_trough_the_cows_use(fresh_db, tmp_path):
    # #98 Q1: map water marks used to be labels only; the cows drank from the scenario's trough alone.
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.post("/api/sandbox", json={"preset": "demo"}).status_code == 201
        assert client.post("/api/sandbox/reset", json={"overrides": {"run": {"cows": 4}}}).status_code == 200
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            boss.tick()
            runner = next(iter(boss.sessions.values())).runner
            p = runner.pasture
            lon, lat = p.to_lonlat(500, 300)
            assert client.post("/api/marks", headers=MINE, json={"kind": "water", "name": "New trough",
                                                                   "lat": lat, "lon": lon}).status_code == 201
            runner.backend.marks_at = 0
            runner.step(1)
            assert any(abs(x - 500) < 1 and abs(y - 300) < 1 for x, y in p.waters)
            mark = [m for m in client.get("/api/marks", headers=MINE).json() if m["name"] == "New trough"][0]
            assert client.delete(f"/api/marks/{mark['id']}", headers=MINE).status_code == 204
            runner.backend.marks_at = 0
            runner.step(1)
            assert not any(abs(x - 500) < 1 and abs(y - 300) < 1 for x, y in p.waters)
        finally:
            boss.close()


def test_fleet_digest_sees_every_ranch_and_the_hourly_herd_log(fresh_db, tmp_path, monkeypatch, capsys):
    # #99 Q6/Q7: the sandbox writes the same hourly herd line as the live sim, and one command reads every ranch.
    import json

    from engine import fleet
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.post("/api/sandbox", json={"preset": "demo"}).status_code == 201
        assert client.post("/api/sandbox/reset", json={"overrides": {"run": {"cows": 4}}}).status_code == 200
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            session.runner.metrics.emit(session.runner.hour_line(3600, 0.0))
            monkeypatch.setenv("OP_DB", fresh_db)
            fleet.main(["--live-run", str(tmp_path / "no-live"), "--sandbox-runs", str(tmp_path)])
        finally:
            boss.close()
    data = json.loads(capsys.readouterr().out)
    names = [r["name"] for r in data["ranches"]]
    assert names[0] == "live" and len(names) == 2
    box = data["ranches"][1]
    assert "error" not in box, box
    assert box["fence"]["version"] >= 1 and box["paddocks"] == 1  # collars appear once they report
    assert box["sim"]["hours"] == 1 and sum(box["sim"]["doing"].values()) == 4 and box["sim"]["why"]
    assert data["ranches"][0]["sim"] == {"log": "missing"}


def test_a_restarted_sandbox_does_not_flood_the_app_with_no_gps_boot_reports(fresh_db, tmp_path):
    # F3 (2026-12-01): every worker restart rebooted the collars and their first reports said "safe mode, no GPS",
    # which the owner saw as "Check collar". The base now stays deaf until they have a fix.
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.post("/api/sandbox", json={"preset": "demo"}).status_code == 201
        assert client.post("/api/sandbox/reset", json={"overrides": {"run": {"cows": 30}}}).status_code == 200
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        boss.tick()
        session = next(iter(boss.sessions.values()))
        for _ in range(900):
            session.runner.step(session.steps)
            session.steps += 1
        session.sync(1, False, checkpoint=True)
        restart = session.runner.now()
        boss.close()
        boss = Supervisor(app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            for _ in range(300):
                session.runner.step(session.steps)
                session.steps += 1
                if session.steps % 30 == 0:
                    session.sync(1, False)
            session.sync(1, False)
            with session.db.connection() as conn:
                bad = conn.execute("SELECT count(*) AS n FROM report WHERE time >= to_timestamp(%s) AND state=5 "
                                   "AND sats=0", (restart,)).fetchone()["n"]
            assert bad == 0
        finally:
            boss.close()


def test_fault_drills_break_things_on_purpose(fresh_db, tmp_path):
    # F4 (#99): the visitor unplugs the base, blocks one collar's GPS, resets one, breaks a pulse board.
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.post("/api/sandbox", json={"preset": "demo"}).status_code == 201
        assert client.post("/api/sandbox/reset", json={"overrides": {"run": {"cows": 4}}}).status_code == 200
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            runner = session.runner
            actions = []
            for kind, cid in (("base_off", None), ("gps_off", 1001), ("reset", 1002), ("pulse_fault", 1003)):
                queued = client.post("/api/sandbox/drill", json={"kind": kind, "collar_id": cid})
                assert queued.status_code == 200
                actions.append(queued.json()["id"])
            pending = client.get("/api/sandbox/movement").json()["drills_pending"]
            assert [d["id"] for d in pending] == actions
            assert pending[1]["collar_id"] == 1001
            assert client.post("/api/sandbox/drill", json={"kind": "meteor"}).status_code == 422
            assert client.post("/api/sandbox/drill", json={"kind": "muddy_panel", "collar_id": 1000}).status_code == 200
            assert client.post("/api/sandbox/drill", json={"kind": "reset", "collar_id": 99}).status_code == 404
            assert client.post("/api/sandbox/drill", json={"kind": "base_off", "collar_id": 1001}).status_code == 422
            session.sync(1, False)
            k = runner.k if hasattr(runner, "k") else 0
            now = runner.now()
            f = runner.faults  # E3: drills are on the fault timeline
            assert f.base_down(now) and f.collars("gps_off", now)[1] and runner.drill_reset[2]
            assert f.collars("pulse_fault", now)[3] and f.panel_share(now)[0] == 0.1
            runner.step(k + 1)
            assert not runner.drill_reset.any() and runner.sim.inp["valid"][1] == 0 and runner._pulse_broken[3]
            observed = client.get("/api/sandbox/movement").json()
            assert not observed["drills_pending"]
            done = observed["drills_recent"]
            assert len(done) == 5 and done[0]["what"].startswith("base radio") and done[1]["what"].startswith("#1001")
            assert done[1]["id"] == actions[1] and done[1]["collar_id"] == 1001 and done[1]["applied"]
            assert runner.sim.inp["solar_ma"][0] <= 0.1 * runner.sim.inp["solar_ma"].max() + 1e-6 or \
                runner.sim.inp["solar_ma"].max() == 0  # the muddy one charges at a tenth
        finally:
            boss.close()


def test_a_dead_collar_and_a_spare_in_the_sandbox(fresh_db, tmp_path):
    """O59 end to end: kill a cow's collar, fit a spare, the spare reports as a new blank collar, the rancher puts it
    on her (O57) and the spare runs the herd fence; the dead one never reports again."""
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.post("/api/sandbox", json={"preset": "demo"}).status_code == 201
        assert client.post("/api/sandbox/reset", json={"overrides": {"run": {"cows": 4}}}).status_code == 200
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            runner, out = session.runner, session.runner.sim.out

            def step_until(check, limit=3600):
                for _ in range(limit // 10):
                    for _ in range(10):
                        runner.step(session.steps)
                        session.steps += 1
                    session.sync(60, False)
                    if check():
                        return
                pytest.fail("the collar did not get there")

            step_until(lambda: (out["fence_version"] > 0).all())
            herd = int(out["fence_version"][0])
            assert client.post("/api/sandbox/drill", json={"kind": "dead", "collar_id": 1001}).status_code == 200
            session.sync(1, False)
            assert runner.dead[1]
            assert client.post("/api/sandbox/drill", json={"kind": "spare", "collar_id": 1001}).status_code == 200
            session.sync(1, False)
            assert runner.ids[1] == 1004
            step_until(lambda: any(s["id"] == 1004 for s in client.get("/api/spares", headers=MINE).json()))
            done = client.get("/api/sandbox/movement").json()["drills_recent"]
            assert "#1004" in done[-1]["what"] and "1004" in client.get("/api/sandbox/movement").json()["cows"]
            assert client.post("/api/collars/1001/replace", json={"spare_id": 1004}, headers=MINE).status_code == 200
            step_until(lambda: out["fence_version"][1] == herd)
            collars = {c["id"]: c for c in client.get("/api/state", headers=MINE).json()["collars"]}
            assert collars[1001]["retired"] and collars[1004]["name"] == collars[1001]["name"]
            assert client.post("/api/sandbox/drill", json={"kind": "gps_off", "collar_id": 1001}).status_code == 404
        finally:
            boss.close()


def _done(session):
    from engine.db import get_meta
    with session.db.connection() as conn:
        return get_meta(conn, "drills_done") or []


def test_off_fence_reaches_the_real_firmware_and_back_on_restores_it(fresh_db, tmp_path):
    """#106 end to end: the app's Off fence goes engine -> base agent -> base radio -> collar firmware, which drops its
    fence (fence 0, no-fence safe state); Back on brings the herd fence back."""
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.post("/api/sandbox", json={"preset": "demo"}).status_code == 201
        assert client.post("/api/sandbox/reset", json={"overrides": {"run": {"cows": 4}}}).status_code == 200
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            out = session.runner.sim.out

            def step_until(check, limit=3600):
                for _ in range(limit // 10):
                    for _ in range(10):
                        session.runner.step(session.steps)
                        session.steps += 1
                    session.sync(60, False)
                    if check():
                        return
                pytest.fail("the collar did not get there")

            step_until(lambda: (out["fence_version"] > 0).all())
            herd = int(out["fence_version"][1])
            assert client.post("/api/collars/1001", json={"off_fence": True}, headers=MINE).status_code == 200
            step_until(lambda: out["fence_version"][1] == 0)
            assert out["safe"][1] != 0 and out["buzzer_hz"][1] == 0  # quiet, in the no-fence safe state
            assert (out["fence_version"][[0, 2, 3]] > 0).all()  # the others keep theirs
            assert client.post("/api/collars/1001", json={"off_fence": False}, headers=MINE).status_code == 200
            step_until(lambda: out["fence_version"][1] == herd)
        finally:
            boss.close()


def test_a_drill_retried_after_a_rollback_hits_one_collar_once(fresh_db, tmp_path, monkeypatch):
    """Codex #64 D1: the checkpoint after a drill landed, then the database write rolled back; the retry picked
    another random cow, so one request broke two collars. Now the target is picked when queued and the checkpoint
    remembers the drill's id."""
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    import engine.sandbox_runner as sr
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.post("/api/sandbox", json={"preset": "demo"}).status_code == 201
        assert client.post("/api/sandbox/reset", json={"overrides": {"run": {"cows": 6}}}).status_code == 200
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            runner = session.runner
            assert client.post("/api/sandbox/drill", json={"kind": "gps_off"}).status_code == 200
            real, failed = sr.set_meta, []

            def flaky(conn, key, value):
                if key == "drills_done" and not failed:
                    failed.append(1)
                    raise RuntimeError("database went away")
                return real(conn, key, value)

            monkeypatch.setattr(sr, "set_meta", flaky)
            with pytest.raises(RuntimeError):
                session.sync(1, False)
            session.sync(1, False)
            hit = runner.faults.collars("gps_off", runner.now())
            assert int(hit.sum()) == 1
            assert len([d for d in _done(session) if "GPS" in d["what"]]) == 1  # reported once, applied once
        finally:
            boss.close()


def test_an_unwatched_ranch_rests_after_its_limit_and_a_visit_wakes_it():
    from types import SimpleNamespace
    from engine.sandbox_runner import UNWATCHED_MAX_S, Session

    session = Session.__new__(Session)
    session.runner = SimpleNamespace(now=lambda: 10 * 86400)
    session.watched_at, session.last_tick = 10 * 86400 - UNWATCHED_MAX_S, 0.0
    row = {"skip_to": None, "speed": 60, "paused": False, "watched": False}
    assert session.tick(row, 1.0) == "resting"
    session.end_at, session.credit, session.last_sync, session.saved_at = 20 * 86400, 0.0, 1e18, 0
    assert session.tick(row | {"watched": True}, 1.0) == "running" and session.watched_at == 10 * 86400


def test_waking_up_extends_only_the_old_default_duration():
    from engine.sandbox_settings import scenario_end

    start = 1000
    old = start + 60 * 86400
    assert scenario_end(start, old, 365, {}) == start + 365 * 86400
    assert scenario_end(start, old, 60, {"run": {"days": 60}}) == old
    assert scenario_end(start, start + 86400, 365, {}) == start + 86400
