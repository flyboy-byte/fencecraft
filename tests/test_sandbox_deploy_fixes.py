"""The five problems found before the sandbox's first deploy (docs/history/audits/claude-pr-review-2026-11-30.md)."""
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from engine import sandbox_runner
from engine.api import create_app
from engine.config import Settings
from engine.db import SCHEMA, Database, LayoutConflict
from engine.resources import Capacity, ResourceBudget
from engine.sandbox import COOKIE, COOKIE_DAYS
from engine.sandbox_runner import MIN_HOLD_SECONDS, RETRY_DELAYS, SafetyViolation, Supervisor, choose
from engine.sandbox_settings import validate

ROOT = Path(__file__).resolve().parents[1]
ROLLBACK = ROOT / "deploy" / "vps" / "rollback-live.sql"


def old_layout(url, *, collar=False):
    """What an engine from before the sandbox leaves in the database when it starts."""
    with psycopg.connect(url) as c:
        c.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        c.execute(SCHEMA.read_text())
        if collar:
            c.execute("INSERT INTO collar (id, name) VALUES (1, 'legacy')")
            c.execute("CREATE TABLE report_2026_06 PARTITION OF report "
                      "FOR VALUES FROM ('2026-06-01+00') TO ('2026-07-01+00')")
            c.execute("INSERT INTO report (time, collar_id, rx_time) VALUES ('2026-06-10+00', 1, '2026-06-10+00')")
            c.execute("INSERT INTO event (time, rx_time, collar_time, collar_id, code, name, value, seq) "
                      "VALUES (now(), now(), 1, 1, 1, 'first', 0, 1)")


def tables(url, schema):
    with psycopg.connect(url) as c:
        return {r[0] for r in c.execute("SELECT tablename FROM pg_tables WHERE schemaname=%s", (schema,))}


def roll_back(url):
    with psycopg.connect(url, autocommit=True) as c:
        c.execute(ROLLBACK.read_text())


def test_rollback_script_restores_the_old_layout_and_upgrading_again_works(fresh_db):
    old_layout(fresh_db, collar=True)
    Database(fresh_db).close()
    roll_back(fresh_db)
    assert {"meta", "collar", "report", "report_2026_06", "event"} <= tables(fresh_db, "public")
    assert not tables(fresh_db, "ranch_live")
    old_layout(fresh_db)  # the old engine starts again on it
    with psycopg.connect(fresh_db) as c:
        assert c.execute("SELECT to_regnamespace('ranch_live')").fetchone()[0] is None
        assert c.execute("SELECT name FROM collar").fetchone()[0] == "legacy"
        assert c.execute("SELECT count(*) FROM report").fetchone()[0] == 1
        c.execute("INSERT INTO event (time, rx_time, collar_time, collar_id, code, name, value, seq) "
                  "VALUES (now(), now(), 2, 1, 1, 'second', 0, 2)")  # the id sequence came along
    db = Database(fresh_db)
    try:
        with db.connection() as conn:
            assert conn.execute("SELECT count(*) AS n FROM event").fetchone()["n"] == 2
            assert conn.execute("SELECT count(*) AS n FROM report_2026_06").fetchone()["n"] == 1
        assert not {"collar", "report", "report_2026_06"} & tables(fresh_db, "public")
    finally:
        db.close()


def test_empty_tables_from_an_old_engine_do_not_stop_the_new_one(fresh_db):
    old_layout(fresh_db, collar=True)
    Database(fresh_db).close()
    old_layout(fresh_db)  # rolled back without the script: an empty ranch
    db = Database(fresh_db)
    try:
        with db.connection() as conn:
            assert conn.execute("SELECT name FROM collar").fetchone()["name"] == "legacy"
        assert not {"meta", "collar", "report"} & tables(fresh_db, "public")
    finally:
        db.close()


def test_data_in_both_layouts_stops_clearly_and_changes_nothing(fresh_db):
    old_layout(fresh_db, collar=True)
    Database(fresh_db).close()
    old_layout(fresh_db, collar=True)
    before = tables(fresh_db, "public"), tables(fresh_db, "ranch_live")
    with pytest.raises(LayoutConflict, match="public.collar"):
        Database(fresh_db)
    with pytest.raises(psycopg.errors.RaiseException, match="both layouts"):
        roll_back(fresh_db)
    assert (tables(fresh_db, "public"), tables(fresh_db, "ranch_live")) == before


def rows(*names, watched=True):
    return [{"schema_name": n, "watched": watched} for n in names]


def test_a_third_ranch_waits_its_turn():
    held, waiting = {"a": 0.0, "b": 1.0}, {"c": 2.0}
    assert choose(rows("a", "b", "c"), held, waiting, 2, 10) == ["a", "b"]
    assert choose(rows("a", "b", "c"), held, waiting, 2, MIN_HOLD_SECONDS) == ["c", "b"]
    # Nobody is watching b: it gives way at once. An unwatched waiter never takes a held slot.
    away = rows("a", "c") + rows("b", watched=False)
    assert choose(away, held, waiting, 2, 10) == ["a", "c"]
    assert choose(rows("a", "b") + rows("c", watched=False), held, waiting, 2, 10 * MIN_HOLD_SECONDS) == ["a", "b"]
    # With nobody waiting, a ranch keeps its slot for as long as it stays eligible.
    assert choose(rows("a", "b"), held, {}, 2, 10 * MIN_HOLD_SECONDS) == ["a", "b"]


def test_longest_waiting_ranch_goes_first():
    held, waiting = {"a": 0.0}, {"b": 20.0, "c": 5.0}
    assert choose(rows("a", "b", "c"), held, waiting, 1, MIN_HOLD_SECONDS) == ["c"]


def sandbox_app(url):
    return create_app(Settings(db=url, password="ranch-password", agent_token="agent-token",
                               public=True, sandbox=True, tick_s=3600))


class Fake:
    """Stands in for a simulator session."""
    def __init__(self, db, settings, row, ranches, out):
        self.error = None

    def tick(self, row, now):
        if self.error:
            raise self.error
        return "running"

    def close(self, *, save):
        pass


def supervisor(app, tmp_path, limit, now):
    budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
    return Supervisor(app.state.db, None, ROOT, tmp_path, limit, budget=budget, clock=lambda: now[0])


def test_three_browsers_two_slots_no_reload_churn(fresh_db, tmp_path, monkeypatch):
    loads = []
    monkeypatch.setattr(sandbox_runner, "Session", lambda *a: loads.append(a[2]["schema_name"]) or Fake(*a))
    app = sandbox_app(fresh_db)
    now = [1000.0]
    with TestClient(app) as client:
        cookies = []
        for _ in range(3):
            client.cookies.clear()
            assert client.post("/api/sandbox", json={}).status_code == 201
            cookies.append(client.cookies.get(COOKIE))
        boss = supervisor(app, tmp_path, 2, now)

        def poll():
            states = []
            for token in cookies:
                client.cookies.clear()
                client.cookies.set(COOKIE, token)
                with app.state.db.connection() as conn:  # as if 10 s passed: every ranch is watched
                    conn.execute("UPDATE public.sandbox SET last_seen=now()")
                states.append(client.get("/api/sandbox").json()["state"])
            return states

        for _ in range(20):
            boss.tick()
            states = poll()
            now[0] += 5
        assert len(loads) == 2 and sorted(states) == ["queued", "running", "running"]
        now[0] += MIN_HOLD_SECONDS
        boss.tick()
        assert len(loads) == 3 and len(set(loads)) == 3
        assert sorted(poll()) == ["queued", "running", "running"]
        boss.close()


@pytest.mark.parametrize("error", [ZeroDivisionError("model"), SafetyViolation("pulse")])
def test_a_failing_ranch_is_retried_with_backoff(fresh_db, tmp_path, monkeypatch, error):
    loads = []

    def failing(*args):
        loads.append(1)
        session = Fake(*args)
        session.error = error
        return session

    monkeypatch.setattr(sandbox_runner, "Session", failing)
    app = sandbox_app(fresh_db)
    now = [1000.0]
    with TestClient(app) as client:
        assert client.post("/api/sandbox", json={}).status_code == 201
        boss = supervisor(app, tmp_path, 2, now)
        state = lambda: client.get("/api/sandbox").json()["state"]
        boss.tick()
        if isinstance(error, SafetyViolation):
            assert state() == "error"
            now[0] += 3600
            boss.tick()
            assert len(loads) == 1
            return
        for attempt, delay in enumerate(RETRY_DELAYS, start=1):
            assert state() == "retrying" and len(loads) == attempt
            now[0] += delay - 1
            boss.tick()
            assert len(loads) == attempt
            now[0] += 1
            boss.tick()
        assert state() == "error" and len(loads) == len(RETRY_DELAYS) + 1


@pytest.mark.parametrize("section,name", [("cows", "forage_pull"), ("cows", "memory_half_life_d"),
                                          ("gps", "tau_s"), ("gps", "bad_every_h")])
def test_settings_the_model_divides_by_refuse_zero(section, name):
    with pytest.raises(ValueError, match=name):
        validate({section: {name: 0}})


def test_each_visit_extends_the_ranch_and_its_cookie(fresh_db):
    app = sandbox_app(fresh_db)
    with TestClient(app) as client:
        assert client.post("/api/sandbox", json={}).status_code == 201
        token = client.cookies.get(COOKIE)
        with app.state.db.connection() as conn:
            conn.execute("UPDATE public.sandbox SET expires_at=now()+interval '1 hour', "
                         "last_seen=now()-interval '13 days'")
        visit = client.get("/api/sandbox")
        cookie = visit.headers["set-cookie"]
        assert f"{COOKIE}={token}" in cookie and f"Max-Age={COOKIE_DAYS * 86400}" in cookie
        assert {"HttpOnly", "SameSite=strict"} <= set(cookie.split("; "))
        with app.state.db.connection() as conn:
            left = conn.execute("SELECT expires_at - now() > interval '13 days 23 hours' AS ok, expires_at "
                                "FROM public.sandbox").fetchone()
        assert left["ok"]
        assert visit.json()["expires_at"][:19] == left["expires_at"].isoformat()[:19]
