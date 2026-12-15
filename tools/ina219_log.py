"""Log a collar board's battery current with an INA219 breakout on a Raspberry Pi (power bench, collar-energy README).

Wiring: INA219 VIN+ to the battery's +, VIN- to the board's battery +; grounds common; SDA/SCL to the Pi's I2C pins.
The INA219 alternates averaged shunt and bus conversions (~68 ms each). The mAh total estimates charge over
accepted polling intervals. Bursts during bus conversions may be missed. The shunt step is 10 uV: 0.1 mA
with a 0.1 ohm shunt, so use a meter for sleep current in the tens of uA.

    python tools/ina219_log.py out.csv                 # until Ctrl-C; a summary line every minute
    python tools/ina219_log.py out.csv --shunt 0.1 --addr 0x40 --bus 1

Needs smbus2 (pip install smbus2) and I2C turned on (raspi-config).
"""
from __future__ import annotations

import argparse
import csv
import math
import time

REG_CONFIG, REG_SHUNT, REG_BUS = 0x00, 0x01, 0x02
# 16 V bus range, +/-80 mV shunt range (0.8 A at 0.1 ohm), 128-sample averaging on both, continuous.
CONFIG = (0 << 13) | (0b01 << 11) | (0b1111 << 7) | (0b1111 << 3) | 0b111
SAMPLE_S = 2 * 0.0681  # one nominal pair of shunt and bus conversions (INA219 datasheet, ADC settings)
MAX_INTERVAL_S = 2 * SAMPLE_S
SHUNT_LIMIT_COUNTS = 8_000  # +/-80 mV at 10 uV per count


def read_reg(bus, addr: int, reg: int) -> int:
    w = bus.read_word_data(addr, reg)
    return ((w & 0xFF) << 8) | (w >> 8)  # the INA219 sends the high byte first


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv")
    ap.add_argument("--shunt", type=float, default=0.1, help="shunt resistor, ohm (most breakouts: 0.1)")
    ap.add_argument("--addr", type=lambda s: int(s, 0), default=0x40)
    ap.add_argument("--bus", type=int, default=1)
    a = ap.parse_args()
    if not math.isfinite(a.shunt) or a.shunt <= 0:
        ap.error("--shunt must be finite and positive")

    from smbus2 import SMBus  # imported here so --help works without it

    with SMBus(a.bus) as bus, open(a.csv, "x", newline="") as f:
        bus.write_word_data(a.addr, REG_CONFIG, ((CONFIG & 0xFF) << 8) | (CONFIG >> 8))
        out = csv.writer(f)
        out.writerow(["unix_s", "ma", "bus_v", "mah_total", "elapsed_s", "interval_s", "quality", "covered_s"])
        started = minute_started = time.monotonic()
        previous = None
        mah = covered = 0.0
        minute_currents = []
        try:
            while True:
                time.sleep(SAMPLE_S)
                raw = read_reg(bus, a.addr, REG_SHUNT)
                now = time.monotonic()
                unix_s = time.time()
                bus_v = (read_reg(bus, a.addr, REG_BUS) >> 3) * 0.004
                counts = raw - 0x10000 if raw & 0x8000 else raw
                ma = counts * 0.01 / a.shunt
                elapsed = now - started
                interval = None if previous is None else now - previous
                previous = now
                if abs(counts) >= SHUNT_LIMIT_COUNTS:
                    quality = "shunt_limit"
                elif interval is None:
                    quality = "first"
                elif not 0 < interval <= MAX_INTERVAL_S:
                    quality = "poll_gap"
                else:
                    quality = "ok"
                    mah += ma * interval / 3600
                    covered += interval
                    minute_currents.append(ma)
                out.writerow([
                    f"{unix_s:.3f}", f"{ma:.2f}", f"{bus_v:.3f}", f"{mah:.4f}", f"{elapsed:.6f}",
                    "" if interval is None else f"{interval:.6f}", quality, f"{covered:.6f}",
                ])
                if now - minute_started >= 60:
                    f.flush()
                    if minute_currents:
                        avg = sum(minute_currents) / len(minute_currents)
                        print(f"last min sampled avg {avg:.2f} mA, max {max(minute_currents):.1f} mA")
                    print(f"{elapsed / 3600:.2f} h elapsed  bus {bus_v:.2f} V  "
                          f"estimated {mah:.4f} mAh over {covered:.1f}/{elapsed:.1f} s")
                    minute_currents.clear()
                    minute_started = now
        except KeyboardInterrupt:
            elapsed = time.monotonic() - started
            print(f"\nestimated {mah:.4f} mAh over {covered:.1f}/{elapsed:.1f} s")


if __name__ == "__main__":
    main()
