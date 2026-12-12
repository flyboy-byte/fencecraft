"""An unnamed animal with a class or birth date is not an unused spare collar."""
import pytest
from test_engine import T0, Feed, app, login  # noqa: F401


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
