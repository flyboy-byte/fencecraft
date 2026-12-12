"""An unnamed animal with a class or birth date is not an unused spare collar."""
import pytest
from test_engine import T0, Feed, app, login, square  # noqa: F401


@pytest.mark.parametrize("record", [{"animal_class": "heifer"}, {"born": "2025-04-17"}])
def test_spare_selection_preserves_partial_animal_records(app, record):
    headers, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(2000, T0 + 60), feed.status(2001, T0 + 60))
    assert app.post("/api/collars/1000", json={"name": "Daisy"}, headers=headers).status_code == 200
    assert app.post("/api/collars/2000", json=record, headers=headers).status_code == 200
    listed = [c["id"] for c in app.get("/api/spares", headers=headers).json()]
    refused = app.post("/api/collars/1000/replace", json={"spare_id": 2000}, headers=headers)
    kept = app.get("/api/collars/2000", headers=headers).json()
    for key, value in record.items():
        assert kept[key] == value
    assert refused.status_code == 409
    assert listed == [2001]
    assert kept["replaces"] is None
    assert app.post("/api/collars/1000/replace", json={"spare_id": 2001}, headers=headers).status_code == 200


def test_a_marked_spare_stays_out_of_the_herd_until_it_is_swapped_on(app):
    """Audit #123 F1: a spare switched on near the base must not count as a cow waiting for the fence."""
    headers, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(1001, T0), feed.status(2000, T0 + 60))
    for cid, name in ((1000, "Daisy"), (1001, "Rose")):
        assert app.post(f"/api/collars/{cid}", json={"name": name}, headers=headers).status_code == 200
    # A cow's collar can't be made a spare, so marking never silences an animal.
    assert app.post("/api/collars/1000", json={"spare": True}, headers=headers).status_code == 409
    assert app.post("/api/collars/2000", json={"spare": True}, headers=headers).status_code == 200
    app.post("/api/fences", json={"inclusion": square(), "accept_warnings": True}, headers=headers)
    delivery = app.get("/api/state", headers=headers).json()["fence"]["delivery"]
    assert delivery["target"] == 2
    spare = {c["id"]: c for c in app.get("/api/state", headers=headers).json()["collars"]}[2000]
    assert spare["spare"] is True and spare["fence_off_at"] is not None
    assert [c["id"] for c in app.get("/api/spares", headers=headers).json()] == [2000]
    # Daisy's collar dies; the spare goes on her and joins the herd fence.
    assert app.post("/api/collars/1000/replace", json={"spare_id": 2000}, headers=headers).status_code == 200
    swapped = app.get("/api/collars/2000", headers=headers).json()
    assert swapped["spare"] is False and swapped["fence_off_at"] is None and swapped["name"] == "Daisy"
    assert app.get("/api/state", headers=headers).json()["fence"]["delivery"]["target"] == 2


def test_naming_a_spare_or_unmarking_it_returns_it_to_the_herd_rules(app):
    headers, feed = login(app), Feed(app)
    feed.send(feed.status(2000, T0), feed.status(2001, T0))
    for cid in (2000, 2001):
        assert app.post(f"/api/collars/{cid}", json={"spare": True}, headers=headers).status_code == 200
    assert app.post("/api/collars/2000", json={"spare": False}, headers=headers).status_code == 200
    unmarked = app.get("/api/collars/2000", headers=headers).json()
    assert unmarked["spare"] is False and unmarked["fence_off_at"] is None
    assert app.post("/api/collars/2001", json={"name": "Bess"}, headers=headers).status_code == 200
    named = app.get("/api/collars/2001", headers=headers).json()
    assert named["spare"] is False and named["fence_off_at"] is not None  # still off until she is put on
