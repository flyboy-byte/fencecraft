"""Has each cow learned the fence? (app-gaps scope §3, commercial-app-screens §6 item 5; #99 A1)

From what collars already report: `report.warnings` (audio warnings since the previous report) and PULSE events.
Rule (PROPOSED, from Nofence's published count of 20): **learned** = at least 20 warnings in the last 30 days and none
of the most recent 20 ended in a pulse. Reports give counts per interval, not each warning's outcome, so "the most
recent 20" is approximate: we walk back report by report until 20 warnings are covered and count pulses since then.
"""
from __future__ import annotations

from collections import defaultdict

WINDOW_S = 30 * 86400
NEEDED = 20


def per_collar(conn, now: int, when) -> dict[int, dict]:
    """{collar id: {"status", "warnings_7d", "pulses_7d", "answered_7d", "last_pulse"}} for collars with any history."""
    since, week = when(now - WINDOW_S), now - 7 * 86400
    warns = defaultdict(list)  # newest first: (time s, warnings)
    for r in conn.execute("SELECT collar_id, extract(epoch FROM time)::bigint AS t, warnings FROM report "
                          "WHERE time > %s AND warnings > 0 ORDER BY time DESC", (since,)):
        warns[r["collar_id"]].append((r["t"], r["warnings"]))
    pulses = defaultdict(list)  # newest first
    for r in conn.execute("SELECT collar_id, extract(epoch FROM time)::bigint AS t FROM event "
                          "WHERE name='PULSE' AND time > %s ORDER BY time DESC", (since,)):
        pulses[r["collar_id"]].append(r["t"])
    out = {}
    for cid in set(warns) | set(pulses):
        w, p = warns.get(cid, []), pulses.get(cid, [])
        total, start = 0, None
        for t, n in w:
            total += n
            if total >= NEEDED:
                start = t
                break
        if start is None:
            status = "learning" if p else "too_few"  # a pulse already says she is still learning
        else:
            # The 20th warning back came in the interval before that report: count pulses from about then on.
            status = "learned" if not any(t >= start - 900 for t in p) else "learning"  # 900 s: one report interval
        w7 = sum(n for t, n in w if t >= week)
        p7 = sum(1 for t in p if t >= week)
        out[cid] = {"status": status, "warnings_7d": w7, "pulses_7d": p7, "answered_7d": max(0, w7 - p7),
                    "last_pulse": p[0] if p else None}
    return out
