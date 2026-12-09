#!/usr/bin/env python3
"""Module numbers per output variant, from gen/gen_sch.py's netlists: data for business decisions, not a choice.

Per variant (fitted parts only; DNF options excluded):
  parts, unique part lines (each extended part line costs a JLC loading fee per order), through-hole parts (hand or
  selective soldering), off-board magnetics, footprint courtyard area (KiCad library files; a floor for board area:
  HV spacing comes on top), parts cost at 1 and 100 boards, and stock depth: how many boards today's JLC stock of
  each looked-up part covers (the smallest is the limit).
Sources: LCSC prices and stock from jlc_get_parts, snapshot 2026-12-08 (KNOWN below). Parts without an LCSC number yet
are priced from EST, Claude's estimates by footprint class (INF); totals say how much of the cost is estimated.
JLC loading fee: ~$1.50-3 per extended part line per order (pcb-design skill, reported, unchecked): $3 used, on every
line, so fees are an upper bound (basic parts carry none; most generic passives are basic).
Usage: python3 gen/module_metrics.py   (run gen/gen_sch.py first)
"""
import json, os, re, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
KICAD_FP = "/usr/share/kicad/footprints"
PROJ_FP = os.path.join(HERE, "..", "lib", "fencecraft.pretty")
# lcsc: (price at 1, price at 100, stock), jlc_get_parts 2026-12-08
KNOWN = {"C249001": (0.961, 0.642, 641), "C7420347": (0.033, 0.030, 32898), "C106335": (0.080, 0.064, 31403),
         "C2869832": (0.391, 0.311, 82882), "C41376104": (0.045, 0.036, 28505), "C154890": (0.126, 0.101, 42733),
         "C52033501": (0.047, 0.037, 23077), "C967628": (0.204, 0.167, 22431), "C3014301": (0.214, 0.167, 24909),
         "C47279112": (0.088, 0.071, 793), "C53446704": (0.111, 0.089, 7433), "C2075262": (0.506, 0.405, 904), "C52766632": (1.94, 1.27, 998), "C105923": (0.034, 0.027, 4046), "C783491": (0.058, 0.046, 3064), "C52098145": (0.045, 0.035, 2973),
         "C42421636": (0.391, 0.303, 1367), "C47546": (0.018, 0.014, 508592),
         "C47279143": (0.871, 0.534, 131), "C55250713": (0.850, 0.850, 1390), "C47279117": (0.457, 0.457, 90)}   # films: 100-qty price not looked up, 1-qty used
# generics (jlc_search snapshot 2026-12-08, 1-piece price; 100-piece taken as 0.8 x, INF)
for _l, _p, _st in [("C2907567", .0218, 273624), ("C2960832", .0439, 60729), ("C2907360", .0064, 100330), ("C3013238", .005, 28573),
                    ("C2999533", .0045, 18929), ("C488718", .0048, 5045), ("C4410", .0047, 1874062), ("C17902", .0055, 2011978),
                    ("C2907375", .004, 337271), ("C54315", .0354, 43348), ("C17408", .0032, 5244567), ("C149504", .0035, 3029324),
                    ("C17414", .0031, 39878518), ("C17514", .003, 1674768), ("C17513", .0028, 34994464), ("C17520", .0035, 2548603),
                    ("C17561", .0047, 829902), ("C17556", .0029, 359336), ("C17675", .0052, 327968), ("C17714", .0027, 695839),
                    ("C17713", .0036, 1355245), ("C2933440", .0028, 22421), ("C49678", .0138, 16609867), ("C1710", .0066, 2734953),
                    ("C46653", .011, 1226070), ("C28323", .028, 3768532), ("C62774", .0092, 619052), ("C107137", .0116, 78936),
                    ("C45783", .0924, 4143879), ("C46550458", .183, 66204), ("C47279082", .0582, 900), ("C47279025", .2075, 1369),
                    ("C412437", .013, 1525996), ("C7502705", .0082, 102430), ("C19077412", .0179, 436255), ("C19077395", .0118, 387042),
                    ("C20526", .0103, 3621538), ("C133065", .2611, 26575), ("C506575", .5895, 8246), ("C17802", .0028, 456189), ("C2150", .0147, 2704698), ("C17710", .0041, 1459652), ("C3025164", .0389, 1196532)]:
    KNOWN[_l] = (_p, _p * 0.8, _st)
EST = {"R_0805": 0.003, "R_1206": 0.005, "R_2512": 0.03, "C_0805": 0.01, "C_1206": 0.02, "CP_Elec": 0.20, "SOT-23": 0.02,
       "D_SOD-123": 0.01, "D_SMA": 0.02, "D_SMB": 0.05, "C_Rect": 0.12, "JST_GH": 0.25, "CP_Radial": 0.08}
FEE = 3.0


def _blocks(txt, head):
    """top-level s-expression blocks starting with `(head`, matched by brackets (KiCad files span lines)."""
    out, i = [], 0
    while True:
        i = txt.find("(" + head, i)
        if i < 0: return out
        depth, j = 0, i
        while True:
            depth += {"(": 1, ")": -1}.get(txt[j], 0); j += 1
            if depth == 0: break
        out.append(txt[i:j]); i = j


def courtyard(fp):
    """bounding-box area of the F.CrtYd shapes, mm^2"""
    lib, name = fp.split(":")
    path = os.path.join(PROJ_FP if lib == "fencecraft" else os.path.join(KICAD_FP, lib + ".pretty"), name + ".kicad_mod")
    txt = open(path).read()
    xs, ys = [], []
    for b in _blocks(txt, "fp_"):
        if '"F.CrtYd"' not in b: continue
        for a, c in re.findall(r'\((?:start|end|xy|center|mid) ([-\d.]+) ([-\d.]+)\)', b):
            xs.append(float(a)); ys.append(float(c))
    return (max(xs) - min(xs)) * (max(ys) - min(ys)) if xs else 0.0


def est(fp):
    return next((v for k, v in EST.items() if k in fp), 0.05)


def main():
    rows = {}
    cy = {}
    for f in sorted(os.listdir(OUT)):
        m = re.match(r"netlist_(\w+)\.json", f)
        if not m: continue
        v = m.group(1)
        parts = [p for p in json.load(open(os.path.join(OUT, f)))["parts"] if not p["dnf"]]
        lines = Counter((p["value"], p["fp"]) for p in parts)
        tht = sum("THT" in p["fp"] or "DIP" in p["fp"] or "HV_Wire" in p["fp"] for p in parts)
        offb = [p["ref"] for p in parts if "off board" in p["value"]]
        area = 0.0
        for p in parts:
            cy.setdefault(p["fp"], courtyard(p["fp"]))
            area += cy[p["fp"]]
        c1 = c100 = c_est = 0.0
        depth = {}
        per_board = Counter(p["lcsc"] for p in parts if p["lcsc"])
        for p in parts:
            if p["lcsc"] in KNOWN:
                a, b, _ = KNOWN[p["lcsc"]]; c1 += a; c100 += b
            elif "off board" not in p["value"] and p["value"] not in ("0",):
                e = est(p["fp"]); c1 += e; c100 += e * 0.8; c_est += e
        for l, n in per_board.items():
            if l in KNOWN: depth[l] = KNOWN[l][2] // n
        lim = min(depth.items(), key=lambda kv: kv[1]) if depth else ("-", 0)
        rows[v] = dict(parts=len(parts), lines=len(lines), tht=tht, offboard=offb, area_mm2=round(area),
                       cost_1=round(c1, 2), cost_100=round(c100, 2), cost_estimated=round(c_est, 2),
                       fees_per_order=FEE * len(lines), stock_limit=f"{lim[1]} boards ({lim[0]})")
    print(f"{'variant':>7} {'parts':>5} {'lines':>5} {'THT':>4} {'area mm2':>8} {'$ @1':>6} {'$ @100':>6} {'of it est.':>10} {'fees/order':>10}  stock limit / off-board")
    for v, r in rows.items():
        print(f"{v:>7} {r['parts']:5d} {r['lines']:5d} {r['tht']:4d} {r['area_mm2']:8d} {r['cost_1']:6.2f} {r['cost_100']:6.2f} {r['cost_estimated']:10.2f} {r['fees_per_order']:10.0f}  {r['stock_limit']}; {', '.join(r['offboard']) or '-'}")
    json.dump(rows, open(os.path.join(OUT, "module_metrics.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
