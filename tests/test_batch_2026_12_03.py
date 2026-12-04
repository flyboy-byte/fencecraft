"""F7 water memory, F27 weather traces, F29 manager, F11/F22 codec (2026-12-03 batch)."""
import importlib.util
import struct
from pathlib import Path

import numpy as np

from opcodec import Config, usb_restore
from opsim.cattle.herd import Herd
from opsim.cattle.weather import Weather
from opsim.world import Pasture

ROOT = Path(__file__).resolve().parents[1]


def test_a_cow_warned_off_one_trough_heads_for_another():
    herd = Herd(3, Pasture(600, 400, water=(100.0, 200.0), more_water=((400.0, 200.0),)), np.random.default_rng(1), (0, 0, 600, 400))
    idx = np.arange(3)
    herd.x[:], herd.y[:] = 150.0, 200.0
    assert list(herd.water_for(idx)[2]) == [0, 0, 0]
    herd.water_fear[0, 0] = 1.0
    assert list(herd.water_for(idx)[2]) == [1, 0, 0]


def test_a_weather_trace_replays():
    a, b = Weather(1, 34.3, -104.9, "trace:hot-clear"), Weather(99, 34.3, -104.9, "trace:hot-clear")
    t = 1_780_000_000.0
    assert a.sample(t).temp_c == b.sample(t).temp_c == a.sample(t + 72 * 3600).temp_c
    assert a.season == "trace:hot-clear"


def test_codec_carries_the_ttl_and_the_ceiling():
    assert Config(3, ttl_q=120).encode()[7] == 120
    assert struct.unpack("<I", usb_restore(10, [(1, 2)], 4106)[0][-4:])[0] == 4106


def test_manager_decides_from_observations_only():
    spec = importlib.util.spec_from_file_location("ranch_manager", ROOT / "tools/ranch_manager.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    state = {"ranch_time": 100000, "collars": [{"id": 1, "last_rx": 99990, "truth": "x"}, {"id": 2, "last_rx": 10}],
             "paddocks": [{"id": 1}, {"id": 2}], "rotation": None, "move": None}
    got = m.decide(m.observe(state))
    assert [d["do"] for d in got] == ["inspect_collar", "start_rotation"]
    assert got == m.decide(m.observe(state))
