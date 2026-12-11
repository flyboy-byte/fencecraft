#!/usr/bin/env python3
"""Rev A bench board for pulse module A (CANDIDATE.md): placement, net classes, chain pre-routes, Freerouting, pours.

Owner 2026-12-08: "just make the pulse board ... figure out how to order it". A only (XFMR variant of gen_sch.py), plus
the bench parts (J2 header, J3 battery, D20 charged lamp). The output transformer is off board on wire pads (T2: P1 P2
S2 along the bottom edge); its hot secondary lead goes straight to electrode 1, never onto this board.

Clearance by voltage difference, IPC-2221B B2 external uncoated (as transcribed in gen_pcb.py; to confirm against the
standard): <=100 V 0.6 mm, 101-300 V 1.25 mm, 301-500 V 2.5 mm. Net voltages at 330 V (OV cut):
  HV  ~330 V: HV SEC SA SB SW DMPD           MV1 ~250 V: OV1 VS1 GF1 LC1
  MV2 ~165 V: TVM OV2 VS2 GF2 DM1 LC2        MV3 ~85 V: OV3 VS3 GF3 LC3      LV: the rest (<= ~40 V)
Routing (DSN) uses one clearance per class (HV 2.6, MV1/MV2 1.3, MV3 0.65, LV 0.25 mm); DRC uses the pairwise rules in
stimulus_a.kicad_dru, which also exempt the pads inside one footprint for parts rated by their maker for it (T1, Q4, Q8).
Usage: python3 gen/gen_board_a.py [--no-route]   (run gen/gen_sch.py first)
  -> board/stimulus_a.kicad_pcb (+ .kicad_pro, .kicad_dru), board/route.log
"""
import json, os, subprocess, sys, tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BOARD = os.path.join(ROOT, "board")
KICAD_FP = "/usr/share/kicad/footprints"
PROJ_FP = os.path.join(ROOT, "lib", "fencecraft.pretty")
FREEROUTING = os.path.expanduser("~/.local/share/freerouting/freerouting-2.5.0.jar")
W, H = 95.0, 83.0          # board, mm (75 -> 83 in round 1: a row for the J5 gate pad, J1 on the new edge)
OX, OY = 50.0, 50.0        # page offset
mm = pcbnew.FromMM

CLASSES = {   # name: (nets, routing clearance, track width)
    "HV": (["HV", "SEC", "SA", "SB", "SW", "DMPD"], 2.6, 0.8),
    "MV1": (["OV1", "VS1", "GF1", "LC1"], 1.3, 0.3),
    "MV2": (["TVM", "OV2", "VS2", "GF2", "DM1", "LC2"], 1.3, 0.3),
    "MV3": (["OV3", "VS3", "GF3", "LC3"], 0.65, 0.3),
    "PWR": (["VBAT", "VBAT_T1", "GND", "DRAIN", "SRC", "SCRK", "RET", "E2"], 0.25, 0.8),
}
# DRC minimum clearances between classes (IPC-2221B B2 by the voltage between them, see the docstring)
PAIR_MIN = {("HV", "LV"): 2.5, ("HV", "PWR"): 2.5, ("HV", "MV3"): 1.25, ("HV", "MV2"): 1.25, ("HV", "MV1"): 0.6,
            ("MV1", "LV"): 1.25, ("MV1", "PWR"): 1.25, ("MV1", "MV3"): 1.25, ("MV1", "MV2"): 0.6,
            ("MV2", "LV"): 1.25, ("MV2", "PWR"): 1.25, ("MV2", "MV3"): 0.6, ("MV3", "LV"): 0.6, ("MV3", "PWR"): 0.6}
EXEMPT = ["T1", "Q4", "Q8", "D3", "D4", "D5", "D6"]   # maker-rated spacing inside the part (flash transformer, 600 V SOT-23, DPAK SCR, 1 kV SMA/SMC)
NEAR = ["T1"]   # T1's secondary pads sit 0.78 mm (edge to edge) from its primary pads: HV copper leaving them can't clear 2.5 mm there

# Placement: ref -> (x, y, rotation deg), board mm from the top-left corner. Chains run right (HV end) to left.
PLACE = {
    # bench connectors (left edge) and the MCU cable (bottom edge, opening toward the edge)
    "J3": (11, 4, 0), "J2": (4, 12, 0), "J1": (16, 78, 0),
    # charger primary; T1's secondary pads face right (SA top, SB bottom)
    "C3": (18, 24.5, 0), "F1": (25.5, 24.5, 0), "C1": (31, 22, 0), "C2": (31, 25, 0),
    "T1": (36, 10, -90),
    "Q1": (30, 12, 0), "R3": (30, 16, 0), "R4": (25, 16, 0), "Q2": (25, 20, 0), "R2": (25, 12, 0), "U1": (20, 12, 0),
    "C4": (14, 9, 0), "R1": (14, 14, 0), "D1": (14, 17, 0),
    "D2": (31, 4, 0), "C5": (25, 4, 0), "R5": (20, 4, 0),
    # secondary polarity links as a square (SA top-left, SEC top-right, SB bottom-right, GND bottom-left): the four
    # links form one loop, so nothing crosses. Fit R200 + R201 (option A) or R202 + R203 (option B).
    "R202": (51, 5, 0), "R200": (45, 11, -90), "R201": (57, 11, 90), "R203": (51, 17, 180),
    "D3": (61, 3, 180), "D4": (51, 27, 180), "D5": (51, 33.5, 180), "D6": (47, 38.5, 0),
    "C6": (63, 16.5, 0), "C6B": (63, 37, 0),
    # chains (rot 180: pin 1, the high end, on the right)
    "R6": (58, 48, 180), "R7": (52.8, 48, 180), "R8": (47.6, 48, 180), "R9": (42.4, 48, 180),
    "R23": (58, 51, 180), "R24": (52.8, 51, 180), "R25": (47.6, 51, 180), "R26": (42.4, 51, 180),
    "R18": (58, 54, 180), "R19": (52.8, 54, 180), "R20": (47.6, 54, 180), "R21": (42.4, 54, 180),
    "R400": (58, 57, 180), "R410": (52.8, 57, 180), "R420": (47.6, 57, 180), "R430": (42.4, 57, 180),
    "R16": (56, 61.5, 180), "R17": (47, 61.5, 180), "Q4": (40.5, 61.5, 0),
    # low ends of the chains
    "R10": (36, 48, 0), "U2": (31, 48, 0), "C20": (27, 48, 90), "R12": (31, 44.5, 0), "Q3": (21, 48, 0),
    "R27": (36, 51, 0), "C11": (31, 51.5, 0),
    "D9": (35, 55, 0), "C10": (30, 55, 0), "Q5": (35, 64.5, 0), "R22": (30, 64.5, 0),
    "D20": (37, 57.5, 0),
    # output: SCR pins up, tab down onto P2; transformer pads on the bottom edge; shunt next to S2
    "T2": (66, 71, 0), "J4": (56, 71, 0), "J5": (76, 79.5, 0), "Q8": (76, 63, -90), "R35": (83, 57, 90), "R32": (71, 55, 0), "R33": (75, 55, 0), "C13": (75, 52.5, 0),
    "R36": (88, 63, 90), "R40": (92.5, 59, 90), "E2": (92.5, 51.5, 0),
    "D10": (71.5, 49, 0), "R37": (76, 49, 0), "C14": (79.8, 49, 0), "R38": (83.4, 49, 0), "D11": (87.9, 49, 0),
}
# GND pads the pours can't reach (walled in by HV clearance, or a tight SOT pin): a stub and a via to the B.Cu pour
GND_VIAS = [("D4", "2", -2.0, 0.0), ("Q4", "2", -1.3, 1.1), ("U2", "2", -1.3, 0.0), ("R10", "2", 0.0, 1.3)]
SKIP = {"T1B", "C4B"}   # second-source charger (not fitted): left off the bench board; long DRAIN/SEC runs otherwise
# Hand-routed HV copper, F.Cu: (net, points, width mm). Trunk at x 65.5 from D3 to T2 P1, under the film caps.
TRUNK = 65.5
HV_ROUTES = [
    ("SA", [(36.89, 8.5), (38.3, 7.1), (45, 7.1), (45, 8.04)], 0.6), ("SA", [(45, 8.04), (48.04, 5)], 0.6),
    ("SB", [(36.89, 11.5), (38.3, 12.9), (39.85, 12.9), (39.85, 22.5), (57, 22.5), (57, 13.96)], 0.6),
    ("SB", [(57, 13.96), (53.96, 17)], 0.6),
    ("GND", [(45, 13.96), (48.04, 17)], 0.6),
    ("SEC", [(53.96, 5), (57, 5), (57, 8.04)], 0.6), ("SEC", [(57, 5), (59, 3)], 0.6),
    ("HV", [(63, 3), (TRUNK, 3), (TRUNK, 69.5), (66, 71)], 1.5),
    ("HV", [(63, 16.5), (TRUNK, 16.5)], 1.5), ("HV", [(63, 37), (TRUNK, 37)], 1.5),
    ("HV", [(TRUNK, 27), (53.6, 27), (53.6, 33.5), (53.15, 33.5)], 0.8),
    ("HV", [(59.46, 48), (TRUNK, 48)], 0.6), ("HV", [(59.46, 51), (TRUNK, 51)], 0.6), ("HV", [(59.46, 54), (TRUNK, 54)], 0.6),
    ("HV", [(59.46, 57), (TRUNK, 57)], 0.6), ("HV", [(58.96, 61.5), (TRUNK, 61.5)], 0.6),
    ("TVM", [(48.85, 33.5), (44.85, 33.5), (44.85, 38.5)], 0.5),
    ("SW", [(76, 64.26), (76, 71)], 2.0),
    ("DMPD", [(44.04, 61.5), (41.44, 61.5)], 0.5),
    # T1 primary leaves left, away from the secondary pads (the router keeps 2.6 mm from those and can't reach them)
    ("VBAT_T1", [(35.11, 8.5), (33.0, 8.5)], 0.5), ("DRAIN", [(35.11, 11.5), (33.0, 11.5), (32.5, 12), (30.94, 12)], 0.5),
    ("DRAIN", [(33.0, 6.2), (33.0, 4.9)], 0.5),
    # dump gate: Q5 pin 3 to Q4 pin 1, leaving Q4 away from its drain (the router keeps 2.6 mm from DMPD and can't)
    ("DG", [(39.56, 60.55), (37.0, 60.55), (35.94, 61.6), (35.94, 64.5)], 0.3),
]
# (net, layer, points, width) on B.Cu, with vias at both ends
B_ROUTES = [("DRAIN", [(33.0, 11.5), (33.0, 6.2)], 0.5),
]
# Packed into regions (x0, y0, x1): ARM detect and the FIRE drive, in netlist order
REGIONS = {"B4": (8, 29, 38), "B7": (8, 37, 38)}


def load(fp):
    lib, name = fp.split(":")
    f = pcbnew.FootprintLoad(PROJ_FP if lib == "fencecraft" else os.path.join(KICAD_FP, lib + ".pretty"), name)
    if f is None: sys.exit(f"FAIL footprint {fp}")
    return f


def at(x, y): return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def courtyard(f):
    try:
        b = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
        if b.GetWidth() > 0: return b
    except Exception: pass
    return f.GetBoundingBox(False)


def build():
    d = json.load(open(os.path.join(HERE, "out", "netlist_XFMR.json")))
    board = pcbnew.BOARD()
    nets = {}

    def net(n):
        if n not in nets:
            ni = pcbnew.NETINFO_ITEM(board, n); board.Add(ni); nets[n] = ni
        return nets[n]

    fps, packq = {}, {"B4": [], "B7": []}
    for p in d["parts"]:
        if p["ref"] in SKIP: continue
        f = load(p["fp"]); f.SetReference(p["ref"]); f.SetValue(p["value"].split(" (")[0])
        board.Add(f); fps[p["ref"]] = f
        for pad in f.Pads():
            n = p["pins"].get(pad.GetNumber())
            if n and not n.startswith("NC_"): pad.SetNet(net(n))
        if p.get("dnf"):
            f.SetDNP(True); f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True)
            for pad in f.Pads():   # no solder paste on a part JLC leaves off
                ls = pad.GetLayerSet(); ls.RemoveLayer(pcbnew.F_Paste); pad.SetLayerSet(ls)
        if p["ref"] in PLACE:
            x, y, r = PLACE[p["ref"]]
            f.SetPosition(at(x, y)); f.SetOrientationDegrees(r)
        elif p["block"] in packq:
            packq[p["block"]].append(f)
        else:
            sys.exit(f"FAIL no place for {p['ref']} ({p['block']})")
    # shelf-pack the small blocks
    for blk, fl in packq.items():
        x0, y0, x1 = REGIONS[blk]; x, y, shelf = x0, y0, 0.0
        for f in fl:
            f.SetPosition(at(0, 0)); b = courtyard(f)
            w, h = pcbnew.ToMM(b.GetWidth()), pcbnew.ToMM(b.GetHeight())
            cx, cy = pcbnew.ToMM(b.GetCenter().x) - OX, pcbnew.ToMM(b.GetCenter().y) - OY
            if x + w > x1: x, y, shelf = x0, y + shelf + 0.6, 0.0
            f.SetPosition(at(x + w / 2 - cx, y + h / 2 - cy))
            x += w + 0.6; shelf = max(shelf, h)
    # mounting holes, outline
    for i, (x, y) in enumerate([(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]):
        h = load("MountingHole:MountingHole_3.2mm_M3"); h.SetReference(f"H{i+1}"); h.SetPosition(at(x, y))
        h.SetExcludedFromBOM(True); h.SetExcludedFromPosFiles(True); board.Add(h)
    pts = [(0, 0), (W, 0), (W, H), (0, H)]
    for (a, b), (c, e) in zip(pts, pts[1:] + pts[:1]):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(at(a, b)); s.SetEnd(at(c, e)); s.SetWidth(mm(0.1)); board.Add(s)
    # net classes
    ns = board.GetDesignSettings().m_NetSettings
    dflt = ns.GetDefaultNetclass(); dflt.SetClearance(mm(0.25)); dflt.SetTrackWidth(mm(0.3))
    dflt.SetViaDiameter(mm(0.7)); dflt.SetViaDrill(mm(0.35))
    for cname, (nl, clr, wid) in CLASSES.items():
        nc = pcbnew.NETCLASS(cname); nc.SetClearance(mm(clr)); nc.SetTrackWidth(mm(wid))
        nc.SetViaDiameter(mm(0.8 if cname in ("HV", "PWR") else 0.7)); nc.SetViaDrill(mm(0.4 if cname in ("HV", "PWR") else 0.35))
        ns.SetNetclass(cname, nc)
        for n in nl: ns.SetNetclassPatternAssignment(n, cname)
    ns.RecomputeEffectiveNetclasses()
    return board, fps, nets


def prerouted_chains(board, fps, nets):
    """Lock straight stubs between neighbouring chain resistors (same net, pads ~2 mm apart): the router's class
    clearance can't thread them, and they are the obvious route."""
    links = [("R6", "R7"), ("R7", "R8"), ("R8", "R9"), ("R23", "R24"), ("R24", "R25"), ("R25", "R26"),
             ("R18", "R19"), ("R19", "R20"), ("R20", "R21"), ("R400", "R410"), ("R410", "R420"), ("R420", "R430"),
             ("R16", "R17")]
    for a, b in links:
        pa = [p for p in fps[a].Pads() if p.GetNumber() == "2"][0]
        pb = [p for p in fps[b].Pads() if p.GetNumber() == "1"][0]
        if pa.GetNetname() != pb.GetNetname(): sys.exit(f"FAIL chain {a}-{b}: {pa.GetNetname()} vs {pb.GetNetname()}")
        t = pcbnew.PCB_TRACK(board); t.SetStart(pa.GetPosition()); t.SetEnd(pb.GetPosition())
        t.SetWidth(mm(0.4)); t.SetLayer(pcbnew.F_Cu); t.SetNet(pa.GetNet()); t.SetLocked(True); board.Add(t)


def hv_routes(board, nets):
    for n, pts, w in HV_ROUTES:
        for (a, b), (c, e) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board); t.SetStart(at(a, b)); t.SetEnd(at(c, e)); t.SetWidth(mm(w))
            t.SetLayer(pcbnew.F_Cu); t.SetNet(nets[n]); t.SetLocked(True); board.Add(t)


def b_routes(board, nets):
    for n, pts, w in B_ROUTES:
        for (a, b), (c, e) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board); t.SetStart(at(a, b)); t.SetEnd(at(c, e)); t.SetWidth(mm(w))
            t.SetLayer(pcbnew.B_Cu); t.SetNet(nets[n]); t.SetLocked(True); board.Add(t)
        for x, y in (pts[0], pts[-1]):
            v = pcbnew.PCB_VIA(board); v.SetPosition(at(x, y)); v.SetWidth(mm(0.7)); v.SetDrill(mm(0.35))
            v.SetNet(nets[n]); v.SetLocked(True); board.Add(v)


def gnd_vias(board, fps, nets):
    for ref, pn, dx, dy in GND_VIAS:
        pad = [p for p in fps[ref].Pads() if p.GetNumber() == pn][0]
        if pad.GetNetname() != "GND": sys.exit(f"FAIL {ref}.{pn} is {pad.GetNetname()}")
        a = pad.GetPosition(); b = pcbnew.VECTOR2I(a.x + mm(dx), a.y + mm(dy))
        t = pcbnew.PCB_TRACK(board); t.SetStart(a); t.SetEnd(b); t.SetWidth(mm(0.3)); t.SetLayer(pcbnew.F_Cu)
        t.SetNet(nets["GND"]); t.SetLocked(True); board.Add(t)
        v = pcbnew.PCB_VIA(board); v.SetPosition(b); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(nets["GND"])
        v.SetLocked(True); board.Add(v)


def project(path):
    """KiCad keeps net classes in the project file: write one so DRC (and a person opening KiCad) sees them."""
    classes = [dict(name="Default", clearance=0.25, track_width=0.3, via_diameter=0.7, via_drill=0.35, priority=2147483647)]
    for i, (c, (nl, clr, wid)) in enumerate(CLASSES.items()):
        classes.append(dict(name=c, clearance=clr, track_width=wid, via_diameter=0.8, via_drill=0.4, priority=i))
    pats = [dict(netclass=c, pattern=n) for c, (nl, _, _) in CLASSES.items() for n in nl]
    json.dump({"meta": {"filename": os.path.basename(path), "version": 3},
               "net_settings": {"classes": classes, "meta": {"version": 4}, "netclass_patterns": pats},
               "board": {"design_settings": {"rules": {"min_clearance": 0.2, "min_track_width": 0.2, "min_via_diameter": 0.6,
                                                         "min_through_hole_diameter": 0.3, "min_copper_edge_clearance": 0.5}}}},
              open(path, "w"), indent=1)


def rules():
    """DRC rules: pairwise class clearances, footprint-internal exemptions, JLC basics."""
    # LV = in none of the named classes. Not `A.NetClass == 'Default'`: in KiCad 10 every class also carries Default, so
    # that test matched HV and MV copper too, and the later MV3-LV rule (0.6 mm) overrode HV-MV3 and MV1-MV3 (1.25 mm).
    # Caught by checks/rules_fire.py, round 2 (2026-12-09).
    lv = "(" + " && ".join(f"!A.hasNetclass('{c}')" for c in CLASSES) + ")"
    cls = lambda c: lv if c == "LV" else f"A.hasNetclass('{c}')"
    out = ["(version 1)"]
    for (a, b), v in PAIR_MIN.items():
        ca, cb = cls(a), cls(b).replace("A.", "B.")
        out.append(f"(rule \"{a}-{b}\" (constraint clearance (min {v}mm)) (condition \"({ca} && {cb}) || ({ca.replace('A.', 'B.')} && {cb.replace('B.', 'A.')})\"))")
    # Same class, different nets: HV nets can be a full store apart (SEC swings to -43 V while HV is 312 V: 355 V), so
    # 2.5 mm; MV nets of one class sit at the same step of parallel chains (OV1 248, VS1 235, GF1 238, LC1 234 V: < 20 V
    # apart, ../archive/rev-a/bringup-a.md voltage map), so 0.6 mm. Before round 2 these pairs were checked only by accident (the LV bug).
    for c, v in (("HV", 2.5), ("MV1", 0.6), ("MV2", 0.6), ("MV3", 0.6)):
        out.append(f"(rule \"{c}-{c}\" (constraint clearance (min {v}mm)) (condition \"A.hasNetclass('{c}') && B.hasNetclass('{c}') && A.NetName != B.NetName\"))")
    # Exemptions cover only copper on the part's OWN nets inside its courtyard (its pads and the tracks leaving them),
    # never a foreign track passing through (round 2 F5: the first version exempted anything in the courtyard).
    # Never a zone either (sidewinderzz PR #117 S1, 2026-12-11): the GND pour intersects D4/D6/Q4's courtyards and is on
    # their own net, so it filled to 0.2 mm from their HV pads. Zones keep the class gaps.
    parts = {p["ref"]: p for p in json.load(open(os.path.join(HERE, "out", "netlist_XFMR.json")))["parts"]}
    own = lambda r, X: "(" + " || ".join(f"{X}.NetName == '{n}'" for n in sorted(set(parts[r]["pins"].values()))) + ")"
    for r in EXEMPT:
        out.append(f"(rule \"inside {r}\" (constraint clearance (min 0.2mm)) (condition \"A.intersectsCourtyard('{r}') && B.intersectsCourtyard('{r}') && {own(r, 'A')} && {own(r, 'B')} && A.Type != 'Zone' && B.Type != 'Zone'\"))")
    for r in NEAR:
        # the maker's own primary-to-secondary pad gap on T1 is 0.78 mm: HV copper next to it may come no closer than that
        out.append(f"(rule \"near {r}\" (constraint clearance (min 0.75mm)) (condition \"(A.intersectsCourtyard('{r}') || B.intersectsCourtyard('{r}')) && (A.hasNetclass('HV') || B.hasNetclass('HV')) && {own(r, 'A')} && {own(r, 'B')}\"))")
    out.append("(rule \"edge\" (constraint edge_clearance (min 0.5mm)))")
    return "\n".join(out) + "\n"


def route(board, td):
    dsn, ses = os.path.join(td, "b.dsn"), os.path.join(td, "b.ses")
    pcbnew.ExportSpecctraDSN(board, dsn)
    r = subprocess.run(["java", "-Djava.awt.headless=true", "-jar", FREEROUTING, "-de", dsn, "-do", ses, "-mp", "40",
                        "--gui.enabled=false", "--router.automatic_neckdown=false"], capture_output=True, text=True, timeout=1800)
    open(os.path.join(BOARD, "route.log"), "w").write(r.stdout + r.stderr)
    if not os.path.exists(ses) or os.path.getsize(ses) < 100: sys.exit("FAIL freerouting wrote no session")
    pcbnew.ImportSpecctraSES(board, ses)
    print("freerouting:", "\n".join((r.stdout + r.stderr).splitlines()[-3:]))


STITCHED = []


def prune(board):
    """Router leftovers: a signal via joined on fewer than two layers, and the stub track that only fed it."""
    for _ in range(3):
        tracks = [t for t in board.GetTracks() if t.Type() in (pcbnew.PCB_TRACE_T, pcbnew.PCB_ARC_T)]
        gone = []
        for v in [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and not t.IsLocked() and t.GetNetname() != "GND"]:
            p, n = v.GetPosition(), v.GetNetname()
            r = v.GetWidth(pcbnew.F_Cu) // 2
            near = lambda q: (q.x - p.x) ** 2 + (q.y - p.y) ** 2 <= r * r
            layers = {t.GetLayer() for t in tracks if t.GetNetname() == n and (near(t.GetStart()) or near(t.GetEnd()) or t.HitTest(p))}
            layers |= {l for f in board.GetFootprints() for pad in f.Pads() if pad.GetNetname() == n and pad.HitTest(p)
                       for l in (pcbnew.F_Cu, pcbnew.B_Cu) if pad.IsOnLayer(l)}
            if len(layers) < 2: gone.append(v)
        # a track end that touches no pad, via or other track of its net
        items = list(board.GetTracks())
        pads = [pad for f in board.GetFootprints() for pad in f.Pads()]
        for t in tracks:
            if t.IsLocked() or t in gone: continue
            n = t.GetNetname()
            def touched(q, t=t, n=n):
                return any(o is not t and o not in gone and o.GetNetname() == n and o.HitTest(q, 1000) for o in items) or \
                       any(pad.GetNetname() == n and pad.HitTest(q) and pad.IsOnLayer(t.GetLayer()) for pad in pads)
            if not touched(t.GetStart()) or not touched(t.GetEnd()):
                if n != "GND": gone.append(t)
        for v in gone: board.Remove(v)
        if not gone: break
        print("pruned dangling vias/stubs:", len(gone))


def stitch(board, nets, pitch=4.0, r=0.3):
    """GND vias on a grid wherever they keep every rule (HV/MV class gaps, holes, edge, SMD pads): ties the two pours."""
    gap = {n: PAIR_MIN[(c, "PWR")] for c, (nl, _, _) in CLASSES.items() if (c, "PWR") in PAIR_MIN for n in nl}
    items = [p for f in board.GetFootprints() for p in f.Pads()] + list(board.GetTracks())
    n = 0
    for i in range(int(W / pitch)):
        for j in range(int(H / pitch)):
            x, y = 2.5 + i * pitch, 2.5 + j * pitch
            if not (1.5 < x < W - 1.5 and 1.5 < y < H - 1.5): continue
            c = at(x, y); ok = True
            for it in items:
                nn = it.GetNetname()
                smd = it.Type() == pcbnew.PCB_PAD_T and it.GetAttribute() == pcbnew.PAD_ATTRIB_SMD
                if nn == "GND" and not smd and it.Type() != pcbnew.PCB_VIA_T: continue
                g = gap.get(nn, 0.3) + r + 0.05
                if nn == "" and it.Type() == pcbnew.PCB_PAD_T: g = 1.0 + r   # mounting holes
                if it.HitTest(c, mm(g)): ok = False; break
            if not ok: continue
            v = pcbnew.PCB_VIA(board); v.SetPosition(c); v.SetWidth(mm(2 * r)); v.SetDrill(mm(0.3)); v.SetNet(nets["GND"])
            board.Add(v); items.append(v); STITCHED.append(v); n += 1
    print("stitch vias:", n)


SILK = [  # (text, x, y, height mm): terminal numbers and names for wiring (skill rule 4), and the warning
    ("1 VBAT", 6.3, 12, 0.8), ("2 GND", 6.3, 14.54, 0.8), ("3 ARM", 6.3, 17.08, 0.8), ("4 FIRE", 6.3, 19.62, 0.8),
    ("5 VCAP", 6.3, 22.16, 0.8), ("6 HIT", 6.3, 24.7, 0.8),
    ("1+ 2-", 7.9, 7.4, 0.8), ("J1: collar cable, pins as J2", 16, 71.6, 0.8),
    ("P1", 61.6, 73.6, 1.0), ("P2", 79.6, 73.6, 1.0), ("S2", 89.6, 73.6, 1.0),
    ("DANGER 345 V - store stays charged", 46, 76.6, 1.0), ("Fencecraft pulse A rev A - bench only, not for animals", 46, 78.6, 0.8),
    ("T2 off board: P1 P2 primary, S2 secondary return", 46, 80.4, 0.8),
    ("GND", 56, 74.4, 0.9), ("BLEED: resistor GND-P1", 45.5, 67.4, 0.8), ("SCR G", 71.4, 79.5, 0.9),
]
FULL = [("R35", "2"), ("R35", "1")]   # pulse primary return: solid to the pour, no spokes


def silk(board):
    for txt, x, y, h in SILK:
        t = pcbnew.PCB_TEXT(board); t.SetText(txt); t.SetPosition(at(x, y)); t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); t.SetTextThickness(mm(h * 0.15))
        if txt[0].isdigit(): t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        board.Add(t)


def pours(board, nets):
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(nets["GND"]); z.SetLocalClearance(mm(0.3))
        z.SetMinThickness(mm(0.25)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); z.SetThermalReliefSpokeWidth(mm(0.8))
        o = z.Outline(); o.NewOutline()
        for x, y in [(0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5)]: o.Append(at(x, y).x, at(x, y).y)
        board.Add(z)
    for f in board.GetFootprints():
        for pad in f.Pads():
            if (f.GetReference(), pad.GetNumber()) in FULL: pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # a stitch via must land in the GND fill on both layers, or it's a dangling via: drop those and fill again
    fills = [z for z in board.Zones() if z.GetNetname() == "GND"]
    drop = [t for t in STITCHED if not all(any(z.GetLayer() == l and z.GetFilledPolysList(l).Contains(t.GetPosition()) for z in fills)
                        for l in (pcbnew.F_Cu, pcbnew.B_Cu))]
    for v in drop: board.Remove(v)
    if drop: pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    print("stitch vias dropped (not in both fills):", len(drop))


def drc_counts(path):
    with tempfile.TemporaryDirectory() as td:
        j = os.path.join(td, "d.json")
        subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "-o", j, path], capture_output=True)
        d = json.load(open(j))
    return sum(v["severity"] == "error" for v in d["violations"]), len(d["unconnected_items"])


def main():
    """Freerouting differs run to run: try up to 4 times, keep the first with 0 DRC errors and 0 unconnected."""
    path = os.path.join(BOARD, "stimulus_a.kicad_pcb")
    for attempt in range(1, 5):
        STITCHED.clear()
        one()
        if "--no-route" in sys.argv: return
        e, u = drc_counts(path)
        print(f"attempt {attempt}: {e} DRC errors, {u} unconnected")
        if e == 0 and u == 0: return
    sys.exit("FAIL: no clean route in 4 attempts; the last one is on disk")


def one():
    os.makedirs(BOARD, exist_ok=True)
    board, fps, nets = build()
    prerouted_chains(board, fps, nets)
    hv_routes(board, nets)
    gnd_vias(board, fps, nets)
    b_routes(board, nets)
    silk(board)
    path = os.path.join(BOARD, "stimulus_a.kicad_pcb")
    project(path.replace(".kicad_pcb", ".kicad_pro"))
    open(os.path.join(BOARD, "stimulus_a.kicad_dru"), "w").write(rules())
    if "--no-route" not in sys.argv:
        with tempfile.TemporaryDirectory() as td: route(board, td)
        board.Save(path)
        sys.path.insert(0, os.path.join(ROOT, "checks")); import finish_routes
        finish_routes.CLEAR = 0.3   # this board's default rule is 0.25 mm (the module assumes 0.2)
        finish_routes.CLEAR_BY_NET = {n: PAIR_MIN[(c, "LV")] for c, (nl, _, _) in CLASSES.items() if (c, "LV") in PAIR_MIN for n in nl}
        finish_routes.finish(board, path)   # what the router left (DRC lists them); HV/MV nets keep their class gap to LV
        prune(board)
        stitch(board, nets)
        pours(board, nets)
        board.Save(path)
        drc_prune(board, path)
    board.Save(path)
    print("wrote", path)


def drc_prune(board, path):
    """KiCad's own DRC names the leftovers prune() misses (a stub that ends a hair off its neighbour): drop them."""
    for _ in range(3):
        with tempfile.TemporaryDirectory() as td:
            j = os.path.join(td, "d.json")
            subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "-o", j, path], capture_output=True)
            d = json.load(open(j))
        ids = {i["uuid"] for v in d["violations"] if v["type"] in ("track_dangling", "via_dangling") for i in v["items"]}
        gone = [t for t in board.GetTracks() if t.m_Uuid.AsString() in ids and not t.IsLocked()]
        if not gone: return
        before = len(d["unconnected_items"])
        for t in gone: board.Remove(t)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        board.Save(path)
        # Guard (2026-12-09): DRC can call a piece of a real route "dangling" (the ARM route lost 5 pieces in a cascade over
        # three passes and left J1 unconnected). If a removal breaks a connection, put the pieces back and stop.
        if drc_counts(path)[1] > before:
            for t in gone: board.Add(t)
            pcbnew.ZONE_FILLER(board).Fill(board.Zones())
            board.Save(path)
            print("DRC-prune undone: it would break a connection;", len(gone), "pieces kept")
            return
        print("DRC-pruned:", len(gone))


if __name__ == "__main__":
    main()
