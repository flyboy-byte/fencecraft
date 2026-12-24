"""Herd moves through the real collar firmware and the simulated radio, in a sandbox. The cows are picked up and put
where the test wants them, so this is quick and certain; whether simulated cows walk there is
tools/herd_move_trial.py."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from engine.api import create_app
from engine.config import Settings
from engine.resources import Capacity, ResourceBudget
from engine.sandbox_runner import Supervisor
from opsim.native import find_lib

RANCHES = Path(__file__).resolve().parents[1] / "sim" / "ranches"
MINE = {"X-Ranch": "mine"}
COWS, OUTSIDE_NEW = 6, 4


class Ranch:
    """Two paddocks side by side, a trough in each, the herd in the west one."""

    def __init__(self, client, session):
        self.client, self.session = client, session
        self.runner, self.sim = session.runner, session.runner.sim
        self.outside_new = np.zeros(COWS, dtype=bool)
        self.east: list[bool] = [False] * COWS  # where each cow is held

    def ask(self, method, path, **kw):
        r = self.client.request(method, f"/api/{path}", headers=MINE, **kw)
        assert r.status_code < 300, (path, r.text)
        return r.json()

    def move(self):
        return self.ask("GET", "move")

    def paddock(self, west, east):
        corners = [(west, 5), (east, 5), (east, 395), (west, 395)]
        return [list(self.runner.pasture.to_lonlat(x, y)) for x, y in corners]

    def running(self) -> list[int]:
        return [int(v) for v in self.sim.out["fence_version"]]  # what each collar's firmware holds

    def hold(self):
        """Keep each cow well inside the paddock the test put her in (the herd model would wander off)."""
        herd = self.runner.herd
        east = np.array(self.east)
        herd.x[:] = np.where(east, np.clip(herd.x, 260, 340), np.clip(herd.x, 60, 140))
        herd.y[:] = np.clip(herd.y, 100, 300)

    def step_until(self, check, limit=4 * 3600):
        for _ in range(limit // 10):
            for _ in range(10):
                self.runner.step(self.session.steps)
                self.session.steps += 1
                self.outside_new[:] |= self.sim.out["state"] == OUTSIDE_NEW
            self.hold()
            self.session.sync(60, False)
            if check():
                return
        pytest.fail(f"collars run {self.running()}, move {self.move()}")

    def start(self):
        """Send the west paddock and wait until every collar runs it."""
        self.session.sync(60, False)
        west = self.ask("POST", "fences", json={"inclusion": self.paddock(5, 200), "accept_warnings": True})["version"]
        self.step_until(lambda: self.running() == [west] * COWS)
        return west

    def ask_to_move(self, **body):
        return self.ask("POST", "move", json={"inclusion": self.paddock(200, 395), "name": "East",
                                              "accept_warnings": True, **body})


@contextmanager
def sandbox_ranch(fresh_db, tmp_path, fence: dict):
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/sandbox", json={"preset": "nm-dry-cows"}).status_code == 201
        assert client.post("/api/sandbox/reset", json={"overrides": {
            "run": {"cows": COWS, "start": "2026-06-10T07:00:00-07:00"},
            "pasture": {"width": 400.0, "height": 400.0, "water": [40.0, 200.0], "more_water": [[360.0, 200.0]]},
            "fence": fence}}).status_code == 200
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(client.app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            boss.tick()
            yield Ranch(client, next(iter(boss.sessions.values())))
        finally:
            boss.close()


def test_dropped_collar_reaches_ranch_once_while_other_cows_rest(fresh_db, tmp_path):
    with sandbox_ranch(fresh_db, tmp_path, {"plan": "static"}) as ranch:
        runner, session = ranch.runner, ranch.session
        session.sync(60, False)
        runner.drill("collar_off", 0)
        dropped = runner.now()
        resting = 0
        delivered = None
        for minute in range(1, 71):
            for _ in range(60):
                runner.step(session.steps)
                session.steps += 1
                resting += int(runner.herd.lying()[1:].sum())
            session.sync(60, False)
            alerts = [a for a in ranch.ask("GET", "alerts") if a["type"] == "collar_off"]
            if minute < 30:
                assert not alerts
            if alerts and delivered is None:
                delivered = runner.now() - dropped
        assert resting > 0
        assert delivered is not None and 1800 <= delivered <= 2400, delivered
        assert [a["collar_id"] for a in alerts] == [runner.ids[0]]
        assert "no collar motion" in alerts[0]["message"] and not alerts[0]["cleared"]
        events = [e for e in ranch.ask("GET", "events?limit=200") if e["name"] == "COLLAR_OFF"]
        assert [(e["collar_id"], e["value"]) for e in events] == [(runner.ids[0], 30)]
        print(f"Drop to alert {delivered}s, fitted cows lying for {resting} cow-seconds")


def test_the_collars_follow_a_herd_move(fresh_db, tmp_path):
    # With the sim's own daily rotation switched on and fast, to show that it waits while a visitor's move runs.
    with sandbox_ranch(fresh_db, tmp_path, {"plan": "strip", "move_days": 0.05, "edits_per_week": 0.0}) as ranch:
        ranch.start()
        opened = ranch.ask_to_move(close_at=0.8)["open"]
        ranch.step_until(lambda: ranch.running() == [opened] * COWS)
        ranch.outside_new[:] = False

        ranch.east = [True] * (COWS - 2) + [False] * 2      # 4 of 6 is not 8 in 10
        ranch.step_until(lambda: ranch.move()["across"] == COWS - 2)
        assert ranch.move()["dest"] is None and ranch.running() == [opened] * COWS

        ranch.east[COWS - 2] = True                         # 5 of 6 is
        ranch.step_until(lambda: ranch.move()["dest"] is not None)
        dest = ranch.move()["dest"]
        ranch.step_until(lambda: ranch.running().count(dest) == COWS - 1)
        assert ranch.running()[COWS - 1] == opened and ranch.move()["state"] == "running"

        ranch.east[COWS - 1] = True
        ranch.step_until(lambda: ranch.move()["state"] == "complete")
        assert ranch.running() == [dest] * COWS
        state = ranch.ask("GET", "state")
        assert state["fence"]["current"]["version"] == dest and state["fence"]["own"] == []
        # The sim's rotation was due many times during the move and sent nothing.
        assert max(f["version"] for f in ranch.ask("GET", "fences")) == dest
        assert not ranch.outside_new.any(), "a close left a cow outside her fence"
        assert not ranch.runner.metrics.violations


def test_a_cancelled_move_replaces_what_the_collars_have_stored(fresh_db, tmp_path):
    with sandbox_ranch(fresh_db, tmp_path, {"plan": "static"}) as ranch:
        west = ranch.start()
        later = ranch.ask_to_move(delay_s=3600)
        ranch.step_until(lambda: ranch.ask("GET", "state")["fence"]["delivery"]["stored"] == COWS)
        assert ranch.running() == [west] * COWS             # stored, due in an hour

        ranch.ask("POST", "move/cancel", json={})
        copy = ranch.ask("GET", "fences")[0]["version"]
        assert copy not in (west, later["open"])
        ranch.step_until(lambda: ranch.runner.now() > later["begin"] + 900)
        assert ranch.running() == [copy] * COWS             # the stored one never switched on
        assert not ranch.runner.metrics.violations


def test_planner_transfer_tracks_shared_ground_without_placing_cows(fresh_db, tmp_path):
    from tools.planner_move_trial import trial

    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    result = trial(fresh_db, tmp_path, seed=1, cows=6, before_s=1800, after_s=3600)
    assert result["source_active"] == result["cows"]
    assert result["start"]["target_only"] == result["start"]["neither"] == 0
    assert result["mode_at_end"] == "guide"
    checks = result["checkpoints"]
    assert "all_open" in checks and "final_sent" in checks
    assert checks["all_final"]["elapsed_s"] >= checks["final_sent"]["elapsed_s"]
    assert checks["engine_complete"]["final_active"] == result["cows"]
    assert checks["engine_complete"]["elapsed_s"] >= checks["all_final"]["elapsed_s"]
    for sample in (result["start"], *checks.values(), result["end"]):
        assert sum(sample[k] for k in ("source_only", "shared", "target_only", "neither")) == result["cows"]
        assert sample["target_only"] <= result["observed_on_target_only"] <= result["cows"]


def test_planner_loop_carries_versions_and_times_the_return():
    from tools.planner_move_trial import _loop

    requests = []

    def leg(i, j, version):
        requests.append((i, j, version))
        return dict(outcome="complete", final_active=6, dest_version=version + 3,
                    mode_at_end="open" if i == 1 else "guide",
                    checkpoints={"engine_complete": {"elapsed_s": [120, 60, 180][i]}})

    result = _loop(3, 7, 6, leg)
    assert requests == [(0, 1, 7), (1, 2, 10), (2, 0, 13)]
    assert result["outcome"] == "complete" and result["stopped_step"] is None
    assert result["slowest_completed_step"] == 3
    assert result["fallback_steps"] == [2]


@pytest.mark.parametrize("failure", [
    dict(outcome="source not ready"),
    dict(outcome="refused", reason=["the lane doesn't reach both paddocks"]),
    dict(outcome="running", mode_at_end="open", final_active=0),
    dict(outcome="complete", final_active=5, checkpoints={"engine_complete": {"elapsed_s": 60}}),
])
def test_planner_loop_stops_at_unfinished_transfer(failure):
    from tools.planner_move_trial import _loop

    result = _loop(3, 7, 6, lambda *_: failure)
    assert result["outcome"] == "incomplete" and result["stopped_step"] == 1
    assert len(result["legs"]) == 1
    assert result["fallback_steps"] == ([1] if failure.get("mode_at_end") == "open" else [])


def test_destination_grazing_counts_only_uninterrupted_exclusive_samples():
    from types import SimpleNamespace

    from opsim.cattle import GRAZE, WALK
    from tools.planner_move_trial import Grazing

    herd = SimpleNamespace(activity=np.array([GRAZE, GRAZE, WALK, GRAZE, GRAZE]),
                           stop_left=np.zeros(5), away_left=np.zeros(5))
    here = np.array([False, True, False, False, False])
    there = np.array([True, True, True, True, False])
    stats = Grazing(5)
    for minute in range(13):
        herd.stop_left[3] = int(minute == 1)
        herd.away_left[3] = int(minute == 2)
        stats.sample(60 * minute, here, there, herd)
    assert stats.report() == dict(samples=13, shared_cow_samples=13, grazing_cow_samples=24, days=[[65, 13, 13, 24]],
                                  first_s=[0, None, None, 0, None],
                                  tenth_consecutive_s=[540, None, None, 720, None])
