"""F7 water memory, F27 weather traces, F29 manager, F11/F22 codec (2026-12-03 batch)."""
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
    assert list(herd.water_for(idx)[0]) == [100, 100, 100]
    herd.water_fear[0, herd.water_slot_near([100.0], [200.0])[0]] = 1.0
    assert list(herd.water_for(idx)[0]) == [400, 100, 100]
    # Another trough added in front of it in the list: she still remembers the right one.
    herd.p.more_water = ((590.0, 390.0), (400.0, 200.0))
    assert list(herd.water_for(idx)[0]) == [400, 100, 100]
    # The same troughs in another order: the memory stays with the place.
    herd.p.water, herd.p.more_water = (400.0, 200.0), ((100.0, 200.0),)
    assert herd.water_fear_of(idx)[0].tolist() == [0.0, 1.0]
    # The feared trough taken away: its memory goes with it, and a new one there later starts fresh.
    herd.p.more_water = ()
    herd.water_fear_of(idx)
    herd.p.more_water = ((100.0, 200.0),)
    assert herd.water_fear_of(idx)[0].tolist() == [0.0, 0.0]


def test_a_warning_on_the_way_to_water_is_remembered_for_that_trough():
    from opsim.cattle import herd as H, learning
    herd = Herd(2, Pasture(600, 400, water=(100.0, 200.0), more_water=((400.0, 200.0),)), np.random.default_rng(1),
                (0, 0, 600, 400))
    herd.x[:], herd.y[:] = 150.0, 200.0
    herd.activity[:], herd.goal[:] = H.WALK, H.TO_WATER
    herd.tx[:], herd.ty[:] = 100.0, 200.0
    learning.hear(herd, np.array([True, False]), 10.0)
    fear = herd.water_fear_of(np.arange(2))
    assert fear[0, 0] > 0 and fear[0, 1] == 0 and not fear[1].any()


def test_past_where_she_was_warned_the_trough_no_longer_frightens_her():
    """The live-layout trial (2026-12-04): warned walking to a trough behind a fence, then the fence opened and the herd
    crossed; the fear she learned on the far side sent her back to the old trough. The fear holds while the place she
    was warned lies on her way to the trough; past it, or coming at the trough from another side, it doesn't."""
    from opsim.cattle import herd as H, learning
    herd = Herd(1, Pasture(600, 400, water=(100.0, 200.0), more_water=((400.0, 200.0),)), np.random.default_rng(1),
                (0, 0, 600, 400))
    herd.x[:], herd.y[:] = 250.0, 200.0  # 150 m from the trough at 400 when warned on the way to it
    herd.activity[:], herd.goal[:] = H.WALK, H.TO_WATER
    herd.tx[:], herd.ty[:] = 400.0, 200.0
    learning.hear(herd, np.array([True]), 10.0)
    i = np.arange(1)
    assert herd.water_fear_of(i)[0, 1] > 0
    herd.x[:] = 240.0  # back where she came from: still afraid of it
    assert herd.water_fear_of(i)[0, 1] > 0
    herd.x[:] = 300.0  # 100 m from it now, 50 m past where she was warned
    assert herd.water_fear_of(i)[0, 1] == 0
    assert list(herd.water_for(i)[0]) == [400]  # 100 m beats the 200 m to the other trough
    herd.x[:], herd.y[:] = 400.0, 50.0  # due south of it: the warning place is 150 m off her way
    assert herd.water_fear_of(i)[0, 1] == 0
    herd.x[:], herd.y[:] = 200.0, 210.0  # behind the warning place again, a little to the side: it holds
    assert herd.water_fear_of(i)[0, 1] > 0


def test_a_weather_trace_replays():
    a, b = Weather(1, 34.3, -104.9, "trace:hot-clear"), Weather(99, 34.3, -104.9, "trace:hot-clear")
    t = 1_780_000_000.0
    assert a.sample(t).temp_c == b.sample(t).temp_c == a.sample(t + 72 * 3600).temp_c
    assert a.season == "trace:hot-clear"


def test_codec_carries_the_ttl_and_the_ceiling():
    assert Config(3, ttl_q=120).encode()[7] == 120
    assert struct.unpack("<I", usb_restore(10, [(1, 2)], 4106)[0][-4:])[0] == 4106


def test_a_weather_trace_survives_a_checkpoint(tmp_path):
    from opsim.simulation import Scenario, Simulation
    whole = Simulation(Scenario(cows=4, weather="trace:wet-windy"))
    whole.step(301)
    whole.save(tmp_path / "w.npz")
    resumed = Simulation.load(tmp_path / "w.npz")
    whole.step(400)
    resumed.step(400)
    assert whole.observe() == resumed.observe()
    assert whole.weather.sample(whole.now) == resumed.weather.sample(resumed.now)


def test_a_trace_needs_its_header_and_can_be_recorded_weather(tmp_path):
    from opsim.cattle.weather import read_trace
    cols = "temp_c,humidity,cloud,wind_mps,raining\n10,50,0.2,3,0\n20,40,0.1,2,0\n"
    bad = tmp_path / "bad.csv"
    bad.write_text("# source: x\n" + cols)
    import pytest
    with pytest.raises(ValueError, match="place"):
        read_trace(bad)
    good = tmp_path / "good.csv"
    good.write_text("# source: a station\n# place: 34.3,-104.9\n# start: 2026-06-10T00:00:00Z\n# units: as columns\n" + cols)
    meta, rows, digest = read_trace(good)
    assert meta["start_unix"] == 1_781_049_600 and len(rows) == 2 and len(digest) == 16
    w = Weather(1, 34.3, -104.9, "summer")
    w._trace, w.trace_meta = rows, meta  # as the constructor would for trace:good
    assert w.sample(1_781_049_600 + 1800).temp_c == 15.0  # half-way between the first two hours


def test_a_ranch_file_can_name_a_trace_and_a_wrong_name_is_refused():
    import pytest
    from opsim.run import parse_args
    assert parse_args([], ranch_data={"weather": {"season": "trace:hot-clear"}}).weather == "trace:hot-clear"
    with pytest.raises(SystemExit):
        parse_args([], ranch_data={"weather": {"season": "trace:../../etc/passwd"}})
