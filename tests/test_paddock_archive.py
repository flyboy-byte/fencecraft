"""Removing used map paddocks must retain their sent-fence history and grazing exports."""
import csv
import io

import pytest

from engine.db import set_meta, set_ranch_clock
from test_engine import T0, Feed, app, login, square  # noqa: F401


def setup_paddock(app):
    headers, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0))
    body = {"name": "North", "inclusion": square()}
    pad = app.post("/api/paddocks", headers=headers, json=body).json()["id"]
    sent = app.post(f"/api/paddocks/{pad}/send", headers=headers, json={"accept_warnings": True}).json()["version"]
    feed.send(feed.status(1000, T0 + 600, fence=sent))
    with app.app.state.db.connection() as conn:
        set_ranch_clock(conn, T0 + 3600, paused=True)
    return headers, pad, sent, body


def test_used_paddock_is_archived_without_losing_exports_or_changing_the_fence(app, monkeypatch):
    from engine import paddocks
    monkeypatch.setattr(paddocks, "MAX_PADDOCKS", 1)
    headers, pad, version, body = setup_paddock(app)
    path = "/api/export/grazing.csv"
    before = app.get(path, headers=headers).text
    assert len(list(csv.DictReader(io.StringIO(before)))) == 1
    assert app.delete(f"/api/paddocks/{pad}", headers=headers).status_code == 204
    assert app.get("/api/paddocks", headers=headers).json() == []
    assert app.get(path, headers=headers).text == before
    state = app.get("/api/state", headers=headers).json()
    assert state["paddocks"] == [] and state["fence"]["current"]["version"] == version
    from engine import fleet
    from engine.db import LIVE_SCHEMA
    with app.app.state.db.connection() as conn:
        digest = fleet.ranch(conn, LIVE_SCHEMA)
        assert digest["paddocks"] == 0 and digest["map"]["paddocks"] == []
    assert [p["id"] for p in app.get("/api/paddocks?archived=true", headers=headers).json()] == [pad]
    archived = app.get(f"/api/paddocks/{pad}", headers=headers).json()
    assert archived["archived"] is True and archived["history"]
    assert app.post(f"/api/paddocks/{pad}/send", headers=headers, json={"accept_warnings": True}).status_code == 404
    assert app.post(f"/api/paddocks/{pad}", headers=headers, json=body).status_code == 404
    assert app.post(f"/api/paddocks/{pad}/notes", headers=headers, json={"notes": "changed"}).status_code == 404
    assert app.post("/api/rotation", headers=headers,
                    json={"steps": [{"paddock_id": pad, "days": 1}]}).status_code == 404
    # Names and active-paddock slots can be reused without rewriting the old paddock's identity.
    new = app.post("/api/paddocks", headers=headers, json=body)
    assert new.status_code == 201 and new.json()["id"] != pad


def test_unused_paddock_is_removed_instead_of_archived(app):
    headers = login(app)
    pad = app.post("/api/paddocks", headers=headers, json={"name": "Draft", "inclusion": square()}).json()["id"]
    assert app.delete(f"/api/paddocks/{pad}", headers=headers).status_code == 204
    assert app.get(f"/api/paddocks/{pad}", headers=headers).status_code == 404
    assert app.get("/api/paddocks?archived=true", headers=headers).json() == []


@pytest.mark.parametrize("key, plan", [
    ("herd_move", {"state": "running", "paddock_id": "PAD"}),
    ("strip", {"state": "running", "paddock_id": "PAD"}),
    ("rotation", {"state": "running", "steps": [{"paddock_id": "PAD", "days": 1}], "i": 0}),
])
def test_removal_requires_finishing_automation_that_references_the_paddock(app, key, plan):
    headers, pad, _, _ = setup_paddock(app)
    import json
    plan = json.loads(json.dumps(plan).replace('"PAD"', str(pad)))
    with app.app.state.db.connection() as conn:
        set_meta(conn, key, plan)
    response = app.delete(f"/api/paddocks/{pad}", headers=headers)
    assert response.status_code == 409
    assert "stop" in response.json()["detail"].lower()
    with app.app.state.db.connection() as conn:
        assert conn.execute("SELECT archived FROM paddock WHERE id=%s", (pad,)).fetchone()["archived"] is False


def test_archive_column_upgrades_existing_records_without_changing_their_history(app):
    from engine.db import SCHEMA
    headers, pad, _, _ = setup_paddock(app)
    before = app.get("/api/export/grazing.csv", headers=headers).text
    with app.app.state.db.connection() as conn:
        conn.execute("ALTER TABLE paddock DROP COLUMN archived")
        conn.execute(SCHEMA.read_text())
        assert conn.execute("SELECT archived FROM paddock WHERE id=%s", (pad,)).fetchone()["archived"] is False
    assert app.get("/api/export/grazing.csv", headers=headers).text == before


def test_archive_hides_lanes_and_rejects_new_connections_to_the_archived_paddock(app):
    headers, pad, _, _ = setup_paddock(app)
    other = app.post("/api/paddocks", headers=headers,
                     json={"name": "East", "inclusion": square(lon=-106.897)}).json()["id"]
    lane = {"from_id": pad, "to_id": other, "lane": [
        [-106.8975, 34.051], [-106.8965, 34.051], [-106.8965, 34.052], [-106.8975, 34.052]]}
    created = app.post("/api/lanes", headers=headers, json=lane)
    assert created.status_code == 201, created.text
    assert len(app.get("/api/state", headers=headers).json()["lanes"]) == 1
    assert app.delete(f"/api/paddocks/{pad}", headers=headers).status_code == 204
    assert app.get("/api/state", headers=headers).json()["lanes"] == []
    assert app.post("/api/lanes", headers=headers, json=lane).status_code == 404


@pytest.mark.parametrize("loop, expected", [(False, 204), (True, 409)])
def test_completed_rotation_step_only_blocks_archiving_if_it_will_loop_back(app, loop, expected):
    headers, pad, _, _ = setup_paddock(app)
    other = app.post("/api/paddocks", headers=headers,
                     json={"name": "East", "inclusion": square(lon=-106.897)}).json()["id"]
    with app.app.state.db.connection() as conn:
        set_meta(conn, "rotation", {"state": "running", "loop": loop, "i": 1,
                                   "steps": [{"paddock_id": pad, "days": 1}, {"paddock_id": other, "days": 1}]})
    assert app.delete(f"/api/paddocks/{pad}", headers=headers).status_code == expected
