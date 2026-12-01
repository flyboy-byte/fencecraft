"""Pull a digest of every ranch on the server (#99 Q7): python tools/fleet.py [--hours 24] [--json]

Runs engine.fleet on the server over ssh, as the service user with the engine's environment (the database address is
read there and never printed), then prints a short Markdown digest and saves it, with the raw JSON, under
runs/fleet/ (gitignored). Needs `ssh flyboybyte` and sudo there.
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REMOTE = ("sudo -u pasture sh -c 'set -a; . /etc/open-pasture/env; set +a; "
          "exec /opt/open-pasture/.venv/bin/python -m engine.fleet --hours {hours}'")


def hhmm(t):
    return "?" if t is None else datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M")


def digest(data, hours):
    lines = [f"# Fleet digest {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC (last {hours} sim hours per ranch)", ""]
    for r in data["ranches"]:
        sim = r.get("sim", {})
        head = f"## {r['name']}" + (f" · {r.get('preset')} · {r.get('runner_state')} · {r.get('speed')}x"
                                     f"{' paused' if r.get('paused') else ''} · seen {str(r.get('last_seen'))[:16]}"
                                     if r["name"] != "live" else "")
        lines.append(head)
        if "error" in r:
            lines.append(f"- ERROR: {r['error']}")
        fence = r.get("fence") or {}
        lines.append(f"- ranch time {hhmm(r.get('ranch_now'))} · {r.get('collars')} collars, quiet {r.get('quiet_s')} s"
                     f" · fence v{fence.get('version')} {fence.get('name', '')!r} · collars on {r.get('collars_on')}")
        lines.append(f"- paddocks {r.get('paddocks')} · water marks {r.get('water_marks')}")
        if r.get("move"):
            m = r["move"]
            lines.append(f"- move: {m.get('state')} / {m.get('stage')} to {m.get('name')!r}"
                         + (f" ({m['reason']})" if m.get("reason") else ""))
        for a in r.get("alerts") or []:
            lines.append(f"- ALERT {a['type']}: {a['message']}")
        if sim.get("log"):
            lines.append(f"- sim log: {sim['log']}")
        elif sim:
            lines.append(f"- sim {sim['sim_h']} h · containment {sim['containment']} · escapes {sim['escapes']} · "
                         f"violations {sim['violations']} · {sim['audio']} beeps, {sim['pulses']} pulses in "
                         f"{sim['hours']} h · battery min {sim['soc_min']}")
            lines.append(f"- herd: {sim['temp_c']} °C · thirst {sim['thirst_l']} L · heat {sim['heat']} · "
                         f"spread {sim['spread_m']} m · troughs {sim['troughs']}")
            total = sum(sim["doing"].values()) or 1
            lines.append("- doing: " + ", ".join(f"{k} {round(100 * v / total)}%" for k, v in sim["doing"].items()))
            total = sum(sim["why"].values()) or 1
            lines.append("- why: " + ", ".join(f"{k} {round(100 * v / total)}%" for k, v in sim["why"].items()))
        lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hours", type=int, default=24)
    ap.add_argument("--host", default="flyboybyte")
    ap.add_argument("--json", action="store_true", help="print the raw JSON instead of the digest")
    a = ap.parse_args()
    r = subprocess.run(["ssh", a.host, REMOTE.format(hours=int(a.hours))], capture_output=True, text=True, timeout=120)
    if r.returncode:
        sys.exit(f"fleet failed on the server:\n{r.stderr[-2000:]}")
    data = json.loads(r.stdout)
    out = Path(__file__).resolve().parents[1] / "runs" / "fleet"
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    text = digest(data, a.hours)
    (out / f"{stamp}.json").write_text(json.dumps(data, indent=1))
    (out / f"{stamp}.md").write_text(text)
    print(json.dumps(data, indent=1) if a.json else text)
    print(f"\nsaved runs/fleet/{stamp}.md", file=sys.stderr)


if __name__ == "__main__":
    main()
