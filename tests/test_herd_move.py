"""Move herd (server/docs/engine.md "Move herd"): the opened fence, closing behind each cow, finishing, and the ways it
can be ended. The collars here are played by hand; test_herd_move_sim.py runs the real firmware."""
from __future__ import annotations

import time
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from shapely.geometry import Polygon

from engine import alerts, fences, moves, rotation
from engine.api import create_app
from engine.config import Settings
from test_engine import T0, Feed, login, open_alerts

LON, LAT = -106.9, 34.05
HOUR = 3600
COWS = list(range(1000, 1010))


def box(west, east, south=0.0, north=0.003):
    """A rectangle in thousandths-of-a-degree offsets from the ranch corner (0.001 of longitude is about 92 m)."""
    return [[LON + west, LAT + south], [LON + east, LAT + south], [LON + east, LAT + north], [LON + west, LAT + north]]


OLD = box(0, .003)
NEW = box(.003, .006)
APART = box(.004, .007)
IN_OLD = .0015, .0015
IN_NEW = .0045, .0015
AT_THE_GATE = .00305, .0015      # inside the new paddock, but not yet by the warning zone


def test_closing_keeps_observed_arrival_separate_from_the_destination_assignment(monkeypatch):
    now = T0 + HOUR
    conn = Mock()
    monkeypatch.setattr(moves, "_interval", lambda _: 600)
    fixes = [{"collar_id": 1001, "lat": LAT + IN_NEW[1], "lon": LON + IN_NEW[0]}] * 2
    collars = [
        {"id": 1000, "name": "Juniper", "lat": LAT + IN_OLD[1], "lon": LON + IN_OLD[0],
         "last_fix": T0, "last_rx": T0, "last_status": T0, "own": None, "since": None, "fence_running": 10},
        {"id": 1001, "name": "Clover", "lat": LAT + IN_NEW[1], "lon": LON + IN_NEW[0],
         "last_fix": now - 30, "last_rx": now, "last_status": now - 30, "own": None, "since": None, "fence_running": 11},
    ]
    conn.execute.side_effect = [Mock(**{"fetchall.return_value": rows}) for rows in (fixes, collars)]
    plan = {"dest": 11, "begin": T0, "destination": [NEW], "close_at": .9, "zone_width_m": 15,
            "mode": "guide", "final_sent_at": T0 + 60}
    status = moves.tally(conn, plan, now)
    assert status["closed"] == 2 and status["running_new"] == 1
    late, confirmed = status["cows"]
    assert late["position"] == "unknown" and not late["report_fresh"] and late["last_rx"] == T0
    assert confirmed["position"] == "across" and confirmed["status_fresh"]
    assert status["loose_if_closed"] == 1


@pytest.mark.parametrize("outcome", ["complete", "cancelled"])
def test_rotation_dwell_waits_for_the_move_to_finish(monkeypatch, outcome):
    plan = {"state": "running", "steps": [{"paddock_id": 7, "days": 2}],
            "i": 0, "arrived_at": None, "moving": True}
    conn = Mock()
    monkeypatch.setattr(rotation, "current", lambda _: plan)
    monkeypatch.setattr(rotation.paddocks, "herd_in", lambda *_: 7)
    monkeypatch.setattr(rotation, "ranch_now", lambda _: T0)
    monkeypatch.setattr(rotation.moves, "lock", Mock())
    pending = Mock(return_value={"stage": "closing", "paddock_id": 7, "started": T0 - 30})
    monkeypatch.setattr(rotation.moves, "running", pending)
    monkeypatch.setattr(rotation.moves, "status", lambda _: {"state": outcome, "paddock_id": 7})
    save = Mock()
    monkeypatch.setattr(rotation, "set_meta", save)
    monkeypatch.setattr(rotation.alerts, "clear", Mock())
    monkeypatch.setattr(rotation, "step_name", lambda *_: "East pasture")
    monkeypatch.setattr(rotation, "_wait", Mock())

    rotation.advance(conn)
    assert plan["arrived_at"] is None and plan["moving"]
    save.assert_not_called()
    # A stay saved by the previous implementation can already be counting during the move.
    plan.update(arrived_at=T0 - 10, moving=False)
    rotation.advance(conn)
    assert plan["arrived_at"] is None and plan["moving"]
    save.reset_mock()
    pending.return_value = None
    rotation.advance(conn)
    assert not plan["moving"]
    if outcome == "complete":
        assert plan["arrived_at"] == T0
    else:
        assert plan["arrived_at"] is None and plan["state"] == "paused"
    save.assert_called_once_with(conn, rotation.KEY, plan)


# ---- the joined shape ----
def area(rings):
    return Polygon(rings[0], rings[1:]).area


def test_touching_paddocks_join_into_one_fence():
    rings = moves.join([OLD], [NEW])
    assert len(rings) == 1 and len(rings[0]) == 4
    assert area(rings) == pytest.approx(area([OLD]) + area([NEW]), rel=0.001)


def test_paddocks_apart_need_a_lane_that_reaches_both():
    with pytest.raises(fences.Invalid, match="draw a lane"):
        moves.join([OLD], [APART])
    short = box(.0025, .0035, .001, .002)
    with pytest.raises(fences.Invalid, match="reach both"):
        moves.join([OLD], [APART], short)
    lane = box(.0025, .0045, .001, .002)
    [joined] = moves.join([OLD], [APART], lane)
    assert area([joined]) == pytest.approx(area([OLD]) + area([APART]) + 0.001 * 0.001, rel=0.001)


def test_the_keep_outs_of_both_paddocks_stay():
    pond, rocks = box(.001, .0013, .001, .0013), box(.004, .0043, .001, .0013)
    rings = moves.join([OLD, pond], [NEW, rocks])
    assert len(rings) == 3
    assert area(rings) == pytest.approx(area([OLD]) + area([NEW]) - 2 * area([pond]), rel=0.001)


def test_a_new_paddock_overlapping_or_inside_the_old_one_joins():
    assert area(moves.join([OLD], [box(.002, .005)])) == pytest.approx(area([box(0, .005)]), rel=0.001)
    assert area(moves.join([OLD], [box(.001, .002, .001, .002)])) == pytest.approx(area([OLD]), rel=0.001)


# ---- the move itself ----
class Ranch:
    def __init__(self, client):
        self.c, self.feed, self.h, self.t = client, Feed(client), login(client), T0
        self.where = {cow: IN_OLD for cow in COWS}
        self.runs = {cow: 0 for cow in COWS}
        self.silent: set[int] = set()
        self.report()
        self.make_fence(OLD)
        self.report()
        self.obey()
        self.report()

    def db(self):
        return self.c.app.state.db.connection()

    def make_fence(self, ring):
        with self.db() as conn:
            return fences.create(conn, ring, [], 15, None, 0, "", True)["version"]

    def report(self, after=600):
        """Time passes and every collar that can be heard reports."""
        self.t += after
        msgs = []
        for cow in COWS:
            if cow not in self.silent:
                east, north = self.where[cow]
                msgs.append(self.feed.status(cow, self.t, lat=LAT + north, lon=LON + east, fence=self.runs[cow]))
        if msgs:
            self.feed.send(*msgs)

    def sent(self) -> dict[int, int]:
        with self.db() as conn:
            return {i["collar"]: i["tag"] for i in fences.desired_downlinks(conn)["items"] if i["group"] == 0}

    def obey(self):
        """Every collar that can be heard stores what it is sent and runs it if it is due."""
        with self.db() as conn:
            # (the engine's clock reads a second or so past the newest report)
            due = {f["version"] for f in conn.execute("SELECT version FROM fence WHERE active_from<=%s", (self.t + 5,))}
        for cow, version in self.sent().items():
            if cow not in self.silent and version in due:
                self.runs[cow] = version

    def advance(self):
        with self.db() as conn:
            moves.advance(conn)
            return moves.status(conn)

    def turn(self, after=600):
        self.report(after)
        move = self.advance()
        self.obey()
        return move

    def post(self, path="move", body=None, expect=None):
        r = self.c.post(f"/api/{path}", json=body, headers=self.h)
        assert r.status_code == (expect or (201 if path == "move" else 200)), r.text
        return r.json()

    def start(self, **body):
        return self.post(body={"inclusion": NEW, "name": "East", "accept_warnings": True, **body})

    def open(self):
        """Start a move and wait until the opened fence is running everywhere."""
        move = self.start()
        self.turn(1300)
        self.turn()
        assert set(self.runs.values()) <= {move["open"], 1}
        return move

    def walk(self, cows, to=IN_NEW):
        for cow in cows:
            self.where[cow] = to

    def herd_version(self):
        with self.db() as conn:
            return fences.herd_fence(conn)["version"]


@pytest.fixture
def ranch(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123", tick_s=3600)
    with TestClient(create_app(settings)) as c:
        c.settings = settings
        yield Ranch(c)


def test_the_fence_opens_then_closes_behind_each_cow_and_becomes_the_herd_fence(ranch):
    move = ranch.start()
    opened = move["open"]
    assert (move["state"], move["stage"], move["dest"]) == ("running", "opening", None)
    assert move["begin"] == move["started"] + 1200  # two report intervals ahead
    assert set(ranch.sent().values()) == {opened}

    move = ranch.turn()                               # not yet switched on
    assert move["stage"] == "opening" and "switch on" in move["reason"]
    ranch.walk(COWS)                                  # positions from before the switch don't count
    ranch.report(60)
    assert ranch.advance()["stage"] == "opening"
    ranch.walk(COWS, IN_OLD)
    move = ranch.turn(1200)
    assert move["stage"] == "waiting" and (move["across"], move["waiting"], move["needed"]) == (0, 10, 9)

    ranch.walk(COWS[:8])
    ranch.walk(COWS[8:9], AT_THE_GATE)                # just over the line is not across
    move = ranch.turn()
    assert (move["across"], move["dest"]) == (0, None)  # one report inside is not enough: she may wander back
    move = ranch.turn()
    assert (move["across"], move["dest"]) == (8, None)
    assert move["loose_if_closed"] == 1               # the one at the gate is inside, the one behind is not

    ranch.walk(COWS[8:9])
    assert ranch.turn()["dest"] is None
    move = ranch.turn()
    dest = move["dest"]
    assert move["stage"] == "closing" and dest != opened
    assert ranch.sent() == {**{c: dest for c in COWS[:9]}, COWS[9]: opened}
    assert ranch.herd_version() == opened
    assert ranch.c.get("/api/state", headers=ranch.h).json()["move"]["dest"] == dest
    move = ranch.turn()
    assert (move["across"], move["closed"], move["waiting"], move["total"]) == (9, 9, 1, 10)

    ranch.walk(COWS[:2], IN_OLD)                      # wandering back does not give her the old paddock again
    move = ranch.turn()
    assert (move["closed"], move["waiting"]) == (9, 1)
    ranch.walk(COWS[:2])

    ranch.walk(COWS[9:])
    ranch.turn()
    move = ranch.turn()                               # the last one is given the fence
    assert ranch.sent() == {c: dest for c in COWS} and move["state"] == "running"
    move = ranch.turn()                               # and says she is running it
    assert (move["state"], move["reason"]) == ("complete", None)
    assert ranch.herd_version() == dest and ranch.sent() == {c: dest for c in COWS}  # nothing new to send
    state = ranch.c.get("/api/state", headers=ranch.h).json()
    assert state["fence"]["current"]["version"] == dest and state["fence"]["own"] == []
    assert state["fence"]["delivery"]["running"] == 10
    history = ranch.c.get("/api/history?hours=24", headers=ranch.h).json()
    assert [(m["name"], m["state"]) for m in history["moves"]] == [("East", "complete")]
    assert history["fences"][-1]["version"] == dest


def test_a_silent_collar_does_not_hold_up_closing_but_the_move_waits_for_it(ranch):
    ranch.open()
    ranch.silent = {COWS[9]}
    ranch.walk(COWS[:9])
    for _ in range(4):                                # until her position is too old to count
        move = ranch.turn()
    assert move["dest"] and move["unknown"] == 1 and move["state"] == "running"
    for _ in range(3):
        move = ranch.turn()
    assert move["state"] == "running" and move["closed"] == 9
    assert ranch.sent()[COWS[9]] == move["open"]
    move = ranch.post("move/close")
    assert move["state"] == "complete" and "1 not seen inside" in move["reason"]
    assert ranch.sent()[COWS[9]] == move["dest"] == ranch.herd_version()


def test_it_does_not_close_while_most_of_the_herd_is_unheard(ranch):
    ranch.open()
    ranch.silent = set(COWS[4:])
    ranch.walk(COWS)
    for _ in range(5):
        move = ranch.turn()
    assert move["dest"] is None and move["across"] == 4 and "hear from the herd" in move["reason"]
    ranch.silent = set()
    ranch.turn()
    assert ranch.turn()["dest"]                       # two reports each inside


def test_the_share_that_starts_closing_is_a_setting(ranch):
    ranch.start(close_at=0.5)
    ranch.turn(1300)
    ranch.walk(COWS[:4])
    assert ranch.turn()["dest"] is None
    ranch.walk(COWS[:5])
    ranch.turn()
    assert ranch.turn()["dest"]


def test_after_a_day_an_alert_names_those_still_to_go(ranch):
    move = ranch.open()
    ranch.walk(COWS[:8])
    ranch.turn()
    late = move["begin"] + moves.LATE_S
    ranch.turn(late - ranch.t - 60)
    assert ("move_waiting", None) not in open_alerts(ranch.c, ranch.h)
    move = ranch.turn(600)
    assert move["state"] == "running" and move["dest"] is None  # it never closes on them by itself
    [alert] = [a for a in ranch.c.get("/api/alerts", headers=ranch.h).json() if a["type"] == "move_waiting"]
    assert alert["message"] == "Move to East: 2 not across after 24 h (#1008, #1009)"
    ranch.walk(COWS)
    ranch.turn()
    ranch.turn()
    ranch.turn()
    assert ranch.advance()["state"] == "complete"
    assert ("move_waiting", None) not in open_alerts(ranch.c, ranch.h)


def test_cancel_before_the_switch_sends_the_old_fence_again(ranch):
    move = ranch.start(delay_s=HOUR)
    ranch.turn()
    got = ranch.post("move/cancel")
    assert got["state"] == "cancelled" and "old fence was requested again" in got["reason"]
    herd = ranch.herd_version()
    assert herd not in (1, move["open"]) and set(ranch.sent().values()) == {herd}
    current = ranch.c.get("/api/state", headers=ranch.h).json()["fence"]
    assert current["next"] is None and current["current"]["rings"][0] == OLD


def test_cancel_once_open_leaves_everyone_the_opened_fence(ranch):
    move = ranch.open()
    ranch.walk(COWS[:9])
    move = ranch.turn()
    opened, dest = move["open"], move["dest"]
    shape = ranch.c.get(f"/api/fences/{opened}", headers=ranch.h).json()["rings"]
    got = ranch.post("move/cancel")
    assert got["state"] == "cancelled" and "opened fence" in got["reason"]
    herd = ranch.herd_version()
    assert herd not in (opened, dest)  # a new number: nothing a collar has stored can outlast it
    assert ranch.c.get(f"/api/fences/{herd}", headers=ranch.h).json()["rings"] == shape
    assert ranch.sent() == {c: herd for c in COWS}
    with ranch.db() as conn:
        assert not conn.execute("SELECT 1 FROM collar_fence").fetchone()
        assert fences.delivery_counts(conn, herd) == {"target": 10, "running": 0, "stored": 0, "waiting": 10}
    ranch.walk(COWS)
    ranch.turn()
    assert ranch.advance()["state"] == "cancelled" and ranch.herd_version() == herd
    ranch.post("move/cancel", expect=409)


def test_close_now_before_anyone_has_moved(ranch):
    ranch.open()
    move = ranch.post("move/close")
    assert move["state"] == "complete" and "10 not seen inside" in move["reason"]
    assert ranch.herd_version() == move["dest"] and set(ranch.sent().values()) == {move["dest"]}


def test_sending_a_different_fence_ends_the_move(ranch):
    ranch.open()
    ranch.walk(COWS[:9])
    ranch.turn()
    assert ranch.turn()["dest"]
    sent = ranch.post("fences", {"inclusion": box(0, .006), "accept_warnings": True})
    move = ranch.c.get("/api/move", headers=ranch.h).json()
    assert move["state"] == "stopped" and "different fence" in move["reason"]
    assert ranch.sent() == {c: sent["version"] for c in COWS}


def test_one_move_at_a_time_and_only_from_a_running_fence(ranch):
    ranch.start()
    ranch.post(body={"inclusion": NEW, "accept_warnings": True}, expect=409)
    ranch.post("move/cancel")
    with ranch.db() as conn:
        fences.create(conn, OLD, [], 15, None, HOUR, "", True)
    ranch.post(body={"inclusion": NEW, "accept_warnings": True}, expect=409)


def test_the_preview_says_what_would_happen_and_stores_nothing(ranch):
    ask = lambda body: ranch.post("move/preview", body, expect=200)
    ranch.walk(COWS[:3])
    ranch.report()
    got = ask({"inclusion": NEW})
    assert got["ok"] and got["preview"] == {"inside": 3, "elsewhere": 7, "unknown": 0}
    assert got["open_size"]["area_m2"] == pytest.approx(2 * got["size"]["area_m2"], rel=0.01)
    assert "draw a lane" in ask({"inclusion": APART})["errors"][0]
    assert "width" in ask({"inclusion": APART, "lane": box(.0025, .0045, .0014, .0016)})["errors"][0]
    assert ask({"inclusion": APART, "lane": box(.0025, .0045, .001, .002)})["ok"]
    assert "too narrow to tell" in ask({"inclusion": box(.003, .00339)})["errors"][0]
    assert ask({"inclusion": box(.003, .0031)})["errors"][0].startswith("new paddock: ")
    ranch.post("marks", {"kind": "water", "lat": LAT + .0015, "lon": LON + .001}, expect=201)
    warned = ask({"inclusion": NEW})["warnings"]
    assert any(w.startswith("no water in the new paddock") for w in warned)
    ranch.post(body={"inclusion": NEW}, expect=409)  # a warning to confirm
    with ranch.db() as conn:
        assert conn.execute("SELECT count(*) AS n FROM fence").fetchone()["n"] == 1
    assert ranch.c.get("/api/move", headers=ranch.h).json() is None


def test_a_live_ranch_runs_a_move_from_the_engines_own_jobs(ranch):
    ranch.open()
    ranch.walk(COWS)
    ranch.report()
    ranch.report()
    ranch.c.app.state.run_jobs(ranch.c.app.state.db)
    assert ranch.c.get("/api/move", headers=ranch.h).json()["dest"]


def test_only_the_owner_moves_the_live_ranch(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123",
                        public=True, sandbox=True, tick_s=3600)
    with TestClient(create_app(settings)) as c:
        assert c.get("/api/move").status_code == 200 and c.get("/api/move").json() is None
        for path in ("move", "move/close", "move/cancel"):
            assert c.post(f"/api/{path}", json={"inclusion": NEW}).status_code in (401, 403), path
        h = login(c)
        assert c.post("/api/move/cancel", headers=h).status_code == 409
        assert c.get("/api/move", headers={"X-Ranch": "mine"}).status_code == 404
        assert c.post("/api/sandbox", json={}).status_code == 201
        waiting = c.post("/api/move", json={"inclusion": NEW}, headers={"X-Ranch": "mine"})
        assert waiting.status_code == 409 and "simulator" in waiting.json()["detail"]


def test_it_does_not_close_within_a_report_interval_of_the_switch(ranch):
    # Audit 2026-11-30 M1: closing went by whichever half of the herd had reported since the switch.
    ranch.start()
    ranch.walk(COWS)                                  # all already in the new paddock
    ranch.turn(1230)                                  # just after the switch
    move = ranch.turn(60)                             # two reports inside, but within one report interval of it
    assert move["dest"] is None and "report on the opened fence" in move["reason"]
    assert ranch.turn(600)["dest"]


def test_a_cow_given_the_new_fence_who_goes_silent_is_named_and_holds_the_move(ranch):
    # Audit 2026-11-30 M2: the move waited for her for ever and no alert said why.
    ranch.open()
    ranch.walk(COWS)
    ranch.turn()
    ranch.report()
    move = ranch.advance()
    assert move["closed"] == 10
    ranch.silent = {COWS[0]}                          # goes quiet before her collar takes the new fence
    ranch.obey()
    for _ in range(4):
        move = ranch.turn()
    assert move["state"] == "running"
    [alert] = [a for a in ranch.c.get("/api/alerts", headers=ranch.h).json() if a["type"] == "move_waiting"]
    assert alert["message"] == "Move to East: 1 given the new paddock but not heard lately (#1000)"
    ranch.silent = set()
    ranch.turn()
    assert ranch.turn()["state"] == "complete"
    assert ("move_waiting", None) not in open_alerts(ranch.c, ranch.h)


@pytest.mark.parametrize("finish", ["cancel", "close"])
@pytest.mark.parametrize("legacy", [False, True])
def test_finishing_fast_move_preserves_new_owner_settings(ranch, finish, legacy):
    # Faster reports are sandbox-only at the API; exercise their shared engine path directly.
    with ranch.db() as conn:
        moves.start(conn, moves.MoveIn(inclusion=NEW, name="East", accept_warnings=True, report_min=1))
    if legacy:
        with ranch.db() as conn:
            from engine.db import get_meta, set_meta
            plan = get_meta(conn, moves.KEY)
            plan.pop("fast_config_seq")
            set_meta(conn, moves.KEY, plan)
    settings = {"audio_scale_s": 10, "level": 1, "training": True,
                "report_interval_min": 5, "fix_interval_min": 1}
    sent = ranch.post("config", settings)["version"]
    ranch.post(f"move/{finish}")
    actual = ranch.c.get("/api/config", headers=ranch.h).json()
    assert actual["version"] == sent
    assert actual["settings"] == settings


def test_finishing_fast_move_still_restores_unchanged_settings(ranch):
    before = ranch.c.get("/api/config", headers=ranch.h).json()["settings"]
    # Faster reports are sandbox-only at the API; exercise their shared engine path directly.
    with ranch.db() as conn:
        moves.start(conn, moves.MoveIn(inclusion=NEW, name="East", accept_warnings=True, report_min=1))
    ranch.post("move/cancel")
    assert ranch.c.get("/api/config", headers=ranch.h).json()["settings"] == before


@pytest.mark.parametrize("total, outside", [(30, 14), (50, 4), (1, 1)])
def test_guided_destination_needs_current_herd_evidence(monkeypatch, total, outside):
    now = T0 + HOUR
    plan = dict(dest=11, begin=T0, destination=[NEW], close_at=.9, zone_width_m=15,
                mode="guide", final_sent_at=now - 60, steps=3)
    conn = Mock()
    rows = [dict(id=i, name=f"Cow{i}", lat=LAT + IN_NEW[1], lon=LON + (IN_OLD if i < outside else IN_NEW)[0],
                 last_fix=now, last_rx=now, last_status=now, own=None, since=None, fence_running=11)
            for i in range(total)]
    conn.execute.side_effect = lambda sql, *args: Mock(**{"fetchall.return_value": [] if "FROM report" in sql else rows})
    monkeypatch.setattr(moves, "_interval", lambda _: 600)
    end = Mock()
    monkeypatch.setattr(moves, "_end", end)
    assert not moves._guide(conn, plan, now)
    assert f"{outside} outside (Cow0" in plan["reason"]
    for row in rows:
        row["lon"] = LON + AT_THE_GATE[0]  # inside, even without two reports deep inside
    for stamp in (None, T0, now - 60, now - 1, now + 1):
        rows[0]["last_fix"] = stamp
        assert not moves._guide(conn, plan, now)
        assert "without a current position" in plan["reason"]
    rows[0].update(last_fix=now, fence_running=10)
    assert not moves._guide(conn, plan, now)
    assert "waiting for 1 collar" in plan["reason"]
    end.assert_not_called()
    rows[0]["fence_running"] = 11
    assert moves._guide(conn, plan, now)
    end.assert_called_once()
    rows.clear()
    assert not moves._guide(conn, plan, now)


def test_an_inside_fix_before_the_switch_counts_once_the_new_fence_runs(monkeypatch):
    """Codex #181 F3: a collar reports inside after the final fence was sent, then switches to it with no new position.
    That position was taken after the send, inside the new paddock, so it counts: the move completes. A fix from before
    the send never counts, and neither does one whose report lost GPS (last_status newer than last_fix)."""
    now = T0 + HOUR
    sent = now - 600
    plan = dict(dest=11, begin=T0, destination=[NEW], close_at=.9, zone_width_m=15,
                mode="guide", final_sent_at=sent, steps=3)
    row = dict(id=1, name="Cow1", lat=LAT + IN_NEW[1], lon=LON + AT_THE_GATE[0], last_fix=sent + 30, last_rx=now,
               last_status=sent + 30, own=None, since=None, fence_running=10)
    conn = Mock()
    conn.execute.side_effect = lambda sql, *args: Mock(**{"fetchall.return_value": [] if "FROM report" in sql else [row]})
    monkeypatch.setattr(moves, "_interval", lambda _: 600)
    end = Mock()
    monkeypatch.setattr(moves, "_end", end)
    assert not moves._guide(conn, plan, now)  # still on the old fence
    assert "waiting for 1 collar" in plan["reason"]
    row["fence_running"] = 11  # the switch event: no new position with it
    for fix, status in ((sent - 30, sent - 30), (sent + 30, sent + 200)):
        row.update(last_fix=fix, last_status=status)
        assert not moves._guide(conn, plan, now)
        assert "without a current position" in plan["reason"]
    row.update(last_fix=sent + 30, last_status=sent + 30)
    assert moves._guide(conn, plan, now)
    end.assert_called_once()


def test_guide_reports_shared_ground_only_after_confirmation(monkeypatch):
    now = T0 + HOUR
    plan = dict(dest=11, previous=8, begin=T0, destination=[NEW], close_at=.9, zone_width_m=15,
                mode="guide", final_sent_at=now - 60, steps=2)
    rows = [dict(id=i, name=f"Cow{i}", lat=LAT + .0015, lon=LON + x, last_fix=now, last_rx=now,
                 last_status=now, own=None, since=None, fence_running=11)
            for i, x in enumerate((.0035, .0045, .0055))]
    # First two points are within the old boundary. Its keep-out excludes the second.
    source = [box(0, .005), box(.0042, .0048, .001, .002)]
    conn = Mock()

    def query(sql, args=None):
        if "SELECT rings FROM fence" in sql:
            assert args == (8,)
            return Mock(**{"fetchone.return_value": {"rings": source}})
        return Mock(**{"fetchall.return_value": [] if "FROM report" in sql else rows})

    conn.execute.side_effect = query
    monkeypatch.setattr(moves, "_interval", lambda _: 600)
    end = Mock()
    monkeypatch.setattr(moves, "_end", end)
    rows[0]["last_fix"] = now - 150
    assert not moves._guide(conn, plan, now)
    end.assert_not_called()
    rows[0]["last_fix"] = now
    assert moves._guide(conn, plan, now)
    assert "1 of 3 reported positions" in end.call_args.args[-1]
    assert not moves._arrival_note(conn, plan, rows, rows[1:])
    source[:] = [OLD]
    assert not moves._arrival_note(conn, plan, rows, rows)
