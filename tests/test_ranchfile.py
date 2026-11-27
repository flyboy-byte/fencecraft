"""Ranch files: every preset loads, the all-knobs file is current, mistakes are caught, layers stack."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from opsim import ranchfile, run
from opsim.world import Pasture

RANCHES = Path(__file__).resolve().parents[1] / "sim" / "ranches"


@pytest.mark.parametrize("path", sorted(RANCHES.glob("*.toml")), ids=lambda p: p.name)
def test_every_preset_loads(path):
    ranchfile.load(path)


def test_all_knobs_file_is_current():
    assert (RANCHES / "ALL-KNOBS.toml").read_text().strip() == ranchfile.template().strip(), \
        "regenerate: python -m opsim.ranchfile template > sim/ranches/ALL-KNOBS.toml"


def test_mistakes_are_caught(tmp_path):
    f = tmp_path / "bad.toml"
    f.write_text('[pasture]\nwidht = 500\n[cows]\nstep_mps = "fast"\n[nope]\nx = 1\n')
    with pytest.raises(ranchfile.RanchFileError) as e:
        ranchfile.load(f)
    text = str(e.value)
    assert "widht is not a knob" in text and "should be a number" in text and "[nope]" in text


def test_files_stack_and_flags_win(tmp_path):
    a, b = tmp_path / "a.toml", tmp_path / "b.toml"
    a.write_text('[run]\ncows = 20\n[pasture]\nwidth = 900.0\n[cows]\nstep_mps = 0.5\n[firmware]\nsf = 9\n')
    b.write_text('[run]\ncows = 30\n[gps]\nsigma_m = 3.0\n[cows]\nstation_s = 7\n')
    args = run.parse_args(["--ranch", str(a), "--ranch", str(b), "--cow", "step_mps=0.45"])
    assert args.cows == 30 and args.pasture_kw == {"width": 900.0} and args.gps_kw == {"sigma_m": 3.0}
    assert args.cow == ["step_mps=0.5", "station_s=7", "step_mps=0.45"]  # applied in order: the flag wins
    assert args.set == ["sf=9"]
    assert run.parse_args(["--ranch", str(a), "--cows", "5"]).cows == 5


def test_several_troughs():
    p = Pasture(1000, 1000, water=(0.0, 0.0), more_water=((1000.0, 1000.0),))
    wx, wy = p.nearest_water(np.array([10.0, 990.0]), np.array([10.0, 990.0]))
    assert list(wx) == [0.0, 1000.0] and list(wy) == [0.0, 1000.0]
