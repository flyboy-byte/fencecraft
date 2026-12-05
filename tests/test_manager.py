"""F29 slices A-C: the simulated ranch manager (sim/opsim/manager.py)."""
import json

import pytest

from conftest import fresh_db, postgres  # noqa: F401
from test_engine import T0, Feed, app, login, square  # noqa: F401

from opsim import manager as M


def state(t, collars, paddocks=(1, 2), move=None):
    return {"ranch_time": t, "report_interval_min": 10, "paddocks": [{"id": i} for i in paddocks], "move": move,
            "collars": [{"id": i, "last_rx": rx, "truth": "hidden"} for i, rx in collars]}


def test_a_same_observations_same_decisions_whatever_is_hidden():
    a = state(T0, [(1, T0 - 60), (2, T0 - 60)])
    b = json.loads(json.dumps(a))
    for c in b["collars"]:
        c["truth"] = "something else"
        c["battery_inside"] = 3
    oa, ob = M.observe(a, None), M.observe(b, None)
    assert oa == ob and M.digest(oa) == M.digest(ob)
    assert M.decide(oa, M.Memory()) == M.decide(ob, M.Memory())
    assert [d["do"] for d in M.decide(oa, M.Memory())] == ["start_rotation"]


def test_a_wont_start_what_it_cannot_follow():
    obs = M.observe(state(T0, [(1, T0 - 60), (2, T0 - 9000), (3, T0 - 9000)]), None)
    got = M.decide(obs, M.Memory())
    assert "start_rotation" not in [d["do"] for d in got]
    assert [d["do"] for d in got].count("inspect_collar") == 1  # one trip at a time


def test_c_a_field_visit_takes_ranch_time_and_survives_a_restart(tmp_path):
    log = tmp_path / "m.jsonl"
    world = {"t": T0, "rx": T0 - 9000}
    calls = []

    def call(method, path, body):
        calls.append((method, path, body))
        if path == "state":
            return 200, state(world["t"], [(1, world["rx"]), (2, world["t"] - 60), (3, world["t"] - 60)], paddocks=(1,))
        if path == "rotation":
            return 200, None
        if path == "sandbox/movement":
            return 200, {"truth": {"collars": {"1": {"on_cow": False}}}}
        return 200, {}

    m = M.Manager(call, str(log), act=True, sandbox=True)
    assert [r["do"] for r in m.tick()] == ["inspect_collar", "wait"]  # one paddock: nothing to rotate
    world["t"] += 600
    assert m.tick() == []  # still on the way
    m = M.Manager(call, str(log), act=True, sandbox=True)  # a restart part way
    world["t"] += M.TRIP_S
    rows = m.tick()
    assert [r["do"] for r in rows] == ["finish_task"]
    assert rows[0]["found"] == "collar off, in the grass" and rows[0]["fixed"]
    assert ("POST", "sandbox/drill", {"kind": "refit", "collar_id": 1}) in calls
    m = M.Manager(call, str(log), act=True, sandbox=True)
    world["t"] += 600
    assert [r["do"] for r in m.tick()] == []  # not redone, not repeated for the same silence


def test_b_runs_one_rotation_never_twice_and_steps_back_for_a_person(app, tmp_path):
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(c, T0, lat=34.0515, lon=-106.8985) for c in (1000, 1001)])
    west, east = square(-106.9, 34.05, 0.003), square(-106.897, 34.05, 0.003)
    for name, ring in (("West", west), ("East", east)):
        assert app.post("/api/paddocks", json={"name": name, "inclusion": ring}, headers=h).status_code in (200, 201)
        app.post("/api/marks", json={"kind": "water", "name": f"{name} trough", "lon": ring[0][0] + 0.0015,
                                     "lat": ring[0][1] + 0.0015}, headers=h)
    assert app.post("/api/fences", json={"inclusion": west, "name": "West", "accept_warnings": True},
                    headers=h).status_code in (200, 201)

    def call(method, path, body):
        r = app.request(method, f"/api/{path}", json=body, headers=h)
        return r.status_code, r.json()

    log = tmp_path / "m.jsonl"
    shadow = M.Manager(call, str(tmp_path / "shadow.jsonl"))
    assert [r["do"] for r in shadow.tick()] == ["start_rotation"]
    assert call("GET", "rotation", None)[1] is None  # shadow: logged, not done

    m = M.Manager(call, str(log), act=True)
    rows = m.tick()
    # Touching paddocks, a trough in each: nothing to warn about, so it starts.
    assert rows[0]["do"] == "start_rotation" and rows[0]["ok"], str(rows[0])
    assert call("GET", "rotation", None)[1]["state"] == "running"
    assert m.tick() == [] and M.Manager(call, str(log), act=True).tick() == []  # never a second one, even restarted
    call("POST", "rotation/stop", None)  # a person takes over
    m = M.Manager(call, str(log), act=True)
    assert [r["do"] for r in m.tick()] == ["pause"]
    assert m.tick() == []  # stays out of it


def test_b_a_warning_goes_to_a_person_and_is_not_retried_at_once(app, tmp_path):
    h = login(app)
    west, far = square(-106.9, 34.05, 0.003), square(-106.89, 34.05, 0.003)  # apart, no lane
    for name, ring in (("West", west), ("Far", far)):
        app.post("/api/paddocks", json={"name": name, "inclusion": ring}, headers=h)
    app.post("/api/fences", json={"inclusion": west, "name": "West", "accept_warnings": True}, headers=h)
    Feed(app).send(Feed(app).status(1000, T0, lat=34.0515, lon=-106.8985))

    def call(method, path, body):
        r = app.request(method, f"/api/{path}", json=body, headers=h)
        return r.status_code, r.json()

    m = M.Manager(call, str(tmp_path / "m.jsonl"), act=True)
    rows = m.tick()
    assert rows[0]["do"] == "start_rotation" and not rows[0]["ok"] and "lane" in " ".join(rows[0]["ask_person"])
    assert call("GET", "rotation", None)[1] is None  # the warning was not accepted for the owner
    assert m.tick() == []  # waits RETRY_S before asking again


def test_every_call_goes_to_the_one_ranch_and_a_missing_sandbox_fails_closed():
    """Codex #68 P1: the sandbox CLI sent its cookie but read and wrote the shared ranch."""
    import http.server
    import threading

    import pytest

    seen, sandbox_ok = [], {"code": 200}

    class Stub(http.server.BaseHTTPRequestHandler):
        def _answer(self):
            seen.append((self.command, self.path, self.headers.get("X-Ranch"), self.headers.get("Cookie")))
            code = sandbox_ok["code"] if self.path == "/api/sandbox" else 200
            body = json.dumps({"token": "t"} if self.path == "/api/login" else {}).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = do_POST = _answer

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_port}"
    try:
        call = M.web(url, None, "sid=abc", ranch="mine")
        call("GET", "state", None)
        call("GET", "rotation", None)
        call("POST", "rotation", {"steps": []})
        assert all(r == "mine" and c == "sid=abc" for _, _, r, c in seen)
        assert not any(p == "/api/login" for _, p, _, _ in seen)  # a sandbox is the cookie's, not the password's
        seen.clear()
        M.web(url, "pw", ranch="live")("GET", "state", None)
        assert [r for _, _, r, _ in seen] == ["live", "live"]
        sandbox_ok["code"] = 404
        with pytest.raises(SystemExit, match="no sandbox"):
            M.web(url, None, "sid=gone", ranch="mine")
        with pytest.raises(SystemExit, match="cookie"):
            M.web(url, None, None, ranch="mine")
    finally:
        srv.shutdown()


def test_a_failed_rotation_read_is_unavailable_not_none_and_a_cut_log_line_is_skipped(tmp_path):
    log = tmp_path / "m.jsonl"
    log.write_text(json.dumps({"do": "wait", "key": "k1", "why": "x", "t": T0}) + "\n" + '{"do": "start_rot')
    calls = []

    def call(method, path, body):
        calls.append((method, path))
        if path == "state":
            return 200, state(T0, [(1, T0 - 60), (2, T0 - 60)])
        return 503, None  # the rotation read fails

    m = M.Manager(call, str(log), act=True)
    assert "k1" in m.mem.done
    assert m.tick() == [] and ("POST", "rotation") not in calls
    m.write({"do": "wait", "key": "after_crash", "t": T0})
    assert "after_crash" in M.Manager(call, str(log)).mem.done


@pytest.mark.parametrize("applied", [True, False])
def test_c2_an_unanswered_write_is_settled_from_the_ranch_before_anything_else(tmp_path, applied):
    log = tmp_path / "m.jsonl"
    posts, rotation = [], [None]

    def call(method, path, body):
        if path == "state":
            return 200, state(T0, [(1, T0 - 60), (2, T0 - 60)])
        if method == "GET":
            return 200, rotation[0]
        posts.append(body)
        if applied:
            rotation[0] = {"state": "running", "started": T0 + 5, "steps": body["steps"]}
        raise TimeoutError("no answer")

    first = M.Manager(call, str(log), act=True).tick()
    assert first[0]["unknown"] and first[0]["action"]
    again = M.Manager(call, str(log), act=True)  # restarted before it knew
    [row] = again.tick()
    assert row["do"] == "reconciled" and row["applied"] is applied and row["action"] == first[0]["action"]
    assert again.mem.rotation_started == (T0 + 5 if applied else None) and not again.mem.pending
    assert len(posts) == 1  # not sent twice by the look that settled it


def test_a_journal_is_only_replayed_for_its_bound_ranch(tmp_path):
    log = str(tmp_path / "m.jsonl")
    manager = M.Manager(lambda *_: None, log, journal_id="mine")
    manager.write({"do": "wait", "key": "test", "t": T0})
    assert "test" in M.Manager(lambda *_: None, log, journal_id="mine").mem.done
    with pytest.raises(ValueError, match="another ranch"):
        M.Manager(lambda *_: None, log, journal_id="live")
