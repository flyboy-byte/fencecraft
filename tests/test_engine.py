"""The engine against a real Postgres: ingest, the fence pipeline, alerts and the API."""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from engine.db import get_meta
from engine import alerts, fences
from engine.api import create_app
from engine.config import Settings
from opcodec import DG_FENCE, F_ACK_REQ, MT_EVENT, MT_STATUS, Config, Event, Status, decode_fence_blob

T0 = 1_780_000_800  # ranch time, 2026-05-28
AGENT = {"Authorization": "Bearer agent-token-123"}


def _finish(ws):
    """Let the engine close its side before the test client cancels it: otherwise about 1 exit in 10 raised CancelledError
    after every check had passed (2026-12-22)."""
    ws.send_text("done")
    while ws.receive()["type"] != "websocket.close":
        pass


def square(lon=-106.9, lat=34.05, d=0.003):
    return [[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d]]


class Feed:
    """Plays the base agent."""

    def __init__(self, client):
        self.c, self.seq, self.fc, self.store = client, 0, 0, "store-a"

    def send(self, *msgs, expect=200):
        items = []
        for m in msgs:
            self.seq += 1
            items.append({"seq": self.seq, "msg": m})
        r = self.c.post("/api/agent/ingest", json={"store_id": self.store, "stats": {"radio_connected": True},
                                                    "items": items}, headers=AGENT)
        assert r.status_code == expect, r.text
        return r.json()

    def uplink(self, collar, mtype, payload, t, flags=0):
        self.fc += 1
        return {"kind": "uplink", "rx_time": t, "collar": collar, "type": mtype, "flags": flags, "fc": self.fc,
                "rssi": -90, "snr": 5.0, "via": 0, "payload": payload.hex()}

    def status(self, collar, t, lat=34.0515, lon=-106.8985, state=0, batt=80, fence=0, audio=0, pulses=0, valid=True):
        s = Status(t, round(lat * 1e7), round(lon * 1e7), 10, 9, batt, 25, 0, state, 0, fence, audio, pulses, 0, 0,
                   1 if valid else 0)
        return self.uplink(collar, MT_STATUS, s.encode(), t + 1)

    def event(self, collar, t, code, seq, value=0, lat=34.0515, lon=-106.8985):
        e = Event(t, code, value, seq, round(lat * 1e7), round(lon * 1e7))
        import struct
        return self.uplink(collar, MT_EVENT, struct.pack(Event.FMT, t, code, value, seq, e.lat_e7, e.lon_e7), t + 2,
                           F_ACK_REQ)


@pytest.fixture
def app(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123", tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        client.settings = settings
        yield client


def login(c) -> dict:
    r = c.post("/api/login", json={"password": "ranch-password"})
    assert r.status_code == 200
    c.cookies.clear()
    return {"Authorization": f"Bearer {r.json()['token']}"}


def tick(c, wall=None):
    with c.app.state.db.connection() as conn:
        alerts.tick(conn, c.settings, wall or time.time())


def open_alerts(c, h):
    return {(a["type"], a["collar_id"]) for a in c.get("/api/alerts", headers=h).json() if not a["cleared"]}



def test_a_pulse_says_what_the_collar_saw(app):
    """Codex #100 B-I2: a PULSE's value carries the level and what HIT saw; both pulses still count."""
    h, feed = login(app), Feed(app)
    feed.send(feed.event(1000, T0, 3, 1, value=1), feed.event(1000, T0 + 60, 3, 2, value=0x12),
              feed.event(1000, T0 + 120, 3, 3, value=0x23))
    ev = {e["t"]: (e["value"], e["delivery"]) for e in app.get("/api/events", headers=h).json()}
    assert ev == {T0: (1, "none"), T0 + 60: (2, "seen"), T0 + 120: (3, "not_seen")}
    assert "not_seen" in app.get("/api/export/events.csv", headers=h).text


def test_an_early_event_alerts_now_and_counts_once(app):
    """Codex #95: an escape sent ahead of a backlog raises its alert at once, doesn't move the ack past unsent rows,
    and its in-order copy later is the same event."""
    h, feed = login(app), Feed(app)
    old = feed.status(1000, T0, audio=1)
    esc = feed.event(1000, T0 + 7200, 1, 9)  # ESCAPE, two hours after the backlog's report
    r = app.post("/api/agent/ingest", headers=AGENT, json={"store_id": "store-a", "items": [{"seq": 1, "msg": old}],
                                                          "early": [{"seq": 5, "msg": esc}]})
    assert r.json()["acked"] == 1  # seq 2-4 are still unsent: the ack stops at the batch
    assert ("escape", 1000) in open_alerts(app, h)
    app.post("/api/agent/ingest", headers=AGENT, json={"store_id": "store-a", "items": [
        {"seq": 2, "msg": feed.status(1000, T0 + 600, audio=1)}, {"seq": 5, "msg": esc}]})
    assert len([e for e in app.get("/api/events", headers=h).json() if e["name"] == "ESCAPE"]) == 1
    assert ("escape", 1000) in open_alerts(app, h)  # an older report arriving late doesn't close it

def test_auth(app):
    for path in ("/api/state", "/api/alerts", "/api/export/events.csv", "/api/config"):
        assert app.get(path).status_code == 401
    assert app.post("/api/agent/ingest", json={"store_id": "x"}).status_code == 401
    assert app.get("/api/state", headers=AGENT).status_code == 401  # the agent's token can't act as the owner
    h = login(app)
    assert app.post("/api/agent/ingest", json={"store_id": "x"}, headers=h).status_code == 401
    assert app.get("/api/state", headers={"Authorization": "Bearer 99999999999.00"}).status_code == 401
    with pytest.raises(Exception):
        with app.websocket_connect("/api/agent/ws") as ws:
            ws.receive_text()
    for _ in range(10):
        app.post("/api/login", json={"password": "wrong-guess"})
    assert app.post("/api/login", json={"password": "ranch-password"}).status_code == 429


def test_ingest_once_and_live_state(app):
    h, feed = login(app), Feed(app)
    msgs = [feed.status(1000, T0, audio=5), feed.status(1000, T0 + 600, audio=8), feed.event(1000, T0 + 610, 3, 5),
            feed.status(1000, T0 + 1200, audio=8, valid=False, lat=0, lon=0)]
    assert feed.send(*msgs)["acked"] == 4
    again = app.post("/api/agent/ingest", json={"store_id": "store-a", "items": [{"seq": 1, "msg": msgs[0]}]},
                     headers=AGENT)
    assert again.json()["acked"] == 4
    feed.send(feed.event(1000, T0 + 610, 3, 5))  # the collar resent it: same event
    st = app.get("/api/state", headers=h).json()
    c = st["collars"][0]
    assert c["id"] == 1000 and abs(c["lat"] - 34.0515) < 1e-6  # the last valid position stays
    assert c["audio_today"] == 8 and st["base"]["online"] and 0 <= st["ranch_time"] - (T0 + 612) < 5
    assert c["warnings_24h"] == 3  # the herd list's count: the first report is only the baseline
    assert len(app.get("/api/events", headers=h).json()) == 1
    track = app.get("/api/collars/1000/track?hours=2", headers=h).json()["points"]
    assert len(track) == 2 and [p[4] for p in track] == [0, 3]  # first report is the baseline, then 3 new warnings
    early = app.get(f"/api/collars/1000/track?hours=2&end={T0 + 300}", headers=h).json()
    assert len(early["points"]) == 1 and early["pulses"] == []  # a day picked on the cow page: only up to its end
    days = app.get("/api/collars/1000/days?days=3", headers=h).json()["days"]
    assert len(days) == 3 and days[0]["t"] < days[-1]["t"]
    assert sum(x["warnings"] for x in days) == 3 and sum(x["pulses"] for x in days) == 1
    # A11: the animal record.
    assert app.post("/api/collars/1000", json={"tag": "B-17", "animal_class": "heifer", "born": "2024-03-01",
                                               "notes": "Bad left foot"}, headers=h).status_code == 200
    rec = app.get("/api/collars/1000", headers=h).json()
    assert (rec["tag"], rec["animal_class"], rec["born"], rec["notes"]) == ("B-17", "heifer", "2024-03-01", "Bad left foot")
    assert app.post("/api/collars/1000", json={"born": "2024-02-31"}, headers=h).status_code == 422
    assert app.post("/api/collars/1000", json={"animal_class": "unicorn"}, headers=h).status_code == 422
    app.post("/api/collars/1000", json={"notes": ""}, headers=h)
    assert app.get("/api/collars/1000", headers=h).json()["notes"] is None and rec["tag"] == "B-17"
    health = {c["id"]: c for c in app.get("/api/fleet/health", headers=h).json()["collars"]}
    assert health[1000]["last_rx"] and health[1000]["per_day"] is None  # under a day of reports: no trend yet
    assert all(x["m"] is None or x["m"] >= 0 for x in days) and sum(x["fixes"] for x in days) == len(track)  # the same fixes as the track
    stats = app.get("/api/stats/animals", headers=h).json()[0]
    assert stats["warnings"] == 3 and stats["pulses"] == 1
    assert sum(x["warnings"] for x in app.get("/api/stats/hourly?hours=2", headers=h).json()["hours"]) == 3
    assert app.get("/api/heatmap", headers=h).json()["cells"]
    assert "PULSE" in app.get("/api/export/events.csv", headers=h).text
    assert app.get("/api/export/reports.csv", headers=h).text.count("\n") == 4
    # A new local database in the agent starts its numbers again.
    feed.store, feed.seq = "store-b", 0
    feed.send(feed.status(1001, T0 + 700))
    assert len(app.get("/api/state", headers=h).json()["collars"]) == 2


def test_a_bad_message_does_not_block_the_queue(app):
    h, feed = login(app), Feed(app)
    bad = {"kind": "uplink", "rx_time": T0, "collar": 1000, "type": MT_STATUS, "flags": 0, "fc": 1, "rssi": 0,
           "snr": 0, "via": 0, "payload": "00"}
    assert feed.send(bad, feed.status(1001, T0))["acked"] == 2
    assert [c["id"] for c in app.get("/api/state", headers=h).json()["collars"]] == [1001]


def test_fence_validation(app):
    h = login(app)

    def v(**body):
        return app.post("/api/fences/validate", json=body, headers=h).json()

    assert v(inclusion=square())["ok"]
    assert "crosses itself" in v(inclusion=[square()[i] for i in (0, 2, 1, 3)])["errors"][0]
    assert "too narrow" in v(inclusion=[[-106.9, 34.05], [-106.897, 34.05], [-106.897, 34.0502],
                                        [-106.9, 34.0502]])["errors"][0]
    assert not v(inclusion=square(), zone_width_m=2)["ok"]
    assert not v(inclusion=square()[:2])["ok"]
    assert "inside" in v(inclusion=square(), exclusions=[square(-106.8975, 34.051, 0.001)])["errors"][0]
    assert not v(inclusion=square(d=0.5))["ok"]
    neck = [[-106.9, 34.05], [-106.898, 34.05], [-106.898, 34.0509], [-106.897, 34.0509], [-106.897, 34.05],
            [-106.895, 34.05], [-106.895, 34.052], [-106.897, 34.052], [-106.897, 34.0511], [-106.898, 34.0511],
            [-106.898, 34.052], [-106.9, 34.052]]
    assert "pinches" in v(inclusion=neck)["errors"][0]


def test_fence_delivery_pipeline(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(1001, T0, lat=34.06))  # 1001 is north of the fence
    r = app.post("/api/fences", json={"inclusion": square()}, headers=h)
    assert r.status_code == 409 and "outside" in r.json()["warnings"][0]
    first = app.post("/api/fences", json={"inclusion": square(), "accept_warnings": True}, headers=h).json()
    assert first["version"] == 1
    with app.websocket_connect("/api/agent/ws", headers=AGENT) as ws:
        msg = ws.receive_json()
        assert [(i["collar"], i["tag"]) for i in msg["items"]] == [(1000, 1), (1001, 1)]
        frames = msg["blobs"]["f1"]
        blob = b"".join(bytes.fromhex(p)[4:] for t, p in frames if t == 0x10)
        spec = decode_fence_blob(1, blob)
        assert len(spec.inclusion) == 4 and spec.zone_width_m == 15
        assert max(abs(a - b) for p, q in zip(spec.inclusion, square()) for a, b in zip(p, q)) < 3e-6
        # 1000 stores it, then runs it.
        feed.send({"kind": "downlink_acked", "collar": 1000, "group": DG_FENCE, "tag": 1, "status": 0})
        d = app.get("/api/state", headers=h).json()["fence"]["delivery"]
        assert d == {"version": 1, "target": 2, "stored": 1, "running": 0, "waiting": 1}
        feed.send(feed.status(1000, T0 + 600, fence=1))
        d = app.get("/api/state", headers=h).json()["fence"]["delivery"]
        assert d["running"] == 1 and d["stored"] == 0
        # A move scheduled for later: a collar without the current fence gets that first.
        feed.send(feed.status(1002, T0 + 601))
        app.post("/api/fences", json={"inclusion": square(d=0.0035), "delay_s": 7200, "accept_warnings": True},
                 headers=h)
        while True:
            tags = {i["collar"]: i["tag"] for i in ws.receive_json()["items"]}
            if 2 in tags.values():
                break
        assert tags == {1000: 2, 1001: 1, 1002: 1}
        feed.send({"kind": "downlink_acked", "collar": 1002, "group": DG_FENCE, "tag": 1, "status": 0})
        while ({i["collar"]: i["tag"] for i in ws.receive_json()["items"]}) != {1000: 2, 1001: 1, 1002: 2}:
            pass
        _finish(ws)
    feed.send(feed.event(1002, T0 + 900, 13, 40, 1))  # FENCE_ACTIVE shows without waiting for the next report
    assert {c["id"]: c["fence_running"] for c in app.get("/api/state", headers=h).json()["collars"]}[1002] == 1
    detail = app.get("/api/fences/1", headers=h).json()
    assert {c["id"]: c["status"] for c in detail["collars"]}[1000] == "running"
    gj = app.get("/api/export/fences.geojson", headers=h).json()
    assert len(gj["features"]) == 2
    fs = app.get("/api/state", headers=h).json()["fence"]
    assert fs["current"]["version"] == 1 and fs["next"]["version"] == 2


def test_polled_downlinks_match_the_websocket(app):
    """The standalone base polls GET /api/agent/downlinks; it must see what the WebSocket sends, and 304 when nothing
    changed."""
    h, feed = login(app), Feed(app)
    assert app.get("/api/agent/downlinks").status_code == 401
    feed.send(feed.status(1000, T0))
    app.post("/api/fences", json={"inclusion": square(), "accept_warnings": True}, headers=h)
    r = app.get("/api/agent/downlinks", headers=AGENT)
    assert r.status_code == 200 and r.headers["etag"]
    with app.websocket_connect("/api/agent/ws", headers=AGENT) as ws:
        assert ws.receive_text() == r.text
        _finish(ws)
    assert [(i["collar"], i["tag"]) for i in r.json()["items"]] == [(1000, 1)]
    same = app.get("/api/agent/downlinks", headers={**AGENT, "If-None-Match": r.headers["etag"]})
    assert same.status_code == 304 and same.content == b""
    feed.send({"kind": "downlink_acked", "collar": 1000, "group": DG_FENCE, "tag": 1, "status": 0})
    feed.send(feed.status(1001, T0 + 60))
    changed = app.get("/api/agent/downlinks", headers={**AGENT, "If-None-Match": r.headers["etag"]})
    assert changed.status_code == 200 and changed.headers["etag"] != r.headers["etag"]
    assert {i["collar"] for i in changed.json()["items"]} == {1000, 1001}


def test_an_escape_with_her_fix_inside_the_fence_waits_for_a_report_outside(app):
    """O14: the collar also gives up after three warning rounds; a fix inside her fence is GPS at the line, not news."""
    h, feed = login(app), Feed(app)
    v = app.post("/api/fences", json={"inclusion": square(), "accept_warnings": True}, headers=h).json()["version"]
    edge = -106.9 + 0.003  # the square's east side
    feed.send(feed.status(1000, T0, fence=v), feed.status(1001, T0, fence=v))
    feed.send(feed.event(1000, T0 + 100, 1, 1, lon=edge - 0.00003))  # ESCAPE, about 3 m inside
    got = open_alerts(app, h)
    assert ("escape_at_line", 1000) in got and ("escape", 1000) not in got
    feed.send(feed.status(1000, T0 + 300, state=3, fence=v, valid=False))  # still given up, no fix: no news
    got = open_alerts(app, h)
    assert ("escape_at_line", 1000) in got and ("escape", 1000) not in got
    alert = next(a for a in app.get("/api/alerts", headers=h).json() if a["type"] == "escape_at_line")
    assert "3 m inside" in alert["message"]
    feed.send(feed.status(1000, T0 + 600, state=3, fence=v, lon=edge + 0.0003))  # still given up, now 28 m out
    got = open_alerts(app, h)
    assert ("escape", 1000) in got and ("escape_at_line", 1000) not in got
    feed.send(feed.event(1001, T0 + 700, 1, 1, lon=edge + 0.0002))  # a fix outside: an escape straight away
    assert ("escape", 1001) in open_alerts(app, h)
    feed.send(feed.event(1001, T0 + 1300, 1, 2, lon=edge - 0.0001), feed.status(1001, T0 + 1400, state=0, fence=v))
    assert ("escape", 1001) not in open_alerts(app, h)

    # Codex #76: a report alone (escaped, fix outside) raises the escape; a late inside-the-line event older than it
    # changes nothing.
    feed.send(feed.status(1002, T0, fence=v), feed.status(1002, T0 + 600, state=3, fence=v, lon=edge + 0.0003))
    got = open_alerts(app, h)
    assert ("escape", 1002) in got
    feed.send(feed.event(1002, T0 + 100, 1, 1, lon=edge - 0.00003))
    got = open_alerts(app, h)
    assert ("escape", 1002) in got and ("escape_at_line", 1002) not in got


def test_codex_77_escape_order_outside_on_activation_and_a_late_fix(app):
    """Codex #77: a RETURN closes the escape whatever order they arrive in; an outside-on-activation report alone
    raises its notice; a fix arriving after an unplaced escape says where she is."""
    h, feed = login(app), Feed(app)
    v = app.post("/api/fences", json={"inclusion": square(), "accept_warnings": True}, headers=h).json()["version"]
    edge = -106.9 + 0.003
    feed.send(*[feed.status(c, T0, fence=v) for c in (1000, 1001, 1002)])
    feed.send(feed.event(1000, T0 + 200, 2, 2))  # RETURN first
    feed.send(feed.event(1000, T0 + 100, 1, 1, lon=edge - 0.00003))  # then the older ESCAPE
    got = open_alerts(app, h)
    assert ("escape_at_line", 1000) not in got and ("escape", 1000) not in got
    feed.send(feed.status(1001, T0 + 600, state=4, fence=v, lon=edge + 0.0003))  # outside when it switched on
    assert ("outside_fence", 1001) in open_alerts(app, h)
    feed.send(feed.event(1002, T0 + 100, 1, 1, lat=0, lon=0))  # ESCAPE with no position: unplaced
    assert ("escape", 1002) in open_alerts(app, h)
    feed.send(feed.status(1002, T0 + 600, state=3, fence=v, lon=edge - 0.00003))  # escaped, fix 3 m inside
    got = open_alerts(app, h)
    assert ("escape_at_line", 1002) in got and ("escape", 1002) not in got


def test_codex_77_urgent_phone_alerts_go_first_and_unmuting_sends_open_ones(app):
    import httpx
    h, feed = login(app), Feed(app)
    got = []

    def handler(req):
        got.append((req.headers["Title"], req.content.decode()))
        return httpx.Response(503)

    app.settings.ntfy_url = "http://ntfy.test/topic"
    client = httpx.Client(transport=httpx.MockTransport(handler))
    with app.app.state.db.connection() as conn:
        alerts.raise_alert(conn, "gps_lost", "#1000: no GPS", 1000, T0)
        alerts.clear(conn, "gps_lost", 1000)
    phone = {a["type"]: a["phone"] for a in app.get("/api/alerts", headers=h).json()}
    assert phone["gps_lost"] == "unsent"
    with app.app.state.db.connection() as conn:
        for k in range(210):
            alerts.raise_alert(conn, "low_battery", f"#{k}: battery 8 %", 5000 + k, T0)
    feed.send(feed.status(1000, T0), feed.event(1000, T0 + 100, 1, 11))  # the escape comes last
    alerts.send_pending(app.app.state.db, app.settings, client)
    assert got[0][0] == "Animal escaped"  # first, even with the publisher failing
    app.post("/api/alerts/settings", json={"off": ["low_battery"]}, headers=h)
    alerts.send_pending(app.app.state.db, app.settings, client)
    assert all(a["phone"] == "muted" for a in app.get("/api/alerts", headers=h).json() if a["type"] == "low_battery")
    app.post("/api/alerts/settings", json={"off": []}, headers=h)
    assert not any(a["phone"] == "muted" for a in app.get("/api/alerts", headers=h).json())


def test_codex_77_a_spare_keeps_off_fence_and_her_training_place(app):
    h, feed = login(app), Feed(app)
    app.post("/api/fences", json={"inclusion": square(), "accept_warnings": True}, headers=h)
    feed.send(feed.status(1000, T0), feed.status(1001, T0))
    app.post("/api/collars/1000", json={"name": "Daisy"}, headers=h)
    app.post("/api/collars/1001", json={"name": "Bess"}, headers=h)
    assert app.post("/api/training/start", headers=h).status_code == 201
    with app.app.state.db.connection() as conn:
        assert [c["id"] for c in get_meta(conn, "training")["cohort"]] == [1000, 1001]
    assert app.post("/api/collars/1000", json={"off_fence": True}, headers=h).status_code == 200
    feed.send(feed.status(2000, T0 + 60))
    assert app.post("/api/collars/1001/replace", json={"spare_id": 2000}, headers=h).status_code == 200
    with app.app.state.db.connection() as conn:
        assert [c["id"] for c in get_meta(conn, "training")["cohort"]] == [1000, 2000]
    feed.send(feed.status(2001, T0 + 60))
    assert app.post("/api/collars/1000/replace", json={"spare_id": 2001}, headers=h).status_code == 200
    spare = app.get("/api/collars/2001", headers=h).json()
    assert spare["name"] == "Daisy" and spare["fence_off_at"] is not None  # still off fence: trailer, barn, vet


def test_config(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0))
    cfg = app.get("/api/config", headers=h).json()["settings"]
    assert app.post("/api/config", json={**cfg, "audio_scale_s": 1}, headers=h).status_code == 422
    v = app.post("/api/config", json={**cfg, "training": True}, headers=h).json()["version"]
    with app.app.state.db.connection() as conn:
        d = fences.desired_downlinks(conn)
    assert Config(v, 10, 1, 1, 10, 5).encode().hex() == d["blobs"][f"c{v}"][0][1]


def test_alerts(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(1001, T0))
    feed.send(feed.event(1000, T0 + 100, 1, 11))  # ESCAPE
    feed.send(feed.status(1000, T0 + 50, state=0))  # an older report can't close it
    assert ("escape", 1000) in open_alerts(app, h)
    feed.send(feed.event(1000, T0 + 300, 2, 12))  # RETURN
    assert ("escape", 1000) not in open_alerts(app, h)
    feed.send(feed.status(1000, T0 + 600, pulses=6, batt=8), feed.event(1000, T0 + 601, 6, 13, 8),
              feed.event(1000, T0 + 602, 5, 14, 2))
    for k in range(1, 7):  # an hour on, only 1001 is still being heard: 1000 has gone quiet
        feed.send(feed.status(1001, T0 + 602 + 600 * k))
    feed.send(feed.status(1001, T0 + 3600 * 2 - 3000))
    tick(app)
    got = open_alerts(app, h)
    assert {("low_battery", 1000), ("stim_fault", 1000), ("many_pulses", 1000), ("collar_silent", 1000)} <= got
    assert ("base_offline", None) not in got
    tick(app, time.time() + 3600)
    assert ("base_offline", None) in open_alerts(app, h)
    tick(app)
    assert ("base_offline", None) not in open_alerts(app, h)
    fault = next(a for a in app.get("/api/alerts", headers=h).json() if a["type"] == "stim_fault")
    app.post(f"/api/alerts/{fault['id']}/ack", headers=h)
    feed.send(feed.status(1000, T0 + 7300, batt=60))
    got = open_alerts(app, h)
    assert not got & {("stim_fault", 1000), ("collar_silent", 1000), ("low_battery", 1000)}


def test_silence_after_a_gap_is_not_the_collars_fault(app):
    h, feed = login(app), Feed(app)
    herd = (1000, 1001, 1002)
    feed.send(*[feed.status(c, T0) for c in herd])
    # The agent was down for an hour; the first thing heard afterwards is one collar.
    feed.send(feed.status(1001, T0 + 3600))
    tick(app)
    assert not open_alerts(app, h)
    for k in range(1, 7):  # 1002 stays quiet while the others are heard: now it is its fault
        feed.send(feed.status(1000, T0 + 3600 + 600 * k), feed.status(1001, T0 + 3601 + 600 * k))
    tick(app)
    assert open_alerts(app, h) == {("collar_silent", 1002)}


def test_nothing_heard_at_all_is_one_alert(app):
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(c, T0) for c in (1000, 1001, 1002)])
    with app.app.state.db.connection() as conn:
        from engine.db import set_ranch_clock
        set_ranch_clock(conn, T0 + 3600)  # time passes, the agent is there, no collar is heard
    tick(app)
    assert open_alerts(app, h) == {("herd_silent", None)}
    feed.send(feed.status(1000, T0 + 3700))
    tick(app)
    assert not open_alerts(app, h)


def test_radio_unplugged_only_after_a_while(app):
    h, feed = login(app), Feed(app)
    body = {"store_id": feed.store, "stats": {"radio_connected": False}, "items": []}
    assert app.post("/api/agent/ingest", json=body, headers=AGENT).status_code == 200
    now = time.time()
    tick(app, now)
    assert not open_alerts(app, h)
    app.settings.base_offline_s = 60
    tick(app, now + 61)  # the agent's last word is 61 s old: that counts as the base offline instead
    assert ("base_offline", None) in open_alerts(app, h)
    with app.app.state.db.connection() as conn:
        conn.execute("UPDATE base_station SET last_seen = now() + interval '61 seconds'")
    tick(app, now + 62)
    assert open_alerts(app, h) == {("radio_offline", None)}


def test_reports_the_base_dropped_are_said_once(app):
    """O9: the agent's outbox was full and it dropped old reports; one alert per new loss, not one per batch."""
    h, feed = login(app), Feed(app)
    post = lambda n: app.post("/api/agent/ingest", headers=AGENT,  # noqa: E731
                              json={"store_id": feed.store, "stats": {"radio_connected": True, "dropped": n}, "items": []})
    post(0)
    assert ("base_dropped", None) not in open_alerts(app, h)
    post(500)
    got = [a for a in app.get("/api/alerts", headers=h).json() if a["type"] == "base_dropped"]
    assert len(got) == 1 and "500 old collar reports" in got[0]["message"]
    post(500)
    assert len([a for a in app.get("/api/alerts", headers=h).json() if a["type"] == "base_dropped"]) == 1
    assert app.get("/api/state", headers=h).json()["base"]["dropped"] == 500


def test_log_out_everywhere_ends_every_session_and_survives_a_restart(fresh_db):
    """O8: a lost phone's session can be ended; old-format tokens stop too once it has been used."""
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123", tick_s=3600)
    with TestClient(create_app(settings)) as c:
        phone, laptop = login(c), login(c)
        c.cookies.clear()
        assert c.get("/api/state", headers=phone).status_code == 200
        assert c.post("/api/logout/everywhere").status_code == 401  # only the owner
        assert c.post("/api/logout/everywhere", headers=laptop).status_code == 200
        c.cookies.clear()
        assert c.get("/api/state", headers=phone).status_code == 401
        assert c.get("/api/state", headers=laptop).status_code == 401
        again = login(c)
        c.cookies.clear()
        assert c.get("/api/state", headers=again).status_code == 200
    with TestClient(create_app(settings)) as c:  # an engine restart doesn't bring the old sessions back
        assert c.get("/api/state", headers=phone).status_code == 401
        assert c.get("/api/state", headers=again).status_code == 200


def test_odd_token_is_refused_not_a_crash(app):
    assert app.get("/api/state", headers={"Authorization": "Bearer \u00b2.x".encode()}).status_code == 401


def test_a_database_error_mid_batch_keeps_the_batch(app, monkeypatch):
    import psycopg
    from engine import ingest as ing
    feed = Feed(app)
    real = ing.apply_one

    def flaky(conn, m):
        raise psycopg.OperationalError("connection lost")
    monkeypatch.setattr(ing, "apply_one", flaky)
    body = {"store_id": feed.store, "stats": {}, "items": [{"seq": 1, "msg": feed.status(1000, T0)}]}
    r = app.post("/api/agent/ingest", json=body, headers=AGENT)
    assert r.status_code == 503
    monkeypatch.setattr(ing, "apply_one", real)
    assert app.post("/api/agent/ingest", json=body, headers=AGENT).json()["acked"] == 1


def test_a_database_restart_fails_no_request(app, fresh_db):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0))
    import psycopg
    with psycopg.connect(fresh_db, autocommit=True) as c:
        c.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                  "WHERE datname = current_database() AND pid <> pg_backend_pid()")
    feed.send(feed.status(1000, T0 + 600))
    assert app.get("/api/state", headers=h).status_code == 200


def test_gps_alert_needs_time_not_just_reports(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0, valid=False), feed.status(1000, T0 + 20, valid=False))  # just restarted
    tick(app)
    assert not open_alerts(app, h)
    feed.send(feed.status(1000, T0 + 1200, valid=False))
    tick(app)
    assert ("gps_lost", 1000) in open_alerts(app, h)
    feed.send(feed.status(1000, T0 + 1800))
    assert ("gps_lost", 1000) not in open_alerts(app, h)


def test_ntfy(app):
    import httpx
    h, feed = login(app), Feed(app)
    got, status = [], [500]

    def handler(req):
        got.append((req.headers["Title"], req.content.decode()))
        return httpx.Response(status[0])

    app.settings.ntfy_url = "http://ntfy.test/topic"
    client = httpx.Client(transport=httpx.MockTransport(handler))
    feed.send(feed.status(1000, T0), feed.event(1000, T0 + 100, 1, 11))
    db = app.app.state.db
    alerts.send_pending(db, app.settings, client)
    status[0] = 200
    alerts.send_pending(db, app.settings, client)
    alerts.send_pending(db, app.settings, client)  # sent once it worked
    assert got == [("Animal escaped", "#1000's collar stopped cueing (escaped). Where she is isn't confirmed: no fix or fence to check.")] * 2
    assert "34.0" not in got[0][1]
    phone = {a["type"]: a["phone"] for a in app.get("/api/alerts", headers=h).json()}
    assert phone["escape"] == "sent"
    app.post("/api/alerts/settings", json={"off": ["low_battery"]}, headers=h)
    feed.send(feed.status(1000, T0 + 700, batt=8), feed.event(1000, T0 + 701, 6, 12, 8))
    alerts.send_pending(db, app.settings, client)
    phone = {a["type"]: a["phone"] for a in app.get("/api/alerts", headers=h).json()}
    assert phone["low_battery"] == "muted" and len(got) == 2  # switched off: listed, never pushed, not "sent"


def test_public_demo(fresh_db):
    """OP_PUBLIC: anyone watches and edits fences within a limit; settings stay with the owner; visitors logged."""
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123", tick_s=3600,
                        public=True, public_edits=3)
    with TestClient(create_app(settings)) as c:
        assert c.get("/api/me").json() == {"public": True, "owner": False, "edits_per_10min": 3}
        assert c.get("/api/state").status_code == 200
        assert c.post("/api/collars/1000", json={"retired": True}).status_code == 403  # counts as one edit
        body = {"inclusion": square(), "accept_warnings": True}
        assert [c.post("/api/fences", json=body).status_code for _ in range(3)] == [200, 200, 429]
        assert c.post("/api/config", json={"audio_scale_s": 10, "level": 1, "training": False,
                                           "report_interval_min": 5, "fix_interval_min": 1}).status_code == 401
        assert c.get("/api/visitors").status_code == 401
        h = login(c)
        assert c.get("/api/me", headers=h).json()["owner"]
        assert c.post("/api/fences", json=body, headers=h).status_code == 200  # the owner has no limit
        v = c.get("/api/visitors", headers=h).json()
        assert v["keep_days"] == 30 and v["by_day"][0]["edits"] == 4 and v["recent"][0]["ip"] == "testclient"
        fb = {"runs": "120 cows, NM", "wants": "move the herd", "contact": ""}
        assert c.post("/api/feedback", json=fb).status_code == 429  # a visitor's form shares the edit limit
        assert c.post("/api/feedback", json={}, headers=h).status_code == 422
        assert c.post("/api/feedback", json=fb, headers=h).status_code == 200
        assert c.get("/api/feedback").status_code == 401
        assert c.get("/api/feedback", headers=h).json()[0]["runs"] == "120 cows, NM"


def test_each_cow_says_whether_she_has_learned_the_fence(app):
    # A1 (#99), revised 2026-12-01: learned = 20+ warnings and pulses on at most 10 % of the week's warnings.
    h, feed = login(app), Feed(app)
    msgs = []
    for i, audio in enumerate((0, 10, 25)):  # 25 warnings, never pulsed
        msgs.append(feed.status(1000, T0 + 600 * i, audio=audio))
    for i, audio in enumerate((0, 10, 25)):  # 25 warnings, pulsed in between
        msgs.append(feed.status(1001, T0 + 600 * i, audio=audio))
    msgs += [feed.event(1001, T0 + 900 + 60 * k, 3, 1) for k in range(5)]  # 5 pulses in 25 warnings: 20 %
    msgs += [feed.status(1002, T0, audio=0), feed.status(1002, T0 + 600, audio=4)]
    feed.send(*msgs)
    got = {c["id"]: c["learning"] for c in app.get("/api/state", headers=h).json()["collars"]}
    assert got[1000]["status"] == "learned" and got[1000]["warnings_7d"] == 25
    assert got[1001]["status"] == "learning" and got[1001]["pulses_7d"] == 5
    assert got[1002]["status"] == "too_few"


def test_owner_chooses_phone_alerts_and_a_cow_that_has_not_moved_is_flagged(app):
    # A2 (#99): welfare alerts stay on; a cow still for 8 h while the herd moves raises "not_moving".
    h, feed = login(app), Feed(app)
    got = {a["type"]: a for a in app.get("/api/alerts/settings", headers=h).json()}
    assert got["escape"]["locked"] and got["low_battery"]["pushed"]
    r = app.post("/api/alerts/settings", json={"off": ["low_battery", "escape"]}, headers=h).json()
    got = {a["type"]: a for a in r}
    assert not got["low_battery"]["pushed"] and got["escape"]["pushed"]  # escape can't be switched off
    msgs = []
    for k in range(10):  # 9 h of reports, one an hour: 1000 stays put, 1001-1003 wander 50 m an hour
        t = T0 + k * 3600
        msgs.append(feed.status(1000, t, lat=34.0515, lon=-106.8985))
        for cid in (1001, 1002, 1003):
            msgs.append(feed.status(cid, t, lat=34.0515 + 0.00045 * k, lon=-106.8985 + 0.0001 * (cid - 1000)))
    feed.send(*msgs)
    with app.app.state.db.connection() as conn:
        alerts.not_moving(conn, T0 + 9 * 3600)
    assert ("not_moving", 1000) in open_alerts(app, h)
    assert not {c for t, c in open_alerts(app, h) if t == "not_moving"} - {1000}


def test_a_group_keeps_its_own_fence_when_the_herd_gets_a_new_one(app):
    # A4 (#99): groups with their own fence; a herd fence goes to everyone else.
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(cid, T0) for cid in (1000, 1001, 1002, 1003)])
    big = square(-106.9, 34.05, 0.003)
    herd = app.post("/api/fences", json={"inclusion": big, "accept_warnings": True}, headers=h).json()["version"]
    pad = app.post("/api/paddocks", json={"name": "North", "inclusion": square(-106.899, 34.051, 0.001)},
                   headers=h).json()["id"]
    g = app.post("/api/groups", json={"name": "Heifers", "collars": [1000, 1001]}, headers=h)
    assert g.status_code == 201, g.text
    gid = g.json()["id"]
    sent = app.post(f"/api/paddocks/{pad}/send", json={"group_id": gid, "accept_warnings": True}, headers=h).json()
    own = sent["version"]
    st = app.get("/api/state", headers=h).json()
    by = {c["id"]: c for c in st["collars"]}
    assert by[1000]["own_fence"] == own and by[1001]["own_fence"] == own and by[1002]["own_fence"] is None
    assert st["groups"][0]["name"] == "Heifers" and st["groups"][0]["count"] == 2
    newer = app.post("/api/fences", json={"inclusion": big, "accept_warnings": True}, headers=h).json()["version"]
    by = {c["id"]: c for c in app.get("/api/state", headers=h).json()["collars"]}
    assert newer != herd and by[1000]["own_fence"] == own  # the group kept its paddock
    # Move herd: the end of a move (promote) keeps the group's fence, and the move counts only the others.
    from engine import moves
    with app.app.state.db.connection() as conn:
        fences.assign(conn, newer, [1002])
        fences.promote(conn, newer)
        plan = {"destination": [square(-106.899, 34.051, 0.001)], "zone_width_m": 10, "begin": T0, "dest": None,
                "close_at": 0.9}
        assert {c["id"] for c in moves.tally(conn, plan, T0 + 60)["cows"]} == {1002, 1003}
    by = {c["id"]: c for c in app.get("/api/state", headers=h).json()["collars"]}
    assert by[1000]["own_fence"] == own and by[1002]["own_fence"] is None
    assert app.delete(f"/api/groups/{gid}", headers=h).status_code == 204
    by = {c["id"]: c for c in app.get("/api/state", headers=h).json()["collars"]}
    assert by[1000]["own_fence"] is None and by[1000]["group_id"] is None  # back on the herd fence


def test_strip_grazing_opens_the_paddock_a_strip_at_a_time(app):
    # A9 (#99): the front steps north 100 m at a time until the whole paddock is open; another fence stops it.
    from engine import strips
    from engine.db import get_meta, set_meta
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(cid, T0, lat=34.0505, lon=-106.8985) for cid in (1000, 1001)])
    app.post("/api/fences", json={"inclusion": square(-106.9, 34.05, 0.003), "accept_warnings": True}, headers=h)
    pad = app.post("/api/paddocks", json={"name": "Long", "inclusion": square(-106.9, 34.05, 0.003)},
                   headers=h).json()["id"]
    r = app.post("/api/strip", json={"paddock_id": pad, "heading": "N", "step_m": 100, "every_h": 24,
                                     "accept_warnings": True}, headers=h)
    assert r.status_code == 201, r.text
    first = r.json()
    assert first["n"] == 1 and first["state"] == "running" and 320 < first["length_m"] < 345
    st = app.get("/api/state", headers=h).json()
    size = st["fence"]["next"] or st["fence"]["current"]
    assert 0.25 < size["size"]["area_m2"] / (276 * 333) < 0.35  # about 100 m of the 333 m
    with app.app.state.db.connection() as conn:
        for n in (2, 3, 4):
            plan = get_meta(conn, "strip")
            set_meta(conn, "strip", {**plan, "next_at": 0})
            strips.advance(conn)
            assert get_meta(conn, "strip")["n"] == n
        assert get_meta(conn, "strip")["state"] == "complete"  # 400 m of steps covers 333 m
    whole = app.get("/api/strip", headers=h).json()
    assert whole["depth_m"] == whole["length_m"]
    long_ = next(p for p in app.get("/api/state", headers=h).json()["paddocks"] if p["id"] == pad)
    assert long_["herd_here"] and long_["since"] is not None and long_["left"] is None  # A10: the strips are one stay
    # A new strip, then someone sends a different fence: the strips stop.
    east = app.post("/api/strip", json={"paddock_id": pad, "heading": "E", "step_m": 50, "every_h": 2,
                                        "accept_warnings": True}, headers=h).json()
    assert east["depth_m"] > 138 + 15  # cows stand 138 m in: the first strip reaches past them, not just 50 m
    app.post("/api/fences", json={"inclusion": square(-106.9, 34.05, 0.003), "accept_warnings": True}, headers=h)
    with app.app.state.db.connection() as conn:
        strips.advance(conn)
    assert app.get("/api/strip", headers=h).json()["state"] == "stopped"
    long_ = next(p for p in app.get("/api/state", headers=h).json()["paddocks"] if p["id"] == pad)
    assert not long_["herd_here"] and long_["left"] is not None  # a plain fence was sent: the herd left it
    assert long_["status"] == "resting" and long_["stays"] == 1  # both strip plans back to back: one stay
    assert app.post("/api/paddock-rest", json={"rest_ready_d": 0.000001}, headers=h).status_code == 422
    assert app.post("/api/paddock-rest", json={"rest_ready_d": 1}, headers=h).status_code == 200
    long_ = next(p for p in app.get("/api/state", headers=h).json()["paddocks"] if p["id"] == pad)
    assert long_["rest_ready_d"] == 1 and long_["status"] == "resting"  # left just now: not 1 day yet
    page = app.get(f"/api/paddocks/{pad}", headers=h).json()
    assert len(page["history"]) == 1 and page["history"][0]["end"] is not None and "pulses" in page["history"][0]
    assert app.post(f"/api/paddocks/{pad}/notes", json={"notes": "Wet corner by the gate"},
                    headers=h).json()["notes"] == "Wet corner by the gate"


def test_strip_rings_cut_a_paddock_along_each_heading():
    from engine import strips
    rings = [square(-106.9, 34.05, 0.003)]
    for heading in "NESW":
        part = strips.strip_rings(rings, heading, 50)
        lons, lats = [p[0] for p in part[0]], [p[1] for p in part[0]]
        if heading in "NS":
            assert abs((max(lats) - min(lats)) * 111_320 - 50) < 1
        else:
            assert abs((max(lons) - min(lons)) * 111_320 * 0.8287 - 50) < 1
    assert max(p[1] for p in strips.strip_rings(rings, "S", 50)[0]) == 34.053  # S starts from the north edge


def test_rotation_plan_moves_the_herd_on_when_its_days_are_up(app):
    # #100: paddocks with days in each; the engine starts Move herd to the next when the days are up.
    from engine import moves, rotation
    from engine.db import get_meta, set_meta
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(cid, T0, lat=34.0515, lon=-106.8985) for cid in (1000, 1001)])
    a = app.post("/api/paddocks", json={"name": "A", "inclusion": square(-106.9, 34.05, 0.003)}, headers=h).json()["id"]
    b = app.post("/api/paddocks", json={"name": "B", "inclusion": square(-106.897, 34.05, 0.003)}, headers=h).json()["id"]
    far = app.post("/api/paddocks", json={"name": "Far", "inclusion": square(-106.88, 34.05, 0.003)},
                   headers=h).json()["id"]
    assert app.post(f"/api/paddocks/{a}/send", json={"accept_warnings": True}, headers=h).status_code == 200
    r = app.post("/api/rotation", json={"steps": [{"paddock_id": a, "days": 3}, {"paddock_id": b, "days": 2}]},
                 headers=h)
    assert r.status_code == 409 and any("no water marked in B" in w for w in r.json()["warnings"])  # F12: said now
    r = app.post("/api/rotation", json={"steps": [{"paddock_id": a, "days": 3}, {"paddock_id": b, "days": 2}],
                                        "accept_warnings": True}, headers=h)
    assert r.status_code == 201, r.text
    plan = r.json()
    assert plan["state"] == "running" and plan["steps"][0]["now"] and plan["steps"][1]["in"] == plan["steps"][0]["out"]
    with app.app.state.db.connection() as conn:
        p = get_meta(conn, "rotation")
        set_meta(conn, "rotation", {**p, "arrived_at": p["arrived_at"] - 4 * 86400})  # A's 3 days are up
        rotation.advance(conn)
        assert get_meta(conn, "rotation")["i"] == 1 and moves.running(conn)["paddock_id"] == b
        assert moves.running(conn)["mode"] == "guide"  # owner 2026-12-04: a rotation's moves close in behind the herd
    # The herd gets to B (here: sent by hand, which also ends the move), then B's days run out: done.
    app.post(f"/api/paddocks/{b}/send", json={"accept_warnings": True}, headers=h)
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
        rotation.advance(conn)
        p = get_meta(conn, "rotation")
        assert p["arrived_at"] is not None
        set_meta(conn, "rotation", {**p, "arrived_at": p["arrived_at"] - 3 * 86400})
        rotation.advance(conn)
        assert get_meta(conn, "rotation")["state"] == "complete"
    # Water marked in B (where the herd is) but none in A: the plan won't shut the herd away from water on its own.
    app.post("/api/marks", json={"kind": "water", "name": "B tank", "lon": -106.8955, "lat": 34.0515}, headers=h)
    first = app.post("/api/rotation", json={"steps": [{"paddock_id": a, "days": 1}]}, headers=h)
    assert first.status_code == 409 and "no water marked in A" in first.json()["warnings"][0]  # said up front (Codex #77)
    st = app.post("/api/rotation", json={"steps": [{"paddock_id": a, "days": 1}], "accept_warnings": True}, headers=h).json()
    assert st["state"] == "running" and "no water marked" in st["reason"], st
    with app.app.state.db.connection() as conn:
        assert not moves.running(conn)
    # Mark A's water and the plan carries on at its next look.
    app.post("/api/marks", json={"kind": "water", "name": "A tank", "lon": -106.8985, "lat": 34.0515}, headers=h)
    with app.app.state.db.connection() as conn:
        set_meta(conn, "rotation", {**get_meta(conn, "rotation"), "retry_at": 0})
        rotation.advance(conn)
        assert moves.running(conn)["paddock_id"] == a
        moves.cancel(conn)
    app.post("/api/rotation/stop", headers=h)
    # Paddocks that don't touch and no lane used before: the plan waits and says so.
    r = app.post("/api/rotation", json={"steps": [{"paddock_id": far, "days": 1}]}, headers=h)
    assert r.status_code == 409 and r.json()["needs_lane"]  # said before it starts (Codex #77)
    app.post("/api/rotation", json={"steps": [{"paddock_id": far, "days": 1}], "accept_warnings": True}, headers=h)
    st = app.get("/api/rotation", headers=h).json()
    assert st["state"] == "running" and "Move the herd there by hand" in st["reason"]
    assert ("rotation_waiting", None) in open_alerts(app, h)
    assert app.post("/api/rotation", json={"steps": [{"paddock_id": a, "days": 1}, {"paddock_id": a, "days": 1}]},
                    headers=h).status_code in (400, 422)


def test_moving_the_herd_by_hand_during_a_stay_carries_on_or_pauses_the_plan(app):
    """O18: before, the plan kept running and never moved on once the herd was moved by hand."""
    from engine import moves, rotation
    from engine.db import get_meta
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(cid, T0, lat=34.0515, lon=-106.8985) for cid in (1000, 1001)])
    pad = lambda n, lon: app.post("/api/paddocks", json={"name": n, "inclusion": square(lon, 34.05, 0.003)},  # noqa: E731
                                  headers=h).json()["id"]
    a, b, c = pad("A", -106.9), pad("B", -106.897), pad("C", -106.894)
    app.post(f"/api/paddocks/{a}/send", json={"accept_warnings": True}, headers=h)
    steps = [{"paddock_id": a, "days": 3}, {"paddock_id": b, "days": 3}]
    assert app.post("/api/rotation", json={"steps": steps, "accept_warnings": True}, headers=h).status_code == 201
    app.post(f"/api/paddocks/{b}/send", json={"accept_warnings": True}, headers=h)  # early, by hand, into the next one
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
        rotation.advance(conn)
        p = get_meta(conn, "rotation")
    assert p["state"] == "running" and p["i"] == 1 and p["arrived_at"] is not None
    app.post(f"/api/paddocks/{c}/send", json={"accept_warnings": True}, headers=h)  # somewhere not in the plan
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
        rotation.advance(conn)
        p = get_meta(conn, "rotation")
    assert p["state"] == "paused" and "moved by hand to C during its stay in B" in p["reason"]
    assert ("rotation_waiting", None) in open_alerts(app, h)


def test_a_guided_move_closes_in_behind_the_herd_and_never_leaves_a_cow_outside(app):
    # #100: area shrinking to guide cows; final completion requires delivery, not just sending.
    from engine import moves
    from engine.db import get_meta
    from shapely.geometry import Point, Polygon
    h, feed = login(app), Feed(app)
    cows = (1000, 1001, 1002)
    feed.send(*[feed.status(cid, T0, lat=34.0515, lon=-106.8985 + 0.0002 * (cid - 1000)) for cid in cows])
    a = app.post("/api/paddocks", json={"name": "West", "inclusion": square(-106.9, 34.05, 0.003)}, headers=h).json()["id"]
    b = app.post("/api/paddocks", json={"name": "East", "inclusion": square(-106.897, 34.05, 0.003)}, headers=h).json()["id"]
    app.post(f"/api/paddocks/{a}/send", json={"accept_warnings": True}, headers=h)
    r = app.post("/api/move", json={"paddock_id": b, "mode": "guide", "accept_warnings": True}, headers=h)
    assert r.status_code == 201, r.text
    t = T0 + 3600  # past the opened fence's switch-on and two report intervals
    with app.app.state.db.connection() as conn:
        opened = get_meta(conn, "herd_move")["open"]
    # #108 F4: a step waits for the herd to run the last fence; these reports say they run the opened one.
    feed.send(*[feed.status(cid, t, lat=34.0515, lon=-106.8985 + 0.0002 * (cid - 1000), fence=opened) for cid in cows])
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
        plan = get_meta(conn, "herd_move")
        assert plan["steps"] == 1 and plan["state"] == "running" and plan["stage"] == "guiding"
        fence = conn.execute("SELECT rings FROM fence WHERE version=%s", (plan["open"],)).fetchone()["rings"]
    poly = Polygon(fence[0])
    assert all(poly.contains(Point(-106.8985 + 0.0002 * k, 34.0515)) for k in range(3))  # nobody left outside
    assert min(p[0] for p in fence[0]) > -106.8989  # the back came in to the zone + 15 m behind the rearmost cow
    # They walk into East: the last step is East itself, as the herd's paddock.
    t2 = t + 3 * 3600
    feed.send(*[feed.status(cid, t2, lat=34.0515, lon=-106.8955 + 0.0002 * (cid - 1000), fence=plan["open"]) for cid in cows])
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
        plan = get_meta(conn, "herd_move")
    assert plan["state"] == "running" and plan["stage"] == "closing" and plan["dest"]
    dest = plan["dest"]
    feed.send(*[feed.status(cid, t2 + 600, lat=34.0515, lon=-106.8955 + 0.0002 * (cid - 1000), fence=dest)
                for cid in cows[:2]])
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
        assert get_meta(conn, "herd_move")["state"] == "running"  # last collar hasn't received it
    feed.send(feed.status(cows[2], t2 + 610, lat=34.0515, lon=-106.8951, fence=dest))
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
        plan = get_meta(conn, "herd_move")
    assert plan["state"] == "complete" and "Guided in" in plan["reason"]
    east = next(p for p in app.get("/api/state", headers=h).json()["paddocks"] if p["id"] == b)
    assert east["herd_here"]


def _guided_setup(app, cows):
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(cid, T0, lat=34.0515, lon=-106.8985 + 0.0002 * (cid - 1000)) for cid in cows])
    a = app.post("/api/paddocks", json={"name": "West", "inclusion": square(-106.9, 34.05, 0.003)}, headers=h).json()["id"]
    b = app.post("/api/paddocks", json={"name": "East", "inclusion": square(-106.897, 34.05, 0.003)}, headers=h).json()["id"]
    app.post(f"/api/paddocks/{a}/send", json={"accept_warnings": True}, headers=h)
    assert app.post("/api/move", json={"paddock_id": b, "mode": "guide", "accept_warnings": True},
                    headers=h).status_code == 201
    from engine.db import get_meta
    with app.app.state.db.connection() as conn:
        feed.opened = get_meta(conn, "herd_move")["open"]  # reports below say they run it (#108 F4)
    return h, feed


def _back_edge(app):
    from engine.db import get_meta
    with app.app.state.db.connection() as conn:
        plan = get_meta(conn, "herd_move")
        f = conn.execute("SELECT rings, zone_width_m FROM fence WHERE version=%s", (plan["open"],)).fetchone()
    return plan, min(p[0] for p in f["rings"][0]), f["zone_width_m"]


def test_a_guided_move_does_not_wait_for_a_late_cow_but_leaves_her_room(app):
    """v6 (owner's trend idea): one cow's latest report was lost. v4 waited for her; v6 steps, keeping the back line
    behind where she could have walked since her fix."""
    from engine import moves
    cows = (1000, 1001, 1002)
    h, feed = _guided_setup(app, cows)
    t = T0 + 3600
    o = feed.opened
    feed.send(feed.status(1002, t - 1500, lat=34.0515, lon=-106.8981, fence=o),  # 25 min old: two reports late
              feed.status(1000, t, lat=34.0515, lon=-106.8985, fence=o), feed.status(1001, t, lat=34.0515, lon=-106.8983, fence=o))
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
    plan, back, zone = _back_edge(app)
    assert plan["steps"] == 1
    k = 111_320 * 0.8287
    late_room = 0.1 * (1500 + 1 - 660)  # SPREAD_MPS a second beyond the latest report
    assert back < -106.8985 - (15 + zone) / k  # behind the rearmost cow by the usual margin
    assert back < -106.8981 - (15 + zone + late_room - 1) / k  # and behind the late cow's worst case


def test_a_guided_step_waits_for_the_herd_to_run_the_last_fence(app):
    """#108 F4 (owner: wait for the herd): with only 1 of 3 collars running the opened fence, nothing shrinks yet."""
    from engine import moves
    from engine.db import get_meta
    cows = (1000, 1001, 1002)
    h, feed = _guided_setup(app, cows)
    t = T0 + 3600
    feed.send(feed.status(1000, t, lat=34.0515, lon=-106.8985, fence=feed.opened),
              feed.status(1001, t, lat=34.0515, lon=-106.8983), feed.status(1002, t, lat=34.0515, lon=-106.8981))
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
        plan = get_meta(conn, "herd_move")
    assert plan["steps"] == 0 and "1 of 3 collars" in plan["reason"]


def test_a_guided_move_warns_earlier_when_a_cow_walks_back_at_the_line(app):
    """v6: a cow trending back toward the closing line: the next fence keeps room for her trend and has a wider
    warning zone, so her collar warns sooner."""
    from engine import moves
    cows = (1000, 1001, 1002)
    h, feed = _guided_setup(app, cows)
    t = T0 + 3600
    o = feed.opened
    feed.send(*[feed.status(c, t - 600, lat=34.0515, lon=-106.8970, fence=o) for c in cows])
    feed.send(feed.status(1000, t, lat=34.0515, lon=-106.8975, fence=o),  # 1000 walked ~46 m back west in 10 min
              feed.status(1001, t, lat=34.0515, lon=-106.8970, fence=o), feed.status(1002, t, lat=34.0515, lon=-106.8970, fence=o))
    with app.app.state.db.connection() as conn:
        moves.advance(conn)
    plan, back, zone = _back_edge(app)
    assert plan["steps"] == 1 and zone >= 15 + 15, plan.get("reason")  # the usual 15 m zone, widened
    k = 111_320 * 0.8287
    assert back < -106.8975 - (15 + zone + 0.0005 * k / 600 * 600 - 1) / k  # room for her trend until it lands
    view = plan["view"]  # what the map draws: her arrow red (walking back at the line), the line now and next
    arrows = {a[0]: a for a in view["arrows"]}
    assert arrows[1000][3] and not arrows[1001][3] and arrows[1000][2][0] < arrows[1000][1][0]  # points back west
    assert view["line_now"] and view["line_next"] and view["zone_m"] == zone


def test_a_paddock_splits_in_two_along_a_line(app):
    # #100: draw a line across a paddock; one piece keeps its history, the other is a new paddock.
    h = login(app)
    pad = app.post("/api/paddocks", json={"name": "Big", "inclusion": square(-106.9, 34.05, 0.004)},
                   headers=h).json()["id"]
    app.post(f"/api/paddocks/{pad}/notes", json={"notes": "keep me"}, headers=h)
    mid = -106.898
    r = app.post(f"/api/paddocks/{pad}/split", json={"line": [[mid, 34.049], [mid, 34.055]], "names": ["Big W", "Big E"]},
                 headers=h)
    assert r.status_code == 200, r.text
    ids = r.json()["ids"]
    got = {p["id"]: p for p in app.get("/api/state", headers=h).json()["paddocks"]}
    a, b = got[ids[0]], got[ids[1]]
    assert ids[0] == pad and a["notes"] == "keep me" and {a["name"], b["name"]} == {"Big W", "Big E"}
    total = a["size"]["area_m2"] + b["size"]["area_m2"]
    assert abs(total - 0.004 ** 2 * 111_320 ** 2 * 0.8287) / total < 0.02 and min(a["size"]["area_m2"], b["size"]["area_m2"]) > 0.4 * total
    assert app.post(f"/api/paddocks/{pad}/split", json={"line": [[-106.95, 34.0], [-106.95, 34.01]], "names": ["X", "Y"]},
                    headers=h).status_code == 422  # the line misses the paddock


def test_guided_concave_ground_preserves_the_cow_in_the_other_arm(app):
    """Audit regression through the real API/DB: drawing accepted doesn't imply every shrinking cut is safe."""
    from engine import moves
    from engine.db import get_meta
    from test_guide_geometry import scene

    _, back, _, shapes, cows = scene()
    h, feed = login(app), Feed(app)

    def reports(t, x, lower=True, fence=0):
        msgs = []
        for i, c in enumerate(cows):
            lon, lat = back((x, 50 if lower and i == 0 else 450))
            msgs.append(feed.status(c["id"], t, lat=lat, lon=lon, fence=fence))
        feed.send(*msgs)

    reports(T0, 150)
    assert app.post("/api/fences", json={"inclusion": shapes["opened_rings"][0], "accept_warnings": True},
                    headers=h).status_code == 200
    opened = app.post("/api/move", json={"inclusion": shapes["destination"][0], "mode": "guide", "name": "East",
                                        "accept_warnings": True}, headers=h).json()["open"]

    def advance():
        with app.app.state.db.connection() as conn:
            moves.advance(conn)
            return get_meta(conn, "herd_move")

    reports(T0 + 3600, 250, fence=opened)
    p = advance()
    assert p["steps"] == 0 and "disconnect" in p["reason"]
    assert p["open"] == opened
    reports(T0 + 7200, 600, fence=opened)
    p = advance()
    assert p["dest"] is None and "every cow" in p["reason"]  # alongside East is not inside East
    reports(T0 + 10800, 600, lower=False, fence=opened)
    p = advance()
    assert p["dest"] and p["state"] == "running" and p["stage"] == "closing"
    reports(T0 + 11400, 600, lower=False, fence=p["dest"])
    assert advance()["state"] == "complete"


def test_a_big_batch_of_alerts_never_hides_an_escape():
    """Codex #76: eight low-battery alerts and one escape used to make one message that listed only the batteries."""
    rows = [{"id": i, "type": "low_battery", "message": f"#{i}: battery 15 %"} for i in range(1, 9)]
    rows.append({"id": 9, "type": "escape", "message": "#9 went past the fence, 30 m out"})
    rows += [{"id": 10 + i, "type": "collar_silent", "message": f"#{10 + i} not heard"} for i in range(3)]
    out = alerts.bundle(rows)
    assert out[0] == ([9], "Animal escaped", 5, "#9 went past the fence, 30 m out")  # on its own, first
    ids, title, prio, body = out[1]
    assert sorted(ids) == [i for i in range(1, 13) if i != 9] and title == "11 alerts" and prio == 3
    assert body.count("\n") == 8 and "…and 3 more: 3 " in body  # every alert in the bundle is said
    assert len(alerts.bundle(rows[:5])) == 5


def test_a_gps_gap_is_neither_a_walk_nor_a_zero_on_any_screen(app):
    """Codex #74: two fixes 6 h and ~1.8 km apart with a no-fix report between were one straight walk on the cow's
    page and map, and 0 m on the herd report. Now every view breaks at the gap and counts only covered stretches."""
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0, lon=-106.8985), feed.status(1000, T0 + 600, lon=-106.8980))  # ~46 m, covered
    feed.send(feed.status(1000, T0 + 1200, valid=False))  # no fix
    feed.send(feed.status(1000, T0 + 6 * 3600, lon=-106.8780), feed.status(1000, T0 + 6 * 3600 + 600, lon=-106.8775))
    with app.app.state.db.connection() as conn:
        from engine.db import set_ranch_clock
        set_ranch_clock(conn, T0 + 7 * 3600, paused=True)
    pts = app.get("/api/collars/1000/track?hours=24", headers=h).json()["points"]
    assert [p[5] for p in pts] == [0, 0, 1, 0]  # a new piece after the gap
    got_days = app.get("/api/collars/1000/days", headers=h).json()["days"]
    day_m = sum(d["m"] or 0 for d in got_days)
    assert got_days[0]["m"] is None  # O61: a day with no covered step is unknown, not 0 m
    herd_m = {a["id"]: a["distance_m"] for a in app.get("/api/stats/animals?hours=24", headers=h).json()}[1000]
    assert 80 < day_m < 110 and 80 < herd_m < 110  # the two covered steps (~46 m each), not the 1.8 km jump
    # Codex #77: fixes 20 min apart are one piece at 10-minute reports, and stay one after the interval drops to 5
    feed.send(feed.status(1000, T0 + 6 * 3600 + 1800, lon=-106.8770))
    track = lambda: [p[5] for p in app.get("/api/collars/1000/track?hours=24", headers=h).json()["points"]]  # noqa: E731
    assert track() == [0, 0, 1, 0, 0]
    cfg = app.get("/api/config", headers=h).json()["settings"]
    assert app.post("/api/config", json={**cfg, "report_interval_min": 5}, headers=h).status_code == 200
    assert track() == [0, 0, 1, 0, 0]


def test_a_spare_collar_takes_the_cow_and_her_record(app):
    """Codex #74: a replacement used to start as a blank #id while the cow's tag, notes and group stayed on the dead one."""
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(1001, T0), feed.status(2000, T0 + 60))  # 2000: a spare, switched on
    app.post("/api/collars/1000", json={"name": "Daisy", "tag": "207", "notes": "kicks"}, headers=h)
    app.post("/api/collars/1001", json={"name": "Bess"}, headers=h)  # a named collar is on a cow: not a spare
    g = app.post("/api/groups", json={"name": "Sick pen", "collars": [1000]}, headers=h)
    assert g.status_code in (200, 201), g.text
    assert [s["id"] for s in app.get("/api/spares", headers=h).json()] == [2000]
    assert app.post("/api/collars/1000/replace", json={"spare_id": 1001}, headers=h).status_code == 409  # an animal
    r = app.post("/api/collars/1000/replace", json={"spare_id": 2000}, headers=h)
    assert r.status_code == 200 and r.json()["name"] == "Daisy"
    new = app.get("/api/collars/2000", headers=h).json()
    assert (new["name"], new["tag"], new["notes"], new["replaces"]) == ("Daisy", "207", "kicks", 1000)
    assert [x["id"] for x in new["earlier_collars"]] == [1000]
    live = {c["id"]: c for c in app.get("/api/state", headers=h).json()["collars"]}
    assert live[1000]["retired"] and live[2000]["group_id"] == g.json()["id"] and live[1000]["group_id"] is None
    feed.send(feed.event(1000, T0 + 120, 1, 1))  # a late ESCAPE from the old collar: history, not an alert
    assert ("escape", 1000) not in open_alerts(app, h)
    assert app.post("/api/collars/1000/replace", json={"spare_id": 2000}, headers=h).status_code == 409


def test_the_grazing_record_lists_every_stay_to_share(app):
    """O13: one row per stay: in, out, days, rest before, head, warnings, pulses, escapes, water, notes."""
    import csv
    import io
    from engine.db import set_ranch_clock
    h, feed = login(app), Feed(app)
    pad = lambda n, lon: app.post("/api/paddocks", json={"name": n, "inclusion": square(lon, 34.05, 0.003)},  # noqa: E731
                                  headers=h).json()["id"]
    a, b = pad("A", -106.9), pad("B", -106.897)
    app.post("/api/marks", json={"kind": "water", "name": "tank", "lon": -106.8985, "lat": 34.0515}, headers=h)
    app.post(f"/api/paddocks/{a}/notes", json={"notes": "wet corner"}, headers=h)

    def stay(pid, t):
        with app.app.state.db.connection() as conn:
            set_ranch_clock(conn, t, paused=True)
        return app.post(f"/api/paddocks/{pid}/send", json={"accept_warnings": True}, headers=h).json()["version"]

    va = stay(a, T0)
    feed.send(*[feed.status(c, T0 + 600, fence=va, audio=2) for c in (1000, 1001)], feed.event(1000, T0 + 700, 3, 1))
    vb = stay(b, T0 + 2 * 86400)
    feed.send(feed.status(1000, T0 + 2 * 86400 + 600, fence=vb, lon=-106.8955))
    stay(a, T0 + 5 * 86400)
    body = app.get("/api/export/grazing.csv", headers=h).text
    rows = list(csv.DictReader(io.StringIO(body)))
    first, back = [r for r in rows if r["paddock"] == "A"]
    assert first["days"] == "2.0" and first["animals_reporting"] == "2" and first["pulses"] == "1"
    assert first["water_marked"] == "yes" and first["escape_events"] == "0"
    assert first["notes"] == "wet corner" and back["rested_days_before"] == "3.0" and back["fence_off_utc"] == ""
    assert [r["paddock"] for r in rows] == ["A", "A", "B"]
    one = list(csv.DictReader(io.StringIO(app.get(f"/api/export/grazing.csv?paddock={b}", headers=h).text)))
    assert len(one) == 1 and one[0]["water_marked"] == "no" and one[0]["animals_reporting"] == "1"


def test_the_collar_says_its_firmware_build_at_boot(app):
    """O33: the BOOT event's value is the firmware build; the newest boot wins whatever order they arrive in."""
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.event(1000, T0 + 600, 12, 5, 2))
    assert app.get("/api/collars/1000", headers=h).json()["firmware"] == 2
    feed.send(feed.event(1000, T0 + 100, 12, 4, 1))  # an older boot, late
    assert app.get("/api/collars/1000", headers=h).json()["firmware"] == 2


def test_a_cow_behind_the_moving_line_is_shown_and_clears_when_she_is_back(app):
    """Firmware 3 (#111): BEHIND (14) means through a guided move's moving line, held by its outer ring: an amber
    alert, not an escape. Her RETURN clears it; a BEHIND older than that RETURN, arriving late, opens nothing."""
    h, feed = login(app), Feed(app)
    v = app.post("/api/fences", json={"inclusion": square(), "accept_warnings": True}, headers=h).json()["version"]
    feed.send(feed.status(1000, T0, fence=v))
    feed.send(feed.event(1000, T0 + 100, 14, 1, value=v))
    got = open_alerts(app, h)
    assert ("behind_line", 1000) in got and ("escape", 1000) not in got
    feed.send(feed.event(1000, T0 + 400, 2, 2))  # RETURN: back inside the moving line
    assert ("behind_line", 1000) not in open_alerts(app, h)
    feed.send(feed.event(1000, T0 + 300, 14, 3, value=v))  # an older BEHIND arriving late
    assert ("behind_line", 1000) not in open_alerts(app, h)


def test_old_backlog_does_not_wind_back_a_real_ranch_clock(app):
    """Codex #92 F2: the base comes back after six hours and uploads what it held. On a real ranch (wall clock) the
    records keep their old times and the herd still shows as silent until a collar is heard now."""
    app.settings.ranch_clock = "wall"  # the same object create_app closed over
    h, feed = login(app), Feed(app)
    old = int(time.time()) - 6 * 3600
    feed.send(*[feed.status(c, old) for c in (1000, 1001, 1002)])
    st = app.get("/api/state", headers=h).json()
    assert abs(st["ranch_time"] - time.time()) < 5
    tick(app)
    assert open_alerts(app, h) == {("herd_silent", None)}
    feed.send(feed.status(1000, int(time.time())))
    tick(app)
    assert ("herd_silent", None) not in open_alerts(app, h)


def test_editing_a_paddock_today_does_not_rewrite_its_grazing_record(app):
    """Audit #123 F2: an old row's acres and water come from the fence sent then, not today's outline and marks."""
    import csv
    import io
    from engine.db import set_ranch_clock
    h = login(app)
    pid = app.post("/api/paddocks", json={"name": "West", "inclusion": square(-106.9, 34.05, 0.003)},
                   headers=h).json()["id"]
    with app.app.state.db.connection() as conn:
        set_ranch_clock(conn, T0, paused=True)
    app.post(f"/api/paddocks/{pid}/send", json={"accept_warnings": True}, headers=h)
    with app.app.state.db.connection() as conn:
        set_ranch_clock(conn, T0 + 2 * 86400, paused=True)
    rows = lambda: list(csv.DictReader(io.StringIO(app.get("/api/export/grazing.csv", headers=h).text)))  # noqa: E731
    before = rows()
    # Today the paddock is widened and a tank marked just outside the old outline.
    app.post(f"/api/paddocks/{pid}", json={"name": "West", "inclusion": square(-106.9, 34.05, 0.006)}, headers=h)
    app.post("/api/marks", json={"kind": "water", "name": "tank", "lon": -106.8955, "lat": 34.0545}, headers=h)
    after = rows()
    keep = ("acres", "fence_on_utc", "days", "water_marked")
    assert [{k: r[k] for k in keep} for r in after] == [{k: r[k] for k in keep} for r in before]
    assert before[0]["water_marked"] == "no" and float(before[0]["acres"]) > 0


def test_a_collar_with_no_battery_reading_does_not_clear_its_low_battery_alert(app):
    """Codex #90 F1: 255 % / -128 °C mean the collar had no reading. They are stored as unknown and prove nothing."""
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0, batt=8))
    with app.app.state.db.connection() as conn:
        alerts.raise_alert(conn, "low_battery", "#1000: battery 8 %", 1000, T0)
    feed.send(feed.status(1000, T0 + 600, batt=255))
    open_ = {a["type"] for a in app.get("/api/alerts", headers=h).json() if a["collar_id"] == 1000 and not a["cleared"]}
    assert "low_battery" in open_
    assert {c["id"]: c["batt"] for c in app.get("/api/state", headers=h).json()["collars"]}[1000] is None
    feed.send(feed.status(1000, T0 + 1200, batt=60))
    assert "low_battery" not in {a["type"] for a in app.get("/api/alerts", headers=h).json() if a["collar_id"] == 1000 and not a["cleared"]}


def test_preview_uses_metres_for_both_boundary_and_fix(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(1001, T0, lat=34.06),
              feed.status(1002, T0, valid=False), feed.status(1003, T0, lat=34.0505))
    body = {"inclusion": square()}
    def counts():
        result = app.post("/api/fences/validate", json=body, headers=h).json()
        assert result["ok"], result
        p = result["preview"]
        return p["inside"], p["outside"], p["uncertain"]
    # The northern fix is outside even though a tenfold enlargement would cover it.
    assert counts() == (2, 1, 1)
    # Exclude the centre, keeping the southern animal inside the grazable area.
    body["exclusions"] = [square(-106.899, 34.051, 0.001)]
    assert counts() == (1, 2, 1)
    assert not app.get("/api/fences", headers=h).json()


def test_drawn_fence_names_only_positions_needing_review(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0, lat=34.0505), feed.status(1001, T0, lat=34.06),
              feed.status(1002, T0), feed.status(1003, T0, valid=False),
              feed.status(1004, T0, lat=34.05005))
    body = {"inclusion": square(), "exclusions": [square(-106.899, 34.051, 0.001)]}
    assert "checks" not in app.post("/api/fences/validate", json=body, headers=h).json()["preview"]
    result = app.post("/api/fences/validate?details=true", json=body, headers=h).json()["preview"]
    rows = {r["id"]: r for r in result["checks"]}
    assert {k: r["reason"] for k, r in rows.items()} == {
        1001: "outside", 1002: "keepout", 1003: "unknown", 1004: "near"}
    assert rows[1003]["distance_m"] is None
    assert 5 < rows[1004]["distance_m"] < 6
    assert 760 < rows[1001]["distance_m"] < 800
    assert (result["inside"], result["outside"], result["uncertain"]) == (2, 2, 1)
    assert not app.get("/api/fences", headers=h).json()


def test_after_a_restore_collars_keep_their_fence_until_the_owner_sends_one(app):
    """OW-37: the fence on record is as old as the backup. Sending it would leave a moved herd outside its fence, uncued."""
    from engine.db import set_meta
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0))
    old = app.post("/api/fences", json={"inclusion": square(), "accept_warnings": True}, headers=h).json()["version"]
    pad = app.post("/api/paddocks", json={"name": "New", "inclusion": square(d=0.0035)}, headers=h).json()["id"]
    app.post("/api/config", json={"audio_scale_s": 10, "level": 1, "training": False, "report_interval_min": 5, "fix_interval_min": 5}, headers=h)
    with app.app.state.db.connection() as conn:
        set_meta(conn, fences.RESTORED_KEY, {"at": 5, "fence": True, "config": True})
        setting = fences.current_config(conn)["version"]
    assert app.get("/api/agent/downlinks", headers=AGENT).status_code == 503  # the base keeps the list it has
    assert app.get("/api/state", headers=h).json()["restored"] == 5
    for path, body in (("move", {"paddock_id": pad, "accept_warnings": True}), ("training/start", {}),
                       ("strip", {"paddock_id": pad, "heading": "N", "step_m": 50, "every_h": 24, "accept_warnings": True})):
        r = app.post(f"/api/{path}", json=body, headers=h)
        assert r.status_code == 422 and "restored from a backup" in r.text, (path, r.text)
    app.app.state.run_jobs(app.app.state.db)
    feed.send(feed.status(1000, T0 + 600, fence=old + 1))  # on a fence sent after the backup
    new = app.post(f"/api/paddocks/{pad}/send", json={"accept_warnings": True}, headers=h).json()["version"]
    assert new > old + 900  # a number no collar can already hold with another shape
    got = app.get("/api/agent/downlinks", headers=AGENT).json()
    assert [i["tag"] for i in got["items"] if i["group"] == DG_FENCE] == [new]
    assert app.get("/api/state", headers=h).json()["restored"] is None
    assert app.post("/api/config", json={"audio_scale_s": 10, "level": 1, "training": False, "report_interval_min": 10,
                                         "fix_interval_min": 5}, headers=h).json()["version"] > setting + 900
    assert app.post("/api/fences", json={"inclusion": square(), "accept_warnings": True}, headers=h).json()["version"] == new + 1
