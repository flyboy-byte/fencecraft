"""Regressions for the engine findings in docs/history/audits/claude-full-audit-2026-12-02.md (#1, #5, #6, #7).
Each was a probe that passed while its bug was there; these assert the fixed behaviour."""
from conftest import fresh_db, postgres  # noqa: F401
from test_engine import T0, Feed, _guided_setup, app, login, square  # noqa: F401

from engine import alerts, fences, moves, rotation, strips
from engine.db import get_meta, set_meta


def _stop_during_lock(monkeypatch, app, path, h):
    """The owner's Stop commits between the job reading its plan and taking the lock."""
    real, sent = moves.lock, {}

    def lock(conn):
        if not sent:
            sent["r"] = None
            sent["r"] = app.post(path, headers=h).json()
        real(conn)

    monkeypatch.setattr(moves, "lock", lock)
    return sent, real


def test_stop_strips_holds_when_the_job_steps_at_the_same_time(app, monkeypatch):
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(cid, T0, lat=34.0505, lon=-106.8985) for cid in (1000, 1001)])
    app.post("/api/fences", json={"inclusion": square(-106.9, 34.05, 0.003), "accept_warnings": True}, headers=h)
    pad = app.post("/api/paddocks", json={"name": "Long", "inclusion": square(-106.9, 34.05, 0.003)},
                   headers=h).json()["id"]
    assert app.post("/api/strip", json={"paddock_id": pad, "heading": "N", "step_m": 50, "every_h": 24,
                                        "accept_warnings": True}, headers=h).status_code == 201
    db = app.app.state.db
    with db.connection() as conn:
        set_meta(conn, "strip", {**get_meta(conn, "strip"), "next_at": 0})
    sent, _ = _stop_during_lock(monkeypatch, app, "/api/strip/stop", h)
    with db.connection() as conn:
        strips.advance(conn)
    assert sent["r"]["state"] == "stopped"
    assert app.get("/api/strip", headers=h).json()["state"] == "stopped"


def test_stop_rotation_holds_when_the_job_would_start_the_next_move(app, monkeypatch):
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(cid, T0, lat=34.0515, lon=-106.8985) for cid in (1000, 1001)])
    a = app.post("/api/paddocks", json={"name": "A", "inclusion": square(-106.9, 34.05, 0.003)}, headers=h).json()["id"]
    b = app.post("/api/paddocks", json={"name": "B", "inclusion": square(-106.897, 34.05, 0.003)}, headers=h).json()["id"]
    app.post(f"/api/paddocks/{a}/send", json={"accept_warnings": True}, headers=h)
    app.post("/api/rotation", json={"steps": [{"paddock_id": a, "days": 1}, {"paddock_id": b, "days": 1}],
                                    "accept_warnings": True}, headers=h)
    db = app.app.state.db
    with db.connection() as conn:
        p = get_meta(conn, "rotation")
        set_meta(conn, "rotation", {**p, "arrived_at": p["arrived_at"] - 2 * 86400})
    sent, real = _stop_during_lock(monkeypatch, app, "/api/rotation/stop", h)
    with db.connection() as conn:
        rotation.advance(conn)
    monkeypatch.setattr(moves, "lock", real)
    with db.connection() as conn:
        assert get_meta(conn, "rotation")["state"] == "stopped" and not moves.running(conn)


def test_guided_move_ignores_an_escape_by_a_cow_not_in_the_move(app):
    cows = (1000, 1001, 1002)
    h, feed = _guided_setup(app, cows)
    feed.send(feed.status(1003, T0 + 10, lat=34.0515, lon=-106.8985))
    assert app.post("/api/groups", json={"name": "Sick pen", "collars": [1003]}, headers=h).status_code == 201
    t = T0 + 3600
    feed.send(*[feed.status(cid, t, lat=34.0515, lon=-106.8985 + 0.0002 * (cid - 1000)) for cid in cows],
              feed.event(1003, t + 5, 1, 7))  # ESCAPE from the grouped cow
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
        assert get_meta(conn, "herd_move")["mode"] == "guide"


def _move_alerts(app):
    with app.app.state.db.connection() as conn:
        return conn.execute("SELECT id, message, cleared_at IS NOT NULL AS cleared FROM alert "
                            "WHERE type='move_waiting' ORDER BY id").fetchall()


def test_guided_give_up_alert_stays_open(app):
    cows = (1000, 1001, 1002)
    h, feed = _guided_setup(app, cows)
    t = T0 + 3600
    feed.send(*[feed.status(cid, t, lat=34.0515, lon=-106.8985 + 0.0002 * (cid - 1000)) for cid in cows],
              feed.event(1001, t + 5, 1, 7))  # an escape in the move
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
        moves.advance(conn)
    rows = _move_alerts(app)
    assert [r["cleared"] for r in rows] == [False] and "Guiding stopped" in rows[0]["message"]


def test_a_guided_move_that_gave_up_tries_again_once_the_herd_settles(app):
    """2026-12-22: the live demo waited 25 h behind one escape because nothing tried again."""
    cows = (1000, 1001, 1002)
    h, feed = _guided_setup(app, cows)
    t = T0 + 3600

    def look(at, extra=(), lat=34.0515):
        with app.app.state.db.connection() as conn:
            fence = get_meta(conn, "herd_move")["open"]
        feed.send(*[feed.status(cid, at, lat=lat, lon=-106.8985 + 0.0002 * (cid - 1000), fence=fence) for cid in cows], *extra)
        with app.app.state.db.connection() as conn:
            moves.advance(conn)
            return get_meta(conn, "herd_move")

    plan = look(t, [feed.event(1001, t + 5, 1, 7)])
    if plan["mode"] == "guide":
        plan = look(t + 60)
    assert plan["mode"] == "open" and plan["give_ups"] == 1
    gave_up = plan["gave_up_at"]
    assert look(gave_up + 3600)["mode"] == "open"  # too soon
    assert look(gave_up + 7300, lat=34.2)["mode"] == "open"  # cows outside the opened fence
    burst = [feed.event(1000 + k % 3, gave_up + 7500 + k, 3, 20 + k) for k in range(4)]
    assert look(gave_up + 7600, burst)["mode"] == "open"  # four pulses in one report: let them settle
    assert look(gave_up + 8200)["mode"] == "open"  # still within three reports
    plan = look(gave_up + 9400)  # the same four, longer ago: an ordinary day inside a fence
    assert all(r["cleared"] for r in _move_alerts(app))  # "guiding stopped" isn't true any more
    assert plan["mode"] == "guide" and plan["stage"] == "guiding"
    plan = look(gave_up + 10000)
    assert plan["mode"] == "guide"  # the old escape doesn't end it again
    plan = look(gave_up + 11300, [feed.event(1001, gave_up + 11200, 1, 40)])  # over two reports since any step
    assert plan["mode"] == "open" and plan["give_ups"] == 2
    assert look(plan["gave_up_at"] + 3 * 3600)["mode"] == "open"  # the second wait is twice as long
    again = plan["gave_up_at"]
    look(again + 9000, [feed.event(1001, again + 8900, 1, 41)])  # an escape during the longer wait
    assert look(again + 4 * 3600 + 100)["mode"] == "open"  # counts for all of it, not only the last 2 h


def test_guided_stall_alert_is_one_open_row(app):
    cows = (1000, 1001, 1002)
    h, feed = _guided_setup(app, cows)
    t = T0 + 3600
    pos = lambda t, f=feed.opened: [feed.status(cid, t, lat=34.0515, lon=-106.8985 + 0.0002 * (cid - 1000), fence=f)  # noqa
                                    for cid in cows]  # they run the opened fence (a step waits for that, #108 F4)
    feed.send(*pos(t))
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
        plan = get_meta(conn, "herd_move")
        assert plan["steps"] == 1
        set_meta(conn, "herd_move", {**plan, "moved_at": t - 7 * 3600})  # back of the herd still for 7 h
    for k in range(1, 4):
        feed.send(*pos(t + k * 1300, plan["open"]))
        with app.app.state.db.connection() as conn:
            moves.advance(conn)
    rows = _move_alerts(app)
    assert [r["cleared"] for r in rows] == [False] and "hasn't moved on" in rows[0]["message"]


def test_a_stored_fence_the_collar_never_switches_to_is_flagged(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0, fence=0), feed.status(1001, T0, fence=0))
    with app.app.state.db.connection() as conn:
        v1 = fences.create(conn, square(), [], 15, None, 0, "", True)["version"]
    feed.send(feed.status(1000, T0 + 600, fence=v1), feed.status(1001, T0 + 600, fence=v1))
    with app.app.state.db.connection() as conn:
        v2 = fences.create(conn, square(d=0.0031), [], 15, None, 3600, "", True)["version"]  # switches on in 1 h
    for cid in (1000, 1001):
        feed.send({"kind": "downlink_acked", "collar": cid, "group": 0, "tag": v2, "status": 0, "time": T0 + 700})
    t = T0 + 600
    for _ in range(12):  # 2 h of reports: 1000 switches, 1001 never does
        t += 600
        on = v2 if t >= T0 + 600 + 3600 else v1
        feed.send(feed.status(1000, t, fence=on), feed.status(1001, t, fence=v1))
    with app.app.state.db.connection() as conn:
        alerts.tick(conn, app.settings, float(t + 5))
        behind = conn.execute("SELECT message FROM alert WHERE type='fence_behind' AND cleared_at IS NULL").fetchall()
    assert len(behind) == 1 and "1 collar" in behind[0]["message"]


def test_fence_active_counts_only_a_fence_sent_to_that_collar(app):
    """Codex audit R3: FENCE_ACTIVE carries the version's low byte. It used to take the newest fence with that byte
    anywhere on the ranch, and read the off-fence 0 as fence 256."""
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0, fence=0), feed.status(1001, T0, fence=0))
    with app.app.state.db.connection() as conn:
        v1 = fences.create(conn, square(), [], 15, None, 0, "", True)["version"]
    feed.send({"kind": "downlink_acked", "collar": 1000, "group": 0, "tag": v1, "status": 0, "time": T0 + 10})
    feed.send(feed.event(1000, T0 + 20, 13, 1, v1), feed.event(1001, T0 + 20, 13, 2, v1))
    running = {c["id"]: c["fence_running"] for c in app.get("/api/state", headers=h).json()["collars"]}
    assert running[1000] == v1 and not running[1001]  # 1001 was never sent it: wait for her full STATUS
    with app.app.state.db.connection() as conn:
        conn.execute("UPDATE collar SET fence_off_at=%s WHERE id=1000", (T0 + 30,))
    feed.send(feed.event(1000, T0 + 40, 13, 3, 0))
    running = {c["id"]: c["fence_running"] for c in app.get("/api/state", headers=h).json()["collars"]}
    assert running[1000] == 0


def test_a_late_fence_active_cannot_roll_back_the_running_fence(app):
    """Codex #76: arrival order used to win between two FENCE_ACTIVE events, and an older one rolled the fence back."""
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0, fence=0))
    with app.app.state.db.connection() as conn:
        v1 = fences.create(conn, square(), [], 15, None, 0, "", True)["version"]
        v2 = fences.create(conn, square(d=0.0035), [], 15, None, 0, "", True)["version"]
    for v in (v1, v2):
        feed.send({"kind": "downlink_acked", "collar": 1000, "group": 0, "tag": v, "status": 0, "time": T0 + 10})
    running = lambda: {c["id"]: c["fence_running"] for c in app.get("/api/state", headers=h).json()["collars"]}[1000]  # noqa: E731
    feed.send(feed.event(1000, T0 + 900, 13, 1, v2))
    assert running() == v2
    feed.send(feed.event(1000, T0 + 500, 13, 2, v1))  # older, arrives late
    assert running() == v2
    feed.send(feed.status(1000, T0 + 700, fence=v1))  # a STATUS older than the activation can't either
    assert running() == v2
    feed.send(feed.status(1000, T0 + 1200, fence=v1))  # a newer STATUS can
    assert running() == v1
