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
