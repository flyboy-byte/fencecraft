"""A new engine brings older sandboxes up to its schema (docs/history/scopes/app-gaps-scope.md §0)."""
import re
import time
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from engine import db as engine_db
from engine.api import create_app
from engine.config import Settings
from engine.db import RANCH_TABLES, SCHEMA, Database
from engine.sandbox import COOKIE

ROOT = Path(__file__).resolve().parents[1]
NEWER = """
ALTER TABLE collar ADD COLUMN IF NOT EXISTS test_note text;
ALTER TABLE report ADD COLUMN IF NOT EXISTS test_note text;
CREATE TABLE IF NOT EXISTS test_mark (name text PRIMARY KEY);
"""


def sandbox_app(url):
    return create_app(Settings(db=url, password="ranch-password", agent_token="agent-token",
                               public=True, sandbox=True, tick_s=3600))


def make_sandboxes(url, count):
    """Ranches created by today's engine, each holding a collar and a report. Returns (cookie, schema) pairs."""
    made = []
    with TestClient(sandbox_app(url)) as client:
        for _ in range(count):
            client.cookies.clear()
            assert client.post("/api/sandbox", json={}).status_code == 201
            with psycopg.connect(url) as c:
                schema = c.execute("SELECT schema_name FROM public.sandbox ORDER BY created_at DESC LIMIT 1").fetchone()[0]
            made.append((client.cookies.get(COOKIE), schema))
    db = Database(url)
    try:
        for _, schema in made:
            db.ensure_partitions({1_781_000_000}, schema)  # June 2026
            with db.connection(schema) as conn:
                conn.execute("INSERT INTO collar (id, name) VALUES (1, 'old')")
                conn.execute("INSERT INTO report (time, collar_id, rx_time) "
                             "VALUES (to_timestamp(1781000000), 1, now())")
    finally:
        db.close()
    return made


def newer_engine(monkeypatch, tmp_path, extra):
    schema = tmp_path / "schema.sql"
    schema.write_text(SCHEMA.read_text() + extra)
    monkeypatch.setattr(engine_db, "SCHEMA", schema)


def columns(url, schema, table):
    with psycopg.connect(url) as c:
        return {r[0] for r in c.execute("SELECT column_name FROM information_schema.columns "
                                        "WHERE table_schema=%s AND table_name=%s", (schema, table))}


def test_an_old_sandbox_takes_new_database_changes(fresh_db, tmp_path, monkeypatch):
    made = make_sandboxes(fresh_db, 2)
    newer_engine(monkeypatch, tmp_path, NEWER)
    with TestClient(sandbox_app(fresh_db)) as client:
        for token, schema in made:
            for table in ("collar", "report", "report_2026_06"):
                assert "test_note" in columns(fresh_db, schema, table), (schema, table)
            assert columns(fresh_db, schema, "test_mark") == {"name"}
            with psycopg.connect(fresh_db, options=f"-c search_path={schema},public") as c:
                assert c.execute("SELECT name FROM collar").fetchone()[0] == "old"
                assert c.execute("SELECT count(*) FROM report").fetchone()[0] == 1
            client.cookies.clear()
            client.cookies.set(COOKIE, token)
            state = client.get("/api/state", headers={"X-Ranch": "mine"})
            assert state.status_code == 200 and [c["name"] for c in state.json()["collars"]] == ["old"]
    assert "test_note" in columns(fresh_db, "ranch_live", "collar")
    Database(fresh_db).close()  # and again, with nothing left to change


def test_an_expired_sandbox_is_left_alone(fresh_db, tmp_path, monkeypatch):
    (_, kept), (_, expired) = make_sandboxes(fresh_db, 2)
    with psycopg.connect(fresh_db) as c:
        c.execute("UPDATE public.sandbox SET expires_at=now()-interval '1 minute' WHERE schema_name=%s", (expired,))
    newer_engine(monkeypatch, tmp_path, NEWER)
    Database(fresh_db).close()
    assert "test_note" in columns(fresh_db, kept, "collar")
    assert "test_note" not in columns(fresh_db, expired, "collar")


def test_a_sandbox_that_cannot_upgrade_stops_alone(fresh_db, tmp_path, monkeypatch):
    (token, broken), (_, fine) = make_sandboxes(fresh_db, 2)
    with psycopg.connect(fresh_db) as c:
        c.execute(f"INSERT INTO {broken}.collar (id, name) VALUES (2, 'old')")  # two cows with one name
    newer_engine(monkeypatch, tmp_path, NEWER + "CREATE UNIQUE INDEX IF NOT EXISTS test_names ON collar (name);")
    with TestClient(sandbox_app(fresh_db)) as client:
        assert client.get("/healthz").status_code == 200
        client.cookies.set(COOKIE, token)
        assert client.get("/api/sandbox").json()["state"] == "error"  # the app offers a reset
        assert "test_note" in columns(fresh_db, fine, "collar")
        assert "test_note" not in columns(fresh_db, broken, "collar")  # its changes were undone as one
        assert client.post("/api/sandbox/reset", json={}).status_code == 200
    with psycopg.connect(fresh_db) as c:
        schema, state = c.execute("SELECT schema_name, runner_state FROM public.sandbox "
                                  "WHERE schema_name<>%s", (fine,)).fetchone()
    assert schema != broken and state != "error" and "test_note" in columns(fresh_db, schema, "collar")


def test_a_busy_sandbox_does_not_hold_up_the_engine(fresh_db, tmp_path, monkeypatch):
    (token, busy), (_, fine) = make_sandboxes(fresh_db, 2)
    monkeypatch.setattr(engine_db, "UPGRADE_WAIT", "200ms")
    newer_engine(monkeypatch, tmp_path, NEWER)
    with psycopg.connect(fresh_db) as reader:  # a long read: an export, or someone at a database prompt
        reader.execute(f"SELECT count(*) FROM {busy}.collar")
        started = time.monotonic()
        with TestClient(sandbox_app(fresh_db)) as client:
            assert time.monotonic() - started < 20 and client.get("/healthz").status_code == 200
            assert "test_note" in columns(fresh_db, fine, "collar")
            assert "test_note" not in columns(fresh_db, busy, "collar")
            client.cookies.set(COOKIE, token)
            waiting = client.get("/api/state", headers={"X-Ranch": "mine"})
            assert waiting.status_code == 503 and "being updated" in waiting.json()["detail"]
            assert client.get("/api/sandbox").json()["state"] != "error"
            client.app.state.run_jobs(client.app.state.db)  # still busy
            assert client.app.state.db.behind == {busy}
            reader.rollback()
            client.app.state.run_jobs(client.app.state.db)
            assert client.app.state.db.behind == set()
            assert "test_note" in columns(fresh_db, busy, "collar")
            assert client.get("/api/state", headers={"X-Ranch": "mine"}).status_code == 200


def test_every_ranch_table_is_listed_for_the_move_and_the_rollback(fresh_db):
    """A table added to schema.sql must also be in RANCH_TABLES and rollback-live.sql."""
    Database(fresh_db).close()
    with psycopg.connect(fresh_db) as c:
        made = {r[0] for r in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='ranch_live'")}
    assert made == set(RANCH_TABLES)
    rollback = (ROOT / "deploy" / "vps" / "rollback-live.sql").read_text()
    listed = re.search(r"ARRAY\[(.*?)\]", rollback).group(1)
    assert set(re.findall(r"'(\w+)'", listed)) == set(RANCH_TABLES)
