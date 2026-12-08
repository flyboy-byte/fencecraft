#!/usr/bin/env python3
"""First board: every variant's footprints on one PCB (owner #116 k), zoned by voltage, unrouted. Data, not a layout.

What it answers: how big the all-variant board is, and how big each single-variant board would be, once parts are
packed and the high-voltage gaps are in. Placement is a shelf packer, not a design: routing, thermal and loop-area
care come later (pcb-design skill). Courtyards from the KiCad libraries via pcbnew.

Zones (block -> zone; voltages from BLOCKS.md and the sims):
  LV    B1 B2 B4 B7 B8 B11   battery side, gate drive, sense (<= ~60 V; the flyback secondary is in B2/B3 at 312 V,
                              placed in the LV zone's edge for now: a known simplification)
  HV    B3 B5 B6 B9 B9-Direct the 312 V store, dump, divider, output SCR, electrodes
  one zone per output variant: B9-Hybrid, B9-Split (312-624 V), B9-Marx and B9-CW (kV)
Gaps between zones, IPC-2221B Table 6-1 as transcribed by Altair (help.altair.com Pollex "IPC Material"; other
transcriptions disagree, see BLOCKS.md; to confirm against the standard): B2 external uncoated 2.5 mm for 301-500 V
+0.005 mm/V above 500 V; B4 external coated 0.8 mm +0.00305 mm/V. Used here, uncoated (the conservative case):
  LV <-> HV 2.5 mm; 624 V zone 3.1 mm; Marx/CW zones (3.5 kV peak) 17.5 mm; hybrid zone (5.4 kV open air, sim) 27 mm.
  Coated: 0.8 / 1.2 / 10 / 15.7 mm. A/F's 21-24 kV secondary lead is off the board (gen_sch.py E1, T2, T5).
Usage: python3 gen/gen_pcb.py   (run gen/gen_sch.py first) -> gen/out/stimulus_all.kicad_pcb, gen/out/board_size.json
"""
import glob, json, os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
KICAD_FP = "/usr/share/kicad/footprints"
PROJ_FP = os.path.join(HERE, "..", "lib", "fencecraft.pretty")
ZONE = {"B1": "LV", "B2": "LV", "B4": "LV", "B7": "LV", "B8": "LV", "B11": "LV",
        "B3": "HV", "B5": "HV", "B6": "HV", "B9": "HV", "B9-Direct": "HV",
        "B9-Hybrid": "HYBRID", "B9-Split": "SPLIT", "B9-Marx": "MARX", "B9-CW": "CW"}
GAP_UNCOATED = {"LV": 2.5, "HV": 2.5, "HYBRID": 27.0, "SPLIT": 3.1, "MARX": 17.5, "CW": 17.5}   # mm around each zone
GAP_COATED = {"LV": 0.8, "HV": 0.8, "HYBRID": 15.7, "SPLIT": 1.2, "MARX": 10.0, "CW": 10.0}
VARIANT_ZONES = {"XFMR": [], "DIRECT": [], "HYBRID": ["HYBRID"], "SPLIT": ["SPLIT"], "MARX": ["MARX"], "CW": ["CW"], "MARXE": ["MARX"]}
WIDTH = 60.0       # mm, zone packing width (a collar board strip; INF, to compare variants, not a requirement)
SPACE = 0.5        # mm between courtyards inside a zone
mm = pcbnew.FromMM


def load(fp):
    lib, name = fp.split(":")
    path = PROJ_FP if lib == "fencecraft" else os.path.join(KICAD_FP, lib + ".pretty")
    f = pcbnew.FootprintLoad(path, name)
    if f is None: sys.exit(f"FAIL footprint {fp} not found")
    return f


def bbox(f):
    try:
        b = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
        if b.GetWidth() > 0: return b
    except Exception: pass
    return f.GetBoundingBox(False)


def pack(items, x0, y0, place=True):
    """shelf-pack (footprint, w, h, dx, dy) into WIDTH; returns height used"""
    x = y = shelf = 0.0
    for f, w, h, dx, dy in sorted(items, key=lambda t: -t[2]):
        if x + w > WIDTH and x > 0: x, y, shelf = 0.0, y + shelf + SPACE, 0.0
        if place: f.SetPosition(pcbnew.VECTOR2I(mm(x0 + x + dx), mm(y0 + y + dy)))
        x += w + SPACE; shelf = max(shelf, h)
    return y + shelf


def main():
    union, members = {}, {}
    for f in sorted(glob.glob(os.path.join(OUT, "netlist_*.json"))):
        d = json.load(open(f))
        members[d["variant"]] = {p["ref"] for p in d["parts"] if not p["dnf"]}
        for p in d["parts"]:
            union.setdefault(p["ref"], p)
    board = pcbnew.BOARD()
    nets = {}
    zones = {}
    for ref, p in sorted(union.items()):
        f = load(p["fp"])
        f.SetReference(ref); f.SetValue(p["value"])
        board.Add(f)
        for pad in f.Pads():
            n = p["pins"].get(pad.GetNumber())
            if n is None: continue
            if n not in nets:
                nets[n] = pcbnew.NETINFO_ITEM(board, n); board.Add(nets[n])
            pad.SetNet(nets[n])
        b = bbox(f)
        w, h = pcbnew.ToMM(b.GetWidth()), pcbnew.ToMM(b.GetHeight())
        dx, dy = pcbnew.ToMM(f.GetPosition().x - b.GetLeft()), pcbnew.ToMM(f.GetPosition().y - b.GetTop())
        zones.setdefault(ZONE[p["block"]], []).append((f, w, h, dx, dy))
    order = ["LV", "HV", "HYBRID", "SPLIT", "MARX", "CW"]
    y, heights = 0.0, {}
    for i, z in enumerate(order):
        if i: y += max(GAP_UNCOATED[z], GAP_UNCOATED[order[i - 1]])
        heights[z] = pack(zones[z], 0.0, y)
        y += heights[z]
    edge = 1.0   # copper-to-edge margin
    rect = pcbnew.PCB_SHAPE(board); rect.SetShape(pcbnew.SHAPE_T_RECT)
    rect.SetStart(pcbnew.VECTOR2I(mm(-edge), mm(-edge))); rect.SetEnd(pcbnew.VECTOR2I(mm(WIDTH + edge), mm(y + edge)))
    rect.SetLayer(pcbnew.Edge_Cuts); rect.SetWidth(mm(0.1)); board.Add(rect)
    path = os.path.join(OUT, "stimulus_all.kicad_pcb")
    board.Save(path)

    def size(zs, gaps, refs=None):
        hs = {z: (heights[z] if refs is None else pack([t for t in zones[z] if t[0].GetReference() in refs], 0, 0, False)) for z in zs}
        zs = [z for z in zs if hs[z] > 0]
        h = sum(hs.values()) + sum(max(gaps[a], gaps[b]) for a, b in zip(zs, zs[1:]))
        return round(WIDTH + 2 * edge), round(h + 2 * edge)
    res = {"all variants": dict(uncoated=size(order, GAP_UNCOATED), coated=size(order, GAP_COATED))}
    for v, extra in VARIANT_ZONES.items():   # one variant alone: only its fitted parts, packed again
        zs = ["LV", "HV"] + extra
        res[v] = dict(uncoated=size(zs, GAP_UNCOATED, members[v]), coated=size(zs, GAP_COATED, members[v]))
    res["zone heights mm"] = {z: round(h, 1) for z, h in heights.items()}
    json.dump(res, open(os.path.join(OUT, "board_size.json"), "w"), indent=1)
    print(f"wrote {path}: {len(union)} footprints, {len(nets)} nets")
    print(f"{'board':>13}  uncoated W x H mm   coated W x H mm   (W fixed at {WIDTH + 2 * edge:.0f} mm)")
    for k, r in res.items():
        if k.startswith("zone"): continue
        (wu, hu), (wc, hc) = r["uncoated"], r["coated"]
        print(f"{k:>13}  {wu} x {hu} = {wu * hu / 100:.0f} cm2      {wc} x {hc} = {wc * hc / 100:.0f} cm2")
    print("zone heights:", res["zone heights mm"])


if __name__ == "__main__":
    main()
