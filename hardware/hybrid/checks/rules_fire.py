#!/usr/bin/env python3
"""Prove the custom DRC rules fire: break a copy of the board on purpose and require KiCad's DRC to report it.

  python3 checks/rules_fire.py [checks/rules_fire.json]

A clean DRC proves nothing about a rule that cannot fire. On a high-voltage board [reported: HV pulse board, 2026-12-09]
rules written `A.NetClass == 'HV'` never matched, because KiCad 10 names a net's class 'HV,Default' (use
`A.hasNetclass('HV')`); and `A.NetClass == 'Default'` matched every net, so an LV rule overrode the HV ones. DRC was
clean both times. Each case here changes one thing in a temporary copy of the board (.kicad_pro and .kicad_dru copied
beside it) and expects a violation naming the rule.

rules_fire.json:
  {"board": "board/x.kicad_pcb",
   "cases": [
    {"name": "HV-LV part", "move": "R37", "near": ["Q4", "3"], "offset_mm": [0, -2.2], "expect": "HV-LV"},
    {"name": "edge", "move": "R37", "at_mm": [120.5, 80], "expect_type": "edge"},
    {"name": "foreign track", "track": {"net": "HIT", "layer": "F.Cu", "width_mm": 0.2,
                                        "near": ["Q4", "3"], "from_mm": [-0.8, -1.0], "to_mm": [0.8, -1.0]},
     "expect": "HV-LV", "expect_item": "HIT"},
    {"name": "HV via under cap", "via": {"net": "HV", "at_mm": [100, 60], "size_mm": 0.8, "drill_mm": 0.4},
     "expect": "HV-under-caps"}]}
  - "near": [ref, pad number] makes the other coordinates offsets from that pad's centre; otherwise they are absolute.
  - "expect" is the rule name as written in the .kicad_dru; "expect_type" a substring of the DRC violation type;
    "expect_item" a substring that must appear in the violation's items (proves the right copper tripped it).
Checks made besides the cases:
  - the unbroken board has no clearance-type errors (else a case could pass on an old violation);
  - every rule named in the .kicad_dru has at least one case (a sample of rules is not enough);
  - added test copper kept its net after saving (copper laid over other copper joins that net and the case then
    tests nothing: put it on a stretch with no other copper).
DRC runs with --all-track-errors: without it KiCad reports only the first error on each track, and which one is
first varies between runs. Needs KiCad's pcbnew Python module. Exit 0 only if everything above holds.
"""
import json, os, re, shutil, subprocess, sys, tempfile

try:
    import pcbnew
except ImportError:
    print('SKIPPED rules_fire: no pcbnew module (run with KiCad\'s Python)')
    sys.exit(77)

mm = pcbnew.FromMM
KEEP = []   # SWIG objects added to a board stay referenced until it is saved


def drc(path):
    with tempfile.TemporaryDirectory() as td:
        j = os.path.join(td, 'd.json')
        subprocess.run(['kicad-cli', 'pcb', 'drc', '--all-track-errors', '--format', 'json', '-o', j, path],
                       capture_output=True)
        return json.load(open(j))['violations']


def anchor(b, near):
    if not near:
        return 0, 0
    fp = b.FindFootprintByReference(near[0])
    if fp is None:
        raise SystemExit(f'FAIL rules_fire: no footprint {near[0]}')
    pads = [p for p in fp.Pads() if p.GetNumber() == str(near[1])]
    if not pads:
        raise SystemExit(f'FAIL rules_fire: {near[0]} has no pad {near[1]}')
    c = pads[0].GetPosition()
    return c.x, c.y


def pt(b, spec, key):
    ax, ay = anchor(b, spec.get('near'))
    x, y = spec[key]
    return pcbnew.VECTOR2I(ax + mm(x), ay + mm(y))


def apply(b, c):
    """Make the case's change; return (net, uuid) of added copper to verify after saving, or None."""
    if 'move' in c:
        fp = b.FindFootprintByReference(c['move'])
        if fp is None:
            raise SystemExit(f"FAIL rules_fire: no footprint {c['move']}")
        fp.SetPosition(pt(b, c, 'offset_mm' if 'near' in c else 'at_mm'))
        return None
    if 'track' in c:
        t = c['track']
        tr = pcbnew.PCB_TRACK(b)
        s, e = pt(b, t, 'from_mm'), pt(b, t, 'to_mm')
        tr.SetStart(s); tr.SetEnd(e)
        tr.SetWidth(mm(t.get('width_mm', 0.2)))
        tr.SetLayer(b.GetLayerID(t.get('layer', 'F.Cu')))
        tr.SetNet(b.FindNet(t['net']))
        b.Add(tr); KEEP.append(tr)
        return t['net'], tr.m_Uuid.AsString()
    if 'via' in c:
        v = c['via']
        via = pcbnew.PCB_VIA(b)
        p = pt(b, v, 'at_mm')
        via.SetPosition(p)
        via.SetWidth(mm(v.get('size_mm', 0.6))); via.SetDrill(mm(v.get('drill_mm', 0.3)))
        via.SetNet(b.FindNet(v['net']))
        b.Add(via); KEEP.append(via)
        return v['net'], via.m_Uuid.AsString()
    raise SystemExit(f"FAIL rules_fire: case {c['name']} needs move, track or via")


def run_case(pcb, c):
    with tempfile.TemporaryDirectory() as td:
        base = os.path.splitext(pcb)[0]
        for ext in ('.kicad_pro', '.kicad_dru'):
            if os.path.exists(base + ext):
                shutil.copy(base + ext, os.path.join(td, 'b' + ext))
        b = pcbnew.LoadBoard(pcb)
        added = apply(b, c)
        p = os.path.join(td, 'b.kicad_pcb')
        b.Save(p)
        if added:
            net, uid = added
            b2 = pcbnew.LoadBoard(p)
            got = [t.GetNetname() for t in b2.GetTracks() if t.m_Uuid.AsString() == uid]
            if not got or got[0] != net:
                print(f"FAIL {c['name']}: test copper saved on net {got[0] if got else '?'} not {net} "
                      f"(it touches other copper; move it to a clear stretch)")
                return False
        v = drc(p)

    def hit(x):
        if 'expect' in c and f"'{c['expect']}'" not in x['description'] and c['expect'] not in x.get('rule', ''):
            return False
        if 'expect_type' in c and c['expect_type'] not in x['type']:
            return False
        if 'expect_item' in c and c['expect_item'] not in json.dumps(x.get('items', [])):
            return False
        return True
    h = [x for x in v if hit(x)]
    print(f"{'ok  ' if h else 'FAIL'} {c['name']}: {h[0]['description'][:90] if h else 'no matching violation reported'}")
    return bool(h)


def main():
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else 'checks/rules_fire.json'
    cfg = json.load(open(cfg_path))
    pcb = os.path.abspath(cfg['board'])
    ok = True
    base = [x for x in drc(pcb) if 'clearance' in x['type'] and x['severity'] == 'error']
    print(f"{'ok  ' if not base else 'FAIL'} unbroken board: {len(base)} clearance errors")
    ok &= not base
    dru = os.path.splitext(pcb)[0] + '.kicad_dru'
    rules = re.findall(r'\(rule\s+"([^"]+)"', open(dru).read()) if os.path.exists(dru) else []
    covered = {c.get('expect') for c in cfg['cases']}
    for r in rules:
        if r not in covered and r not in cfg.get('no_case_ok', {}):
            print(f"FAIL rule '{r}' has no fire case (add one, or list it in no_case_ok with the reason)")
            ok = False
    for c in cfg['cases']:
        ok &= run_case(pcb, c)
    print(f"{'PASS' if ok else 'FAIL'} rules fire: {len(cfg['cases'])} cases, {len(rules)} custom rules")
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
