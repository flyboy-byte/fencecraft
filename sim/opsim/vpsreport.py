"""Report on the live demo ranch's data, pulled from the VPS by tools/vps-pull.sh.

    python -m opsim.vpsreport runs/vps/20261128-0100

Everything here comes from what the collars sent over the radio (the engine's tables), the same data a real ranch
would have, so the numbers can be read next to the fence targets in sim/docs/cow-model.md (B1, B2, B5, B7). The sim's
own files (sim-*.csv, sim-live.json) hold what the cows really did, for checks the radio can't see.
Writes report.md next to the data and prints it.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

LOCAL = timezone(timedelta(hours=-7))  # ranch time in New Mexico (MST); good enough for day boundaries
REPORT_MIN = 10                        # collar report interval on the demo (ranch file default)
OUTSIDE_STATES = {3, 4}                # escaped, outside a new fence
SAFE_STATE = 5


def _t(s: str) -> float:
    return datetime.fromisoformat(s).timestamp()


def _rows(d: Path, name: str) -> list[dict]:
    p = d / f"{name}.csv"
    if not p.exists():
        return []
    with p.open() as f:
        return list(csv.DictReader(f))


def _day(ts: float) -> str:
    return datetime.fromtimestamp(ts, LOCAL).strftime("%a %m-%d")


def _q(v: list[float], q: float):
    if not v:
        return None
    v = sorted(v)
    return v[min(len(v) - 1, int(q * len(v)))]


def _fmt(v, nd=2):
    return "-" if v is None else (f"{v:.{nd}f}" if isinstance(v, float) else str(v))


def table(head: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(_fmt(c) for c in r) + " |" for r in rows]
    return out


def analyse(d: Path) -> str:
    reports = _rows(d, "report")
    events = _rows(d, "event")
    fences = _rows(d, "fence")
    collars = [c for c in _rows(d, "collar") if c["retired"] != "t"]
    n = len(collars)
    if not reports:
        return "No reports in this pull."
    for r in reports:
        r["ts"] = _t(r["time"])
        r["state"] = int(r["state"]) if r["state"] else None
        r["warnings"] = int(r["warnings"] or 0)
    t0, t1 = reports[0]["ts"], reports[-1]["ts"]
    lines = [f"# Demo ranch report ({(d / 'pulled_at').read_text().strip() if (d / 'pulled_at').exists() else d.name})",
             "",
             f"Data {datetime.fromtimestamp(t0, LOCAL):%Y-%m-%d %H:%M} to {datetime.fromtimestamp(t1, LOCAL):%Y-%m-%d %H:%M}"
             f" ranch time, {(t1 - t0) / 3600:.1f} h, {n} collars, {len(reports)} reports, {len(events)} events, "
             f"{len(fences)} fences. Deployed commit "
             f"{(d / 'deployed_commit').read_text().strip() if (d / 'deployed_commit').exists() else '?'}.", ""]

    # ---- per day
    by_day = defaultdict(lambda: {"rep": 0, "warn": 0, "out": 0, "safe": 0, "collars": set(), "first": None, "last": 0})
    for r in reports:
        x = by_day[_day(r["ts"])]
        x["rep"] += 1
        x["warn"] += r["warnings"]
        x["out"] += r["state"] in OUTSIDE_STATES
        x["safe"] += r["state"] == SAFE_STATE
        x["collars"].add(r["collar_id"])
        x["first"] = r["ts"] if x["first"] is None else x["first"]
        x["last"] = r["ts"]
    ev_day = defaultdict(lambda: defaultdict(int))
    for e in events:
        ev_day[_day(_t(e["time"]))][e["name"]] += 1
    rows, daily = [], []
    for day, x in by_day.items():
        hours = max((x["last"] - x["first"]) / 3600, 1 / 6)
        cow_days = n * hours / 24
        expected = n * hours * 60 / REPORT_MIN
        p = ev_day[day].get("PULSE", 0)
        daily.append((day, x["warn"] / cow_days, p / cow_days, hours))
        rows.append([day, round(hours, 1), len(x["collars"]), f"{min(1, x['rep'] / expected):.0%}",
                     round(x["warn"] / cow_days, 2), round(p / cow_days, 3), p / x["warn"] if x["warn"] else None,
                     ev_day[day].get("ESCAPE", 0), f"{x['out'] / x['rep']:.1%}", f"{x['safe'] / x['rep']:.1%}"])
    lines += ["## By day", ""]
    lines += table(["Day (MT)", "Hours", "Collars heard", "Reports got", "Warnings / cow-day", "Pulses / cow-day",
                    "Pulses / warning", "Escapes", "Reports outside", "Reports safe mode"], rows)
    lines += ["", "Reports got: share of the reports expected at one per collar every "
              f"{REPORT_MIN} min (radio loss and collars not yet heard both lower it). Safe mode: the collar had no "
              "fence, GPS or battery to work with (shows as Check collar).", ""]

    # ---- per fence
    seen = defaultdict(dict)  # version -> collar -> first report time running it
    for r in reports:
        v = r["fence_version"]
        if v and r["collar_id"] not in seen[v]:
            seen[v][r["collar_id"]] = r["ts"]
    rows = []
    for i, f in enumerate(fences):
        v, start = f["version"], float(f["active_from"])
        end = float(fences[i + 1]["active_from"]) if i + 1 < len(fences) else t1
        mins = [(ts - max(start, float(f["created_ranch"]))) / 60 for ts in seen.get(v, {}).values()]

        def rate(a, b):
            if b <= t0 or a >= t1 or a < t0 - 1:
                return None
            w = sum(r["warnings"] for r in reports if a <= r["ts"] < b)
            return w / (n * (min(b, t1) - max(a, t0)) / 3600)
        rows.append([v, f["name"][:24], datetime.fromtimestamp(start, LOCAL).strftime("%m-%d %H:%M"),
                     round((end - start) / 3600, 1), f"{len(mins)}/{n}", _q(mins, 0.5), _q(mins, 0.9),
                     max(mins) if mins else None, rate(start - 86400, start), rate(start, min(end, start + 86400)),
                     rate(start + 86400, min(end, start + 2 * 86400)) if end > start + 86400 else None])
    lines += ["## By fence", ""]
    lines += table(["Version", "By", "Active from (MT)", "Lasted h", "Collars running it", "Min to half",
                    "Min to 90 %", "Min to last", "Warn/cow-h day before", "Day 1", "Day 2"], rows)
    lines += ["", "Minutes from when the fence was sent (or became active, if later) to each collar's first report "
              "running it. Warnings per cow-hour before and after each change show the herd learning the new line "
              "(target B5: back to normal within 96 h).", ""]

    # ---- fence targets on live data (only meaningful after several days)
    full = [x for x in daily if x[3] >= 20]
    lines += ["## Fence targets on live data", ""]
    if len(full) >= 5:
        w = [x[1] for x in full]
        p = [x[2] for x in full]
        ppw = lambda a, b: sum(p[a:b]) / max(sum(w[a:b]), 1e-9)  # noqa: E731
        b2 = (sum(w[-3:]) / 3) / max(sum(w[:2]) / 2, 1e-9)
        rows = [["B1", "Pulses per warning, day 3 on", ppw(2, None), "0.025-0.09"],
                ["B2", "Warnings, last 3 days over first 2", b2, "0.5-1.3"],
                ["B7", "Pulses per warning, last 3 days over first 2", ppw(-3, None) / max(ppw(0, 2), 1e-9), "< 1"]]
        lines += table(["Target", "What", "Live", "Band"], rows)
    else:
        lines.append(f"Needs 5 full days; this pull has {len(full)}. The fence moves daily, so B2 here mixes learning "
                     "with new lines: compare it with the sim's own strip runs, not the static-fence band alone.")
    lines.append("")

    # ---- sim side
    live = d / "sim-live.json"
    if live.exists():
        s = json.loads(live.read_text())
        st = s.get("stats", {})
        lines += ["## Sim (what really happened)", "",
                  f"Sim running {st.get('sim_h', 0):.1f} h since its last start; radio loss {s.get('lost_pct')} %; "
                  f"time inside the fence {st.get('containment')}; safety violations {st.get('violations')}; "
                  f"audio cues {st.get('audio_cues')}, pulses {st.get('pulses')}, escapes {st.get('escapes')}; "
                  f"collars on the latest fence {st.get('on_latest')}, in safe mode {st.get('safe')}.", ""]
        if "radio" in s:
            lines += ["Radio since the sim started: " + ", ".join(f"{k} {v}" for k, v in s["radio"].items()), ""]
    fb = _rows(d, "feedback")
    lines += [f"## Feedback ({len(fb)})", ""]
    for x in fb[-50:]:
        lines.append(f"- {x['at'][:16]} · runs: {x['runs'] or '-'} · tried: {x['tried'] or '-'} · wants: "
                     f"{x['wants'] or '-'} · pay: {x['pay'] or '-'}" + (" · left contact" if x["contact"] else ""))
    lines.append("")
    alerts = _rows(d, "alert")
    if alerts:
        kinds = defaultdict(int)
        for a in alerts:
            kinds[a["type"]] += 1
        lines += ["## Alerts raised", "", ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())), ""]
    return "\n".join(lines)


def main(argv=None):
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        sys.exit("usage: python -m opsim.vpsreport runs/vps/<stamp>")
    d = Path(args[0])
    text = analyse(d)
    (d / "report.md").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
