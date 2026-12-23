import json
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from engine import api
from engine.config import Settings
from engine.stations import Stations, health

NORTH = dict(id="north", token="north-test-token", collars=[2])
PRIMARY = "primary-test-token"


def auth(token):
    return {"Authorization": "Bearer " + token}


@pytest.mark.parametrize("entry", [dict(id="base1"), dict(token=PRIMARY), dict(collars=[2, 2]),
                                   dict(collars=[True]), dict(token="short"), dict(collars=[])])
def test_invalid_routes(entry):
    with pytest.raises(SystemExit):
        Stations(PRIMARY, json.dumps([NORTH | entry]))


def test_transport_isolation(monkeypatch):
    app = api.create_app(Settings(password="test-password", agent_token=PRIMARY,
                                 extra_bases=json.dumps([NORTH]), ranch_clock="wall"))
    app.state.db = MagicMock()
    client = TestClient(app)
    send = MagicMock(return_value=7)
    monkeypatch.setattr(api, "ingest", send)
    desired = dict(blobs={"a": [1], "b": [2]}, items=[dict(collar=1, blob="a"), dict(collar=2, blob="b")])
    monkeypatch.setattr(api.fences, "desired_downlinks", lambda _: desired)
    monkeypatch.setattr(api.fences, "held", lambda _: None)  # not a ranch just restored from a backup
    url = "/api/agent/ingest"
    batch = dict(store_id="same", items=[dict(seq=7, msg=dict(kind="uplink", collar=2))])
    north = auth(NORTH["token"])
    assert client.post(url, json=batch, headers=auth(PRIMARY)).status_code == 403
    assert client.post(url, json=dict(store_id="same", early=batch["items"]), headers=auth(PRIMARY)).status_code == 403
    assert client.post(url, json=batch, headers=auth("unknown")).status_code == 401
    send.assert_not_called()
    assert client.post(url, json=batch, headers=north).json() == {"acked": 7}
    assert send.call_args.args[1] == "north"
    for headers, key in [(north, "b"), (auth(PRIMARY), "a")]:
        path = "/api/agent/downlinks"
        response = client.get(path, headers=headers)
        assert list(response.json()["blobs"]) == [key]
        assert [i["blob"] for i in response.json()["items"]] == [key]
        assert client.get(path, headers=headers | {"If-None-Match": response.headers["etag"]}).status_code == 304
        with client.websocket_connect("/api/agent/ws", headers=headers) as ws:
            assert ws.receive_json() == response.json()
            ws.send_text("done")  # let the server finish the session before TestClient tears down its event loop
            assert ws.receive()["type"] == "websocket.close"


def test_missing_station_not_hidden():
    rows = [dict(id="base1", ago=3, stats=dict(radio_connected=True, backlog=2))]
    bases, overall = health(["base1", "north"], rows, 60)
    assert bases[0]["online"] and not bases[1]["online"] and not overall["online"]
    rows.append(dict(id="north", ago=1, stats=dict(radio_connected=False, backlog=3)))
    _, overall = health(["base1", "north"], rows, 60)
    assert overall["online"] and not overall["radio_connected"] and overall["backlog"] == 5


def test_two_stores_live_outage_and_recovery(fresh_db):
    import time
    from engine import alerts
    from test_engine import login, open_alerts

    settings = Settings(db=fresh_db, password="ranch-password", agent_token=PRIMARY, tick_s=3600,
                        extra_bases=json.dumps([NORTH]), ranch_clock="wall")
    with TestClient(api.create_app(settings)) as client:
        headers = login(client)

        def send(token, seq, healthy):
            response = client.post("/api/agent/ingest", headers=auth(token), json=dict(
                store_id="same", stats=dict(radio_connected=True, downlink_ok=healthy, downlink_http=200),
                items=[dict(seq=seq, msg=dict(kind="base_status"))]))
            assert response.json() == {"acked": seq}

        def check():
            with client.app.state.db.connection() as conn:
                alerts.tick(conn, settings, time.time(), station_ids=["base1", "north"])
            return client.get("/api/state", headers=headers).json()

        send(PRIMARY, 8, True)
        assert not check()["base"]["online"]
        assert ("base_offline", None) in open_alerts(client, headers)
        send(NORTH["token"], 2, False)
        state = check()
        assert state["base"]["online"] and state["bases"][1]["downlink_ok"] is False
        assert ("base_offline", None) not in open_alerts(client, headers)
        with client.app.state.db.connection() as conn:
            rows = conn.execute("SELECT id, last_seq FROM base_station ORDER BY id").fetchall()
            assert [r["last_seq"] for r in rows] == [8, 2]
            conn.execute("UPDATE base_station SET last_seen=now()-interval '1 day' WHERE id='north'")
        assert not check()["base"]["online"]
        assert ("base_offline", None) in open_alerts(client, headers)
        send(NORTH["token"], 3, True)
        assert check()["bases"][1]["downlink_ok"] is True
        assert ("base_offline", None) not in open_alerts(client, headers)
