"""Every starting ranch a visitor can pick begins with the whole herd inside its paddock, with the water."""
from pathlib import Path

import numpy as np
import pytest

from engine.sandbox_runner import fit_start
from engine.sandbox_settings import scenario_data
from opsim.run import Runner, parse_args

RANCHES = Path(__file__).resolve().parents[1] / "sim" / "ranches"


@pytest.mark.parametrize("preset", ["demo", "nm-dry-cows", "cper-yearlings", "big-rangeland"])
def test_the_herd_starts_inside_the_starting_paddock(preset, tmp_path):
    args = parse_args(["--out", str(tmp_path), "--track-s", "0"], ranch_data=scenario_data(RANCHES, preset, {}))
    args.cows = min(args.cows, 50)
    fit_start(args)
    runner = Runner(args)
    x0, y0, x1, y1 = runner.owner.box()
    herd, (wx, wy) = runner.herd, runner.pasture.water
    assert np.all((herd.x > x0) & (herd.x < x1) & (herd.y > y0) & (herd.y < y1))
    assert x0 < wx < x1 and y0 < wy < y1
