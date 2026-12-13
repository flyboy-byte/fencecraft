#!/usr/bin/env python3
"""Hybrid trigger head board (research, #143): the kV end, potted with the trigger coil. PROPOSED (Claude), never ordered.

Six things on it: the 4-wire link from the main board (H1 HV, H2 T+, H3 T-, H4 GND), the coil's four leads, the two
CL04-12 12 kV diodes and the electrode-1 pad. Placed and routed by hand here (straight runs, no autorouter).

Voltages (sim/hybrid.py): OUT and the coil's secondary (TS) reach 7.7 kV into open air; everything else is the main
board's (<= 442 V worst case). The board keeps the kV pair 22.8 mm from all other copper: IPC-2221B B4 (external,
coated) 0.8 mm + 0.00305 mm/V at 7.4 kV, Altair's transcription (as v1; confirm against the standard). Potting is
better than coating; nothing here relies on that.

Layout (board mm from the top-left; the low end at the bottom):
  bottom row     link pads H1..H4 (10 mm pitch), coil primary and secondary-ground pads right above their link pads
  left column    DH1, upright: anode (HVL) at the low end, cathode (OUT) 30 mm up
  top            DT1 across the top: cathode (OUT) meets DH1's, anode (TS) at the coil's secondary lead; E1 pad
The coil (size not published, INF ~10 x 10 x 15 mm) lies in the middle, its HV lead up to the C-SEC HV pad.

Usage: python3 gen/board_head.py   (run gen/netlist.py first) -> board/head.kicad_pcb, DRC summary
"""
import json, os, shutil, subprocess, sys, tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
NETLIST = os.path.join(HERE, "out", "netlist_head.json")
PROJ_FP = os.path.join(ROOT, "lib", "hybrid.pretty")
KICAD_FP = "/usr/share/kicad/footprints"
OUTDIR = os.path.join(ROOT, "board")
W, H = 42.0, 52.0
OX, OY = 50.0, 50.0
mm = pcbnew.FromMM
KV_GAP = 22.8

# (x, y, rotation); the link row at the bottom, kV at the top
Y_LINK, Y_COIL, Y_TOP = H - 4.0, H - 11.0, 5.0
PLACE = {
    "JK": (5.0, Y_LINK, 0),                  # pads P1 HVL, P2 TP, S1 TA, S2 GND at x 5, 15, 25, 35
    "DH1": (5.0, Y_COIL, 90),                # turned below so pin 2 (HVL) is on (5, Y_COIL) and pin 1 (OUT) 30 mm up
    "DT1": (6.0, Y_TOP, 0),                  # pin 1 (OUT) at x 6, pin 2 (TS) at x 36, along the top edge
    "E1": (13.0, Y_TOP + 6.5, 0),
}
COIL_PADS = [("CP1", "TP", 15.0, Y_COIL, "C-PRI+"), ("CP2", "TA", 25.0, Y_COIL, "C-PRI-"),
             ("CS2", "GND", 35.0, Y_COIL, "C-SEC 0V"), ("CS1", "TS", 36.0, Y_TOP + 6.5, "C-SEC HV")]
KV = {"OUT", "TS"}


def at(x, y): return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def load(fp):
    lib, name = fp.split(":")
    f = pcbnew.FootprintLoad(PROJ_FP if lib == "hybrid" else os.path.join(KICAD_FP, lib + ".pretty"), name)
    if f is None: sys.exit(f"FAIL footprint {fp}")
    return f


def main():
    d = json.load(open(NETLIST))
    board = pcbnew.BOARD(); nets = {}

    def net(n):
        if n not in nets:
            ni = pcbnew.NETINFO_ITEM(board, n); board.Add(ni); nets[n] = ni
        return nets[n]

    fps = {}
    for p in d["parts"]:
        if p["ref"] == "T3": continue        # the coil is wired, not placed: its leads land on CP1, CP2, CS1, CS2
        f = load(p["fp"]); f.SetReference(p["ref"]); f.SetValue(p["value"].split(" (")[0]); board.Add(f); fps[p["ref"]] = f
        for pad in f.Pads():
            n = p["pins"].get(pad.GetNumber())
            if n: pad.SetNet(net(n))
        x, y, r = PLACE[p["ref"]]; f.SetPosition(at(x, y)); f.SetOrientationDegrees(r)
    t3 = next(p for p in d["parts"] if p["ref"] == "T3")
    if sorted(t3["pins"].values()) != sorted(n for _, n, *_ in COIL_PADS): sys.exit(f"FAIL coil pins {t3['pins']}")
    for ref, n, x, y, _ in COIL_PADS:
        f = load("hybrid:HV_Wire_Pad"); f.SetReference(ref); f.SetValue("coil lead"); f.SetPosition(at(x, y))
        f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True); board.Add(f); fps[ref] = f
        for pad in f.Pads(): pad.SetNet(net(n))
    # DH1 upright with pin 2 (HVL anode) at the low end: rotate until pin 2 is the lower pad
    dh = fps["DH1"]
    for rot in (90, -90):
        dh.SetOrientationDegrees(rot); dh.SetPosition(at(5.0, Y_COIL))
        p1 = next(p for p in dh.Pads() if p.GetNumber() == "1").GetPosition()
        p2 = next(p for p in dh.Pads() if p.GetNumber() == "2").GetPosition()
        if p1.y < p2.y: break
    dh.SetPosition(dh.GetPosition() + (at(5.0, Y_COIL) - p2))       # pin 2 exactly on (5, Y_COIL)
    pads = {(f.GetReference(), pad.GetNumber()): pad for f in fps.values() for pad in f.Pads()}

    def track(a, b, n, w):
        t = pcbnew.PCB_TRACK(board); t.SetStart(a); t.SetEnd(b); t.SetWidth(mm(w)); t.SetLayer(pcbnew.F_Cu)
        t.SetNet(net(n)); board.Add(t)

    P = lambda r, n: pads[(r, n)].GetPosition()
    track(P("JK", "P1"), P("DH1", "2"), "HVL", 1.5)                 # link H1 -> DH1 anode
    track(P("JK", "P2"), P("CP1", "1"), "TP", 0.8)
    track(P("JK", "S1"), P("CP2", "1"), "TA", 0.8)
    track(P("JK", "S2"), P("CS2", "1"), "GND", 0.8)
    track(P("DH1", "1"), P("DT1", "1"), "OUT", 1.5)                 # the two cathodes meet
    track(P("DT1", "1"), P("E1", "1"), "OUT", 1.5)
    track(P("CS1", "1"), P("DT1", "2"), "TS", 0.8)

    # outline with 3 mm corners
    r = 3.0
    for a, b in [((r, 0), (W - r, 0)), ((W, r), (W, H - r)), ((W - r, H), (r, H)), ((0, H - r), (0, r))]:
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(at(*a)); s.SetEnd(at(*b)); s.SetWidth(mm(0.1)); board.Add(s)
    for c, k in (((r, r), 0), ((W - r, r), 1), ((W - r, H - r), 2), ((r, H - r), 3)):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_ARC); s.SetLayer(pcbnew.Edge_Cuts)
        s.SetCenter(at(*c)); s.SetStart(at(c[0] + r * [-1, 0, 1, 0][k], c[1] + r * [0, -1, 0, 1][k]))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True); s.SetWidth(mm(0.1)); board.Add(s)

    labels = [("H1 HV", 5, Y_LINK + 2.6), ("H2 T+", 15, Y_LINK + 2.6), ("H3 T-", 25, Y_LINK + 2.6), ("H4 GND", 35, Y_LINK + 2.6),
              ("E1", 13.0, Y_TOP + 9.1)] + [(lab, x, y + (2.6 if y < H / 2 else -2.6)) for _, _, x, y, lab in COIL_PADS] + [
              ("DANGER 8 kV - pot before use", W / 2, H / 2 + 6), ("Fencecraft hybrid head (#143)", W / 2, H / 2 + 8)]
    for txt, x, y in labels:
        t = pcbnew.PCB_TEXT(board); t.SetText(txt); t.SetPosition(at(x, y)); t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(0.9), mm(0.9))); t.SetTextThickness(mm(0.15)); board.Add(t)

    ns = board.GetDesignSettings().m_NetSettings
    dflt = ns.GetDefaultNetclass(); dflt.SetClearance(mm(0.3)); dflt.SetTrackWidth(mm(0.8))
    kv = pcbnew.NETCLASS("KV"); kv.SetClearance(mm(0.3)); kv.SetTrackWidth(mm(1.5)); ns.SetNetclass("KV", kv)
    for n in KV: ns.SetNetclassPatternAssignment(n, "KV")
    ns.RecomputeEffectiveNetclasses()
    os.makedirs(OUTDIR, exist_ok=True)
    path = os.path.join(OUTDIR, "head.kicad_pcb")
    json.dump({"meta": {"filename": "head.kicad_pro", "version": 3},
               "net_settings": {"classes": [dict(name="Default", clearance=0.3, track_width=0.8, via_diameter=0.8, via_drill=0.4, priority=2147483647),
                                            dict(name="KV", clearance=0.3, track_width=1.5, via_diameter=0.8, via_drill=0.4, priority=0)],
                                "meta": {"version": 4}, "netclass_patterns": [dict(netclass="KV", pattern=n) for n in sorted(KV)]},
               "board": {"design_settings": {"rules": {"min_clearance": 0.2, "min_track_width": 0.2, "min_copper_edge_clearance": 0.5}}}},
              open(path.replace(".kicad_pcb", ".kicad_pro"), "w"), indent=1)
    open(path.replace(".kicad_pcb", ".kicad_dru"), "w").write(f"""(version 1)
# kV pair (OUT, TS) to all other copper: IPC-2221B B4 at 7.4 kV (see gen/board_head.py)
(rule "KV-other" (constraint clearance (min {KV_GAP}mm)) (condition "(A.hasNetclass('KV') && !B.hasNetclass('KV')) || (B.hasNetclass('KV') && !A.hasNetclass('KV'))"))
# the main board's 312 V nets: 2.5 mm, as there
(rule "HV-other" (constraint clearance (min 2.5mm)) (condition "A.NetName != B.NetName && !A.hasNetclass('KV') && !B.hasNetclass('KV')"))
(rule "KV-edge" (constraint edge_clearance (min 3mm)) (condition "A.hasNetclass('KV')"))
(rule "edge" (constraint edge_clearance (min 1mm)))
""")
    board.Save(path)
    kc = shutil.which("kicad-cli")
    with tempfile.TemporaryDirectory() as td:
        j = os.path.join(td, "d.json")
        subprocess.run([kc, "pcb", "drc", "--format", "json", "--severity-all", "-o", j, path], capture_output=True)
        dr = json.load(open(j))
    errs = [v for v in dr["violations"] if v["severity"] == "error"]
    # the kV gap, measured: nearest non-kV copper to any kV pad or track edge
    kvi = [it for it in list(board.GetTracks()) + [p for f in board.GetFootprints() for p in f.Pads()] if it.GetNetname() in KV]
    oth = [it for it in list(board.GetTracks()) + [p for f in board.GetFootprints() for p in f.Pads()] if it.GetNetname() and it.GetNetname() not in KV]
    gap = min(pcbnew.ToMM(a.GetEffectiveShape(pcbnew.F_Cu).GetClearance(b.GetEffectiveShape(pcbnew.F_Cu))) for a in kvi for b in oth)
    res = dict(size_mm=[W, H], drc_errors=len(errs), unconnected=len(dr["unconnected_items"]), kv_gap_mm=round(gap, 2),
               errors=[f"{v['type']}: {v['description']}" for v in errs][:10])
    json.dump(res, open(os.path.join(OUTDIR, "head-result.json"), "w"), indent=1)
    print(json.dumps(res))
    print(("PASS" if not errs and not dr["unconnected_items"] and gap >= KV_GAP else "FAIL") +
          f" head {W:.0f} x {H:.0f} mm: {len(errs)} DRC errors, {len(dr['unconnected_items'])} unconnected, kV gap {gap:.1f} mm")


if __name__ == "__main__":
    main()
