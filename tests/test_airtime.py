"""tools/airtime.py (F24c): the Python airtime formula and frame sizes agree with the firmware."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import airtime  # noqa: E402
from opcodec import FenceSpec  # noqa: E402


def test_known_values_from_the_firmware_tests():
    assert airtime.lora_airtime_ms(airtime.STATUS_LEN, 8, 250_000) == 83


def test_matches_the_firmware_function():
    from opsim import native
    try:
        lib = native.lib()
    except (OSError, FileNotFoundError):
        pytest.skip("firmware library (libopsim) not built")
    for sf in range(7, 11):
        for bw in (125_000, 250_000, 500_000):
            for pl in range(10, 65, 6):
                assert airtime.lora_airtime_ms(pl, sf, bw) == lib.opsim_airtime_ms(pl, sf, bw), (pl, sf, bw)


def test_frame_sizes_match_the_codec():
    square = [(-106.9, 34.05), (-106.897, 34.05), (-106.897, 34.053), (-106.9, 34.053)]
    frames = FenceSpec(1, square).downlink_frames()
    assert airtime.fence_frames(4) == [14 + len(p) + 4 for _, p in frames]


def test_more_reports_cost_more():
    a, b = airtime.workload(100, 1, 0, 20, 8, 250_000), airtime.workload(100, 5, 0, 20, 8, 250_000)
    assert a["load"] > b["load"]
