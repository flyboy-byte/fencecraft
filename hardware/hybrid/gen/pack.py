#!/usr/bin/env python3
"""Board size estimate for the hybrid board: real footprints shelf-packed by voltage zone, unrouted. Data, not a layout.

Adapted 2026-12-12 from the v1 room's gen/gen_pcb.py (same packer, same 60 mm strip so the numbers compare with v1's
62 x 53 mm transformer board). Two layouts:
  kv_on_board  the 20 diodes of the two kV strings on the board, behind a gap for the 7.7 kV open-air trigger peak
               (sim/hybrid.py). IPC-2221B B2 uncoated 2.5 mm + 0.005 mm/V above 500 V = 38.5 mm; B4 coated
               0.8 + 0.00305 mm/V = 22.8 mm (Altair transcription, as v1; confirm against the standard)
  kv_in_head   the strings move into the potted trigger head with the coil (off board, like v1's T2): the board then
               carries nothing above the 312 V store (442 V fault ceiling), so one 2.5 / 0.8 mm gap LV <-> HV
Usage: python3 gen/pack.py   (run gen/netlist.py first) -> gen/out/size.json, gen/out/hybrid_packed.kicad_pcb
"""
import json, os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
KICAD_FP = "/usr/share/kicad/footprints"
PROJ_FP = os.path.join(HERE, "..", "lib", "hybrid.pretty")
ZONE = {"B1": "LV", "B2": "LV", "B4": "LV", "B7": "LV", "B8": "LV", "B11": "LV",
        "B3": "HV", "B5": "HV", "B6": "HV", "B9": "HV", "B9-Direct": "HV", "B9-Store": "HV", "B9-Hybrid": "HV"}
WIDTH, SPACE, EDGE = 60.0, 0.5, 1.0
mm = pcbnew.FromMM


def load(fp):
    lib, name = fp.split(":")
    f = pcbnew.FootprintLoad(PROJ_FP if lib == "hybrid" else os.path.join(KICAD_FP, lib + ".pretty"), name)
    if f is None: sys.exit(f"FAIL footprint {fp} not found")
    return f


def bbox(f):
    try:
        b = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
        if b.GetWidth() > 0: return b
    except Exception: pass
    return f.GetBoundingBox(False)


def pack(items, x0, y0, place=True):
    x = y = shelf = 0.0
    for f, w, h, dx, dy in sorted(items, key=lambda t: -t[2]):
        if x + w > WIDTH and x > 0: x, y, shelf = 0.0, y + shelf + SPACE, 0.0
        if place: f.SetPosition(pcbnew.VECTOR2I(mm(x0 + x + dx), mm(y0 + y + dy)))
        x += w + SPACE; shelf = max(shelf, h)
    return y + shelf


def main():
    d = json.load(open(os.path.join(OUT, "netlist.json")))
    board, zones = pcbnew.BOARD(), {}
    for p in d["parts"]:
        if p["dnf"]: continue
        f = load(p["fp"]); f.SetReference(p["ref"]); f.SetValue(p["value"]); board.Add(f)
        b = bbox(f)
        item = (f, pcbnew.ToMM(b.GetWidth()), pcbnew.ToMM(b.GetHeight()),
                pcbnew.ToMM(f.GetPosition().x - b.GetLeft()), pcbnew.ToMM(f.GetPosition().y - b.GetTop()))
        kv = p["ref"].startswith(("DH", "DT")) or p["ref"] in ("T3", "E1")
        zones.setdefault("KV" if kv else ZONE[p["block"]], []).append(item)
    h = {z: pack(items, 0, 0, place=False) for z, items in zones.items()}
    res = {}
    for name, zs, gaps in (("kv_on_board", ["LV", "HV", "KV"], {"uncoated": [2.5, 38.5], "coated": [0.8, 22.8]}),
                           ("kv_in_head", ["LV", "HV"], {"uncoated": [2.5], "coated": [0.8]})):
        res[name] = {}
        for coat, g in gaps.items():
            height = sum(h[z] for z in zs) + sum(g) + 2 * EDGE
            res[name][coat] = [round(WIDTH + 2 * EDGE), round(height)]
    y = 0.0
    for i, z in enumerate(["LV", "HV", "KV"]):
        if i: y += [2.5, 38.5][i - 1]
        pack(zones[z], 0, y); y += h[z]
    board.Save(os.path.join(OUT, "hybrid_packed.kicad_pcb"))
    tallest = max((p for p in d["parts"] if not p["dnf"]), key=lambda p: {"ELEC10": 12.5}.get(p["fp"].split(":")[-1], 0))
    res["zone heights mm"] = {z: round(v, 1) for z, v in h.items()}
    res["tallest on board"] = "C15 10 uF electrolytic, 12.5 mm (13.5 mm seated, FOLLON listing); C16 film ~12 mm (JURCC C3 case, INF)"
    json.dump(res, open(os.path.join(OUT, "size.json"), "w"), indent=1)
    for k in ("kv_on_board", "kv_in_head"):
        (wu, hu), (wc, hc) = res[k]["uncoated"], res[k]["coated"]
        print(f"{k:>12}: uncoated {wu} x {hu} mm ({wu * hu / 100:.0f} cm2), coated {wc} x {hc} mm ({wc * hc / 100:.0f} cm2)")
    print("zone heights:", res["zone heights mm"])


if __name__ == "__main__":
    main()
