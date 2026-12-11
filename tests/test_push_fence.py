"""Move system v7, the push fence (server/engine/push.py): the line rule, the forecast, and a move where one cow
stays put while the herd walks on."""
from conftest import fresh_db, postgres  # noqa: F401
from test_engine import T0, Feed, app, login, square  # noqa: F401

from engine import forecast, guide, moves, push
from engine.db import get_meta


def test_the_line_goes_where_only_a_couple_are_left_behind():
    ahead = [10.0, 20.0] + [200.0 + i for i in range(28)]
    assert push.herd_line(ahead, 15.0, 1000.0) == 200.0 - 15.0 - guide.BACK_MARGIN_M  # zone and v6's margin
    assert push.herd_line([300.0] * 30, 15.0, 100.0) == 100.0  # never past the new paddock


def test_cows_left_behind_are_capped_in_all_not_only_per_step():
    assert push.room_behind(30, 0) == 2      # two at a step
    assert push.room_behind(30, 2) == 1      # 3 of 30 behind in all
    assert push.room_behind(30, 3) == 0 and push.room_behind(30, 8) == 0
    assert push.room_behind(5, 0) == 1 and push.room_behind(5, 1) == 0  # a small herd: one at most


def test_the_forecast_runs_the_cow_model_on_reports_and_repeats():
    cows = [{"id": i, "x": 50.0 + i, "y": 50.0, "vx": 0.2, "vy": 0.0, "dry_min": 60} for i in range(4)]
    area, water = [(0, 0), (300, 0), (300, 100), (0, 100)], [(280.0, 50.0)]
    a = forecast.forecast(cows, area, water, 60, T0, 34.0, -106.9)
    b = forecast.forecast(cows, area, water, 60, T0, 34.0, -106.9)
    assert a == b and len(a[0]) == forecast.SAMPLES
    assert all(-60 < x < 360 for runs in a.values() for x, _ in runs)


def start_trial(app, body):
    """Trial move options are refused on the live ranch's API (PLAN A3); the engine still runs them for a sandbox."""
    with app.app.state.db.connection() as conn:
        out = moves.start(conn, moves.MoveIn(**body))
    assert "needs_confirmation" not in out, out
    return out


def test_trial_move_options_are_sandbox_only(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0, lon=-106.8985))
    app.post("/api/fences", json={"inclusion": square(-106.9, 34.05, 0.003), "name": "West", "accept_warnings": True},
             headers=h)
    east = {"inclusion": square(-106.897, 34.05, 0.003), "name": "East", "mode": "guide", "accept_warnings": True}
    for extra in ({"guide_version": 7}, {"report_min": 2}, {"lag_report_min": 1}):
        r = app.post("/api/move", json=east | extra, headers=h)
        assert r.status_code == 403 and "sandbox" in r.json()["detail"], extra
    assert app.post("/api/move", json=east, headers=h).status_code == 201  # the plain v6 guided move


def test_one_cow_staying_put_does_not_stop_the_move(app):
    h, feed = login(app), Feed(app)
    ids = list(range(1000, 1020))
    still, rest = ids[0], ids[1:]
    lat = lambda i: 34.0505 + 0.00008 * (i % 20)  # noqa: E731
    feed.send(*[feed.status(c, T0, lat=lat(c), lon=-106.8990) for c in ids])
    assert app.post("/api/fences", json={"inclusion": square(-106.9, 34.05, 0.003), "name": "West",
                                         "accept_warnings": True}, headers=h).status_code in (200, 201)
    body = {"inclusion": square(-106.897, 34.05, 0.003), "name": "East", "mode": "guide",
            "guide_version": 7, "report_min": 2, "lag_report_min": 1, "accept_warnings": True}
    assert app.post("/api/move", json=body, headers=h).status_code == 403  # a trial: sandbox only (PLAN A3)
    begin = start_trial(app, body)["begin"]
    db = app.app.state.db
    for k in range(40):  # the herd walks east over 40 reports of 2 min; one cow stays by the west edge
        t = begin + 120 * k
        lon = min(-106.8955, -106.8990 + 0.00025 * k)
        feed.send(*[feed.status(c, t, lat=lat(c), lon=-106.8993 if c == still else lon) for c in ids])
        with db.connection() as conn:
            moves.advance(conn)
            plan = get_meta(conn, "herd_move")
        if str(still) in plan.get("lagging", {}):
            break
    assert plan["steps"] >= 1 or plan["dest"] is not None
    assert list(plan["lagging"]) == [str(still)]
    with db.connection() as conn:
        own = conn.execute("SELECT collar_id FROM collar_fence").fetchall()
        cfg = conn.execute("SELECT a.collar_id, c.settings FROM collar_config a JOIN config c USING (version)").fetchall()
        assert [r["collar_id"] for r in own] == [still]
        assert cfg[0]["collar_id"] == still and cfg[0]["settings"]["report_interval_min"] == 1
        from engine import fences
        assert fences.current_config(conn)["settings"]["report_interval_min"] == 2
        items = {(i["collar"], i["group"]): i for i in fences.desired_downlinks(conn)["items"]}
        assert items[(still, 1)]["tag"] != items[(rest[0], 1)]["tag"]
    app.post("/api/move/cancel", headers=h)
    with db.connection() as conn:
        assert not conn.execute("SELECT 1 FROM collar_config").fetchall()
        assert fences.current_config(conn)["settings"]["report_interval_min"] == 10


def test_move_mode_reports_lapse_on_the_collar_and_in_the_engine_and_a_reboot_gets_them_again(app):
    """The faster report rate is temporary (CONFIG ttl_q): collars go back after fences.TEMP_TTL_Q quarter hours or a
    reboot. The engine expects the usual rate from the same time, and offers it again to a collar that rebooted."""
    from engine import fences
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(c, T0, lon=-106.8985) for c in (1000, 1001)])
    app.post("/api/fences", json={"inclusion": square(-106.9, 34.05, 0.003), "name": "West", "accept_warnings": True},
             headers=h)
    start_trial(app, {"inclusion": square(-106.897, 34.05, 0.003), "name": "East", "mode": "guide",
                      "report_min": 2, "accept_warnings": True})
    db = app.app.state.db
    with db.connection() as conn:
        cfg = fences.current_config(conn)
        assert cfg["settings"]["report_interval_min"] == 2 and cfg["settings"]["ttl_q"] == fences.TEMP_TTL_Q
        plan = get_meta(conn, "herd_move")
        assert plan["fast_until"] == plan["started"] + fences.TEMP_TTL_Q * 900
        before = {i["collar"]: i for i in fences.desired_downlinks(conn)["items"] if i["group"] == 1}
    feed.send(feed.event(1001, T0 + 300, 12, 1))  # collar 1001 rebooted: its flash only has the lasting setting
    with db.connection() as conn:
        after = {i["collar"]: i for i in fences.desired_downlinks(conn)["items"] if i["group"] == 1}
    assert after[1001]["attempt"] == before[1001]["attempt"] + 1 and after[1000] == before[1000]
    t = plan["fast_until"] + 60
    feed.send(*[feed.status(c, t, lon=-106.8985) for c in (1000, 1001)])  # the ranch clock passes the lapse
    with db.connection() as conn:
        moves.advance(conn)
        assert fences.current_config(conn)["settings"]["report_interval_min"] == 10
        assert not fences.current_config(conn)["settings"].get("ttl_q")
        assert get_meta(conn, "herd_move")["state"] == "running"  # the move itself carries on


def test_a_wrapping_move_sends_smaller_fences_and_keeps_them(app):
    """v8 (wrap.py) through the engine: the fence it sends is stored, so the next step only shrinks it."""
    h, feed = login(app), Feed(app)
    ids = list(range(1000, 1010))
    lat = lambda i: 34.0505 + 0.00005 * (i % 10)  # noqa: E731
    feed.send(*[feed.status(c, T0, lat=lat(c), lon=-106.8990) for c in ids])
    app.post("/api/fences", json={"inclusion": square(-106.9, 34.05, 0.003), "name": "West", "accept_warnings": True},
             headers=h)
    begin = start_trial(app, {"inclusion": square(-106.897, 34.05, 0.003), "name": "East", "mode": "guide",
                              "guide_version": 8, "accept_warnings": True})["begin"]
    for k in range(1, 12):  # the herd walks east, a report every 10 min
        t = begin + 600 * k
        with app.app.state.db.connection() as conn:  # they run the fence last sent: a step waits for that (#108 F4)
            running = get_meta(conn, "herd_move")["open"]
        feed.send(*[feed.status(c, t, lat=lat(c), lon=min(-106.8955, -106.8990 + 0.0003 * k), fence=running) for c in ids])
        with app.app.state.db.connection() as conn:
            moves.advance(conn)
            plan = get_meta(conn, "herd_move")
        if plan["steps"] or plan["dest"] is not None:
            break
    assert plan["steps"] >= 1 and plan["wrap_rings"], plan.get("reason")
    from opcodec import MT_FENCE_CHUNK, decode_fence_blob
    with app.app.state.db.connection() as conn:  # what the collars get: the moving ring, with the opened ground outside
        row = conn.execute("SELECT version, frames FROM fence WHERE herd ORDER BY seq DESC LIMIT 1").fetchone()
    blob = b"".join(bytes.fromhex(p)[4:] for t, p in row["frames"] if t == MT_FENCE_CHUNK)
    spec = decode_fence_blob(row["version"], blob)
    assert spec.outer and len(spec.outer) >= 3 and not spec.exclusions
