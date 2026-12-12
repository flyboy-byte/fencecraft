"""Shelf-spare eligibility and animal-record edits must not validate against different moments."""
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from engine import swap
from test_engine import T0, Feed, app, login  # noqa: F401


def test_animal_record_edit_cannot_finish_between_spare_check_and_mark(app, monkeypatch):
    headers, feed = login(app), Feed(app)
    feed.send(feed.status(2000, T0))
    read, release = Event(), Event()
    original = swap.spares

    def held_spares(conn):
        eligible = original(conn)
        read.set()
        assert release.wait(10)
        return eligible

    monkeypatch.setattr(swap, "spares", held_spares)
    db = app.app.state.db
    with ThreadPoolExecutor(max_workers=2) as workers:
        marking = workers.submit(app.post, "/api/collars/2000", headers=headers, json={"spare": True})
        try:
            assert read.wait(5)
            editing = workers.submit(app.post, "/api/collars/2000", headers=headers, json={"name": "Daisy"})
            deadline = time.monotonic() + 5
            while not editing.done():
                with db.connection() as conn:
                    blocked = conn.execute("SELECT 1 FROM pg_stat_activity WHERE datname=current_database() "
                                           "AND wait_event_type='Lock' AND wait_event='advisory'").fetchone()
                if blocked:
                    break
                assert time.monotonic() < deadline
                time.sleep(.01)
        finally:
            release.set()
        assert marking.result(timeout=5).status_code == 200
        assert editing.result(timeout=5).status_code == 200
    collar = app.get("/api/collars/2000", headers=headers).json()
    assert collar["name"] == "Daisy"
    assert collar["spare"] is False
    # Renaming must not silently re-enable cues: returning on fence remains an explicit request.
    assert collar["fence_off_at"] is not None


def test_marked_shelf_spare_cannot_be_added_to_an_animal_group(app):
    headers, feed = login(app), Feed(app)
    feed.send(feed.status(2000, T0))
    assert app.post("/api/collars/2000", headers=headers, json={"spare": True}).status_code == 200
    refused = app.post("/api/groups", headers=headers, json={"name": "Heifers", "collars": [2000]})
    assert refused.status_code == 422
    group = app.post("/api/groups", headers=headers, json={"name": "Heifers"}).json()["id"]
    assert app.post(f"/api/groups/{group}", headers=headers, json={"collars": [2000]}).status_code == 422
    collar = app.get("/api/collars/2000", headers=headers).json()
    assert collar["spare"] is True and collar["group_id"] is None
