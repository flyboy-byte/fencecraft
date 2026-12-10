#!/usr/bin/env python3
"""Prove the custom DRC rules fire: break a copy of the board on purpose and require KiCad's DRC to report it.

  python3 checks/rules_fire.py [board/stimulus_a.kicad_pcb]

Round 1 lesson (LESSONS.md, 2026-12-09): rules written `A.NetClass == 'HV'` never fired because KiCad 10 names the class
'HV,Default', and the DRC was clean for the wrong reason. Each case moves one low-voltage part next to a higher-voltage
net in a temporary copy (with the .kicad_pro and .kicad_dru beside it) and expects a clearance error naming the rule:
  HV-LV   R37 (HIT peak hold, LV) dropped 1.5 mm from the HV trunk         expects rule 'HV-LV'   (2.5 mm)
  MV1-LV  R37 dropped 0.8 mm beside an MV1 chain node (R7 pad 1, OV1)      expects rule 'MV1-LV'  (1.25 mm)
  HV-PWR  C1 (VBAT/GND) dropped 1.3 mm from the HV trunk                    expects rule 'HV-PWR'  (2.5 mm; 'HV-LV' on board B,
          where C1's nets are class SUP)
  HV-MV3  R8 (OV2/OV3) dropped 1.0 mm from the HV trunk                     expects rule 'HV-MV3'  (1.25 mm)
  foreign track inside Q4: an LV track 0.5 mm from Q4's drain, inside its courtyard  expects 'HV-LV' (the exemption
          covers only Q4's own nets; round 2 F5)
  HV-HV   an SW track (HV class, SCR anode) 1.5 mm beside the HV trunk, on a stretch with no other copper        expects rule 'HV-HV'   (2.5 mm; round 3 GP3-05)
  edge    R37 at the board edge                                              expects an edge clearance error
Exit 0 only if every case fires and the unbroken board has no clearance error.
"""
import json, os, shutil, subprocess, sys, tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'board', 'stimulus_a.kicad_pcb'))
mm = pcbnew.FromMM


def drc(path):
    # --all-track-errors: without it KiCad reports only the first error found on each track, and which one is first
    # varies between runs; a test track that breaks two rules then passed or failed by chance (2026-12-09)
    with tempfile.TemporaryDirectory() as td:
        j = os.path.join(td, 'd.json')
        subprocess.run(['kicad-cli', 'pcb', 'drc', '--all-track-errors', '--format', 'json', '-o', j, path], capture_output=True)
        return json.load(open(j))['violations']


def case(name, move, want):
    with tempfile.TemporaryDirectory() as td:
        base = os.path.splitext(PCB)[0]
        for ext in ('.kicad_pro', '.kicad_dru'):
            shutil.copy(base + ext, os.path.join(td, 'b' + ext))
        b = pcbnew.LoadBoard(PCB)
        move(b)
        p = os.path.join(td, 'b.kicad_pcb'); b.Save(p)
        v = drc(p)
    hit = [x for x in v if want(x)]
    print(f"{'ok  ' if hit else 'FAIL'} {name}: {hit[0]['description'][:90] if hit else 'no violation reported'}")
    return bool(hit)


def put(ref, x, y):
    def f(b):
        fp = b.FindFootprintByReference(ref)
        fp.SetPosition(pcbnew.VECTOR2I(x, y))
    return f


KEEP = []


def foreign_track(b):
    """An LV track (net HIT) through Q4's courtyard, 0.5 mm from its 312 V drain pad: the exemption must not cover it."""
    pad = [p for p in b.FindFootprintByReference('Q4').Pads() if p.GetNumber() == '3'][0]
    c, sz = pad.GetPosition(), pad.GetSize()
    y = c.y - sz.y // 2 - mm(0.5 + 0.1)          # track edge 0.5 mm above the pad (width 0.2 mm)
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(c.x - mm(0.8), y)); t.SetEnd(pcbnew.VECTOR2I(c.x + mm(0.8), y))
    t.SetWidth(mm(0.2)); t.SetLayer(pcbnew.F_Cu); t.SetNet(b.FindNet('HIT'))
    b.Add(t)
    KEEP.append(t)   # kept alive until saved (harmless; a wrong first guess at the flaky case, 2026-12-09)


def hv_track(b):
    """A track on net SW (HV class, a different net) 1.5 mm edge to edge beside the locked HV trunk."""
    tr = [t for t in b.GetTracks() if t.GetNetname() == 'HV' and t.IsLocked() and pcbnew.ToMM(t.GetLength()) > 40][0]
    s, e = tr.GetStart(), tr.GetEnd()
    off = tr.GetWidth() // 2 + mm(1.5) + mm(0.4)       # trunk half-width + gap + half of the 0.8 mm test track
    x = s.x - off

    def clear(yc):   # no other copper within 0.5 mm of the test track (touching copper would merge it into that net)
        box = pcbnew.BOX2I(pcbnew.VECTOR2I(x - mm(0.9), yc - mm(3.5)), pcbnew.VECTOR2I(mm(1.8), mm(7)))
        items = [t for t in b.GetTracks() if t.GetLayer() == tr.GetLayer() and t.m_Uuid != tr.m_Uuid]
        items += [p for f in b.GetFootprints() for p in f.Pads() if p.IsOnLayer(tr.GetLayer())]
        return not any(i.GetBoundingBox().Intersects(box) for i in items)
    ys = range(min(s.y, e.y) + mm(5), max(s.y, e.y) - mm(5), mm(1))
    mid = next(yc for yc in ys if clear(yc))
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(x, mid - mm(3))); t.SetEnd(pcbnew.VECTOR2I(x, mid + mm(3)))
    t.SetWidth(mm(0.8)); t.SetLayer(tr.GetLayer()); t.SetNet(b.FindNet('SW'))
    b.Add(t)
    KEEP.append(t)


def hv_piece(b, x, y, dx=0, dy=mm(3), w=0.4):
    """A short track on net HV at (x, y)."""
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(x, y)); t.SetEnd(pcbnew.VECTOR2I(x + dx, y + dy))
    t.SetWidth(mm(w)); t.SetLayer(pcbnew.F_Cu); t.SetNet(b.FindNet('HV'))
    b.Add(t)
    KEEP.append(t)


def hv_near_edge(b):
    """v1: HV copper 1.5 mm from the right edge (general edge rule 0.5 mm passes it, HV-edge 2.5 mm must not)."""
    e = b.GetBoardEdgesBoundingBox()
    hv_piece(b, e.GetRight() - mm(1.5 + 0.2), e.GetTop() + mm(28))


def hv_near_screw(b):
    """v1: HV copper 2 mm from a mounting hole's edge (HV-screw wants 3.65 mm)."""
    h = b.FindFootprintByReference('H2').Pads()[0]
    c, r = h.GetPosition(), h.GetDrillSize().x // 2
    hv_piece(b, c.x - r - mm(2.0 + 0.2), c.y - mm(1.5))


def hv_under_cap(b):
    """v1: an HV via inside a CAPKEEP area (under a film cap's body)."""
    z = [z for z in b.Zones() if z.GetIsRuleArea() and z.GetZoneName() == 'CAPKEEP'][0]
    c = z.GetBoundingBox().GetCenter()
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(c); v.SetWidth(mm(0.8)); v.SetDrill(mm(0.4)); v.SetNet(b.FindNet('HV'))
    b.Add(v)
    KEEP.append(v)


def main():
    base = [x for x in drc(PCB) if x['type'] == 'clearance' and x['severity'] == 'error']
    print(f"{'ok  ' if not base else 'FAIL'} unbroken board: {len(base)} clearance errors")
    b = pcbnew.LoadBoard(PCB)
    trunk = [t for t in b.GetTracks() if t.GetNetname() == 'HV' and t.IsLocked() and pcbnew.ToMM(t.GetLength()) > 40][0]
    tx = trunk.GetStart().x
    ty = (trunk.GetStart().y + trunk.GetEnd().y) // 2
    pad = [p for p in b.FindFootprintByReference('R7').Pads() if p.GetNetname() == 'OV1'][0]
    px, py = pad.GetPosition().x, pad.GetPosition().y
    edge = b.GetBoardEdgesBoundingBox()
    ok = not base
    ok &= case('HV-LV', put('R37', tx - mm(0.75 + 1.5 + 1.5), ty), lambda x: "'HV-LV'" in x['description'])
    # board B moved VBAT/VBAT_T1/GND into class SUP (H6), which the HV-LV rule covers at the same 2.5 mm; expect the rule for C1's class
    c1 = 'PWR' if any(p.GetNetClassName().startswith('PWR') for p in b.FindFootprintByReference('C1').Pads()) else 'LV'
    ok &= case(f'HV-{c1} (C1, supply)', put('C1', tx - mm(0.75 + 1.5 + 1.3), ty), lambda x: f"'HV-{c1}'" in x['description'] and 'C1' in str(x['items']))
    ok &= case('HV-MV3', put('R8', tx - mm(0.75 + 1.0 + 1.6), ty), lambda x: "'HV-MV3'" in x['description'])
    ok &= case('foreign track inside Q4', foreign_track, lambda x: "'HV-LV'" in x['description'] and 'HIT' in str(x['items']))
    ok &= case('MV1-LV', put('R37', px, py + mm(0.9 + 0.8 + 0.7)), lambda x: "'MV1-LV'" in x['description'] or "'MV1-PWR'" in x['description'])
    ok &= case('HV-HV', hv_track, lambda x: "'HV-HV'" in x['description'])
    ok &= case('edge', put('R37', edge.GetRight() - mm(0.6), edge.GetTop() + mm(30)), lambda x: 'edge' in x['type'])
    if any(z.GetIsRuleArea() and z.GetZoneName() == 'CAPKEEP' for z in b.Zones()):   # v1's extra rules (board B)
        ok &= case('HV-edge (v1)', hv_near_edge, lambda x: "'HV-edge'" in x['description'])
        ok &= case('HV-screw (v1)', hv_near_screw, lambda x: "'HV-screw'" in x['description'])
        ok &= case('HV-under-caps (v1)', hv_under_cap, lambda x: "HV-under-caps" in x['description'])
    print('rules fire:', 'all cases PASS' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
