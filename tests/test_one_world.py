"""Ranch engine E1 (#102): the collar runner holds the one world (opsim.simulation.Simulation) instead of its own
land, cows and clock, and a viewer can open the world a collar run saved."""
from __future__ import annotations

import numpy as np
import pytest

from opsim import state
from opsim.simulation import Simulation


@pytest.fixture
def runner(tmp_path):
    from opsim.native import find_lib

    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("host-built firmware library is unavailable")
    from opsim.run import Runner, parse_args

    r = Runner(parse_args(["--cows", "4", "--cattle", "pairs", "--plan", "static", "--track-s", "0",
                           "--out", str(tmp_path / "run")]))
    yield r
    r.sim.close()


def test_the_runner_runs_on_the_one_world_and_one_clock(runner):
    w = runner.world
    assert isinstance(w, Simulation)
    assert runner.herd is w.herd and runner.pasture is w.pasture and runner.weather is w.weather
    for k in range(120):
        runner.step(k)
    assert w.elapsed_s == 120
    # The collars' clock steps second for second with the world's.
    assert runner.now() == w.now == runner.t0 + runner.sim.now_ms() // 1000


def test_a_viewer_opens_the_same_world_a_collar_run_saved(runner, tmp_path):
    for k in range(300):
        runner.step(k)
    state.save(runner)
    seen = Simulation.from_ranch(runner.out / "state.npz")
    h, v = runner.herd, seen.herd
    assert seen.now == runner.now() and v.n == h.n and v.calves.m == h.calves.m
    assert np.array_equal(v.x, h.x) and np.array_equal(v.y, h.y)
    assert np.array_equal(seen.pasture.grass, runner.pasture.grass)
    assert seen.scenario.cattle == "pairs"
    seen.step(60)  # and it carries on, cows only
    assert seen.elapsed_s == 360


def test_viewer_command_starts_from_a_ranch(runner, tmp_path):
    from opsim import cows

    for k in range(60):
        runner.step(k)
    state.save(runner)
    cows.main(["--from-ranch", str(runner.out), "--out", str(tmp_path / "view"), "--seconds", "30", "--track-s", "0"])
    assert (tmp_path / "view" / "world.npz").exists()


def test_a_collar_that_falls_off_lies_still_and_cues_no_one(runner):
    for k in range(60):
        runner.step(k)
    msg = runner.drill("collar_off", 1)
    assert "came off" in msg and not runner.fitted[1] and runner.fitted[0]
    where = runner.dropped[1].copy()
    for k in range(60, 1260):
        runner.step(k)
    # The collar stays where it fell (GPS error aside); the cow does not stay with it.
    assert runner.sim.inp["moving"][1] == 0
    assert abs(runner.sim.inp["x_m"][1] - (where[0] - runner.pasture.base[0])) < 0.01  # float32 in the collar
    assert "back on" in runner.drill("refit")
    assert runner.fitted.all()


def test_a_dropped_collar_is_still_in_the_grass_after_a_restart(runner):
    from opsim.run import Runner

    runner.drill("collar_off", 2)
    for k in range(120):
        runner.step(k)
    state.save(runner)
    a = runner.a
    a.resume = True
    again = Runner(a)
    try:
        assert not again.fitted[2] and np.allclose(again.dropped[2], runner.dropped[2])
    finally:
        again.sim.close()
