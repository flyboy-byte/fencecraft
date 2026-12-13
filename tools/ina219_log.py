"""Log a collar board's battery current with an INA219 breakout on a Raspberry Pi (power bench, collar-energy README).

Wiring: INA219 VIN+ to the battery's +, VIN- to the board's battery +; grounds common; SDA/SCL to the Pi's I2C pins.
The INA219 reads its shunt voltage as an average of 128 samples (~68 ms), so radio bursts and GPS wakes are counted in
the mAh total even though each row shows only the average. Its step is 10 uV on the shunt: 0.1 mA with the usual
0.1 ohm shunt, so the board's sleep current (tens of uA) reads as about zero; take that one with the Fluke on uA.

    python tools/ina219_log.py out.csv                 # until Ctrl-C; a summary line every minute
    python tools/ina219_log.py out.csv --shunt 0.1 --addr 0x40 --bus 1

Needs smbus2 (pip install smbus2) and I2C turned on (raspi-config).
"""
from __future__ import annotations

import argparse
import csv
import time

REG_CONFIG, REG_SHUNT, REG_BUS = 0x00, 0x01, 0x02
# 16 V bus range, +/-80 mV shunt range (0.8 A at 0.1 ohm), 128-sample averaging on both, continuous.
CONFIG = (0 << 13) | (0b01 << 11) | (0b1111 << 7) | (0b1111 << 3) | 0b111
SAMPLE_S = 0.0681  # one averaged conversion at 128 samples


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

    from smbus2 import SMBus  # imported here so --help works without it

    with SMBus(a.bus) as bus, open(a.csv, "w", newline="") as f:
        v = CONFIG
        bus.write_word_data(a.addr, REG_CONFIG, ((v & 0xFF) << 8) | (v >> 8))
        out = csv.writer(f)
        out.writerow(["unix_s", "ma", "bus_v", "mah_total"])
        t_start = t_prev = time.time()
        mah = 0.0
        minute = {"n": 0, "sum": 0.0, "max": 0.0, "t": t_start}
        try:
            while True:
                time.sleep(SAMPLE_S)
                raw = read_reg(bus, a.addr, REG_SHUNT)
                shunt_v = (raw - 0x10000 if raw & 0x8000 else raw) * 10e-6
                bus_v = (read_reg(bus, a.addr, REG_BUS) >> 3) * 0.004
                ma = shunt_v / a.shunt * 1000
                now = time.time()
                mah += ma * (now - t_prev) / 3600
                t_prev = now
                out.writerow([f"{now:.3f}", f"{ma:.2f}", f"{bus_v:.3f}", f"{mah:.4f}"])
                minute["n"] += 1
                minute["sum"] += ma
                minute["max"] = max(minute["max"], ma)
                if now - minute["t"] >= 60:
                    f.flush()
                    hours = (now - t_start) / 3600
                    print(f"{hours:6.2f} h  last min avg {minute['sum'] / minute['n']:6.2f} mA, max {minute['max']:6.1f}"
                          f"  battery {bus_v:.2f} V  total {mah:7.2f} mAh  ({mah / hours * 24:6.1f} mAh/day pace)")
                    minute = {"n": 0, "sum": 0.0, "max": 0.0, "t": now}
        except KeyboardInterrupt:
            hours = (time.time() - t_start) / 3600
            print(f"\n{hours:.2f} h, {mah:.2f} mAh" + (f", {mah / hours * 24:.1f} mAh/day" if hours else ""))


if __name__ == "__main__":
    main()
