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


def test_missing_station_not_hidden():
    rows = [dict(id="base1", ago=3, stats=dict(radio_connected=True, backlog=2))]
    bases, overall = health(["base1", "north"], rows, 60)
    assert bases[0]["online"] and not bases[1]["online"] and not overall["online"]
    rows.append(dict(id="north", ago=1, stats=dict(radio_connected=False, backlog=3)))
    _, overall = health(["base1", "north"], rows, 60)
    assert overall["online"] and not overall["radio_connected"] and overall["backlog"] == 5
