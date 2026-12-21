"""PLAN D4: a collar's battery is the same after a sandbox sleeps and wakes, twice."""
import numpy as np
import pytest

from opsim import state
from opsim.run import Runner, parse_args


def test_batteries_carry_over_two_wakes(tmp_path):
    args = parse_args(["--out", str(tmp_path), "--cows", "2", "--track-s", "0", "--resume"])
    runner = Runner(args)
    for k in range(120):
        runner.step(k)
    for _ in range(2):
        state.save(runner)
        kept = np.array([runner.sim.battery_export(i) for i in range(2)])
        assert kept[0][1] > 0  # some charge has been used, so a fresh collar would differ
        runner = Runner(parse_args(["--out", str(tmp_path), "--cows", "2", "--track-s", "0", "--resume"]))
        assert np.array([runner.sim.battery_export(i) for i in range(2)]) == pytest.approx(kept)
        for k in range(120):
            runner.step(k)
        # The daily log counts this run's use, not the collar's whole life again (2026-12-21: a restart logged 3,595 mAh a day).
        assert runner.day_line(1, 120)["mah_used_per_cow_day"] < 25 * 24 * 1.1  # at most the GPS on throughout
