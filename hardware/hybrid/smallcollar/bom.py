"""Small-animal collar (sheep, goats) with the hybrid pulse stage: a costed BOM next to the cattle collar's.

Research only (#143; the owner's idea, LEANING 2026-12-12: "what's limiting putting it on a pig or a sheep in mass is
cost"). PROPOSED (Claude). Same brain and firmware as the cattle collar; one cell, a smaller panel and shell, a light
counterweight, and the pulse stage included (the cattle BOM leaves it out).

    python3 hardware/hybrid/smallcollar/bom.py          # table, totals, the cattle collar beside it
    python3 hardware/hybrid/smallcollar/bom.py --json

Sources: pub = a seller or maker page (date), jlc = JLC's catalog 2026-12-12 (docs/sourcing.md), est = Claude's
estimate, meas = must be measured. Lines copied from the cattle BOM (hardware/collar/bom.py, 2026-12-07) say so.
Pigs are not covered: a pig's neck is about as wide as its head, so a collar slips off (INF); that is a mechanical
question before it is a cost one.
"""
from __future__ import annotations

import json, os, subprocess, sys
from dataclasses import asdict, dataclass

HERE = os.path.dirname(os.path.abspath(__file__))


@dataclass
class Part:
    name: str
    role: str
    where: str            # top | head | bottom | strap
    qty: int
    usd_one: float
    usd_volume: float     # ~100 collars
    mass_g: float
    source: str           # pub | jlc | est | meas (the weakest of the line)
    note: str = ""


PARTS = [
    Part("Seeed Wio Tracker L1 Lite", "brain: nRF52840, LoRa, GNSS, solar charger (as the cattle collar)", "top", 1,
         28.90, 24.00, 20.0, "pub", "cattle BOM line. The biggest single cost: a custom board is the lever (below)"),
    Part("915 MHz flexible antenna, U.FL", "LoRa", "top", 1, 4.00, 2.00, 2.0, "est", "cattle BOM line"),
    Part("Seeed Grove LIS3DHTR accelerometer", "motion, collar-off", "top", 1, 4.30, 3.90, 3.0, "pub", "cattle BOM line"),
    Part("Piezo sounder with driver", "the audio cue", "top", 1, 3.00, 1.50, 4.0, "est", "cattle BOM line"),
    Part("18650 Li-ion cell, protected, ~3000 mAh", "one cell, ~11 Wh (the cattle collar has two)", "top", 1,
         9.95, 4.00, 46.0, "est", "~65 days with no sun at the firmware's ~46 mAh/day (firmware/docs/battery-estimate.md)"),
    Part("Small ETFE solar panel, ~0.3 W, ~50 x 50 mm", "roof", "top", 1, 9.00, 5.50, 8.0, "est",
         "half the cattle collar's 66 mm panel; Voc must stay under the L1's 5-6 V input or keep the clamp"),
    Part("Solar input clamp", "as the cattle collar", "top", 1, 0.50, 0.15, 0.5, "est", "cattle BOM line"),
    Part("Hybrid pulse main board, assembled", "charger, 12.2 uF store, SCR pair, trigger switch", "top", 1,
         30.00, 8.50, 12.0, "est",
         "parts $6.97 a set (main + head) at 1-piece JLC prices (docs/sourcing.md); one board carries JLC's setup for 5 (~$25 INF); at 100: "
         "parts ~$4.5 + PCB ~$1 + assembly ~$3 (INF). Mass: two SMD electrolytics ~6 g + board ~6 g (INF)"),
    Part("Trigger head: 2 x CL04-12, coil, PCB, potting", "the kV end, potted", "head", 1, 7.50, 4.20, 15.0, "est",
         "CL04-12 $0.54 / $0.33 (jlc C41382582); MODE 90-150-0 coil $2.90 (A1 Parts, pub, out of stock at RP); head PCB "
         "~$0.5 and potting ~$1 at volume (INF)"),
    Part("Electrodes, 2 stainless studs with nuts", "skin contact; long enough to reach through short wool", "head", 2,
         1.50, 0.60, 4.0, "est", "contact through wool is the open question (README)"),
    Part("Top unit shell + lid, PA12 (MJF)", "about 2/3 the cattle shell", "top", 1, 25.00, 10.00, 48.0, "est",
         "scaled from the cattle shell's 71.5 cm3 / $15-40 (OpenPasture MANUFACTURING.md, via the cattle BOM)"),
    Part("Fasteners, inserts, O-ring, vent", "", "top", 1, 5.00, 2.50, 10.0, "est", "scaled from the cattle BOM"),
    Part("Steel counterweight, ~120 g, with cover", "keeps the top unit up", "bottom", 1, 5.00, 1.80, 130.0, "est",
         "the cattle collar's is 315 g with cover"),
    Part("Nylon goat/sheep collar strap, 1 in", "bought strap", "strap", 1, 8.00, 4.00, 45.0, "est", ""),
    Part("Breakaway link", "releases in a fence", "strap", 1, 2.00, 0.80, 5.0, "est", "cattle BOM line"),
]
ASSEMBLY_MIN = {"one": 100, "volume": 28}   # the cattle collar's 90 / 25 plus the head and its potting (est)
LABOUR_USD_H = 30.0
YIELD = {"one": 1.0, "volume": 0.95}
CUSTOM_BRAIN_VOLUME = 15.0   # INF: nRF52840 module + SX1262 + GNSS + charger on our own board at ~100; not designed


def totals(parts=PARTS):
    out = {}
    for k, price in (("one", "usd_one"), ("volume", "usd_volume")):
        s = sum(getattr(p, price) * p.qty for p in parts)
        lab = ASSEMBLY_MIN[k] / 60 * LABOUR_USD_H
        out[k] = {"parts": round(s, 2), "labour": round(lab, 2), "finished": round((s + lab) / YIELD[k], 2)}
    mass = {w: sum(p.mass_g * p.qty for p in parts if p.where == w) for w in ("top", "head", "bottom", "strap")}
    out["mass_g"] = {**{k: round(v) for k, v in mass.items()}, "total": round(sum(mass.values()))}
    out["unsourced_lines"] = sum(p.source not in ("pub", "jlc") for p in parts)
    return out


def cattle():
    """The cattle collar's totals, from its own script (it leaves the pulse stage out)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "collar", "bom.py"), "--json"],
                           capture_output=True, text=True, timeout=60)
        return json.loads(r.stdout)["totals"]
    except Exception:
        return None


def main():
    t = totals()
    c = cattle()
    if "--json" in sys.argv:
        print(json.dumps({"parts": [asdict(p) for p in PARTS], "totals": t, "cattle": c}, indent=2)); return
    print("Small-animal hybrid collar (sheep, goats): research BOM, PROPOSED (Claude) 2026-12-12\n")
    print(f"{'Part':48} {'qty':>3} {'$ one':>7} {'$ @100':>7} {'g':>5}  src")
    for p in PARTS:
        print(f"{p.name[:48]:48} {p.qty:>3} {p.usd_one * p.qty:>7.2f} {p.usd_volume * p.qty:>7.2f} {p.mass_g * p.qty:>5.0f}  {p.source}")
    for k, lab in (("one", "buying one"), ("volume", "at ~100")):
        x = t[k]; print(f"\n{lab:>10}: parts ${x['parts']:.0f} + labour ${x['labour']:.0f} -> finished ${x['finished']:.0f}")
    m = t["mass_g"]
    print(f"\nmass: top {m['top']} g, head {m['head']} g, counterweight {m['bottom']} g, strap {m['strap']} g, total {m['total']} g"
          f" (Nofence sheep 0.51 kg, published, via the cattle BOM)")
    brain = next(p for p in PARTS if p.name.startswith("Seeed Wio"))
    cut = (brain.usd_volume - CUSTOM_BRAIN_VOLUME) / YIELD["volume"]
    print(f"with our own brain board (~${CUSTOM_BRAIN_VOLUME:.0f} at 100, INF, not designed): ~${t['volume']['finished'] - cut:.0f} at ~100")
    if c:
        print(f"\ncattle collar (hardware/collar/bom.py, no pulse stage in it): ${c['one']['finished']:.0f} one, "
              f"${c['volume']['finished']:.0f} at ~100, {c['mass_g']['total']} g")
    print(f"unsourced lines: {t['unsourced_lines']} of {len(PARTS)} (est/meas need a quote or a scale)")


if __name__ == "__main__":
    main()
