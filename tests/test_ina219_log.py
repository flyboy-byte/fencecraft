"""Exercise the INA219 logger with scripted register reads and independent clocks."""
import contextlib
import csv
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tools import ina219_log


class FakeBus:
    def __init__(self, shunt_counts):
        self.shunt_counts = iter(shunt_counts)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def write_word_data(self, address, register, value):
        pass

    def read_word_data(self, address, register):
        value = next(self.shunt_counts) if register == ina219_log.REG_SHUNT else 1000 << 3
        # SMBus returns the sensor's high byte in the low position.
        return int.from_bytes((value & 0xFFFF).to_bytes(2, "big"), "little")


class Ina219LogTest(unittest.TestCase):
    def test_charge_uses_monotonic_time_and_excludes_gaps_and_shunt_limit(self):
        bus = FakeBus([3600, 3600, 3600, 8000, -1800])
        timestamp = Mock(
            time=Mock(side_effect=[1000.0, 1000.1, 900.0, 900.1, 900.2]),
            monotonic=Mock(side_effect=[10.0, 10.15, 10.25, 11.25, 11.35, 11.45, 11.46]),
            sleep=Mock(side_effect=[None] * 5 + [KeyboardInterrupt]),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "run.csv"
            with (
                patch.dict(sys.modules, {"smbus2": SimpleNamespace(SMBus=lambda _: bus)}),
                patch.object(ina219_log, "time", timestamp),
                patch.object(sys, "argv", ["ina219_log.py", str(path)]),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                ina219_log.main()
            with path.open(newline="") as log:
                rows = list(csv.DictReader(log))

        self.assertEqual([r["quality"] for r in rows], ["first", "ok", "poll_gap", "shunt_limit", "ok"])
        self.assertEqual([r["mah_total"] for r in rows], ["0.0000", "0.0100", "0.0100", "0.0100", "0.0050"])
        self.assertEqual(rows[-1]["covered_s"], "0.200000")
        self.assertEqual(rows[-1]["elapsed_s"], "1.450000")
        self.assertEqual(rows[-1]["bus_v"], "4.000")
        self.assertEqual(rows[-1]["ma"], "-180.00")
        self.assertEqual(rows[2]["unix_s"], "900.000")


if __name__ == "__main__":
    unittest.main()
