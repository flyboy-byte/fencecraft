"""W2 (docs/history/build-sheets-2026-12-02.md, 2026-12-02): F4 re-send a stored fence, F10 learned_before, F12 rotation preflight,
F15 escape alerts by collar time, F16 a late report doesn't double-count, F17 paddock history by fence ran,
F18 battery trend from her own reports. Codex repros from #59-#61 where there was one."""
from conftest import fresh_db, postgres  # noqa: F401
from test_engine import T0, Feed, app, login, open_alerts, square  # noqa: F401

from engine import alerts, fences, learning
from engine.db import get_meta
from engine.ingest import when


def test_f4_a_stored_fence_never_run_is_sent_again_then_named(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0, fence=0), feed.status(1001, T0, fence=0))
    with app.app.state.db.connection() as conn:
        v1 = fences.create(conn, square(), [], 15, None, 0, "", True)["version"]
    feed.send(feed.status(1000, T0 + 600, fence=v1), feed.status(1001, T0 + 600, fence=v1))
    with app.app.state.db.connection() as conn:
        v2 = fences.create(conn, square(d=0.0031), [], 15, None, 3600, "", True)["version"]
    ack = lambda: [feed.send({"kind": "downlink_acked", "collar": c, "group": 0, "tag": v2, "status": 0,  # noqa: E731
                              "time": T0 + 700}) for c in (1000, 1001)]
    ack()
    t = T0 + 600
    for _ in range(12):
        t += 600
        feed.send(feed.status(1000, t, fence=v2 if t >= T0 + 4200 else v1), feed.status(1001, t, fence=v1))
    db = app.app.state.db
    with db.connection() as conn:
        alerts.tick(conn, app.settings, float(t + 5))
        items = {i["collar"]: i for i in fences.desired_downlinks(conn)["items"] if i["group"] == 0}
    assert items[1001]["attempt"] == 1 and items[1000]["attempt"] == 0
    ack()  # she says "already have" again and still runs v1
    feed.send(feed.status(1001, t + 600, fence=v1))
    with db.connection() as conn:
        alerts.tick(conn, app.settings, float(t + 605))
        msg = conn.execute("SELECT message FROM alert WHERE type='fence_behind' AND cleared_at IS NULL").fetchone()
    assert f"holds fence {v2} but hasn't switched" in msg["message"]


def test_f4_the_agent_resends_on_a_new_attempt(tmp_path):
    from base_agent.core import Agent  # noqa: PLC0415
    from base_agent.store import Store  # noqa: PLC0415
    sent = []
    a = Agent(Store(str(tmp_path / "s.db")), sent.append)
    state = {"blobs": {"f5": [[3, "00"]]}, "items": [{"collar": 7, "group": 0, "tag": 5, "blob": "f5"}]}
    a.set_downlinks(state)
    n = len(sent)
    a.set_downlinks(state)
    assert len(sent) == n  # unchanged: not sent again
    state["items"][0]["attempt"] = 1
    a.set_downlinks(state)
    assert len(sent) == n + 1


def test_f10_learned_needs_this_week_else_learned_before(app):
    feed = Feed(app)
    old = T0 - 8 * 86400
    feed.send(feed.status(1000, old, audio=0), feed.status(1000, old + 600, audio=20),  # 20 warnings 8 days ago
              feed.status(1001, T0 - 1200, audio=0), feed.status(1001, T0 - 600, audio=20),  # 20 this week, 1 pulse
              feed.event(1001, T0 - 900, 3, 1))
    with app.app.state.db.connection() as conn:
        got = learning.per_collar(conn, T0, when)
    assert got[1000]["status"] == "learned_before" and got[1000]["last_warning_at"] == old + 600
    assert got[1000]["warnings_30d"] == 20
    assert got[1001]["status"] == "learned" and got[1001]["pulses_7d"] == 1


def test_f12_rotation_warns_at_save_time_and_starts_when_accepted(app):
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(c, T0, lat=34.0515, lon=-106.8985) for c in (1000, 1001)])
    pad = lambda n, lon: app.post("/api/paddocks", json={"name": n, "inclusion": square(lon, 34.05, 0.003)},  # noqa: E731
                                  headers=h).json()["id"]
    a, b, far = pad("A", -106.9), pad("B", -106.897), pad("Far", -106.88)
    for lon in (-106.8985, -106.8955, -106.8785):
        app.post("/api/marks", json={"kind": "water", "name": "tank", "lon": lon, "lat": 34.0515}, headers=h)
    app.post(f"/api/paddocks/{a}/send", json={"accept_warnings": True}, headers=h)
    steps = [{"paddock_id": a, "days": 1}, {"paddock_id": b, "days": 1}, {"paddock_id": far, "days": 1}]
    r = app.post("/api/rotation", json={"steps": steps}, headers=h)
    assert r.status_code == 409, r.text
    w = r.json()["warnings"]
    assert len(w) == 1 and w[0].startswith("step 3: B and Far don't touch")
    assert r.json()["needs_lane"] == [[b, far]]
    # Codex #77: from where the herd is now (A) to step 1 (Far) is checked too
    r = app.post("/api/rotation", json={"steps": [{"paddock_id": far, "days": 1}]}, headers=h)
    assert r.status_code == 409 and r.json()["warnings"][0].startswith("step 1 (from where the herd is now): A and Far")
    assert r.json()["needs_lane"] == [[a, far]]


def test_o17_a_lane_drawn_for_the_plan_is_checked_saved_and_clears_the_warning(app):
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(c, T0, lat=34.0515, lon=-106.8985) for c in (1000, 1001)])
    pad = lambda n, lon: app.post("/api/paddocks", json={"name": n, "inclusion": square(lon, 34.05, 0.003)},  # noqa: E731
                                  headers=h).json()["id"]
    b, far = pad("B", -106.897), pad("Far", -106.88)
    for lon in (-106.8955, -106.8785):
        app.post("/api/marks", json={"kind": "water", "name": "tank", "lon": lon, "lat": 34.0515}, headers=h)
    app.post(f"/api/paddocks/{b}/send", json={"accept_warnings": True}, headers=h)
    box = lambda w, e: [[w, 34.0505], [e, 34.0505], [e, 34.0525], [w, 34.0525]]  # noqa: E731
    short = app.post("/api/lanes/validate", json={"from_id": b, "to_id": far, "lane": box(-106.8945, -106.886)}, headers=h)
    assert short.status_code == 200 and not short.json()["ok"] and "reach" in short.json()["errors"][0]
    assert app.post("/api/lanes", json={"from_id": b, "to_id": far, "lane": box(-106.8945, -106.886)},
                    headers=h).status_code == 422  # nothing saved
    lane = box(-106.8945, -106.8795)
    assert app.post("/api/lanes/validate", json={"from_id": b, "to_id": far, "lane": lane}, headers=h).json()["ok"]
    assert app.post("/api/lanes", json={"from_id": b, "to_id": far, "lane": lane}, headers=h).status_code == 201
    steps = [{"paddock_id": b, "days": 1}, {"paddock_id": far, "days": 1}]
    r = app.post("/api/rotation", json={"steps": steps, "loop": True}, headers=h)
    assert r.status_code == 201, r.text  # the lane serves both ways, so the loop back needs none either
    assert [(x["from_id"], x["to_id"]) for x in app.get("/api/state", headers=h).json()["lanes"]] == [(b, far)]
    assert app.delete(f"/api/lanes/{far}/{b}", headers=h).status_code == 200  # either order
    assert app.get("/api/state", headers=h).json()["lanes"] == []
    r = app.post("/api/rotation", json={"steps": steps, "accept_warnings": True}, headers=h)
    assert r.status_code == 201 and r.json()["state"] == "running"


def test_f15_an_old_escape_arriving_late_opens_nothing(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0 + 600, state=0))  # inside at T0+600
    feed.send(feed.event(1000, T0, 1, 1))  # the escape from T0 arrives after it
    assert ("escape", 1000) not in open_alerts(app, h)
    feed.send(feed.event(1000, T0 + 1200, 1, 2), feed.status(1000, T0 + 900, state=0))  # new escape, older report late
    assert ("escape", 1000) in open_alerts(app, h)


def test_f16_a_late_report_between_two_does_not_double_count(app):
    feed = Feed(app)
    feed.send(feed.status(1000, T0, audio=0), feed.status(1000, T0 + 1200, audio=20))
    feed.send(feed.status(1000, T0 + 600, audio=10))
    with app.app.state.db.connection() as conn:
        n = conn.execute("SELECT sum(warnings)::int AS n FROM report WHERE collar_id=1000").fetchone()["n"]
    assert n == 20


def test_f17_paddock_history_counts_only_cows_on_its_fence(app):
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(c, T0, fence=0) for c in (1000, 1001)])
    home = app.post("/api/paddocks", json={"name": "Home", "inclusion": square()}, headers=h).json()["id"]
    app.post(f"/api/paddocks/{home}/send", json={"accept_warnings": True}, headers=h)
    with app.app.state.db.connection() as conn:
        v = fences.herd_fence(conn)["version"]
    feed.send(feed.status(1000, T0 + 600, fence=v, audio=0), feed.status(1001, T0 + 600, fence=999, audio=0))
    feed.send(feed.status(1000, T0 + 1200, fence=v, audio=3), feed.status(1001, T0 + 1200, fence=999, audio=7))
    hist = app.get(f"/api/paddocks/{home}", headers=h).json()["history"]
    assert hist[0]["warnings"] == 3


def test_f18_a_quiet_collar_keeps_her_own_trend_and_says_it_is_old(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0, batt=80), feed.status(1000, T0 + 86400, batt=60),
              feed.status(1001, T0, batt=80), feed.status(1001, T0 + 2 * 86400, batt=70))  # 1001 heard last: the clock
    got = {c["id"]: c for c in app.get("/api/fleet/health", headers=h).json()["collars"]}
    assert got[1000]["stale_since"] == T0 + 86400 and round(got[1000]["days_left"]) == 3  # 80 -> 60 % in her day
    assert got[1001]["stale_since"] is None and round(got[1001]["per_day"]) == -5


def test_f20_a_wrapped_fence_number_skips_every_one_still_held(app):
    """Codex #62 V1: at the 16-bit wrap, the next number must not be one a group, a stored-but-not-switched fence or
    an offline collar still holds."""
    feed = Feed(app)
    feed.send(*[feed.status(c, T0, fence=0) for c in (1000, 1001, 1002)])
    db = app.app.state.db
    with db.connection() as conn:
        herd = fences.create(conn, square(), [], 15, None, 0, "Herd", True)["version"]            # 1
        g = conn.execute("INSERT INTO herd_group (name, color) VALUES ('Sick pen', '#000') RETURNING id").fetchone()
        conn.execute("UPDATE collar SET group_id=%s WHERE id=1000", (g["id"],))
        own = fences.create(conn, square(), [], 15, None, 0, "Group", True, [1000])["version"]     # 2: a group's
        stored = fences.create(conn, square(), [], 15, None, 0, "Next", True)["version"]          # 3
        conn.execute("INSERT INTO delivery (collar_id, grp, version, status) VALUES (1001, 0, %s, 0)", (stored,))
        conn.execute("UPDATE collar SET fence_running=%s WHERE id=1002", (herd,))  # offline, still on fence 1
        # Jump the counter to the wrap: the newest fence is number 65535.
        conn.execute("UPDATE fence SET version=65535 WHERE version=%s", (stored,))
        conn.execute("UPDATE delivery SET version=65535 WHERE version=%s", (stored,))
        nxt = fences.create(conn, square(), [], 15, None, 0, "After the wrap", True)["version"]
        assert {herd, own} == {1, 2}
        assert nxt == 3  # 1 (collar 1002 runs it), 2 (the group's) are skipped; 65535 is collar 1001's stored one
        assert conn.execute("SELECT 1 FROM collar_fence WHERE collar_id=1000 AND version=%s", (own,)).fetchone()
