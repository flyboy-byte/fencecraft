"""One animal can report through nonadjacent collars in a replacement chain during a stay."""
import csv
import io

from engine.db import set_ranch_clock
from test_engine import T0, Feed, app, login, square  # noqa: F401


def test_grazing_head_count_follows_unreported_intermediate_replacements(app):
    headers, feed = login(app), Feed(app)
    feed.send(*(feed.status(cid, T0) for cid in (1000, 2000, 3000, 4000)))
    assert app.post("/api/collars/1000", headers=headers, json={"name": "Daisy"}).status_code == 200
    pad = app.post("/api/paddocks", headers=headers,
                   json={"name": "North", "inclusion": square()}).json()["id"]
    with app.app.state.db.connection() as conn:
        set_ranch_clock(conn, T0 + 100, paused=True)
    sent = app.post(f"/api/paddocks/{pad}/send", headers=headers, json={"accept_warnings": True})
    assert sent.status_code == 200, sent.text
    version = sent.json()["version"]
    feed.send(feed.status(1000, T0 + 200, fence=version))
    assert app.post("/api/collars/1000/replace", headers=headers, json={"spare_id": 2000}).status_code == 200
    # The intermediate collar fails before its first on-animal report.
    assert app.post("/api/collars/2000/replace", headers=headers, json={"spare_id": 3000}).status_code == 200
    feed.send(feed.status(3000, T0 + 300, fence=version), feed.status(4000, T0 + 300, fence=version))
    response = app.get("/api/export/grazing.csv", headers=headers)
    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 1
    assert rows[0]["animals_reporting"] == "2"  # Daisy (1000 -> 2000 -> 3000) plus the independent animal 4000.
