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


def svg_map(m, size=320):
    """A small top-down picture of one ranch: fence (orange), paddocks (dashed), water (blue), collars (dots)."""
    pts = [p for ring in (m.get("fence") or []) for p in ring]
    pts += [p for rings in m.get("paddocks", []) for ring in rings for p in ring]
    pts += [m_[1:] for m_ in m.get("marks", [])] + m.get("collars", [])
    if not pts:
        return "<p>no geometry yet</p>"
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    span = max(x1 - x0, (y1 - y0), 1e-6) * 1.1
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    xy = lambda p: f"{(p[0] - cx) / span * size + size / 2:.1f},{size / 2 - (p[1] - cy) / span * size:.1f}"  # noqa
    out = [f'<svg viewBox="0 0 {size} {size}" width="{size}" height="{size}" style="background:#dfe8cf;border-radius:6px">']
    for rings in m.get("paddocks", []):
        for ring in rings[:1]:
            out.append(f'<polygon points="{" ".join(map(xy, ring))}" fill="none" stroke="#555" stroke-dasharray="4 3"/>')
    for ring in (m.get("fence") or [])[:1]:
        out.append(f'<polygon points="{" ".join(map(xy, ring))}" fill="#e8892b22" stroke="#e8892b" stroke-width="2"/>')
    for ring in (m.get("fence") or [])[1:]:
        out.append(f'<polygon points="{" ".join(map(xy, ring))}" fill="#c0392b33" stroke="#c0392b"/>')
    for kind, lon, lat in m.get("marks", []):
        x, y = xy((lon, lat)).split(",")
        color = "#2d7fb8" if kind == "water" else "#777"
        out.append(f'<rect x="{float(x) - 4}" y="{float(y) - 3}" width="8" height="6" fill="{color}"/>')
    for c in m.get("collars", []):
        x, y = xy(c).split(",")
        out.append(f'<circle cx="{x}" cy="{y}" r="2.5" fill="#5b3a1e"/>')
    return "".join(out) + "</svg>"


def html_page(data, text):
    import html
    cards = []
    for r in data["ranches"]:
        cards.append(f'<section><h2>{html.escape(r["name"])}</h2>{svg_map(r.get("map") or {})}</section>')
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>Fleet digest</title><style>body{font:14px system-ui;margin:16px;background:#f6f5f0}"
            "main{display:flex;flex-wrap:wrap;gap:16px}section{background:#fff;padding:8px 12px;border-radius:8px}"
            "h2{font-size:14px;margin:4px 0}pre{white-space:pre-wrap}</style>"
            f"<main>{''.join(cards)}</main><pre>{html.escape(text)}</pre>")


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
    (out / f"{stamp}.html").write_text(html_page(data, text))
    print(json.dumps(data, indent=1) if a.json else text)
    print(f"\nsaved runs/fleet/{stamp}.md and .html (maps)", file=sys.stderr)


if __name__ == "__main__":
    main()
