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


def test_a_drill_survives_a_restart(runner):
    """E3 (was F5): drills are on the fault timeline the checkpoint keeps."""
    from opsim.run import Runner

    runner.drill("gps_off", 1)
    runner.drill("pulse_fault", 2)
    for k in range(120):
        runner.step(k)
    runner.drill("reset", 3)  # applies at the next simulator step, which may follow a worker wake
    state.save(runner)
    a = runner.a
    a.resume = True
    again = Runner(a)
    try:
        assert again.drill_reset.tolist() == [False, False, False, True]
        again.step(0)
        assert not again.drill_reset.any()
        now = again.now()
        assert again.faults.collars("gps_off", now)[1] and again.sim.inp["valid"][1] == 0
        assert again._pulse_broken[2]  # told its board is broken again after the restart
    finally:
        again.sim.close()


def test_a_failing_battery_drains_faster(tmp_path):
    from opsim.native import find_lib
    from opsim.run import Runner, parse_args

    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("host-built firmware library is unavailable")
    r = Runner(parse_args(["--cows", "2", "--plan", "static", "--track-s", "0", "--start", "2026-06-01T03:00:00",
                           "--fault", "failing_battery:0:0:1", "--out", str(tmp_path / "b")]))
    try:
        r.faults.items[0].start -= 10 * 86400  # ten days into failing: a 10 mA leak
        for k in range(3600):  # a night hour: no sun
            r.step(k)
        used = r.sim.out["mah_used"]
        assert used[1] > used[0] + 8  # ~10 mAh more in the hour
    finally:
        r.sim.close()


def test_a_stuck_charger_switch_costs_milliamps_not_the_battery(tmp_path):
    """A pulse fault is a stuck charger switch (inject 3): the cap sits at its regulated voltage and the charger only
    replaces the bleed. Before 2026-12-04 the sim billed the full 1 W every millisecond at v_max: ~360 mA, a flat
    collar 7 h after the fault (ranch_year --faults)."""
    from opsim.native import find_lib
    from opsim.run import Runner, parse_args

    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("host-built firmware library is unavailable")
    r = Runner(parse_args(["--cows", "2", "--plan", "static", "--track-s", "0", "--start", "2026-06-01T03:00:00",
                           "--fault", "pulse_fault:0:0:1", "--out", str(tmp_path / "p")]))
    try:
        for k in range(600):  # ten night minutes: no sun
            r.step(k)
        used = r.sim.out["mah_used"]
        assert r.sim.out["stim_fault"][1]
        # The charger only replaces the bleed (C V^2 / tau over the charger's efficiency). On pulse board v1 (15 uF at
        # 312 V, 2026-12-11) that is ~2.4 mAh in 10 min; 10 uF at 250 V gave ~0.5. Billing the full 1 W was ~60 mAh.
        assert used[1] - used[0] < 4
    finally:
        r.sim.close()


def test_a_scheduled_fault_starts_and_ends_on_time(tmp_path):
    from opsim.native import find_lib
    from opsim.run import Runner, parse_args

    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("host-built firmware library is unavailable")
    r = Runner(parse_args(["--cows", "2", "--plan", "static", "--track-s", "0",
                           "--fault", "gps_off:0.01:0.01:1", "--out", str(tmp_path / "s")]))
    try:
        seen = []
        for k in range(120):
            r.step(k)
            seen.append(int(r.sim.inp["valid"][1] == 0 and r.sim.inp["valid"][0] != 0))
        assert seen[30] == 0 and seen[40] == 1 and seen[60] == 1 and seen[80] == 0  # 36 s to 72 s
    finally:
        r.sim.close()


def test_collar_truth_shows_what_each_collar_is_doing(runner):
    """E4: the sandbox cow sheet's "Inside the collar" card."""
    runner.drill("collar_off", 0)
    runner.drill("gps_off", 1)
    for k in range(200):
        runner.step(k)
    t = runner.collar_truth()
    assert set(t["collars"]) == {"1000", "1001", "1002", "1003"} and t["base_off"] is False
    assert t["collars"]["1000"]["on_cow"] is False and t["collars"]["1001"]["faults"] == ["gps_off"]
    one = t["collars"]["1002"]
    assert 0 <= one["battery"] <= 100 and one["base_m"] > 0 and one["state"] in range(6)
    lon, lat = runner.pasture.to_lonlat(runner.herd.x[2], runner.herd.y[2])
    assert one["at"] == pytest.approx([lon, lat], abs=1e-5) and len(t["base"]) == 2
    x, y = runner.dropped[0]
    assert t["collars"]["1000"]["at"] == pytest.approx(list(runner.pasture.to_lonlat(x, y)), abs=1e-5)


def test_worker_resume_keeps_physical_batteries_and_leak_not_just_flash(runner):
    from opsim.run import Runner

    runner.drill("failing_battery", 1)
    runner.faults.items[0].start -= 30 * 86400
    for k in range(120):
        runner.step(k)
    # Include a nearly empty battery: reboot must not postpone its low-battery state.
    b = runner.sim.battery_export(0)
    b[4] += 0.02 - b[0]
    b[0] = 0.02
    runner.sim.battery_import(0, b)
    runner.step(120)
    before = np.array([runner.sim.battery_export(i) for i in range(runner.herd.n)])
    state.save(runner)
    runner.a.resume = True
    again = Runner(runner.a)
    try:
        after = np.array([again.sim.battery_export(i) for i in range(again.herd.n)])
        np.testing.assert_array_equal(before, after)  # full precision, including energy counters
        truth = again.collar_truth()["collars"]["1001"]
        assert truth["power"]["used_mah"] == round(before[1, 1], 2)
        assert truth["power"]["leak_ma"] == 30
        assert again.collar_truth()["collars"]["1000"]["battery"] == 2
        again.step(0)
        assert again.sim.inp["leak_ma"][1] == 30
        assert again.sim.out["soc"][0] < 0.021
        assert again.sim.out["safe"][0] & 4  # firmware SAFE_LOW_BATT, not merely its boot/GPS safe state
        assert again.sim.battery_export(0)[1] >= before[0, 1]
    finally:
        again.sim.close()


def test_old_checkpoint_without_batteries_still_resumes(runner):
    from opsim.run import Runner

    state.save(runner)
    path = runner.out / state.FILE
    with np.load(path) as saved:
        old = {k: saved[k] for k in saved.files if k != "batteries"}
    np.savez(path, **old)
    runner.a.resume = True
    again = Runner(runner.a)
    try:
        again.step(0)
        assert 0.84 < again.sim.out["soc"][0] < 0.86
    finally:
        again.sim.close()


def test_battery_physics_survives_cpu_reset_and_rejects_invalid_state(runner):
    b = runner.sim.battery_export(0)
    b[4] += 0.03 - b[0]
    b[0] = 0.03
    runner.sim.battery_import(0, b)
    runner.sim.inp["reboot"][0] = 1
    runner.step(0)
    assert runner.sim.out["soc"][0] < 0.031
    with pytest.raises(ValueError, match="invalid battery"):
        runner.sim.battery_import(0, [float("nan"), 0, 0, 0, 0.85])
    with pytest.raises(ValueError, match="five values"):
        runner.sim.battery_import(0, [0.5])


def test_world_edits_survive_a_checkpoint_for_viewer_and_worker(runner):
    """Codex audit E1 (2026-12-02): a checkpoint kept the starting settings, so water, wire and shade added while
    running were gone in the viewer and after a resume."""
    from opsim.run import Runner

    w, p = runner.world, runner.pasture
    x0, y0 = p.water
    w.add_place("water", x0 + 50, y0 + 20)
    w.add_place("shade", x0 + 60, y0 + 30)
    w.add_fence(x0 + 100, y0 - 50, x0 + 100, y0 + 50, 0)
    want = (len(p.waters), len(p.fences), len(p.shade))
    for k in range(30):
        runner.step(k)
    state.save(runner)
    seen = Simulation.from_ranch(runner.out / "state.npz")
    assert (len(seen.pasture.waters), len(seen.pasture.fences), len(seen.pasture.shade)) == want
    a = runner.a
    a.resume = True
    again = Runner(a)
    try:
        q = again.pasture
        assert (len(q.waters), len(q.fences), len(q.shade)) == want
        assert again.herd.shade_fear.shape == runner.herd.shade_fear.shape
    finally:
        again.sim.close()


def test_collar_off_twice_leaves_the_collar_where_it_fell(runner):
    runner.drill("collar_off", 1)
    lay = runner.dropped[1].copy()
    runner.herd.x[1] += 200
    assert "already off" in runner.drill("collar_off", 1)
    assert np.allclose(runner.dropped[1], lay)


def test_a_dead_collar_goes_quiet_and_a_spare_reports_in_its_place(runner):
    """O59: "dead" stops a collar for good; "spare" fits a new collar (new id) on the same cow, and a restart keeps
    both. The engine then sees the spare as a new blank collar for "Put a spare collar on her"."""
    from opsim.run import Runner

    for k in range(120):
        runner.step(k)
    assert "died" in runner.drill("dead", 1)
    sent = int(runner.sim.out["uplinks"][1])
    for k in range(120, 1500):
        runner.step(k)
    assert int(runner.sim.out["uplinks"][1]) == sent and runner.sim.out["buzzer_hz"][1] == 0
    assert "already dead" in runner.drill("dead", 1)
    assert "still working" in runner.drill("spare", 0) and runner.ids[0] == 1000
    said = runner.drill("spare")  # the dead one, when no cow is named
    assert "#1001" in said and "#1004" in said and runner.ids == [1000, 1004, 1002, 1003] and not runner.dead.any()
    for k in range(1500, 1700):
        runner.step(k)
    assert 1004 in runner.backend.last_fc and runner.backend.index == {1000: 0, 1004: 1, 1002: 2, 1003: 3}
    runner.drill("dead", 2)
    state.save(runner)
    a = runner.a
    a.resume = True
    again = Runner(a)
    try:
        assert again.ids == [1000, 1004, 1002, 1003] and again.dead.tolist() == [False, False, True, False]
        assert again.backend.index[1004] == 1
        sent = int(again.sim.out["uplinks"][2])
        for k in range(600):
            again.step(k)
        assert int(again.sim.out["uplinks"][2]) == sent
    finally:
        again.sim.close()
