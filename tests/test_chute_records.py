"""Chute day records (decision #141): collar fit checks and grass heights."""
from __future__ import annotations

from conftest import fresh_db, postgres  # noqa: F401
from test_engine import T0, Feed, app, login  # noqa: F401
from test_herd_move import box

from engine.db import set_ranch_clock

D = 86400


def at(app, t):
    with app.app.state.db.connection() as conn:
        set_ranch_clock(conn, t, paused=True, sandbox=True)


def test_a_chute_day_checks_many_collars_and_they_come_due_after_the_interval(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(1001, T0), feed.status(1002, T0))
    app.post("/api/collars/1002", headers=h, json={"spare": True})  # a shelf spare isn't an animal to check
    at(app, T0 + 100)
    assert app.get("/api/chute", headers=h).json() == {"days": 30, "due": [1000, 1001], "checked": 0, "animals": 2}
    r = app.post("/api/fit-checks", headers=h, json={"collars": [1000, 1001], "notes": "loosened 1001"})
    assert r.status_code == 201 and len(r.json()) == 2
    state = app.get("/api/state", headers=h).json()
    assert state["fit_check_days"] == 30 and {c["id"]: c["fit_checked"] for c in state["collars"]}[1000] == T0 + 100
    assert app.get("/api/chute", headers=h).json()["due"] == []
    at(app, T0 + 100 + 30 * D)
    assert app.get("/api/chute", headers=h).json()["due"] == [1000, 1001]
    assert app.post("/api/chute/settings", headers=h, json={"fit_check_days": 45}).status_code == 200
    assert app.get("/api/chute", headers=h).json()["due"] == []
    [last] = app.get("/api/collars/1001/fit-checks", headers=h).json()[:1]
    assert last["notes"] == "loosened 1001"


def test_fit_checks_refuse_unknown_retired_and_future_dates(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(1001, T0))
    at(app, T0 + 100)
    app.post("/api/collars/1001", headers=h, json={"retired": True})
    assert app.post("/api/fit-checks", headers=h, json={"collars": [4040]}).status_code == 404
    assert app.post("/api/fit-checks", headers=h, json={"collars": [1001]}).status_code == 409
    assert app.post("/api/fit-checks", headers=h, json={"collars": [1000], "checked_on": "2099-01-01"}).status_code == 422
    assert app.post("/api/fit-checks", json={"collars": [1000]}).status_code == 401  # visitors can't record


def test_grass_heights_are_dated_readings_on_the_paddock_and_read_only_once_archived(app):
    h = login(app)
    at(app, T0 + 100)
    pid = app.post("/api/paddocks", headers=h, json={"name": "East", "inclusion": box(0, .003)}).json()["id"]
    r = app.post(f"/api/paddocks/{pid}/heights", headers=h, json={"height_cm": 12.7, "residual_cm": 5.1, "notes": "after rain"})
    assert r.status_code == 201, r.text
    assert app.post(f"/api/paddocks/{pid}/heights", headers=h, json={"height_cm": 5, "residual_cm": 9}).status_code == 422
    detail = app.get(f"/api/paddocks/{pid}", headers=h).json()
    assert [(x["height_cm"], x["residual_cm"], x["notes"]) for x in detail["heights"]] == [(12.7, 5.1, "after rain")]
    hid = detail["heights"][0]["id"]
    second = app.post(f"/api/paddocks/{pid}/heights", headers=h, json={"height_cm": 20}).json()["id"]
    assert app.delete(f"/api/paddocks/{pid}/heights/{second}", headers=h).status_code == 204
    assert [x["id"] for x in app.get(f"/api/paddocks/{pid}/heights", headers=h).json()] == [hid]
    # An unused paddock is deleted, not archived: send a fence from it first so removal archives it.
    Feed(app).send(Feed(app).status(1000, T0))
    assert app.post(f"/api/paddocks/{pid}/send", headers=h, json={"accept_warnings": True}).is_success
    assert app.delete(f"/api/paddocks/{pid}", headers=h).status_code == 204
    assert [x["id"] for x in app.get(f"/api/paddocks/{pid}/heights", headers=h).json()] == [hid]
    assert app.post(f"/api/paddocks/{pid}/heights", headers=h, json={"height_cm": 9}).status_code == 404
