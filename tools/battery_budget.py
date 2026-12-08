"""Paper battery budget for the cattle collar: mAh a day and days of runtime, from the stated specs (no hardware).

The same arithmetic as firmware/docs/electrical-architecture.md §3, with the knobs exposed so a firmware power policy can
be compared: how often the GPS wakes, how long it is on near a fence, how often the radio reports, how many cues.
Every current is INFERRED (datasheet-class figures); T3 (INA219 on a real board) replaces them.

    python tools/battery_budget.py                 # the tables in firmware/docs/battery-estimate.md
    python tools/battery_budget.py --sim           # the same with the firmware simulator's own currents
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Parts:
    batt_mah: float = 3000.0      # one 18650
    usable: float = 0.80          # of it, before the collar goes into safe mode
    i_sleep: float = 0.050        # mA, whole collar asleep
    i_gnss: float = 25.0          # mA, receiver tracking
    fix_s: float = 5.0            # s on for a routine hot fix
    mcu_mah_day: float = 5.0      # mAh, MCU awake for fence checks and bookkeeping (typical day)
    i_tx: float = 118.0           # mA at +22 dBm
    tx_s: float = 0.077           # s per STATUS frame (SF9/BW500, the default since 2026-12-08; SF8/BW250 was 0.082)
    rx_mah_day: float = 0.3       # mAh, receive windows (fence downloads, acks)
    accel_mah_day: float = 0.3
    i_buzzer: float = 30.0        # mA
    cue_s: float = 10.0           # s of sound per cue
    pulse_mah: float = 0.06       # per pulse at the cap (0.75 J from the cell; a full 1 J pulse is ~0.10 mAh at ~75 % charger efficiency, est)
    panel_w: float = 0.5
    panel_eff: float = 0.5        # real-world: angle, dirt, charger loss, temperature gate
    vbat: float = 3.7


SIM = replace(Parts(), i_sleep=0.012, i_tx=95.0, i_buzzer=18.0)  # firmware/sim/sim.cpp Params, guesses too


def per_day(p: Parts, fix_min: float, near_h: float, cues: int, pulses: int, report_min: float = 10.0) -> dict:
    fixes = 1440 / fix_min
    out = {
        "sleep": p.i_sleep * 24,
        "gps routine": fixes * p.fix_s * p.i_gnss / 3600,
        "gps near fences": near_h * p.i_gnss,  # 1 Hz tracking for these hours
        "mcu": p.mcu_mah_day * (1 + near_h / 3),
        "lora tx": 1440 / report_min * p.tx_s * p.i_tx / 3600,
        "lora rx + accel": p.rx_mah_day + p.accel_mah_day,
        "buzzer": cues * p.cue_s * p.i_buzzer / 3600,
        "pulses": pulses * p.pulse_mah,
    }
    out["total"] = sum(out.values())
    return out


def solar_mah(p: Parts, sun_h: float, cloud: float = 0.0) -> float:
    return p.panel_w * sun_h * p.panel_eff * (1 - 0.7 * cloud) / p.vbat * 1000


def days_without_sun(p: Parts, use: float) -> float:
    return p.batt_mah * p.usable / use


def tables(p: Parts) -> str:
    lines = []
    lines += ["| GPS fix every | Near a fence | Cues / pulses a day | Use mAh/day | Days with no sun |", "|---|---|---|---|---|"]
    rows = [(15, 1, 20, 5), (5, 1, 20, 5), (1, 1, 20, 5), (5, 3, 40, 20), (1, 3, 40, 20), (5, 0, 0, 0)]
    for fix, near, cues, pulses in rows:
        d = per_day(p, fix, near, cues, pulses)
        lines.append(f"| {fix} min | {near} h | {cues} / {pulses} | {d['total']:.0f} | {days_without_sun(p, d['total']):.0f} |")
    lines += ["", "Where one typical day goes (5 min fixes, 1 h near fences, 20 cues, 5 pulses):", "",
              "| Item | mAh | Share |", "|---|---|---|"]
    d = per_day(p, 5, 1, 20, 5)
    for k, v in d.items():
        if k != "total":
            lines.append(f"| {k} | {v:.1f} | {100 * v / d['total']:.0f} % |")
    lines += ["", "Solar against that use (0.5 W panel, 50 % real-world):", "",
              "| Weather | Sun hours | Solar mAh/day | Covers a typical day | Covers a busy day (3 h near, 40 cues) |",
              "|---|---|---|---|---|"]
    typ, busy = per_day(p, 5, 1, 20, 5)["total"], per_day(p, 5, 3, 40, 20)["total"]
    for name, sun, cloud in (("Clear summer", 5.0, 0.0), ("Mixed", 4.0, 0.4), ("Clear winter", 2.5, 0.0),
                             ("Overcast winter", 2.0, 1.0)):
        s = solar_mah(p, sun, cloud)
        lines.append(f"| {name} | {sun} | {s:.0f} | {s / typ:.1f}x | {s / busy:.1f}x |")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", action="store_true", help="use the firmware simulator's currents")
    a = ap.parse_args()
    print(tables(SIM if a.sim else Parts()))
