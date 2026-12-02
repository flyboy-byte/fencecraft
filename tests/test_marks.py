"""Paddock facts (acres and fence length) and marks on the map: water, gates and the rest
(docs/history/scopes/app-gaps-scope.md §1-2)."""
import psycopg
import pytest
from fastapi.testclient import TestClient

from engine import fences, marks
from engine.api import create_app
from engine.config import Settings
from test_engine import T0, Feed, login, square

MINE = {"X-Ranch": "mine"}
# About 400 m by 300 m, and a keep-out of about 100 m by 50 m inside it.
PADDOCK = [[-104.950, 34.3000], [-104.94565, 34.3000], [-104.94565, 34.3027], [-104.950, 34.3027]]
KEEP_OUT = [[-104.949, 34.3010], [-104.9479, 34.3010], [-104.9479, 34.30145], [-104.949, 34.30145]]
IN = {"lat": 34.3022, "lon": -104.9465}
OUT = {"lat": 34.3050, "lon": -104.9465}
NO_WATER = "no water inside this fence"


def ground(url, ring):
    """Area and edge length on the ellipsoid, from PostGIS: an independent measure."""
    wkt = "POLYGON((" + ",".join(f"{x} {y}" for x, y in ring + ring[:1]) + "))"
    with psycopg.connect(url) as c:
        c.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        return c.execute("SELECT ST_Area(%s::geography), ST_Perimeter(%s::geography)", (wkt, wkt)).fetchone()


def test_a_paddock_measures_right_to_one_percent(fresh_db):
    area, length = ground(fresh_db, PADDOCK)
    assert 100_000 < area < 140_000
    size = fences.measure(PADDOCK, [])
    assert size["area_m2"] == pytest.approx(area, rel=0.01)
    assert size["length_m"] == pytest.approx(length, rel=0.01)
    hole = ground(fresh_db, KEEP_OUT)[0]
    holed = fences.measure(PADDOCK, [KEEP_OUT])
    assert holed["area_m2"] == pytest.approx(area - hole, rel=0.01)
    assert holed["length_m"] == size["length_m"]  # the outer line only


def test_shapes_that_cannot_be_measured_say_nothing():
    assert fences.measure(PADDOCK[:2], []) is None
    assert fences.measure([PADDOCK[0], PADDOCK[2], PADDOCK[1], PADDOCK[3]], []) is None  # crosses itself
    assert fences.measure([["x", 1]] * 4, []) is None
    assert fences.measure(PADDOCK, [KEEP_OUT[:2]]) == fences.measure(PADDOCK, [])  # a keep-out still being drawn


def test_the_water_warning_goes_by_what_is_marked():
    def warned(waters, exclusions=()):
        warnings = fences.check(PADDOCK, list(exclusions), 15, 5, waters=waters)[1]
        return any(NO_WATER in w for w in warnings)

    assert not warned([])  # nothing marked: nothing known
    assert not warned([IN]) and not warned([OUT, IN])
    assert warned([OUT])
    assert warned([{"lat": 34.3012, "lon": -104.9484}], [KEEP_OUT])  # inside a keep-out is not inside the fence


@pytest.fixture
def client(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123", tick_s=3600)
    with TestClient(create_app(settings)) as c:
        yield c


def test_marks_are_added_kept_and_deleted(client, fresh_db):
    h = login(client)
    assert client.get("/api/marks").status_code == 401
    assert client.post("/api/marks", json={"kind": "water", **IN}).status_code == 401
    added = client.post("/api/marks", json={"kind": "gate", "name": "  North gate ", **IN}, headers=h)
    assert added.status_code == 201, added.text
    mark = added.json()
    assert mark == {"id": mark["id"], "kind": "gate", "name": "North gate", **IN}
    assert client.get("/api/marks", headers=h).json() == [mark]
    assert client.get("/api/state", headers=h).json()["marks"] == [mark]
    restarted = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123", tick_s=3600)
    with TestClient(create_app(restarted)) as again:  # a restarted engine
        assert again.get("/api/marks", headers=login(again)).json() == [mark]
    assert client.delete(f"/api/marks/{mark['id']}").status_code == 401
    assert client.delete(f"/api/marks/{mark['id']}", headers=h).status_code == 204
    assert client.delete(f"/api/marks/{mark['id']}", headers=h).status_code == 404
    assert client.get("/api/marks", headers=h).json() == []


@pytest.mark.parametrize("bad", [
    {"kind": "barn", **IN}, {"kind": "water", "lat": 91, "lon": 0}, {"kind": "water", "lat": 0, "lon": 181},
    {"kind": "water", "lat": "NaN", "lon": 0}, {"kind": "water", "name": "x" * 41, **IN}, {"kind": "water"},
    {"kind": "water", "colour": "blue", **IN}])
def test_a_bad_mark_is_refused(client, bad):
    assert client.post("/api/marks", json=bad, headers=login(client)).status_code == 422


def test_a_ranch_holds_only_so_many_marks(client, monkeypatch):
    h = login(client)
    monkeypatch.setattr(marks, "MAX_MARKS", 2)
    codes = [client.post("/api/marks", json={"kind": "other", **IN}, headers=h).status_code for _ in range(3)]
    assert codes == [201, 201, 409]


def test_troughs_are_marked_once(client):
    h = login(client)
    seed = {"water": [[IN["lon"], IN["lat"]], [OUT["lon"], OUT["lat"]]]}
    assert client.post("/api/marks/seed", json=seed).status_code == 401
    assert client.post("/api/marks/seed", json=seed, headers=h).json() == {"added": 2}
    listed = client.get("/api/marks", headers=h).json()
    assert [(m["kind"], m["name"]) for m in listed] == [("water", "Trough 1"), ("water", "Trough 2")]
    assert client.delete(f"/api/marks/{listed[0]['id']}", headers=h).status_code == 204
    assert client.post("/api/marks/seed", json=seed, headers=h).json() == {"added": 0}  # deleted stays deleted
    assert len(client.get("/api/marks", headers=h).json()) == 1
    assert client.post("/api/marks/seed", json={"water": [[0, 95]]}, headers=h).status_code == 422


def test_drawing_shows_the_size_and_warns_about_water(client):
    h, feed = login(client), Feed(client)
    feed.send(feed.status(1000, T0, lat=34.3012, lon=-104.947))
    narrow = [PADDOCK[0], PADDOCK[1], [PADDOCK[1][0], 34.30005], [PADDOCK[0][0], 34.30005]]
    refused = client.post("/api/fences/validate", json={"inclusion": narrow}, headers=h).json()
    assert not refused["ok"] and refused["size"]["area_m2"] > 0  # too narrow to send, still measured
    body = {"inclusion": PADDOCK}
    first = client.post("/api/fences/validate", json=body, headers=h).json()
    assert first["ok"] and first["size"] == fences.measure(PADDOCK, [])
    assert client.post("/api/marks", json={"kind": "gate", **OUT}, headers=h).status_code == 201
    assert client.post("/api/marks", json={"kind": "water", **OUT}, headers=h).status_code == 201
    asked = client.post("/api/fences", json=body, headers=h)  # a warning to confirm, never a block
    assert asked.status_code == 409 and any(NO_WATER in w for w in asked.json()["warnings"])
    assert client.post("/api/fences", json={**body, "accept_warnings": True}, headers=h).status_code == 200
    state = client.get("/api/state", headers=h).json()
    assert state["fence"]["current"]["size"] == first["size"]
    assert client.get("/api/fences", headers=h).json()[0]["size"] == first["size"]


def test_live_marks_are_the_owners_and_a_sandbox_has_its_own(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123",
                        public=True, sandbox=True, tick_s=3600)
    with TestClient(create_app(settings)) as c:
        h = login(c)
        live = c.post("/api/marks", json={"kind": "water", **IN}, headers=h).json()
        assert c.get("/api/marks").json() == [live]  # anyone may look
        assert c.post("/api/marks", json={"kind": "gate", **IN}).status_code == 401
        assert c.delete(f"/api/marks/{live['id']}").status_code == 401
        assert c.get("/api/marks", headers=MINE).status_code == 404
        assert c.post("/api/sandbox", json={"preset": "empty"}).status_code == 201
        assert c.get("/api/marks", headers=MINE).json() == []
        mine = c.post("/api/marks", headers=MINE, json={"kind": "gate", **OUT})
        assert mine.status_code == 201
        assert [m["kind"] for m in c.get("/api/marks", headers=MINE).json()] == ["gate"]
        assert c.delete(f"/api/marks/{mine.json()['id']}", headers=MINE).status_code == 204
        assert c.get("/api/marks").json() == [live]


def test_the_simulator_does_not_hammer_an_engine_that_errors():
    import httpx

    from opsim.bridge import BridgeBackend

    class Engine:
        def __init__(self, status):
            self.status, self.asked = status, []

        def post(self, path, body):
            self.asked.append(path)
            request = httpx.Request("POST", "http://ranch" + path)
            raise httpx.HTTPStatusError(f"{self.status} no", request=request,
                                        response=httpx.Response(self.status, request=request))

    for status, kept in ((500, True), (429, True), (404, False), (422, False)):
        backend = BridgeBackend.__new__(BridgeBackend)  # only the owner's half: no radio needed
        backend.engine, backend.errors, backend.retry_at = Engine(status), [], 0.0
        backend.pending_fence = backend.pending_config = None
        backend.mark_water([(-104.95, 34.30)])
        assert (backend.pending_water is not None) == kept, status
        assert (backend.retry_at > 0) == kept, status
