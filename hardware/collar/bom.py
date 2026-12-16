"""The Fencecraft cattle collar, v0: a sourced bill of materials with mass and cost, and the checks that fall out of it.

    python hardware/collar/bom.py            # tables
    python hardware/collar/bom.py --json     # for other tools (the commercial model, the CAD)

Every line says where its numbers came from:
  pub   a seller or maker page, searched on the date given
  est   Claude's estimate; replace with a quote or a scale reading
  meas  must be measured on the real part (no published figure)

Shape (PROPOSED, Claude, 2026-12-07): everything electronic in one sealed top unit (board, cells, accelerometer,
buzzer, panel on its roof); a plain steel counterweight under the jaw; a bought nylon cattle strap between them. No
harness along the strap: the cheapest, most repairable layout, and it keeps the GPS and panel up. The strap interface
(44.45 mm strap, clamp bars, M3 inserts, O-ring seal) follows OpenCollar's common standard (CERN-OHL-W-2.0) so the two
projects' parts can be mixed.

The pulse stage is not in this BOM: it stays at requirements and independent validation (owner, 2026-12-07).
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass

SEARCHED = "2026-12-07"


@dataclass
class Part:
    name: str
    role: str
    where: str            # top | bottom | strap
    qty: int
    usd_one: float        # unit price buying one, retail
    usd_volume: float     # unit price at ~100 collars (est unless a break was published)
    mass_g: float
    price_src: str
    mass_src: str
    source: str           # pub | est | meas (the weakest of the line)
    note: str = ""


PARTS = [
    Part("Seeed Wio Tracker L1 Lite", "nRF52840, SX1262 LoRa, L76K GNSS, CN3165 solar charger, 1.25 mm battery JST",
         "top", 1, 28.90, 24.00, 20.0, "Seeed datasheet 114993653 (updated 2026-11-27)", "no published mass", "meas",
         "board outline not published either: measure, or take it from Seeed's L1 Pro shell files"),
    Part("GNSS antenna (in the box)", "active patch for the L76K", "top", 1, 0.0, 0.0, 8.0, "included with the L1",
         "est", "meas", "size not published; the CAD keeps a 25 x 25 mm pocket under the roof"),
    Part("915 MHz flexible antenna, U.FL", "LoRa; replaces the RP-SMA whip in the box, which would snag on a cow", "top",
         1, 4.00, 2.00, 2.0, "est", "est", "est"),
    Part("Seeed Grove LIS3DHTR accelerometer", "motion and still-and-tilted (collar off) detection; the L1 has no IMU",
         "top", 1, 4.30, 3.90, 3.0, "Seeed MSRP; Seeed price sheet $3.90", "est", "pub"),
    Part("Piezo sounder, ~95 dB at 10 cm, with MOSFET driver", "the cue; the L1's own buzzer is a small passive part",
         "top", 1, 3.00, 1.50, 4.0, "est", "est", "est", "loudness needed at a cow's ear is a requirement still open"),
    Part("18650 Li-ion cell, protected, ~3000 mAh", "power: 2 in parallel, ~22 Wh", "top", 2, 9.95, 4.00, 46.0,
         "est (protected single cells retail ~$10)", "OpenCollar dims.py: Adafruit 1781 ~46 g", "est",
         "at volume: bare cells to a pack maker with UN38.3 reports"),
    Part("Voltaic P123 solar panel, 66 x 66 mm ETFE", "0.6 W on the roof", "top", 1, 14.00, 10.00, 14.4,
         "est (Adafruit 5856 lists it; DigiKey P123)", "Voltaic: 14.4 g", "pub",
         "Voc 7.04-7.28 V: above the L1's 5 V solar input (see checks)"),
    Part("Solar input clamp (5.1 V zener or TVS + series resistor)", "keeps the panel's open-circuit voltage off the L1",
         "top", 1, 0.50, 0.15, 0.5, "est", "est", "est"),
    Part("Top unit shell + lid, PA12 (MJF)", "sealed, light grey; strap channel underneath", "top", 1, 35.00, 15.00,
         72.0, "OpenPasture MANUFACTURING.md: $15-40 a shell set at a print service",
         "CAD cad/top-unit-v0: 71.5 cm3 x 1.01 g/cm3 (solid)", "est"),
    Part("Fasteners, inserts, O-ring, ePTFE vent", "M3 x 8 lid screws, heat-set inserts, 2 mm silicone cord, M6 vent",
         "top", 1, 6.00, 3.00, 15.0, "est (OpenCollar BOM lists the same parts)", "est", "est"),
    Part("Clamp bars, TPU 95A", "hold the strap in both units", "top", 2, 1.00, 0.30, 6.0, "est", "est", "est"),
    Part("Steel counterweight, 60 x 44 x 14 mm, zinc plated", "keeps the top unit on top", "bottom", 1, 5.00, 2.00, 290.0,
         "est (cut flat bar)", "7.85 g/cm3 x 37 cm3", "est"),
    Part("Counterweight cover, TPU 95A", "no bare steel against the jaw", "bottom", 1, 4.00, 1.50, 25.0, "est", "est",
         "est"),
    Part("Weaver nylon neck strap, 1-3/4 x 44 in", "the strap; bought, not printed", "strap", 1, 15.99, 9.00, 120.0,
         "Bomgaars $15.99 (sale), searched 2026-12-07", "no published mass", "meas"),
    Part("Breakaway link", "releases in a fence (all four US systems have one)", "strap", 1, 2.00, 0.80, 5.0, "est",
         "est", "est", "force not chosen: Arizona extension says it differs by vendor"),
]

# Not parts, but the cost of a finished collar (est, Claude).
ASSEMBLY_MIN = {"one": 90, "volume": 25}    # minutes: flash, solder 4 joints, fit, seal, test
LABOUR_USD_H = 30.0
YIELD = {"one": 1.0, "volume": 0.95}


def totals():
    out = {}
    for k, price in (("one", "usd_one"), ("volume", "usd_volume")):
        parts = sum(getattr(p, price) * p.qty for p in PARTS)
        labour = ASSEMBLY_MIN[k] / 60 * LABOUR_USD_H
        out[k] = {"parts": round(parts, 2), "labour": round(labour, 2),
                  "finished": round((parts + labour) / YIELD[k], 2)}
    mass = {w: sum(p.mass_g * p.qty for p in PARTS if p.where == w) for w in ("top", "bottom", "strap")}
    out["mass_g"] = {**{k: round(v) for k, v in mass.items()}, "total": round(sum(mass.values()))}
    out["unsourced_lines"] = sum(p.source != "pub" for p in PARTS)
    return out


def checks():
    """What the BOM itself says is wrong or open."""
    t = totals()
    m = t["mass_g"]
    return [
        ("Solar input over-voltage", "FAIL as bought",
         "Seeed wiki: solar input 5 V, 'do not exceed 5V'; the datasheet's block diagram marks the CN3165 charger "
         "'max 6v'. Every small Voltaic panel (P123, P124, the P124 OpenCollar uses) has Voc ~7.0-7.3 V. Needs the "
         "clamp line above, or a panel with Voc under 6 V."),
        ("No motion sensor on the board", "covered by the BOM",
         "The firmware's motion input (CollarHal::imu_moved) and collar-off detection need one: Grove LIS3DHTR."),
        ("Cue loudness", "OPEN",
         "The L1's buzzer (8506 passive) is sized for a handheld. A cow's ear, outdoors, in wind: requirement not set."),
        ("Counterweight vs top unit", "ok" if m["bottom"] >= 0.9 * m["top"] else "LOW",
         f"top {m['top']} g, bottom {m['bottom']} g. A bottom at least as heavy as the top keeps the panel and GPS up "
         "(the industry pattern: Nofence, OpenCollar V1-REQUIREMENTS)."),
        ("Total mass", "ok" if m["total"] <= 900 else "HEAVY",
         f"{m['total']} g with strap. Published: Nofence cattle ~1.4 kg (press), Nofence sheep 0.51 kg, Monil 0.71 kg."),
        ("Battery", "OPEN",
         "~22 Wh vs 20-70 Wh in the industry (Nofence 72 Wh). The ~46 mAh/day of firmware/docs/battery-estimate.md "
         "assumes 25 mA GPS and 1 h a day near a fence; the 3-zone always-on band makes a 4 ha paddock ~380-620 "
         "mAh/day of GPS alone (docs/research/collar-energy/). Measure first: bench-and-range-plan.md."),
        ("Unsourced numbers", f"{t['unsourced_lines']} of {len(PARTS)} lines",
         "est/meas lines need a quote or a scale before any price is promised."),
    ]


def main():
    t = totals()
    if "--json" in sys.argv:
        print(json.dumps({"searched": SEARCHED, "parts": [asdict(p) for p in PARTS], "totals": t,
                          "checks": checks()}, indent=2))
        return
    print(f"Fencecraft cattle collar v0 BOM (prices searched {SEARCHED}; est = estimate, meas = must measure)\n")
    print(f"{'Part':52} {'qty':>3} {'$ one':>7} {'$ @100':>7} {'g':>6}  src")
    for p in PARTS:
        print(f"{p.name[:52]:52} {p.qty:>3} {p.usd_one * p.qty:>7.2f} {p.usd_volume * p.qty:>7.2f} "
              f"{p.mass_g * p.qty:>6.0f}  {p.source}")
    for k, label in (("one", "buying one"), ("volume", "at ~100")):
        x = t[k]
        print(f"\n{label:>10}: parts ${x['parts']:.0f} + labour ${x['labour']:.0f} -> finished ${x['finished']:.0f}")
    m = t["mass_g"]
    print(f"\nmass: top {m['top']} g, counterweight {m['bottom']} g, strap {m['strap']} g, total {m['total']} g\n")
    for name, verdict, why in checks():
        print(f"- {name}: {verdict}. {why}")


if __name__ == "__main__":
    main()
