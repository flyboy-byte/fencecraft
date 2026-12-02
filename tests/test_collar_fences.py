"""Different cows on different fences (docs/history/scopes/herd-move-scope.md, step H1): who is sent what, who counts toward
which fence, and which fence a cow was on when she was pulsed."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from engine import alerts, fences
from engine.api import create_app
from engine.config import Settings
from engine.resources import Capacity, ResourceBudget
from engine.sandbox_runner import Supervisor
from opsim.native import find_lib
from test_engine import T0, Feed, login, open_alerts, square

PULSE = 3
RANCHES = Path(__file__).resolve().parents[1] / "sim" / "ranches"
MINE = {"X-Ranch": "mine"}
HOUR = 3600


@pytest.fixture
def client(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123", tick_s=3600)
    with TestClient(create_app(settings)) as c:
        c.settings = settings
        yield c


def make(client, d=0.003, collars=None, delay_s=0, accept=True):
    with client.app.state.db.connection() as conn:
        return fences.create(conn, square(d=d), [], 15, None, delay_s, "", accept, collars)


def sent(client) -> dict[int, int]:
    """Which fence version each collar is being sent."""
    with client.app.state.db.connection() as conn:
        items = fences.desired_downlinks(conn)["items"]
    return {i["collar"]: i["tag"] for i in items if i["group"] == 0}


def acked(client, feed, collar, version):
    feed.send({"kind": "downlink_acked", "collar": collar, "group": 0, "tag": version, "status": 0, "time": T0 + 5})


def two_cows(client, running=0):
    h, feed = login(client), Feed(client)
    feed.send(feed.status(1000, T0, fence=running), feed.status(1001, T0, fence=running))
    return h, feed


def test_each_collar_is_sent_and_counted_against_its_own_fence(client):
    h, feed = two_cows(client)
    assert make(client)["version"] == 1
    feed.send(feed.status(1000, T0 + 600, fence=1), feed.status(1001, T0 + 600, fence=1))
    assert make(client, d=0.004, collars=[1001])["version"] == 2
    assert sent(client) == {1000: 1, 1001: 2}

    state = client.get("/api/state", headers=h).json()
    fence = state["fence"]
    assert fence["current"]["version"] == 1 and fence["next"] is None  # the herd fence is still the herd's
    assert fence["delivery"] == {"version": 1, "target": 1, "running": 1, "stored": 0, "waiting": 0}
    [own] = fence["own"]
    assert (own["version"], own["collars"], own["herd"]) == (2, [1001], False)
    assert own["delivery"] == {"target": 1, "running": 0, "stored": 0, "waiting": 1}
    assert {c["id"]: c["own_fence"] for c in state["collars"]} == {1000: None, 1001: 2}

    acked(client, feed, 1001, 2)
    assert client.get("/api/fences/2", headers=h).json()["collars"][0]["status"] == "stored"
    feed.send(feed.status(1001, T0 + 1200, fence=2))
    for version, collar in ((1, 1000), (2, 1001)):
        got = client.get(f"/api/fences/{version}", headers=h).json()
        assert [(c["id"], c["status"]) for c in got["collars"]] == [(collar, "running")]
    listed = {f["version"]: f for f in client.get("/api/fences", headers=h).json()}
    assert listed[1]["delivery"]["target"] == 1 and listed[2]["delivery"] is None and not listed[2]["herd"]
    changes = client.get("/api/stats/hourly", headers=h).json()["fence_changes"]
    assert len(changes) <= 1  # one cow's fence is not a fence change for the herd


def test_a_herd_fence_takes_everyone_back_without_going_through_the_old_one(client):
    _, feed = two_cows(client)
    make(client)
    feed.send(feed.status(1000, T0 + 600, fence=1), feed.status(1001, T0 + 600, fence=1))
    make(client, d=0.004, collars=[1001])
    feed.send(feed.status(1001, T0 + 1200, fence=2))
    assert make(client, d=0.005, delay_s=HOUR)["version"] == 3
    # 1001 holds a fence of her own: she gets the new one to preload, never the older herd fence in between.
    assert sent(client) == {1000: 3, 1001: 3}
    with client.app.state.db.connection() as conn:
        assert not conn.execute("SELECT 1 FROM collar_fence").fetchone()
        assert fences.delivery_counts(conn, 3)["target"] == 2


def test_a_collar_with_no_fence_is_not_left_waiting_for_a_later_one(client):
    _, feed = two_cows(client)
    make(client)
    make(client, d=0.004, collars=[1001], delay_s=HOUR)
    assert sent(client) == {1000: 1, 1001: 1}  # the herd fence first
    acked(client, feed, 1001, 1)
    assert sent(client) == {1000: 1, 1001: 2}


def test_a_cow_already_fenced_is_sent_her_later_fence_at_once(client):
    _, feed = two_cows(client)
    make(client)
    feed.send(feed.status(1001, T0 + 600, fence=1))
    make(client, d=0.004, collars=[1001], delay_s=HOUR)
    assert sent(client)[1001] == 2


def test_an_old_answer_does_not_count_after_a_cow_changes_fence(client):
    h, feed = two_cows(client)
    make(client)
    make(client, d=0.004, collars=[1001])
    acked(client, feed, 1001, 2)
    make(client, d=0.0045, collars=[1001])
    with client.app.state.db.connection() as conn:
        fences.assign(conn, 2, [1001])  # back to the earlier one: the collar replaced it meanwhile
        assert fences.delivery_counts(conn, 2) == {"target": 1, "running": 0, "stored": 0, "waiting": 1}
        assert fences.delivery_counts(conn, 3)["target"] == 0
    acked(client, feed, 1001, 2)
    with client.app.state.db.connection() as conn:
        fences.assign(conn, 2, [1001])  # asked again: nothing changes, so the answer stands
        assert fences.delivery_counts(conn, 2)["stored"] == 1


def test_a_fence_for_some_cows_is_checked_for_those_cows(client):
    h, feed = login(client), Feed(client)
    feed.send(feed.status(1000, T0), feed.status(1001, T0, lat=34.06))  # 1001 is north of the paddock
    with pytest.raises(fences.Invalid, match="herd a fence first"):
        make(client, collars=[1000])
    make(client)
    for bad in ([], [1000, 99]):
        with pytest.raises(fences.Invalid, match="on this ranch"):
            make(client, collars=bad)
    assert "version" in make(client, collars=[1000, 1000], accept=False)  # 1000 alone is inside: nothing to confirm
    assert "would be outside (#1001)" in make(client, collars=[1001], accept=False)["needs_confirmation"][0]
    client.post("/api/collars/1001", json={"retired": True}, headers=h)
    with pytest.raises(fences.Invalid, match="on this ranch"):
        make(client, collars=[1001])


def test_the_late_fence_alert_goes_by_each_collars_own_fence(client):
    h, feed = two_cows(client)
    make(client)
    feed.send(feed.status(1000, T0 + 600, fence=1), feed.status(1001, T0 + 600, fence=1))
    make(client, d=0.004, collars=[1001])

    def check(t):
        feed.send(feed.status(1000, t, fence=1))  # the base is up and the ranch clock moves on
        with client.app.state.db.connection() as conn:
            alerts.tick(conn, client.settings, __import__("time").time())
        return [a["message"] for a in client.get("/api/alerts", headers=h).json()
                if a["type"] == "fence_behind" and not a["cleared"]]

    assert check(T0 + 660) == []  # given moments ago
    assert check(T0 + 600 + HOUR) == ["1 collar not yet on fence 2"]
    feed.send(feed.status(1001, T0 + 700 + HOUR, fence=2))
    assert check(T0 + 800 + HOUR) == []
    assert ("fence_behind", None) not in open_alerts(client, h)


def test_a_pulse_shows_the_fence_that_cow_was_on(client):
    h, feed = two_cows(client)
    make(client)
    feed.send(feed.status(1000, T0 + 600, fence=1), feed.status(1001, T0 + 600, fence=1))
    make(client, d=0.004, collars=[1001])
    feed.send(feed.status(1001, T0 + 1200, fence=2),
              feed.event(1000, T0 + 1300, PULSE, 1), feed.event(1001, T0 + 1300, PULSE, 1))
    make(client, d=0.0045, collars=[1001])
    # She says she switched before her next report is due.
    from opcodec import EVENT_NAMES
    code = next(k for k, name in EVENT_NAMES.items() if name == "FENCE_ACTIVE")
    feed.send(feed.event(1001, T0 + 1400, code, 2, value=3), feed.event(1001, T0 + 1500, PULSE, 3))
    def seen(cow):
        got = client.get(f"/api/collars/{cow}/track?hours=24", headers=h).json()["pulses"]
        return [(p["t"] - T0, p["fence"]) for p in got]
    assert seen(1000) == [(1300, 1)]
    assert seen(1001) == [(1300, 2), (1500, 3)]


def test_two_collars_hold_two_fences_through_the_simulated_radio(fresh_db, tmp_path):
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/sandbox", json={"preset": "nm-dry-cows"}).status_code == 201
        assert client.post("/api/sandbox/reset", json={"overrides": {"run": {"cows": 6}}}).status_code == 200
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(client.app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            sim = session.runner.sim

            def running() -> list[int]:
                return [int(v) for v in sim.out["fence_version"]]  # what each collar's firmware holds

            def step_until(check, limit=2 * HOUR):
                for _ in range(limit // 10):
                    for _ in range(10):
                        session.runner.step(session.steps)
                        session.steps += 1
                    session.sync(60, False)
                    if check():
                        return
                pytest.fail(f"collars run {running()}")

            def known():
                return client.get("/api/state", headers=MINE).json()

            step_until(lambda: running() == [1] * 6 and len(known()["collars"]) == 6)
            first, *rest = sorted(c["id"] for c in known()["collars"])
            rings = known()["fence"]["current"]["rings"]
            lons, lats = [p[0] for p in rings[0]], [p[1] for p in rings[0]]
            wider = [[min(lons) - .0003, min(lats) - .0003], [max(lons) + .0003, min(lats) - .0003],
                     [max(lons) + .0003, max(lats) + .0003], [min(lons) - .0003, max(lats) + .0003]]
            with session.db.connection() as conn:
                assert fences.create(conn, wider, [], 15, None, 0, "One cow", True, [first])["version"] == 2
            step_until(lambda: running().count(2) == 1)
            assert sorted(running()) == [1, 1, 1, 1, 1, 2]
            step_until(lambda: known()["fence"]["own"][0]["delivery"]["running"] == 1)
            for _ in range(HOUR // 60):  # and they stay apart
                for _ in range(60):
                    session.runner.step(session.steps)
                    session.steps += 1
                session.sync(60, False)
            assert sorted(running()) == [1, 1, 1, 1, 1, 2]
            assert known()["fence"]["delivery"]["running"] == 5
            sent = client.post("/api/fences", headers=MINE, json={"inclusion": wider, "accept_warnings": True})
            assert sent.status_code == 200, sent.text
            step_until(lambda: running() == [3] * 6)
            assert known()["fence"]["own"] == []
            assert not session.runner.metrics.violations
        finally:
            boss.close()


def test_off_fence_sends_drop_your_fence_and_back_on_gives_the_herd_fence_again(client):
    """#106: before the trailer, barn or vet. Her collar is sent FENCE_OFF (tag 0); she leaves the herd fence's count
    and its late-fence alert; back on, she is sent the herd fence again and its old "stored" answer no longer counts."""
    h, feed = two_cows(client, running=0)
    make(client)
    feed.send(feed.status(1000, T0 + 600, fence=1), feed.status(1001, T0 + 600, fence=1))
    acked(client, feed, 1001, 1)
    assert client.post("/api/collars/1001", json={"off_fence": True}, headers=h).status_code == 200
    with client.app.state.db.connection() as conn:
        d = fences.desired_downlinks(conn)
        assert fences.delivery_counts(conn, 1)["target"] == 1  # only 1000 is meant to hold it now
    assert sent(client) == {1000: 1, 1001: 0} and d["blobs"]["off"] == [[0x16, "0000"]]
    assert client.get("/api/collars/1001", headers=h).json()["fence_off_at"] is not None
    feed.send(feed.status(1001, T0 + 1200, fence=0, state=5))
    acked(client, feed, 1001, 0)
    assert client.post("/api/collars/1001", json={"off_fence": False}, headers=h).status_code == 200
    assert sent(client) == {1000: 1, 1001: 1}
    with client.app.state.db.connection() as conn:
        assert fences.delivery_counts(conn, 1) == {"target": 2, "running": 1, "stored": 0, "waiting": 1}
