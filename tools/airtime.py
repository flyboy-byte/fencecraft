#!/usr/bin/env python3
"""F24c (PLAN §4b, docs/history/build-sheets-2026-12-02.md W4): what move mode costs in airtime and battery at 1-10 minute reports.

    python tools/airtime.py            # the tables in sim/docs/guided-move.md "Move mode numbers"

Paper arithmetic on the real frame sizes and the firmware's airtime formula (checked against it in
tests/test_airtime.py). It is *offered* airtime: what is sent, not what gets through; measured loss comes from opsim.
Battery currents are INFERRED (tools/battery_budget.py).
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from battery_budget import SIM, Parts, per_day  # noqa: E402

HDR, TAG, CHUNK = 14, 4, 40
STATUS_LEN = HDR + 28 + TAG          # 46
ACK_LEN = HDR + 4 + TAG              # an MT_ACK
COMMIT_LEN = HDR + 8 + TAG
BANDS = [("SF8/BW250", 8, 250_000), ("SF9/BW500", 9, 500_000)]  # BW250 is outside the FCC 500 kHz case (PLAN §4b)
DEFAULT_SF, DEFAULT_BW_HZ = 9, 500_000  # selected collar/base Kconfig defaults
FCC_DWELL_MS = 400
SLOT_S = 0.5                          # collar.cpp schedule_status: 2 * report-seconds slots of 500 ms


def lora_airtime_ms(pl: int, sf: int, bw_hz: int, cr_denom: int = 5, preamble: int = 8) -> int:
    """Mirror of firmware/common/src/proto.cpp."""
    tsym = (1 << sf) / bw_hz * 1000.0
    de = 1 if tsym > 16.0 else 0
    num = 8.0 * pl - 4.0 * sf + 28 + 16
    n = 8 + max(math.ceil(num / (4.0 * (sf - 2 * de))) * (cr_denom - 4 + 4), 0.0)
    return math.ceil((preamble + 4.25) * tsym + n * tsym)


def fence_frames(verts: int) -> list[int]:
    """On-air lengths of one fence download: the blob (header 15 B, one ring 9 B + 4 B a further corner), cut into
    40-byte chunks, and the commit."""
    blob = 15 + 9 + 4 * (verts - 1)
    n = math.ceil(blob / CHUNK)
    return [HDR + 4 + min(CHUNK, blob - i * CHUNK) + TAG for i in range(n)] + [COMMIT_LEN]


def workload(n: int, report_min: float, laggers: int, verts: int, sf: int, bw: int, lag_min: float = 1.0) -> dict:
    """An hour of move mode. The back line steps every 2 reports; each step is a download to every collar in its own
    window (the base unicasts) plus an ack. A lagging cow reports every lag_min and gets her own fence at that pace."""
    a = lambda ln: lora_airtime_ms(ln, sf, bw)  # noqa: E731
    normal, lag = n - laggers, laggers
    reports = normal * 60 / report_min + lag * 60 / lag_min
    steps = 60 / (2 * report_min)
    fences = normal * steps + lag * 60 / (2 * lag_min)
    down_ms = fences * sum(a(x) for x in fence_frames(verts))
    up_ms = reports * a(STATUS_LEN) + fences * a(ACK_LEN)
    slots = report_min * 60 / SLOT_S
    busiest = (up_ms + down_ms) / 3_600_000
    return {"up_s_h": up_ms / 1000, "down_s_h": down_ms / 1000, "load": busiest,
            "slot_use": n / slots, "p_slot_shared": 1 - (1 - 1 / slots) ** max(n - 1, 0),
            "max_frame_ms": max(a(x) for x in fence_frames(verts) + [STATUS_LEN])}


def move_day(p: Parts, report_min: float, move_h: float) -> dict:
    """A day with one move of move_h hours: the collar runs 1 Hz GPS (near a moving line) and reports every report_min
    for those hours; otherwise a normal day (5 min fixes, 1 h near fences, 20 cues, 5 pulses, 10 min reports)."""
    normal = per_day(p, 5, 1, 20, 5, 10)
    move = per_day(p, 5, 1 + move_h, 40, 10, 10)
    extra_reports = move_h * 60 / report_min - move_h * 60 / 10
    radio = extra_reports * p.tx_s * p.i_tx / 3600 + extra_reports / 144 * p.rx_mah_day
    total = move["total"] + max(radio, 0)
    return {"normal": normal["total"], "move_day": total, "extra": total - normal["total"], "extra_radio": radio,
            "days_weekly": p.batt_mah * p.usable / ((6 * normal["total"] + total) / 7),
            "days_daily": p.batt_mah * p.usable / total}


def tables(move_h: float = 12.0, verts: int = 20) -> str:
    out = [f"Airtime per hour of move mode ({verts}-corner fence, a step every 2 reports, offered load, not delivery):",
           "", "| Band | Collars | Laggers | Report | Up s/h | Down s/h | Channel load | Slots used | Slot shared |",
           "|---|---|---|---|---|---|---|---|---|"]
    for name, sf, bw in BANDS:
        for n in (30, 100, 300):
            for k in (0, 3, 10):
                for r in (1, 2, 3, 5, 10):
                    if k and (r < 2 or n == 300 and k == 3):
                        continue  # a 1-min herd already covers laggers
                    w = workload(n, r, k, verts, sf, bw)
                    out.append(f"| {name} | {n} | {k} | {r} min | {w['up_s_h']:.0f} | {w['down_s_h']:.0f} | "
                               f"{100 * w['load']:.1f} % | {100 * w['slot_use']:.0f} % | {100 * w['p_slot_shared']:.0f} % |")
    worst = max(workload(30, 1, 0, 64, sf, bw)["max_frame_ms"] for _, sf, bw in BANDS)
    out += ["", f"Longest frame: {worst} ms (FCC dwell limit {FCC_DWELL_MS} ms).", "",
            f"Battery, one {move_h:.0f} h move (currents INFERRED; no sun counted):", "",
            "| Currents | Report | Extra mAh a move | of it radio | Days, a move a week | Days, a move a day |",
            "|---|---|---|---|---|---|"]
    for name, p in (("datasheet", Parts()), ("firmware sim", SIM)):
        for r in (1, 2, 3, 5, 10):
            m = move_day(p, r, move_h)
            out.append(f"| {name} | {r} min | {m['extra']:.0f} | {m['extra_radio']:.1f} | {m['days_weekly']:.0f} | "
                       f"{m['days_daily']:.0f} |")
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--move-h", type=float, default=12.0)
    ap.add_argument("--verts", type=int, default=20, help="corners of the stepping fence")
    a = ap.parse_args()
    print(tables(a.move_h, a.verts))
