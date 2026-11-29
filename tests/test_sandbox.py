import time

import psycopg
from fastapi.testclient import TestClient

from engine.api import create_app
from engine.config import Settings
from engine.db import Database, SCHEMA, ranch_now, set_ranch_clock
from engine.sandbox import COOKIE

MINE = {"X-Ranch": "mine"}


def test_browser_ranches_are_isolated_and_resettable(fresh_db):
    app = create_app(Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                              public=True, sandbox=True, tick_s=3600))
    with TestClient(app, base_url="https://testserver") as client:
        db = app.state.db
        with db.connection() as conn:
            conn.execute("INSERT INTO collar (id, name) VALUES (1, 'live')")
        assert client.get("/api/state", headers=MINE).status_code == 404
        created = client.post("/api/sandbox", json={"preset": "demo"})
        assert created.status_code == 201, created.text
        assert {"HttpOnly", "SameSite=strict", "Secure"} <= set(created.headers["set-cookie"].split("; "))
        first_cookie = client.cookies.get(COOKIE)
        assert client.post("/api/sandbox", json={}).status_code == 409
        with db.connection() as conn:
            first = conn.execute("SELECT schema_name FROM public.sandbox").fetchone()["schema_name"]
        with db.connection(first) as conn:
            conn.execute("INSERT INTO collar (id, name) VALUES (1, 'first')")
        assert client.get("/api/state", headers=MINE).json()["collars"][0]["name"] == "first"
        assert client.get("/api/state").json()["collars"][0]["name"] == "live"
        assert client.get("/api/state", headers={"X-Ranch": first}).status_code == 404
        assert client.get("/api/visitors", headers=MINE).status_code == 401

        client.cookies.clear()
        assert client.get("/api/state", headers=MINE).status_code == 404
        assert client.post("/api/sandbox", json={"preset": "cper-yearlings"}).status_code == 201
        second_cookie = client.cookies.get(COOKIE)
        assert client.get("/api/state", headers=MINE).json()["collars"] == []
        assert client.post("/api/collars/1", headers=MINE, json={"name": "wrong ranch"}).status_code == 404

        client.cookies.set(COOKIE, first_cookie, domain="testserver.local", path="/")
        assert client.get("/api/state", headers=MINE).json()["collars"][0]["name"] == "first"
        assert client.post("/api/collars/1", headers=MINE, json={"name": "renamed"}).status_code == 200
        assert client.get("/api/state").json()["collars"][0]["name"] == "live"
        reset = client.post("/api/sandbox/reset", json={"preset": "empty"})
        assert reset.status_code == 200, reset.text
        assert reset.json()["preset"] == "empty"
        assert client.get("/api/state", headers=MINE).json()["collars"] == []
        assert client.delete("/api/sandbox").status_code == 204
        assert client.get("/api/sandbox").status_code == 404
        client.cookies.set(COOKIE, second_cookie, domain="testserver.local", path="/")
        assert client.get("/api/sandbox").json()["preset"] == "cper-yearlings"


def test_legacy_live_schema_and_ranch_clock(fresh_db, monkeypatch):
    with psycopg.connect(fresh_db) as conn:
        conn.execute("CREATE EXTENSION postgis")
        conn.execute(SCHEMA.read_text())
        conn.execute("INSERT INTO collar (id, name) VALUES (1, 'legacy')")
        conn.execute("CREATE TABLE report_2026_06 PARTITION OF report "
                     "FOR VALUES FROM ('2026-06-01') TO ('2026-07-01')")
        conn.execute("INSERT INTO report (time, collar_id, rx_time) VALUES ('2026-06-10', 1, '2026-06-10')")
        conn.execute("INSERT INTO meta VALUES ('ranch_clock', '{\"ranch\": 10000, \"wall\": 100}')")

    monkeypatch.setattr(time, "time", lambda: 105)
    db = Database(fresh_db)
    try:
        with db.connection() as conn:
            assert conn.execute("SELECT current_schema() AS name").fetchone()["name"] == "ranch_live"
            assert conn.execute("SELECT name FROM collar").fetchone()["name"] == "legacy"
            assert conn.execute("SELECT count(*) AS n FROM report_2026_06").fetchone()["n"] == 1
            assert ranch_now(conn) == 10005
            set_ranch_clock(conn, 20000, speed=60)
        monkeypatch.setattr(time, "time", lambda: 110)
        with db.connection() as conn:
            assert ranch_now(conn) == 20300
            set_ranch_clock(conn, 20300, speed=60, paused=True)
        monkeypatch.setattr(time, "time", lambda: 120)
        with db.connection() as conn:
            assert ranch_now(conn) == 20300
    finally:
        db.close()


def test_expired_ranches_and_daily_create_limit(fresh_db):
    app = create_app(Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                              sandbox=True, tick_s=3600))
    with TestClient(app) as client:
        for _ in range(5):
            assert client.post("/api/sandbox", json={}).status_code == 201
            with app.state.db.connection() as conn:
                old_schema = conn.execute("SELECT schema_name FROM public.sandbox").fetchone()["schema_name"]
                conn.execute("UPDATE public.sandbox SET expires_at=now()-interval '1 second'")
            assert client.get("/api/state", headers=MINE).status_code == 404
        assert client.post("/api/sandbox", json={}).status_code == 429
        with app.state.db.connection() as conn:
            assert conn.execute("SELECT count(*) AS n FROM public.sandbox").fetchone()["n"] == 1
            conn.execute("UPDATE public.sandbox_creation SET day=current_date-1")
        assert client.post("/api/sandbox", json={}).status_code == 201
        with app.state.db.connection() as conn:
            assert conn.execute("SELECT to_regnamespace(%s) AS n", (old_schema,)).fetchone()["n"] is None
