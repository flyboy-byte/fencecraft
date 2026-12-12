#!/usr/bin/env python3
"""Build the system map: one source (template.html), two copies.

  python3 tools/system_map/build.py --owner runs/system-map/index.html   # owner's copy: decisions, dose counts
  python3 tools/system_map/build.py OUT.html                              # public copy for the website

The public copy follows site/README.md: no third-party requests (the site's own fonts), no dose counts until field data
(#135), no owner decisions or prices. Parts come from the released pulse board netlist."""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
NETLIST = ROOT / "hardware/stimulus/gen/out/netlist_XFMR.json"
OV = {"U2", "R6", "R7", "R8", "R9", "R10", "R12", "Q3", "C20"}
BLOCK = {"B1": "iface", "B2": "charger", "B3": "store", "B4": "pump", "B5": "dump", "B6": "vcap", "B7": "fire",
         "B8": "scr", "B9": "t2", "B11": "hit"}

# Public copy: each pair must match exactly once, so a template edit that moves the text fails the build.
PUBLIC = [
    ("s:['2 per event','20 per 24 h, 5 s apart','saved before FIRE']", "s:['caps compiled in','saved before FIRE']"),
    ("s:['rising tone scale','5-20 s before a pulse']", "s:['rising tone scale','always before a pulse']"),
    ("s:['no pulse under 15 %','safe at 60 °C','unknown = keep guard']", "s:['low battery: no pulse','safe at 60 °C','unknown = keep guard']"),
    ("'Battery low: no pulse under 15 %'", "'Battery low: no pulse'"),
    (",['Pulse-grade fix','HDOP under 2, 6+ satellites, under 5 s old']", ""),
    ("nums:[['Low','20 %; critical 10 %; no pulse under 15 %'],", "nums:["),
    ("how:['Zone 1 and heading out: warning tone','Still heading out at the end of the scale: a pulse, if the limits allow','Past 3 zone widths: escaped, no more pulses; it can guide her home for up to 30 min','60 s calm ends the event'],", ""),
    ("what:'Hard limits on pulses, compiled in. Air settings can only move inside them.',nums:[['Per event','2 (zones 1 and 2 only, #31)'],['Per day','20, rolling 24 h, kept on flash (#35)'],['Spacing','5 s minimum'],['Battery','none under 15 %']]",
     "what:'Hard caps on pulses, compiled into the firmware; settings sent over the air can only move inside them. The counts are interim until field data (#135).'"),
    ("what:'A PWM buzzer playing a rising scale. Audio always comes first; the pulse only follows if she keeps going out.',nums:[['Scale','5-20 s, set per herd (floors compiled in)']]",
     "what:'A PWM buzzer playing a rising scale. Audio always comes first; the pulse only follows if she keeps going out.'"),
    ("x:'The <b>buzzer</b> plays the rising scale, 5-20 s. If she turns back, it stops and nothing else happens.'",
     "x:'The <b>buzzer</b> plays the rising scale. If she turns back, it stops and nothing else happens.'"),
    ("x:'Still heading out as the scale ends: the <b>pulse limits</b> check. Under 2 this event, under 20 in 24 h, 5 s since the last, battery at least 15 %, a fresh good fix.'",
     "x:'Still heading out as the scale ends: the <b>pulse caps</b> are checked, with the battery and a fresh, good GPS fix.'"),
    ("p:'As built: per pulse. A shock is up to 2 pulses per event.'", "p:''"),
    ('<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@600;700&family=IBM+Plex+Sans:wght@400;600&display=swap">',
     '<style>@font-face{font-family:Fraunces;src:url(fonts/fraunces-latin-wght-normal.woff2) format("woff2");font-weight:100 900;font-display:swap}'
     '@font-face{font-family:Inter;src:url(fonts/inter-latin-wght-normal.woff2) format("woff2");font-weight:100 900;font-display:swap}</style>'),
    ("<!--back-->", '<a class="back" href="builders.html">‹ Builders</a>'),
]


def parts():
    out = {}
    for p in json.loads(NETLIST.read_text())["parts"]:
        if "XFMR" not in p["variants"]:
            continue
        k = "ovcut" if p["ref"] in OV else BLOCK[p["block"]]
        out.setdefault(k, []).append(dict(ref=p["ref"], value=p["value"], lcsc=p.get("lcsc") or "", why=p["why"], dnf=bool(p["dnf"])))
    order = lambda r: (re.sub(r"\d.*", "", r), int(re.sub(r"\D", "", r) or 0), r)
    for v in out.values():
        v.sort(key=lambda x: order(x["ref"]))
    return out


def build(owner: bool) -> str:
    s = (HERE / "template.html").read_text()
    s = s.replace("__PARTS__", json.dumps(parts(), ensure_ascii=False).replace("</", "<\\/"))
    if owner:
        s = s.replace("<!--back-->", '<span class="brandm">Fencecraft</span>')
        return s.replace("<!--owner-->", "").replace("<!--/owner-->", "").replace("/*owner*/", "").replace("/*/owner*/", "")
    for a, b in PUBLIC:
        if s.count(a) != 1:
            sys.exit(f"system map: public edit matches {s.count(a)} times: {a[:70]}")
        s = s.replace(a, b)
    s = re.sub(r"<!--owner-->.*?<!--/owner-->", "", s, flags=re.S)
    s = re.sub(r"/\*owner\*/.*?/\*/owner\*/", "const D = [];", s, flags=re.S)
    s = s.replace('"Chakra Petch"', "Fraunces").replace("'Chakra Petch'", "Fraunces").replace("Chakra Petch", "Fraunces")
    s = s.replace('"IBM Plex Sans"', "Inter").replace("IBM Plex Sans", "Inter")
    for bad in ("googleapis", "gstatic", "per event", "20 per", "5-20 s", "under 15 %", "$58", "~$100", "Your call"):
        if bad in s:
            sys.exit(f"system map: public copy still has {bad!r}")
    return s


if __name__ == "__main__":
    owner = "--owner" in sys.argv
    out = Path([a for a in sys.argv[1:] if a != "--owner"][0])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(owner))
    print(f"built {out} ({'owner' if owner else 'public'})")
