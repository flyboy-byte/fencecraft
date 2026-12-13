#!/usr/bin/env python3
"""Rev B pulse board: the collar-size board, ordered once (#120, owner LEANING 2026-12-10). Lives in the collar's top unit.

Started from sidewinderzz's collar layout (PR #80, `archive/collar-layout-pr80/gen_board_collar.py`, credited there), changed by Claude
2026-12-10 for rev B:
- Today's netlist: F1 (1 A fuse, net VBAT_T1 to T1) and D4 = S5MC (SMC footprint), both after his base commit.
- Kept (owner, 2026-12-10): J2, the 6-pin bench header, and the charged lamp D20 + R400-R430 (a fourth chain row).
  Still dropped: J4/J5 (the swap pads; D4 is fitted).
- HV kept 2.5 mm from the board edge (audit E8-4) and 3.65 mm from the mounting holes (an M3 head, 2.75 mm radius,
  + 2.5 mm): two extra rules in board/stimulus_b.kicad_dru, so DRC enforces them. The HV column moved 2 mm in.
- Routed with Freerouting 2.5.0, as gen_board_a.py (mode `auto`).

**How the committed v1 board is rebuilt (2026-12-11):** this script at dcd34dc (auto 68 60, then tidy) gave the released
board; gen/patch_b_2026_12_11.py on it gives today's (Q1 AO3422, R35's land). checks/board_b_recipe.py proves it. Running
`auto` today gives a different, unreviewed layout (it re-packs Q7/R271/D11 by 8-10 mm): only for a new revision.

Usage (run gen/gen_sch.py first):
  python3 gen/gen_board_b.py auto 57 55        place, route, finish -> board/stimulus_b.kicad_pcb
  python3 gen/gen_board_b.py place 57 55 OUT   placement only (fit check), + DSN
"""
import glob, json, os, shutil, subprocess, sys, tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
STIM = os.path.join(REPO, "hardware", "stimulus")
NETLIST = os.path.join(STIM, "gen", "out", "netlist_XFMR.json")
PROJ_FP = os.path.join(STIM, "lib", "fencecraft.pretty")
DRU = os.path.join(STIM, "board", "stimulus_b.kicad_dru")   # A's rules + HV-edge and HV-screw (rev B)
FREEROUTING = os.path.expanduser("~/.local/share/freerouting/freerouting-2.5.0.jar")


def _find(cands):
    for c in cands:
        if c and os.path.exists(c): return c
    return cands[-1]


KICAD_FP = _find([os.environ.get("KICAD10_FOOTPRINT_DIR"),
                  os.path.expandvars(r"%LOCALAPPDATA%\Programs\KiCad\10.0\share\kicad\footprints"),
                  r"C:\Program Files\KiCad\10.0\share\kicad\footprints", "/usr/share/kicad/footprints"])
KICAD_CLI = shutil.which("kicad-cli") or _find([os.path.expandvars(r"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\kicad-cli.exe"),
                                                 r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe", "kicad-cli"])
OX, OY = 50.0, 50.0
mm = pcbnew.FromMM

# Net classes, routing clearances and DRC pair minimums: exactly gen_board_a.py's.
CLASSES = {
    "HV": (["HV", "SEC", "SA", "SB", "SW", "DMPD"], 2.6, 0.8),
    "MV1": (["OV1", "VS1", "GF1", "LC1"], 1.3, 0.3),
    "MV2": (["TVM", "OV2", "VS2", "GF2", "DM1", "LC2"], 1.3, 0.3),
    "MV3": (["OV3", "VS3", "GF3", "LC3"], 0.65, 0.3),
    "PWR": (["DRAIN", "SRC", "SCRK", "RET", "E2"], 0.25, 0.8),
    # rev B (H6): supply nets sized to their current, not the pulse paths': VBAT avg 0.12-0.40 A, ~1 A peak
    # (sim/out/charger.json); 0.5 mm 1 oz outer ~1.5 A at 10 C rise (IPC-2221, inferred). The hot-loop copper is fixed 0.8 mm.
    "SUP": (["VBAT", "VBAT_T1", "GND"], 0.25, 0.5),
}
PAIR_MIN = {("HV", "LV"): 2.5, ("HV", "PWR"): 2.5, ("HV", "MV3"): 1.25, ("HV", "MV2"): 1.25, ("HV", "MV1"): 0.6,
            ("MV1", "LV"): 1.25, ("MV1", "PWR"): 1.25, ("MV1", "MV3"): 1.25, ("MV1", "MV2"): 0.6,
            ("MV2", "LV"): 1.25, ("MV2", "PWR"): 1.25, ("MV2", "MV3"): 0.6, ("MV3", "LV"): 0.6, ("MV3", "PWR"): 0.6,
            ("HV", "SUP"): 2.5, ("MV1", "SUP"): 1.25, ("MV2", "SUP"): 1.25, ("MV3", "SUP"): 0.6}
SKIP = {"T1B", "C4B"}                                         # as gen_board_a.py: second-source charger, not fitted
DROP = {"J4", "J5"}   # swap pads only; J2 and the lamp stay (owner, 2026-12-10)
BACK = {"C6", "C6B"}
# rev B: footprints sized to the real bodies (KNSCHA datasheets: C6 31 x 15 x 24.5, C6B 32 x 11 x 20 mm); board A keeps W17
FP_OVERRIDE = {"C6": "Capacitor_THT:C_Rect_L31.5mm_W15.0mm_P27.50mm_MKS4", "C6B": "Capacitor_THT:C_Rect_L31.5mm_W11.0mm_P27.50mm_MKS4"}
CORNER_R = 3.0


def net_class(n):
    for c, (nl, _, _) in CLASSES.items():
        if n in nl: return c
    return "LV"


# ----------------------------------------------------------------------------------------------------------- placement
def layout(variant, W, H):
    """Placement (x, y, rot) in board mm from the top-left corner, hand routes, pack regions. Everything is placed
    relative to the edges so the same layout can be tried a few mm smaller or bigger."""
    T = W - 9.7                      # HV trunk, x (rev B: in from the edge and 3.65 mm from H2's hole, HV rules)
    xd = W - 4.15                    # D4/D5/D6 column right of the trunk (GND pads 2.5 mm clear of it and of C6 pin 1)
    t1x, t1y = T - 31.0, 10.6   # rev B: 0.6 mm lower, D3's HV pad off the top edge        # T1; the secondary cluster keeps gen_board_a.py's geometry, shifted
    dx, dy = t1x - 36.0, t1y - 10.0
    s = lambda x, y: (x + dx, y + dy)
    yt2_ = H - 4.0
    # back-side caps: C6B ends 0.6 mm above the T2 wire pads (their solder joints must stay reachable)
    yc6b = yt2_ - 1.5 - 0.6 - 5.75   # rev B: W11 body
    yc6 = yt2_ - 1.5 - 0.6 - 8.8 - 17.7   # C6 where it was (its GND pin clears the dump row's Q4)
    yt2 = H - 4.0                    # T2 wire pads row (bottom edge): S2 P2 P1 from left
    p1x = T - 2.2                    # P1 a little left of the trunk, clear of the corner hole
    qy = yt2 - 8.0                   # SCR row: tab over P2
    q8x = p1x - 10 - 1.26            # Q8 origin; its tab centre sits over P2
    pin_x = q8x - 5.04               # Q8 pins 1 (SCRK, up) and 3 (GO, down)
    rows_dump = 35.6                 # rev B: under the lamp row
    # R35 stands upright left of Q8, pin 1 (SCRK) level with Q8 pin 1, unless its GND pin 2 would then come within
    # 2.5 mm of the dump row's DMPD: then it drops just far enough and the SCRK lead takes a short jog down
    # R35 is FOJAN's 2512-L land (fencecraft:R_2512_FOJAN_L, 2026-12-11, Codex CP4): pads 4.4 mm apart, 1.55 mm half-length
    # along the body (was KiCad's R_2512: 5.92 apart, 0.62)
    R35_PITCH, R35_HALF = 4.4, 1.55
    r35_y1 = max(qy - 2.28, rows_dump + 1.68 + 2.55 + R35_HALF + R35_PITCH)   # R17 pad half-height 1.68
    # if R35 drops so far that a straight jog would cross its own pad 2, it moves 1 mm further left and SCRK goes
    # down beside it (between R35 and Q8's GO pin) instead
    r35_far = qy - 2.28 < (r35_y1 - R35_PITCH) + R35_HALF + 0.25 + 0.4
    r35_x = pin_x - (5.0 if r35_far else 4.0)
    scrk = ([(pin_x, qy - 2.28), (pin_x - 2.2, qy - 2.28), (pin_x - 2.2, r35_y1), (r35_x, r35_y1)] if r35_far else
            [(pin_x, qy - 2.28), (r35_x, qy - 2.28)] + ([(r35_x, r35_y1)] if r35_y1 > qy - 2.28 else []))
    j1y = H - 13.5                   # J1 on the left edge, mouth out, above the corner hole
    # chain rows just under the square (its SB lead runs on the back now, see HV below)
    rows = {"OV": 22.6, "VS": 25.6, "GF": 28.6, "LC": 31.6, "DUMP": rows_dump}
    P = {
        "T1": (t1x, t1y, -90),
        # rev B (brief, hot loop): C2 right at T1 pin 1 (C1 above it collided with the DRAIN back route; C1 is packed next to it) (pin 1 = (t1x - 0.84, t1y - 1.45), measured), pad 1 toward it
        "C2": (t1x - 0.84 - 2.6, t1y - 1.45, 180),
        # rev B (hot loop, L-H4): R3 (current sense) right under Q1's source pin; F1 at the foot of a B.Cu VBAT_T1 trunk
        "R3": (s(30, 12)[0] - 0.94, s(30, 12)[1] + 4.4, -90), "F1": (t1x - 1.69, 23.45, 90),
        "R202": s(51, 5) + (0,), "R200": s(45, 11) + (-90,), "R201": s(57, 11) + (90,), "R203": s(51, 17) + (180,),
        "D3": s(61, 3) + (180,),
        "Q1": s(30, 12) + (0,), "D2": s(31, 4) + (0,),
        # D4 (HV-GND, pin 1 down), D5/D6 (TVS pair, pin 1 up) in a column right of the trunk: D4 and D5 meet on HV
        "D4": (xd, H - 14.0, -90), "D5": (xd, 18.1, -90), "D6": (xd, 25.6, -90),   # rev B (E9-1): D4 beside P1, cathode (HV) up
        # film caps on the back: pin 1 (HV) on the trunk, pin 2 (GND) 27.5 mm to the left
        "C6": (T, yc6, 0), "C6B": (T, yc6b, 0),
        # T2 wire pads, rotated so P1 sits under the trunk; SCR with its tab over P2
        "T2": (p1x, yt2, 180), "Q8": (q8x, qy, 0),
        "R35": (r35_x, r35_y1 - R35_PITCH / 2, 90),     # pin 1 (SCRK) down, pin 2 (GND) up
        "E2": (23.6, yt2 + 0.5, 0),
        "J1": (4.0, j1y, -90), "J3": (3.5, j1y - 9.0, 90), "J2": (9.6, j1y - 6.3, 0), "C3": (4.2, 21.5, 90),   # rev B: J3 beside J1 (one ground point); J2 beside J1, same pin order (they share 4 signals)
    }
    for name, refs, y in (("OV", ["R6", "R7", "R8", "R9"], rows["OV"]), ("VS", ["R23", "R24", "R25", "R26"], rows["VS"]),
                          ("GF", ["R18", "R19", "R20", "R21"], rows["GF"]), ("LC", ["R400", "R410", "R420", "R430"], rows["LC"])):
        for i, r in enumerate(refs): P[r] = (T - 7.5 - 5.2 * i, y, 180)
    P["R16"] = (T - 9.5, rows["DUMP"], 180); P["R17"] = (T - 18.5, rows["DUMP"], 180); P["Q4"] = (T - 25.0, rows["DUMP"], 0)

    HV = [
        # T1 secondary and the polarity square: gen_board_a.py's copper, shifted with T1
        ("SA", [s(36.89, 8.5), s(38.3, 7.1), s(45, 7.1), s(45, 8.04)], 0.6), ("SA", [s(45, 8.04), s(48.04, 5)], 0.6),
        # SB: gen_board_a.py ran it round the outside of the square on F.Cu (a 10 mm loop below it); here it drops to
        # B.Cu next to T1 and comes up on the R201-R203 link, under the square
        ("SB", [s(36.89, 11.5), s(38.3, 12.9), s(39.0, 13.6)], 0.6),
        ("SB", [s(57, 13.96), s(53.96, 17)], 0.6),
        ("GND", [s(45, 13.96), s(48.04, 17)], 0.6),
        ("SEC", [s(53.96, 5), s(57, 5), s(57, 8.04)], 0.6), ("SEC", [s(57, 5), s(59, 3)], 0.6),
        ("VBAT_T1", [s(35.11, 8.5), s(33.0, 8.5)], 0.5), ("DRAIN", [s(35.11, 11.5), s(33.0, 11.5), s(32.5, 12), s(30.94, 12)], 0.5),
        ("DRAIN", [s(33.0, 6.2), s(33.0, 4.9)], 0.5),
        # trunk: D3 pin 1 to the right, down past both caps to T2 P1
        ("HV", [s(63, 3), (T, s(63, 3)[1]), (T, yt2 - 3.0), (p1x, yt2 - 1.5), (p1x, yt2)], 1.5),
        ("HV", [(T, 14.35), (xd, 14.35)], 0.8), ("HV", [(xd, 14.35), (xd, 15.95)], 0.8), ("HV", [(T, H - 17.4), (xd, H - 17.4)], 0.8),   # D5 pin 1; D4 cathode (SMC pin 1 at -3.4)
        ("TVM", [(xd, 20.25), (xd, 23.45)], 0.5),
        ("SW", [(p1x - 10, qy), (p1x - 10, yt2)], 2.0),
        ("DMPD", [(T - 18.5 - 2.96, rows["DUMP"]), (T - 25.0 + 0.94, rows["DUMP"])], 0.5),
        ("SCRK", scrk, 2.0),   # v1 self-review F-B1 (owner 2026-12-10): the whole pulse runs here, as wide as SW
        ("VBAT_T1", [(t1x - 0.84 - 1.65, t1y - 1.45), (t1x - 0.84, t1y - 1.45)], 0.8),               # C2 pad 1 -> T1 pin 1
        ("SRC", [(s(30, 12)[0] - 0.94, s(30, 12)[1] + 0.95), (s(30, 12)[0] - 0.94, s(30, 12)[1] + 2.94)], 0.8),   # Q1 source -> R3 pad 1
        ("VBAT_T1", [(t1x - 1.69, 20.6), (t1x - 1.69, 22.05)], 0.8),                                  # trunk via -> F1 pad 2
        # dump gate, as gen_board_a.py: leave Q4 pin 1 away from its drain (the router keeps 2.6 mm from DMPD and can't)
        # rev B: DG goes R21 pin 2 -> via -> B.Cu -> via at the end of Q4 pin 1's stub (the router found no path between the lamp and
        # dump rows at 62 and 65 mm wide); DG is LV, allowed on B.Cu under C6
        ("DG", [(T - 24.51, rows["GF"]), (T - 25.8, rows["GF"])], 0.3),
        ("DG", [(T - 25.0 - 0.94, rows["DUMP"] - 0.95), (T - 28.5, rows["DUMP"] - 0.95)], 0.3),   # away from Q4's drain (DMPD, HV)
    ]
    for y, first in ((rows["OV"], "R6"), (rows["VS"], "R23"), (rows["GF"], "R18"), (rows["LC"], "R400")):
        HV.append(("HV", [(T - 7.5 + 1.46, y), (T, y)], 0.6))
    HV.append(("HV", [(T - 9.5 + 2.96, rows["DUMP"]), (T, rows["DUMP"])], 0.6))
    B = [("DRAIN", [s(33.0, 11.5), s(33.0, 6.2)], 0.5, 0.7, 0.35),
         ("SB", [s(39.0, 13.6), s(55.48, 13.6), s(55.48, 15.48)], 0.6, 0.8, 0.4),
         ("VBAT_T1", [(t1x - 1.69, t1y - 1.45), (t1x - 1.69, 20.6)], 0.8, 0.8, 0.4),   # trunk: C2-T1 link down to F1 (L-H4)
         ("DG", [(T - 25.8, rows["GF"]), (T - 25.8, rows["DUMP"] - 3.2), (T - 28.5, rows["DUMP"] - 3.2), (T - 28.5, rows["DUMP"] - 0.95)], 0.3, 0.6, 0.3),
         # rev B lanes for the two long Wio signals, from J2's THT pads (no via there) to a via by their circuit; the
         # router kept walling them in (L6-L9). J2 pin n is at y = j1y - 6.3 + 2.54 (n - 1)
         ("HIT", [(9.6, j1y + 6.4), (24.0, j1y + 6.4)], 0.3, 0.6, 0.3, (False, True)),
         ("VCAP_ADC", [(9.6, j1y + 3.86), (12.0, j1y + 3.86), (24.0, j1y + 3.86 - 12.0), (24.0, rows["VS"] + 3.0)], 0.3, 0.6, 0.3, (False, True))]
    # Everything else is packed by pack() below: each group, in this order, part by part into the free spot nearest
    # its anchor (the pins it wires to), clear of fixed parts and of the HV/MV class gaps.
    lo = T - 26.6                    # left of the chains' low ends
    GROUPS = [
        # rev B (brief, charger hot loop): the input caps go first, at T1 pin 1; placed after "primary" they landed ~13 mm away
        ("bulk", ["C1"], (t1x - 4.0, t1y + 1.5)),
        ("ov", ["R10", "U2", "C20", "R12", "Q3"], (lo - 2.0, rows["OV"])),
        ("vs", ["R27", "C11"], (lo - 2.0, rows["VS"])),
        ("gf", ["D9", "C10", "R22", "Q5"], (lo - 2.0, rows["GF"] + 2.0)),
        ("gate", ["R33", "C13", "R32"], (pin_x - 2.0, qy + 3.5)),
        ("e2", ["R40"], (P["E2"][0] - 1.0, yt2 - 4.5)),
        ("ret", ["R36", "D10", "R37", "C14", "R38", "D11"], (p1x - 24.0, yt2 - 5.0)),
        ("primary", ["R2", "U1", "R4", "Q2", "C4", "R1", "D1", "C5", "R5"], (t1x - 6.0, 14.0)),
        ("lamp", ["D20"], (lo - 2.0, rows["LC"])),
        ("pump", ["R13", "C7", "D7", "C8", "R14", "D8", "C9", "R15"], (12.0, j1y - 9.0)),
        ("fire", ["R28", "R290", "C12", "R29", "R30", "Q6", "U5", "R31", "Q7", "R271"], (12.0, j1y)),
    ]
    return dict(P=P, HV=HV, B=B, GROUPS=GROUPS, T=T)


# ---------------------------------------------------------------------------------------------------------- build
def load(fp):
    lib, name = fp.split(":")
    f = pcbnew.FootprintLoad(PROJ_FP if lib == "fencecraft" else os.path.join(KICAD_FP, lib + ".pretty"), name)
    if f is None: sys.exit(f"FAIL footprint {fp}")
    return f


def at(x, y): return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def courtyard(f):
    try:
        b = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd).BBox()
        if b.GetWidth() > 0: return b
    except Exception: pass
    return f.GetBoundingBox(False)


def outline(board, W, H, r=CORNER_R):
    def seg(a, b):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(at(*a)); s.SetEnd(at(*b)); s.SetWidth(mm(0.1)); board.Add(s)
    def arc(c, a0):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_ARC); s.SetLayer(pcbnew.Edge_Cuts)
        s.SetCenter(at(*c)); s.SetStart(at(c[0] + r * [-1, 0, 1, 0][a0], c[1] + r * [0, -1, 0, 1][a0]))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True); s.SetWidth(mm(0.1)); board.Add(s)
    seg((r, 0), (W - r, 0)); seg((W, r), (W, H - r)); seg((W - r, H), (r, H)); seg((0, H - r), (0, r))
    arc((r, r), 0); arc((W - r, r), 1); arc((W - r, H - r), 2); arc((r, H - r), 3)


GAP_LV = {"HV": 2.5, "MV1": 1.25, "MV2": 1.25, "MV3": 0.6, "PWR": 0.25, "SUP": 0.25, "LV": 0.25}   # pair minimum to LV/PWR copper
PACK_GRID, PACK_GAP = 0.25, 0.3
# H12: wider gaps in the groups the router kept leaving open (OVOUT, VBAT_T1 to R5, CHGF in H7-H11); free board beside them
GROUP_GAP = {"primary": 0.7, "ov": 0.6}


def _r(b):
    return (pcbnew.ToMM(b.GetLeft()) - OX, pcbnew.ToMM(b.GetTop()) - OY, pcbnew.ToMM(b.GetRight()) - OX, pcbnew.ToMM(b.GetBottom()) - OY)


def obstacles(fps, L, W, H):
    """Rectangles a packed part's courtyard must not touch: fixed courtyards, holes, and every fixed pad or hand-routed
    track grown by its class gap to LV copper (less ~0.25 mm, the margin between a pad and its own courtyard)."""
    obs = []
    for ref, f in fps.items():
        if ref not in L["P"]: continue
        if not f.IsFlipped(): obs.append(_r(courtyard(f)))
        for pad in f.Pads():
            if not pad.IsOnLayer(pcbnew.F_Cu): continue
            g = GAP_LV[net_class(pad.GetNetname())] - 0.25
            x0, y0, x1, y1 = _r(pad.GetBoundingBox()); obs.append((x0 - g, y0 - g, x1 + g, y1 + g))
    for n, pts, w in L["HV"]:
        g = GAP_LV[net_class(n)] - 0.25 + w / 2
        for (a, b), (c, e) in zip(pts, pts[1:]):
            obs.append((min(a, c) - g, min(b, e) - g, max(a, c) + g, max(b, e) + g))
    for n, pts, w, vd, _, *ends in L["B"]:
        g = GAP_LV[net_class(n)] - 0.25 + vd / 2
        for x, y in (pts[0], pts[-1]): obs.append((x - g, y - g, x + g, y + g))
    for x, y in [(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]:
        obs.append((x - 3.5, y - 3.5, x + 3.5, y + 3.5))
    return obs


def pack(fps, L, W, H):
    obs = obstacles(fps, L, W, H)
    g, gap = PACK_GRID, PACK_GAP
    xs = [0.4 + i * g for i in range(int((W - 0.8) / g) + 1)]
    ys = [0.4 + j * g for j in range(int((H - 0.8) / g) + 1)]
    overflow = []
    for name, refs, (ax, ay) in L["GROUPS"]:
        cands = sorted(((x, y) for x in xs for y in ys), key=lambda q: (q[0] - ax) ** 2 + (q[1] - ay) ** 2)
        gap = GROUP_GAP.get(name, PACK_GAP)
        for r in refs:
            if r not in fps: continue
            f = fps[r]; best = None
            for rot in (0, 90):
                f.SetPosition(at(0, 0)); f.SetOrientationDegrees(rot); x0, y0, x1, y1 = _r(courtyard(f))
                for cx, cy in cands:   # cx, cy: courtyard centre
                    if best and (cx - ax) ** 2 + (cy - ay) ** 2 >= best[0]: break
                    hw, hh = (x1 - x0) / 2, (y1 - y0) / 2
                    bx0, by0, bx1, by1 = cx - hw, cy - hh, cx + hw, cy + hh
                    if bx0 < 0.3 or by0 < 0.3 or bx1 > W - 0.3 or by1 > H - 0.3: continue
                    if any(bx0 < o[2] + gap and o[0] < bx1 + gap and by0 < o[3] + gap and o[1] < by1 + gap for o in obs): continue
                    best = ((cx - ax) ** 2 + (cy - ay) ** 2, rot, cx - (x0 + x1) / 2, cy - (y0 + y1) / 2, (bx0, by0, bx1, by1))
                    break
            if not best:
                overflow.append(f"{r} ({name})"); f.SetPosition(at(W + 5, 0)); continue
            _, rot, px, py, box = best
            f.SetOrientationDegrees(rot); f.SetPosition(at(px, py)); obs.append(box)
    return overflow


def build(variant, W, H):
    L = layout(variant, W, H)
    d = json.load(open(NETLIST))
    board = pcbnew.BOARD()
    nets = {}

    def net(n):
        if n not in nets:
            ni = pcbnew.NETINFO_ITEM(board, n); board.Add(ni); nets[n] = ni
        return nets[n]

    fps = {}
    for p in d["parts"]:
        if p["ref"] in SKIP | DROP: continue
        f = load(FP_OVERRIDE.get(p["ref"], p["fp"])); f.SetReference(p["ref"]); f.SetValue(p["value"].split(" (")[0])
        board.Add(f); fps[p["ref"]] = f
        for pad in f.Pads():
            n = p["pins"].get(pad.GetNumber())
            if n and not n.startswith("NC_"): pad.SetNet(net(n))
        if p.get("dnf"):
            f.SetDNP(True); f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True)
            for pad in f.Pads():
                ls = pad.GetLayerSet(); ls.RemoveLayer(pcbnew.F_Paste); pad.SetLayerSet(ls)
        if p["ref"] in L["P"]:
            x, y, r = L["P"][p["ref"]]
            f.SetPosition(at(x, y)); f.SetOrientationDegrees(r)
            if p["ref"] in BACK: f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    placed = set(L["P"])
    overflow = pack(fps, L, W, H)
    placed |= {r for _, refs, _ in L["GROUPS"] for r in refs if r in fps}
    missing = [r for r in fps if r not in placed]
    if missing: sys.exit(f"FAIL no place for {missing}")
    for i, (x, y) in enumerate([(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]):
        h = load("MountingHole:MountingHole_3.2mm_M3"); h.SetReference(f"H{i+1}"); h.SetPosition(at(x, y))
        h.SetExcludedFromBOM(True); h.SetExcludedFromPosFiles(True); board.Add(h)
    outline(board, W, H)
    ns = board.GetDesignSettings().m_NetSettings
    dflt = ns.GetDefaultNetclass(); dflt.SetClearance(mm(0.25)); dflt.SetTrackWidth(mm(0.3))
    dflt.SetViaDiameter(mm(0.7)); dflt.SetViaDrill(mm(0.35))
    for cname, (nl, clr, wid) in CLASSES.items():
        nc = pcbnew.NETCLASS(cname); nc.SetClearance(mm(clr)); nc.SetTrackWidth(mm(wid))
        nc.SetViaDiameter(mm(0.8 if cname in ("HV", "PWR") else 0.7)); nc.SetViaDrill(mm(0.4 if cname in ("HV", "PWR") else 0.35))
        ns.SetNetclass(cname, nc)
        for n in nl: ns.SetNetclassPatternAssignment(n, cname)
    ns.RecomputeEffectiveNetclasses()
    return board, fps, nets, L, overflow


def prerouted_chains(board, fps):
    links = [("R6", "R7"), ("R7", "R8"), ("R8", "R9"), ("R23", "R24"), ("R24", "R25"), ("R25", "R26"),
             ("R18", "R19"), ("R19", "R20"), ("R20", "R21"), ("R16", "R17"),
             ("R400", "R410"), ("R410", "R420"), ("R420", "R430")]
    for a, b in links:
        pa = [p for p in fps[a].Pads() if p.GetNumber() == "2"][0]
        pb = [p for p in fps[b].Pads() if p.GetNumber() == "1"][0]
        if pa.GetNetname() != pb.GetNetname(): sys.exit(f"FAIL chain {a}-{b}: {pa.GetNetname()} vs {pb.GetNetname()}")
        t = pcbnew.PCB_TRACK(board); t.SetStart(pa.GetPosition()); t.SetEnd(pb.GetPosition())
        t.SetWidth(mm(0.4)); t.SetLayer(pcbnew.F_Cu); t.SetNet(pa.GetNet()); t.SetLocked(True); board.Add(t)


def hand_routes(board, nets, L):
    for n, pts, w in L["HV"]:
        for (a, b), (c, e) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board); t.SetStart(at(a, b)); t.SetEnd(at(c, e)); t.SetWidth(mm(w))
            t.SetLayer(pcbnew.F_Cu); t.SetNet(nets[n]); t.SetLocked(True); board.Add(t)
    for n, pts, w, vd, vh, *ends in L["B"]:
        ends = ends[0] if ends else (True, True)
        for (a, b), (c, e) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board); t.SetStart(at(a, b)); t.SetEnd(at(c, e)); t.SetWidth(mm(w))
            t.SetLayer(pcbnew.B_Cu); t.SetNet(nets[n]); t.SetLocked(True); board.Add(t)
        for (x, y), want in zip((pts[0], pts[-1]), ends):
            if not want: continue
            v = pcbnew.PCB_VIA(board); v.SetPosition(at(x, y)); v.SetWidth(mm(vd)); v.SetDrill(mm(vh))
            v.SetNet(nets[n]); v.SetLocked(True); board.Add(v)


GND_VIAS = ["Q4", "U2", "U1", "D6", "Q5", "Q3", "C2", "R3", "R27", "C11", "C10", "D9", "U5"]
# U5 added in H10: R29 and U5 GND sat on a dead F.Cu island in H7. H8 (a via on every GND pin) left 4 open, H9 (R29 via,
# class-aware stub check) 3: both crowded the FIRE filter. Old stub check kept. Each listed part's GND pad gets a short
# outward stub and a via to the B.Cu pour; D4 joins the pour directly (its stub would point at H4).

# R27/C11 (VCAP_ADC divider: the ADC's ground reference) and C10/D9 sat on an F.Cu GND island with no via (H6)


def gnd_vias(board, fps):
    import math
    for ref in GND_VIAS:
        f = fps[ref]; c = f.GetPosition()
        for pad in f.Pads():
            if pad.GetNetname() != "GND" or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD: continue
            p = pad.GetPosition(); vx, vy = p.x - c.x, p.y - c.y; n = math.hypot(vx, vy) or 1
            ext = max(pcbnew.ToMM(pad.GetBoundingBox().GetWidth()), pcbnew.ToMM(pad.GetBoundingBox().GetHeight())) / 2 + 0.75
            # rev B: the packer can't see these stubs, so try outward, then sideways, then back; skip if none clears
            others = [o for g in board.GetFootprints() for o in g.Pads() if o.GetNetname() != "GND"]
            fixed = [t for t in board.GetTracks() if t.GetNetname() != "GND"]
            def clear(path):
                # pads: 0.25 mm, as through H11 (a class gap here cost Q4 its stub in H9). Fixed tracks and vias (hand and
                # B.Cu routes): 0.25 mm, the via on both layers (H12: a moved OV group put stubs on DG/VCAP_ADC)
                segs = [pcbnew.SEG(a, b) for a, b in zip(path, path[1:])]
                if any(o.HitTest(path[-1], mm(0.3 + 0.25)) or any(o.GetEffectivePolygon(pcbnew.F_Cu).Collide(sg, mm(0.15 + 0.25)) for sg in segs)
                       for o in others if o.IsOnLayer(pcbnew.F_Cu)): return False
                for t in fixed:
                    g = 0.25   # shorts and the LV gap only: the class gap cost Q4 (dump FET) its stub again; DRC below holds the HV/MV rules
                    if t.Type() == pcbnew.PCB_VIA_T:
                        if (t.GetPosition() - path[-1]).EuclideanNorm() < mm(0.3 + g + 0.3): return False
                        if any(sg.Distance(t.GetPosition()) < mm(0.15 + g + 0.3) for sg in segs): return False
                    else:
                        ts = pcbnew.SEG(t.GetStart(), t.GetEnd()); hw = t.GetWidth() // 2
                        if ts.Distance(path[-1]) < mm(0.3 + g) + hw: return False
                        if t.GetLayer() == pcbnew.F_Cu and any(ts.Distance(sg) < mm(0.15 + g) + hw for sg in segs): return False
                return True
            def at_(ux, uy, d, base=p): return pcbnew.VECTOR2I(int(base.x + ux / n * mm(d)), int(base.y + uy / n * mm(d)))
            path = None
            for k, (ux, uy) in [(k, d) for k in (1.0, 1.8) for d in ((vx, vy), (-vy, vx), (vy, -vx), (-vx, -vy))]:
                if clear([p, at_(ux, uy, ext * k)]): path = [p, at_(ux, uy, ext * k)]; break   # straight, then a longer reach
            if path is None:   # dogleg: out of the pin row, then sideways (a middle pin boxed in by its neighbours, U2 pin 2)
                for side in ((-vy, vx), (vy, -vx)):
                    m = at_(vx, vy, 1.15); q2 = at_(side[0], side[1], 1.85, m)
                    if clear([p, m, q2]): path = [p, m, q2]; break
            if path is None: print(f"gnd_vias: {ref} pad {pad.GetNumber()} has no clear stub; left to the pour"); continue
            q = path[-1]
            for a_, b_ in zip(path, path[1:]):
                t = pcbnew.PCB_TRACK(board); t.SetStart(a_); t.SetEnd(b_); t.SetWidth(mm(0.3)); t.SetLayer(pcbnew.F_Cu)
                t.SetNet(pad.GetNet()); t.SetLocked(True); board.Add(t)
            v = pcbnew.PCB_VIA(board); v.SetPosition(q); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(pad.GetNet())
            v.SetLocked(True); board.Add(v)


def project(path):
    classes = [dict(name="Default", clearance=0.25, track_width=0.3, via_diameter=0.7, via_drill=0.35, priority=2147483647)]
    for i, (c, (nl, clr, wid)) in enumerate(CLASSES.items()):
        classes.append(dict(name=c, clearance=clr, track_width=wid, via_diameter=0.8, via_drill=0.4, priority=i))
    pats = [dict(netclass=c, pattern=n) for c, (nl, _, _) in CLASSES.items() for n in nl]
    json.dump({"meta": {"filename": os.path.basename(path), "version": 3},
               "net_settings": {"classes": classes, "meta": {"version": 4}, "netclass_patterns": pats},
               "board": {"design_settings": {"rules": {"min_clearance": 0.2, "min_track_width": 0.2, "min_via_diameter": 0.6,
                                                         "min_through_hole_diameter": 0.3, "min_copper_edge_clearance": 0.5}}}},
              open(path, "w"), indent=1)


SILK_S = [("DANGER 345 V", 1.0), ("store stays charged", 0.8)]


def silk(board, L, W, H):
    # The warning sits next to the trunk; terminal labels next to the wire pads (skill rule 4: wire by the print)
    P = L["P"]; T = L["T"]; yt2 = P["T2"][1]
    items = [("P1", T, yt2 - 2.6, 0.9), ("P2", T - 10, yt2 + 2.4, 0.9), ("S2", T - 20, yt2 + 2.4, 0.9),
             ("E2", P["E2"][0], yt2 + 2.4, 0.9), ("DANGER 345 V", T - 14, yt2 + 4.2, 0.9)]
    for txt, x, y, h in items:
        t = pcbnew.PCB_TEXT(board); t.SetText(txt); t.SetPosition(at(x, y)); t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); t.SetTextThickness(mm(max(0.16, h * 0.15))); board.Add(t)
    silk_back(board, W, H)


# Back silkscreen (v1, 2026-12-10): the top is full beside J2 and J3, so their pin names go on the back, behind the
# pins, read with the board turned over; the bleed point for the handling sheet (no J4 on v1); the board's name.
# Positions are board mm (origin top-left), measured from the routed board: J2 pins x 9.65, y 40.25 + 2.54 n;
# J3 pin 1 (3.55, 37.55), pin 2 (3.55, 35.55).
SILK_BACK = [(f"{n} {name}", 14.6, 40.25 + 2.54 * (n - 1), 0.8) for n, name in
             enumerate(("VBAT", "GND", "ARM", "FIRE", "VCAP", "HIT"), 1)] + [
    ("J2 (back view)", 14.6, 38.2, 0.8), ("J3", 8.0, 33.7, 0.8), ("2-", 7.0, 35.55, 0.8), ("1+", 7.0, 37.55, 0.8),
    ("BLEED: resistor J2 pin 2 (GND) to P1", 44.0, 58.7, 0.8),
    ("Fencecraft pulse v1 (rev B) - DANGER 345 V, store stays charged", 34.0, 1.6, 0.8)]


def silk_back(board, W, H):
    for txt, x, y, h in SILK_BACK:
        t = pcbnew.PCB_TEXT(board); t.SetText(txt); t.SetLayer(pcbnew.B_SilkS); t.SetPosition(at(x, y))
        t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); t.SetTextThickness(mm(0.16)); t.SetMirrored(True); board.Add(t)


def edge_via_strips(board, W, H, s=1.0):
    """No-via rule areas along the edges: Freerouting ignores KiCad's copper-to-edge rule for vias near the rounded corners."""
    for x0, y0, x1, y1 in [(0, 0, W, s), (0, H - s, W, H), (0, 0, s, H), (W - s, 0, W, H)]:
        z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetDoNotAllowVias(True)
        z.SetDoNotAllowTracks(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowZoneFills(False)
        z.SetLayerSet(pcbnew.LSET.AllCuMask())
        o = z.Outline(); o.NewOutline()
        for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]: o.Append(at(x, y).x, at(x, y).y)
        board.Add(z)


def cap_keepouts(board, fps):
    """Rev B (brief): no HV or MV copper on B.Cu under the film-cap bodies (dirt and dew collect there, coating
    doesn't reach). The areas are named rule areas that forbid nothing themselves; stimulus_b.kicad_dru bans HV/MV
    tracks and vias inside them. GND stitching vias also stay out (in_keepout)."""
    for ref in BACK:
        b = fps[ref].GetCourtyard(pcbnew.B_CrtYd).BBox()
        z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetZoneName("CAPKEEP"); z.SetDoNotAllowVias(False); z.SetDoNotAllowTracks(False)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowZoneFills(False)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
        o = z.Outline(); o.NewOutline()
        for x, y in [(b.GetLeft(), b.GetTop()), (b.GetRight(), b.GetTop()), (b.GetRight(), b.GetBottom()), (b.GetLeft(), b.GetBottom())]:
            o.Append(x, y)
        board.Add(z)


PRE_NEG = ["CHGF", "TRIG"]   # H13: the two FIRE-corner nets left open in H12 (CHGF also in H9 and H11). L8: pre-routing HIT + VCAP_ADC made it worse (10 open vs 4); hook kept


def r29_to_u5(board, fps, nets, w=0.3):
    """H11: R29's GND pad joins U5's GND pad (which has its own via, H10) by a fixed F.Cu track down the gap between
    U5's pad rows. In H7 and H10 the router left R29's GND on a pour island with no via; a via of its own (H9) blocked
    the FIRE filter. Placed from the pads, so it follows the packer; skipped if the parts are not arranged as assumed."""
    def pad(ref, n): return next(p for p in fps[ref].Pads() if p.GetNumber() == n)
    a, g = pad("R29", "2").GetPosition(), pad("U5", "3").GetPosition()
    x1, x5 = pad("U5", "1").GetPosition().x, pad("U5", "5").GetPosition().x
    mid = (x1 + x5) // 2
    if not (a.y < g.y and min(x1, x5) < mid < max(x1, x5) and abs(fps["U5"].GetOrientationDegrees()) < 1):
        print("r29_to_u5: parts not where assumed; skipped"); return
    pts = [a, pcbnew.VECTOR2I(mid, a.y + abs(a.x - mid)), pcbnew.VECTOR2I(mid, g.y), g]
    for s_, e_ in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board); t.SetStart(s_); t.SetEnd(e_); t.SetWidth(mm(w))
        t.SetLayer(pcbnew.F_Cu); t.SetNet(nets["GND"]); t.SetLocked(True); board.Add(t)


def write_base(variant, W, H, out):
    os.makedirs(out, exist_ok=True)
    board, fps, nets, L, overflow = build(variant, W, H)
    prerouted_chains(board, fps)
    hand_routes(board, nets, L)
    gnd_vias(board, fps)
    r29_to_u5(board, fps, nets)
    cap_keepouts(board, fps)
    edge_via_strips(board, W, H)
    if PRE_NEG:   # rev B: nets Freerouting kept leaving open at 68 x 60 (L6) are routed first, locked
        sys.path.insert(0, os.path.join(STIM, "checks")); import finish_routes
        finish_routes.CLEAR = 0.3
        finish_routes.CLEAR_BY_NET = {n: PAIR_MIN[(c, "LV")] for c, (nl, _, _) in CLASSES.items() if (c, "LV") in PAIR_MIN for n in nl}
        finish_routes.negotiate(board, PRE_NEG)
    silk(board, L, W, H)
    path = os.path.join(out, "collar.kicad_pcb")
    project(path.replace(".kicad_pcb", ".kicad_pro"))
    shutil.copyfile(DRU, path.replace(".kicad_pcb", ".kicad_dru"))
    board.Save(path)
    pcbnew.ExportSpecctraDSN(board, os.path.join(out, "collar.dsn"))
    return board, nets, L, overflow, path


# ------------------------------------------------------------------------------------- after Freerouting (from gen_board_a.py)
STITCHED = []
FULL = [("R35", "2"), ("R35", "1")]


def prune(board):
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


def in_keepout(board, c, r):
    """True if a via of radius r at c would touch a rule area that forbids vias (rev B: under the film caps)."""
    for z in board.Zones():
        if z.GetIsRuleArea() and z.GetZoneName() == "CAPKEEP":
            o = z.Outline()
            if o.Contains(c) or o.Collide(c, mm(r)): return True
    return False


def stitch(board, nets, W, H, pitch=3.0, r=0.3):
    gap = {n: PAIR_MIN[(c, "PWR")] for c, (nl, _, _) in CLASSES.items() if (c, "PWR") in PAIR_MIN for n in nl}
    items = [p for f in board.GetFootprints() for p in f.Pads()] + list(board.GetTracks())
    n = 0
    for i in range(int(W / pitch)):
        for j in range(int(H / pitch)):
            x, y = 2.0 + i * pitch, 2.0 + j * pitch
            if not (1.5 < x < W - 1.5 and 1.5 < y < H - 1.5): continue
            c = at(x, y); ok = not in_keepout(board, c, r)
            for it in items:
                nn = it.GetNetname()
                smd = it.Type() == pcbnew.PCB_PAD_T and it.GetAttribute() == pcbnew.PAD_ATTRIB_SMD
                if nn == "GND" and not smd and it.Type() != pcbnew.PCB_VIA_T: continue
                g = gap.get(nn, 0.3) + r + 0.05
                if nn == "" and it.Type() == pcbnew.PCB_PAD_T: g = 1.0 + r
                if it.HitTest(c, mm(g)): ok = False; break
            if not ok: continue
            v = pcbnew.PCB_VIA(board); v.SetPosition(c); v.SetWidth(mm(2 * r)); v.SetDrill(mm(0.3)); v.SetNet(nets["GND"])
            board.Add(v); items.append(v); STITCHED.append(v); n += 1
    return n


def island_vias(board, nets, W, H, r=0.3):
    """A GND pour island with no via gets one where both layers' pours cover it (as fab_export.py's island vias)."""
    import math
    gap = {n: PAIR_MIN[(c, "PWR")] for c, (nl, _, _) in CLASSES.items() if (c, "PWR") in PAIR_MIN for n in nl}
    added = 0
    for _ in range(3):
        fills = [z for z in board.Zones() if z.GetNetname() == "GND" and not z.GetIsRuleArea()]
        def poly(l): return [z.GetFilledPolysList(l) for z in fills if z.IsOnLayer(l)]
        vias = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"]
        items = [p for f in board.GetFootprints() for p in f.Pads()] + list(board.GetTracks())
        new = 0
        for l, other in ((pcbnew.F_Cu, pcbnew.B_Cu), (pcbnew.B_Cu, pcbnew.F_Cu)):
            for ps in poly(l):
                for i in range(ps.OutlineCount()):
                    o = ps.Outline(i)
                    if any(o.PointInside(v.GetPosition()) for v in vias): continue
                    bb = o.BBox(); cx, cy = bb.GetCenter().x, bb.GetCenter().y
                    pts = []
                    step = mm(0.25)
                    for x in range(bb.GetLeft(), bb.GetRight(), step):
                        for y in range(bb.GetTop(), bb.GetBottom(), step):
                            pts.append((math.hypot(x - cx, y - cy), x, y))
                    for _, x, y in sorted(pts):
                        xm, ym = pcbnew.ToMM(x) - OX, pcbnew.ToMM(y) - OY
                        if not (1.2 < xm < W - 1.2 and 1.2 < ym < H - 1.2): continue
                        ring = [pcbnew.VECTOR2I(int(x + mm(r + 0.05) * math.cos(k * math.pi / 4)), int(y + mm(r + 0.05) * math.sin(k * math.pi / 4))) for k in range(8)] + [pcbnew.VECTOR2I(x, y)]
                        if not all(o.PointInside(q) for q in ring): continue
                        if not all(any(op.Contains(q) for op in poly(other)) for q in ring): continue
                        c = pcbnew.VECTOR2I(x, y); ok = not in_keepout(board, c, r)
                        for it in items:
                            nn = it.GetNetname()
                            smd = it.Type() == pcbnew.PCB_PAD_T and it.GetAttribute() == pcbnew.PAD_ATTRIB_SMD
                            if nn == "GND" and not smd: continue      # never a via in an SMD pad, GND ones included
                            g = gap.get(nn, 0.3) + r + 0.05
                            if nn == "" and it.Type() == pcbnew.PCB_PAD_T: g = 1.0 + r
                            if it.HitTest(c, mm(g)): ok = False; break
                        if not ok: continue
                        v = pcbnew.PCB_VIA(board); v.SetPosition(c); v.SetWidth(mm(2 * r)); v.SetDrill(mm(0.3)); v.SetNet(nets["GND"])
                        board.Add(v); vias.append(v); items.append(v); new += 1
                        break
        if not new: break
        added += new
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    return added


def pours(board, nets, W, H):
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
    fills = [z for z in board.Zones() if z.GetNetname() == "GND"]
    drop = [t for t in STITCHED if not all(any(z.GetLayer() == l and z.GetFilledPolysList(l).Contains(t.GetPosition()) for z in fills)
                        for l in (pcbnew.F_Cu, pcbnew.B_Cu))]
    for v in drop: board.Remove(v)
    if drop: pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def drc(path, keep=None):
    with tempfile.TemporaryDirectory() as td:
        j = keep or os.path.join(td, "d.json")
        subprocess.run([KICAD_CLI, "pcb", "drc", "--format", "json", "--severity-all", "-o", j, path], capture_output=True)
        return json.load(open(j))


def counts(d):
    return sum(v["severity"] == "error" for v in d["violations"]), len(d["unconnected_items"])


def tidy_one(path):
    """H13 DRC record: same-net drill holes too close (two GND vias 0.2 mm apart, two VCAP_ADC vias, a GND via against
    C6's pin hole), a via on one layer only, a lane tail left dangling. Removes ONE such via or track and returns True,
    or False when there is nothing left to remove. A locked via only if GND or dangling; never a pad. Kept (put back)
    when removing it opens a connection. One per process: after board.Remove() the pcbnew wrappers break (L-series)."""
    board = pcbnew.LoadBoard(path)
    d = drc(path); _, u0 = counts(d)
    order = [v for v in d["violations"] if v["type"] in ("hole_to_hole", "via_dangling")] + \
            [v for v in d["violations"] if v["type"] == "track_dangling"]
    tried = set(json.load(open(path + ".tidykeep"))) if os.path.exists(path + ".tidykeep") else set()
    for v in order:
        if v["type"] == "hole_to_hole" and len({i["description"].split("[")[1].split("]")[0] for i in v["items"]}) > 1: continue
        for it in v["items"][::-1]:   # the later item: on a via pair the second; against a pad, the via
            key = f'{it["pos"]["x"]:.4f},{it["pos"]["y"]:.4f}'
            if key in tried: continue
            q = pcbnew.VECTOR2I(mm(it["pos"]["x"]), mm(it["pos"]["y"]))
            if it["description"].startswith("Via"):
                t = next((t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetPosition() == q and
                          (not t.IsLocked() or t.GetNetname() == "GND" or v["type"] == "via_dangling")), None)
            elif it["description"].startswith("Track") and v["type"] == "track_dangling":
                t = next((t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.HitTest(q, mm(0.05))), None)
            else:
                t = None
            if t is None: continue
            net = t.GetNetname(); kind = "via" if t.Type() == pcbnew.PCB_VIA_T else "track"
            board.Remove(t); pcbnew.ZONE_FILLER(board).Fill(board.Zones())
            tmp = path + ".tidy.kicad_pcb"; board.Save(tmp)
            for ext in (".kicad_pro", ".kicad_dru"):
                src = os.path.splitext(path)[0] + ext
                if os.path.exists(src): shutil.copyfile(src, os.path.splitext(tmp)[0] + ext)
            if counts(drc(tmp))[1] > u0:   # it carries the net: leave the file as it was, remember the spot
                tried.add(key); json.dump(sorted(tried), open(path + ".tidykeep", "w"))
                print(f"tidy: {net} {kind} at {key} is needed; kept"); os.remove(tmp); return True
            shutil.move(tmp, path)
            print(f"tidy: removed a {net} {kind} ({v['type']})"); return True
    return False


def tidy(path, rounds=12):
    """Runs tidy_one in fresh processes until nothing is left to remove."""
    for _ in range(rounds):
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "tidy1", path], capture_output=True, text=True)
        for ln in r.stdout.splitlines():
            if ln.startswith("tidy:"): print(ln)
        if r.returncode != 0: break
    for ext in (".tidykeep",):
        if os.path.exists(path + ext): os.remove(path + ext)
    for f in glob.glob(path + ".tidy.*"): os.remove(f)


def unstarve(board, path):
    """GND pads the pour reaches with fewer than 2 spokes get a solid connection (small SMD pads, reflowed by JLC)."""
    for _ in range(2):
        d = drc(path); hit = 0
        for v in d["violations"]:
            if v["type"] != "starved_thermal": continue
            for it in v["items"]:
                if not it["description"].startswith("Pad"): continue
                q = pcbnew.VECTOR2I(mm(it["pos"]["x"]), mm(it["pos"]["y"]))
                for f in board.GetFootprints():
                    for pad in f.Pads():
                        if pad.GetNetname() == "GND" and pad.HitTest(q) and pad.GetLocalZoneConnection() != pcbnew.ZONE_CONNECTION_FULL:
                            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL); SOLID.append(f"{f.GetReference()}.{pad.GetNumber()}"); hit += 1
        if not hit: return
        pcbnew.ZONE_FILLER(board).Fill(board.Zones()); board.Save(path)


SOLID = []


def drc_prune(board, path):
    for _ in range(3):
        d = drc(path)
        ids = {i["uuid"] for v in d["violations"] if v["type"] in ("track_dangling", "via_dangling") for i in v["items"]}
        # router/finisher GND tracks too close to the edge: the pours carry GND, so try without them
        ids |= {i["uuid"] for v in d["violations"] if v["type"] == "copper_edge_clearance" for i in v["items"] if "[GND]" in i["description"]}
        gone = [t for t in board.GetTracks() if t.m_Uuid.AsString() in ids and not t.IsLocked()]
        if not gone: return
        before = len(d["unconnected_items"])
        for t in gone: board.Remove(t)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones()); board.Save(path)
        if counts(drc(path))[1] > before:
            for t in gone: board.Add(t)
            pcbnew.ZONE_FILLER(board).Fill(board.Zones()); board.Save(path)
            return


def finish(variant, W, H, out, ses):
    os.environ["PATH"] = os.path.dirname(KICAD_CLI) + os.pathsep + os.environ["PATH"]   # finish_routes calls kicad-cli
    board, nets, L, overflow, path = write_base(variant, W, H, out)
    pcbnew.ImportSpecctraSES(board, ses)
    for t in board.GetTracks():   # rev B: Freerouting leaves 0.15-0.18 mm pad-entry slivers; the board's floor is 0.2 mm
        if t.Type() == pcbnew.PCB_TRACE_T and t.GetWidth() < mm(0.2): t.SetWidth(mm(0.2))
    board.Save(path)
    sys.path.insert(0, os.path.join(STIM, "checks")); import finish_routes
    finish_routes.CLEAR = 0.3
    finish_routes.CLEAR_BY_NET = {n: PAIR_MIN[(c, "LV")] for c, (nl, _, _) in CLASSES.items() if (c, "LV") in PAIR_MIN for n in nl}
    finish_routes.finish(board, path)
    prune(board)
    STITCHED.clear(); stitch(board, nets, W, H)
    pours(board, nets, W, H)
    island_vias(board, nets, W, H)
    board.Save(path)
    drc_prune(board, path)
    board.Save(path)
    unstarve(board, path)
    board.Save(path); tidy(path)   # works on the file in fresh processes; nothing below saves the board again
    d = drc(path, os.path.join(out, "drc.json"))
    e, u = counts(d)
    vias = sum(1 for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t not in STITCHED and t.GetNetname() != "GND")
    vias_all = sum(1 for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T)
    res = dict(errors=e, unconnected=u, signal_vias=vias, vias=vias_all, W=W, H=H, variant=variant, solid_gnd_pads=SOLID)
    json.dump(res, open(os.path.join(out, "result.json"), "w"), indent=1)
    print("RESULT", json.dumps(res))


def auto(W, H):
    """Place, route with Freerouting 2.5.0, finish; the best of a few router runs by DRC errors, then unconnected."""
    out = os.path.join(STIM, "board"); tmp = tempfile.mkdtemp(prefix="revb_")
    _, _, _, overflow, path = write_base("B", W, H, tmp)
    if overflow: sys.exit(f"FAIL no place for {overflow}")
    best = None
    for attempt, mp in enumerate((40, 60, 80), 1):
        ses = os.path.join(tmp, f"r{attempt}.ses")
        r = subprocess.run(["java", "-Djava.awt.headless=true", "-jar", FREEROUTING, "-de", os.path.join(tmp, "collar.dsn"),
                            "-do", ses, "-mp", str(mp), "--gui.enabled=false", "--router.automatic_neckdown=false"],
                           capture_output=True, text=True, timeout=1800)
        if not os.path.exists(ses) or os.path.getsize(ses) < 100: print(f"attempt {attempt}: no session"); continue
        d = os.path.join(tmp, f"f{attempt}"); os.makedirs(d, exist_ok=True)
        finish("B", W, H, d, ses)
        res = json.load(open(os.path.join(d, "result.json")))
        print(f"attempt {attempt} (max passes {mp}): {res['errors']} DRC errors, {res['unconnected']} unconnected, {res['signal_vias']} signal vias")
        key = (res["errors"], res["unconnected"], res["signal_vias"])
        if best is None or key < best[0]: best = (key, d, ses)
        if key[:2] == (0, 0): break
    if best is None: sys.exit("FAIL no route")
    key, d, ses = best
    for ext in ("kicad_pcb", "kicad_pro", "kicad_dru"):
        shutil.copyfile(os.path.join(d, "collar." + ext), os.path.join(out, "stimulus_b." + ext))
    shutil.copyfile(ses, os.path.join(out, "stimulus_b.ses"))
    shutil.copyfile(os.path.join(d, "result.json"), os.path.join(out, "stimulus_b-result.json"))
    print(f"wrote board/stimulus_b.kicad_pcb ({W} x {H} mm): {key[0]} DRC errors, {key[1]} unconnected")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "auto":
        auto(float(sys.argv[2]), float(sys.argv[3]))
    elif mode == "tidy1":   # one removal (see tidy_one); exit 0 if it did something, 3 if not
        sys.exit(0 if tidy_one(sys.argv[2]) else 3)
    elif mode == "tidy":   # the clean-up on the committed board, without re-routing
        P = os.path.join(STIM, "board", "stimulus_b.kicad_pcb"); tidy(P)
        d = drc(P, os.path.join(STIM, "board", "stimulus_b.kicad_pcb.drc.json")); print("tidy: errors, unconnected", counts(d))
    elif mode == "place":
        W, H, out = float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
        _, _, _, overflow, path = write_base("B", W, H, out)
        print("wrote", path, "overflow:", overflow or "none")
