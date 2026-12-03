"""Has each cow learned the fence? (app-gaps scope §3, commercial-app-screens §6 item 5; #99 A1)

From what collars already report: `report.warnings` (audio warnings since the previous report) and PULSE events.
Rule (PROPOSED, revised 2026-12-01 after the Monil-rancher audit): **learned** = at least 20 warnings in the last 30 days
and pulses on at most PULSE_SHARE_MAX (10 %) of the last 7 days' warnings: she turns back on the sound alone
at least 90 % of the time. The first rule (no pulse among the latest 20 warnings) showed 25 of 30 cows "still learning"
on a settled herd that was pulsed on about 9 % of warnings; Monil calls training done when "shocks decline", not zero.
Reports give counts per interval, not each warning's outcome, so the share is pulses over warnings in the window.
F10 (Codex #59 R2, 2026-12-02): a cow that met the rule but had no warnings this week is **learned_before**, not
"learned": the rule says nothing about this week, so the app shows how old the evidence is (`last_warning_at`).
"""
from __future__ import annotations

from collections import defaultdict

WINDOW_S = 30 * 86400
NEEDED = 20
PULSE_SHARE_MAX = 0.10  # learned: pulses are at most this share of the week's warnings


def per_collar(conn, now: int, when) -> dict[int, dict]:
    """{collar id: {"status", "warnings_30d", "warnings_7d", "pulses_7d", "answered_7d", "turns_back", "last_pulse",
    "last_warning_at"}} for collars with any history. status: learned, learned_before, learning, too_few."""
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
        total = sum(n for _, n in w)
        w7 = sum(n for t, n in w if t >= week)
        p7 = sum(1 for t in p if t >= week)
        if total < NEEDED:
            status = "learning" if p else "too_few"  # a pulse already says she is still learning
        elif w7 == 0 and p7 == 0:
            status = "learned_before"  # met the rule earlier in the 30 days; nothing to judge this week
        else:
            status = "learned" if p7 <= PULSE_SHARE_MAX * max(w7, 1) else "learning"
        out[cid] = {"status": status, "warnings_30d": total, "last_warning_at": w[0][0] if w else None,
                    "warnings_7d": w7, "pulses_7d": p7, "answered_7d": max(0, w7 - p7),
                    "turns_back": round(100 * (1 - min(1, p7 / w7))) if w7 else None, "last_pulse": p[0] if p else None}
    return out
