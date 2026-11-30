from fastapi.testclient import TestClient

from engine import research
from engine.api import create_app
from engine.config import Settings
from engine.db import SandboxDatabase, set_ranch_clock

MINE = {"X-Ranch": "mine"}
START = 1780000800
FENCE = {"inclusion": [[-104.95, 34.30], [-104.948, 34.30], [-104.948, 34.302], [-104.95, 34.302]],
         "name": "Internal note should stay private", "accept_warnings": True}


def test_research_is_opt_in_deduplicated_and_owner_only(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        public=True, sandbox=True, demo_research=True, build_id="test-build", tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.get("/api/me").json()["demo_research"]
        assert client.post("/api/sandbox", json={}).status_code == 201
        assert client.get("/api/sandbox").json()["research_opt_in"] is False
        db = app.state.db
        with db.connection() as conn:
            row = conn.execute("UPDATE public.sandbox SET runner_state='paused' "
                               "RETURNING schema_name,browser_hash").fetchone()
        ranch = SandboxDatabase(db, row["schema_name"], row["browser_hash"])

        def record(now):
            with ranch.connection() as conn:
                set_ranch_clock(conn, now, paused=True, sandbox=True, heartbeat=True)
                conn.execute("INSERT INTO collar (id,name,last_rx,last_fix,lat,lon) "
                             "VALUES (1,'Private cow name',%s,%s,34.30,-104.95) ON CONFLICT DO NOTHING", (now, now))
                research.sandbox_observe(conn, build=settings.build_id, scenario={"seed": 1}, movement={
                    "activity": {"graze": 1}, "destinations": {}, "moving": 1, "animals": 1,
                })

        record(START)
        assert client.post("/api/fences", headers=MINE, json=FENCE).status_code == 200
        assert client.get("/api/research/observations").status_code == 401
        token = client.post("/api/login", json={"password": settings.password}).json()["token"]
        owner = {"Authorization": f"Bearer {token}"}
        assert client.get("/api/research/observations", headers=owner).json()["observations"] == []
        assert client.get("/api/research/usage", headers=owner).json()["usage"] == []

        assert client.post("/api/sandbox/research", json={"research_opt_in": True}).status_code == 200
        record(START)
        record(START)
        record(START + 3600)
        assert client.post("/api/fences", headers=MINE, json=FENCE).status_code == 200
        result = client.get("/api/research/observations?limit=1", headers=owner).json()
        sample = result["observations"][0]
        assert sample["source"] == "sandbox" and sample["build_id"] == "test-build"
        assert sample["metrics"]["modeled_activity"] == {"graze": 1}
        assert sample["metrics"]["target_fence"]["target"] == 1
        assert sample["run_key"] != row["schema_name"]
        assert "Private cow name" not in str(sample) and "Internal note" not in str(sample)
        later = client.get(f"/api/research/observations?after={result['next_after']}", headers=owner).json()
        assert len(later["observations"]) == 1
        assert later["observations"][0]["ranch_hour"] == sample["ranch_hour"] + 1

        assert client.post("/api/sandbox/research", json={"research_opt_in": False}).status_code == 200
        record(START + 7200)
        assert client.post("/api/fences", headers=MINE, json=FENCE).status_code == 200
        assert len(client.get("/api/research/observations", headers=owner).json()["observations"]) == 2
        usage = client.get("/api/research/usage", headers=owner).json()["usage"]
        assert [(row["action"], row["count"]) for row in usage] == [("fence_sent", 1)]

        with db.connection() as conn:
            conn.execute("UPDATE public.demo_observation SET recorded_at=now()-interval '91 days'")
            conn.execute("UPDATE public.demo_usage SET day=current_date-91")
            research.prune(conn)
        assert client.get("/api/research/observations", headers=owner).json()["observations"] == []
        assert client.get("/api/research/usage", headers=owner).json()["usage"] == []


def test_live_observations_require_both_public_demo_flags(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        demo_research=True, live_demo_research=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app):
        db = app.state.db
        with db.connection() as conn:
            set_ranch_clock(conn, START)
            conn.execute("INSERT INTO base_station (id,last_seen) VALUES ('base1',now())")
            conn.execute("INSERT INTO collar (id,name,last_rx) VALUES (1,'Private live cow',%s)", (START,))
        app.state.run_jobs(db)
        with db.connection() as conn:
            assert conn.execute("SELECT count(*) AS n FROM public.demo_observation").fetchone()["n"] == 0
        settings.public = True
        app.state.run_jobs(db)
        with db.connection() as conn:
            row = conn.execute("SELECT source,metrics FROM public.demo_observation").fetchone()
            assert row["source"] == "live_demo"
            assert "modeled_activity" not in row["metrics"]


def test_observation_holds_id_allocation_lock_until_commit(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token", tick_s=3600)
    app = create_app(settings)
    with TestClient(app):
        db = app.state.db
        with db.connection() as writer:
            set_ranch_clock(writer, START)
            writer.execute("INSERT INTO collar (id,name,last_rx) VALUES (1,'Cow',%s)", (START,))
            research.observe(writer, source="live_demo", run="live_demo", preset="live-demo", build="test", scenario={})
            with db.connection() as other:
                row = other.execute("SELECT pg_try_advisory_xact_lock(%s) AS acquired",
                                    (research.OBSERVATION_WRITE_LOCK,)).fetchone()
                assert not row["acquired"]
                assert other.execute("SELECT id FROM public.demo_observation").fetchone() is None
        with db.connection() as other:
            row = other.execute("SELECT pg_try_advisory_xact_lock(%s) AS acquired",
                                (research.OBSERVATION_WRITE_LOCK,)).fetchone()
            assert row["acquired"]
            assert other.execute("SELECT id FROM public.demo_observation").fetchone() is not None


def test_failed_usage_write_keeps_ranch_action(fresh_db, caplog):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        public=True, sandbox=True, demo_research=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        with app.state.db.connection() as conn:
            conn.execute("ALTER TABLE public.demo_usage RENAME TO unavailable_demo_usage")
        created = client.post("/api/sandbox", json={"preset": "empty", "research_opt_in": True})
        assert created.status_code == 201
        action = client.post("/api/fences", headers=MINE, json=FENCE)
        assert action.status_code == 200
        assert client.get("/api/fences", headers=MINE).json()[0]["version"] == action.json()["version"]
        assert "demo research sandbox_usage failed (SQLSTATE 42P01)" in caplog.text


def test_blocked_research_write_exits_without_delaying_ranch_commit(fresh_db, caplog):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        public=True, sandbox=True, demo_research=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        with app.state.db.connection() as blocker:
            blocker.execute("LOCK TABLE public.demo_usage IN ACCESS EXCLUSIVE MODE")
            created = client.post("/api/sandbox", json={"preset": "empty", "research_opt_in": True})
            assert created.status_code == 201
            assert client.get("/api/sandbox").status_code == 200
        assert "demo research record_usage failed (SQLSTATE 55P03)" in caplog.text


def test_research_preserves_tighter_timeouts_and_restores_outer_settings(fresh_db):
    app = create_app(Settings(db=fresh_db, password="ranch-password", agent_token="agent-token", tick_s=3600))
    with TestClient(app):
        with app.state.db.connection() as conn:
            conn.execute("SET LOCAL lock_timeout='100ms'")
            conn.execute("SET LOCAL statement_timeout='3s'")
            seen = []

            def read_times(c):
                seen.extend(c.execute("SELECT current_setting('lock_timeout') AS lock_timeout, "
                                      "current_setting('statement_timeout') AS statement_timeout").fetchone().values())

            assert research.attempt(conn, read_times)
            read_times(conn)
            assert seen == ["100ms", "750ms", "100ms", "3s"]
