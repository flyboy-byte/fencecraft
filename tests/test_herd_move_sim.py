"""A herd move through the real collar firmware and the simulated radio, in a sandbox. The cows are picked up and put
in the new paddock, so this is quick and certain; whether simulated cows walk there is tools/herd_move_trial.py."""
from __future__ import annotations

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


def test_the_collars_follow_a_herd_move(fresh_db, tmp_path):
    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("build the firmware simulator first")
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        sandbox=True, public=True, tick_s=3600)
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/sandbox", json={"preset": "nm-dry-cows"}).status_code == 201
        # The sim's own daily rotation, to show that it waits while a visitor's move runs.
        assert client.post("/api/sandbox/reset", json={"overrides": {
            "run": {"cows": COWS, "start": "2026-06-10T07:00:00-07:00"},
            "pasture": {"width": 400.0, "height": 400.0, "water": [40.0, 200.0], "more_water": [[360.0, 200.0]]},
            "fence": {"plan": "strip", "move_days": 0.05, "edits_per_week": 0.0}}}).status_code == 200
        budget = ResourceBudget(tmp_path, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(client.app.state.db, settings, RANCHES, tmp_path, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            runner, sim = session.runner, session.runner.sim
            outside_new = np.zeros(COWS, dtype=bool)

            def running() -> list[int]:
                return [int(v) for v in sim.out["fence_version"]]

            def step_until(check, limit=4 * 3600, each=None):
                for _ in range(limit // 10):
                    for _ in range(10):
                        runner.step(session.steps)
                        session.steps += 1
                        outside_new[:] |= sim.out["state"] == OUTSIDE_NEW
                    if each:
                        each()
                    session.sync(60, False)
                    if check():
                        return
                pytest.fail(f"collars run {running()}, move {move()}")

            def ask(method, path, **kw):
                r = client.request(method, f"/api/{path}", headers=MINE, **kw)
                assert r.status_code < 300, (path, r.text)
                return r.json()

            def move():
                return ask("GET", "move")

            def paddock(west, east):
                corners = [(west, 5), (east, 5), (east, 395), (west, 395)]
                return [list(runner.pasture.to_lonlat(x, y)) for x, y in corners]

            def graze(cows, east: bool):
                """Hold these cows well inside one paddock (the herd model would wander them back)."""
                runner.herd.x[cows] = np.clip(runner.herd.x[cows], *((260, 340) if east else (60, 140)))
                runner.herd.y[cows] = np.clip(runner.herd.y[cows], 100, 300)

            session.sync(60, False)
            west = ask("POST", "fences", json={"inclusion": paddock(5, 200), "accept_warnings": True})["version"]
            step_until(lambda: running() == [west] * COWS, each=lambda: graze(slice(None), False))
            opened = ask("POST", "move", json={"inclusion": paddock(200, 395), "name": "East",
                                               "accept_warnings": True})["open"]
            step_until(lambda: running() == [opened] * COWS, each=lambda: graze(slice(None), False))
            outside_new[:] = False

            first, last = slice(0, COWS - 1), slice(COWS - 1, COWS)

            def most_across():
                graze(first, True)
                graze(last, False)

            # 5 of 6 is not 9 in 10.
            step_until(lambda: move()["across"] == COWS - 1, each=most_across)
            assert move()["dest"] is None and running() == [opened] * COWS

            def all_across():
                graze(slice(None), True)

            # Lower the bar to what is there: a new move, asked for the same way.
            ask("POST", "move/cancel", json={})
            opened = ask("POST", "move", json={"inclusion": paddock(200, 395), "name": "East", "close_at": 0.8,
                                               "accept_warnings": True})["open"]
            step_until(lambda: move()["dest"] is not None, each=most_across)
            dest = move()["dest"]
            step_until(lambda: sorted(running()).count(dest) == COWS - 1, each=most_across)
            assert running()[COWS - 1] == opened and move()["state"] == "running"
            step_until(lambda: move()["state"] == "complete", each=all_across)
            assert running() == [dest] * COWS
            state = ask("GET", "state")
            assert state["fence"]["current"]["version"] == dest and state["fence"]["own"] == []
            # The sim's rotation was due many times during the move and sent nothing.
            assert max(f["version"] for f in ask("GET", "fences")) == dest
            assert not outside_new.any(), "a close left a cow outside her fence"
            assert not runner.metrics.violations
        finally:
            boss.close()
