"""A group deletion and collar replacement must agree on which device owns the group's fence."""
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from engine import groups, swap
from test_engine import T0, Feed, app, login, square  # noqa: F401


def test_deleting_group_during_replacement_clears_the_replacements_group_fence(app, monkeypatch):
    headers, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(2000, T0))
    assert app.post("/api/collars/1000", headers=headers, json={"name": "Daisy"}).status_code == 200
    assert app.post("/api/fences", headers=headers,
                    json={"inclusion": square(), "accept_warnings": True}).status_code == 200
    group = app.post("/api/groups", headers=headers, json={"name": "Heifers", "collars": [1000]}).json()["id"]
    pad = app.post("/api/paddocks", headers=headers,
                   json={"name": "North", "inclusion": square()}).json()["id"]
    sent = app.post(f"/api/paddocks/{pad}/send", headers=headers,
                    json={"group_id": group, "accept_warnings": True})
    assert sent.status_code == 200, sent.text
    db = app.app.state.db
    read, release = Event(), Event()
    original = groups.members

    def held_members(conn, group_id):
        ids = original(conn, group_id)
        read.set()
        assert release.wait(10), "test did not release group deletion"
        return ids

    monkeypatch.setattr(groups, "members", held_members)

    def remove():
        with db.connection() as conn:
            groups.remove(conn, group)

    def replace():
        with db.connection() as conn:
            return swap.replace(conn, 1000, 2000)

    with ThreadPoolExecutor(max_workers=2) as workers:
        deletion = workers.submit(remove)
        try:
            assert read.wait(5), "group deletion did not reach its member read"
            replacement = workers.submit(replace)
            # Release after either the competing transaction completes (old implementation), or
            # PostgreSQL confirms it is waiting on the shared operation lock (fixed implementation).
            deadline = time.monotonic() + 5
            while not replacement.done():
                with db.connection() as conn:
                    blocked = conn.execute("SELECT 1 FROM pg_stat_activity WHERE datname=current_database() "
                                           "AND wait_event_type='Lock' AND wait_event='advisory'").fetchone()
                if blocked:
                    break
                assert time.monotonic() < deadline, "replacement neither completed nor waited on the operation lock"
                time.sleep(.01)
        finally:
            release.set()
        deletion.result(timeout=5)
        assert replacement.result(timeout=5)["id"] == 2000

    with db.connection() as conn:
        row = conn.execute("SELECT group_id FROM collar WHERE id=2000").fetchone()
        assert row["group_id"] is None
        assert conn.execute("SELECT 1 FROM collar_fence WHERE collar_id=2000").fetchone() is None
        assert conn.execute("SELECT 1 FROM herd_group WHERE id=%s", (group,)).fetchone() is None
