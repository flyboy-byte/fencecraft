"""Old uploads must not replace newer radio evidence or clear a later silence alert."""
from test_engine import AGENT, T0, Feed, app, login, open_alerts  # noqa: F401
from engine import alerts


def test_backlog_after_priority_event_preserves_latest_receive_evidence(app):
    feed = Feed(app)
    old = feed.status(1000, T0)
    latest = feed.event(1000, T0 + 7200, 3, 9)
    latest.update(rssi=-75, snr=8)
    response = app.post("/api/agent/ingest", headers=AGENT, json={"store_id": feed.store,
        "items": [{"seq": 1, "msg": old}], "early": [{"seq": 4, "msg": latest}]})
    assert response.json()["acked"] == 1
    middle = feed.status(1000, T0 + 600)
    response = app.post("/api/agent/ingest", headers=AGENT, json={"store_id": feed.store,
        "items": [{"seq": 2, "msg": middle}]})
    assert response.json()["acked"] == 2
    with app.app.state.db.connection() as conn:
        collar = conn.execute("SELECT last_rx, rssi, snr, last_status FROM collar WHERE id=1000").fetchone()
        assert (collar["last_rx"], collar["rssi"], collar["snr"]) == (latest["rx_time"], -75, 8)
        # Its historical status still belongs in the record, despite older reception evidence.
        assert collar["last_status"] == T0 + 600
        assert conn.execute("SELECT count(*) AS n FROM report WHERE collar_id=1000").fetchone()["n"] == 2


def test_backlog_cannot_clear_silence_raised_after_reception(app):
    headers, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0))
    with app.app.state.db.connection() as conn:
        alerts.raise_alert(conn, "collar_silent", "Not heard", 1000, T0 + 3600)
    feed.send(feed.status(1000, T0 + 600))
    assert ("collar_silent", 1000) in open_alerts(app, headers)
    feed.send(feed.status(1000, T0 + 4000))
    assert ("collar_silent", 1000) not in open_alerts(app, headers)
