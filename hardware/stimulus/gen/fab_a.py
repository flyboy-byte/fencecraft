#!/usr/bin/env python3
"""Fab files for JLCPCB from the rev A pulse board, into gen/out/fab_a/ (gitignored). Only checks/release.py copies them
into fab/<rev>/; nothing here orders anything. Adapted from flyboy-byte/wideband-work gen/export_fab.py.

  python3 gen/fab_a.py            write the files
  python3 gen/fab_a.py B          the same for v1 (board B, the one to order): board/stimulus_b.kicad_pcb -> gen/out/fab_b/
  python3 gen/fab_a.py --check    regenerate into a temporary folder and compare with gen/out/fab_a/ (Gerber date and
                                  generator lines ignored): the check checks/checks.json runs, so the hashes it records
                                  are those of the files release.py will copy

Refuses to write unless the board has 0 DRC errors, 0 unconnected items and 0 fab-relevant warnings (hole_to_hole,
copper edge clearance), and checks/jlc_rotation.py passes on it. Writes:
  stimulus_a-gerbers.zip  copper, mask, paste, silkscreen, outline, drill (PTH and NPTH)
  stimulus_a-bom.csv      Comment, Designator, Footprint, LCSC Part #   (JLC's column names), SMD parts only
  stimulus_a-cpl.csv      Designator, Mid X, Mid Y, Layer, Rotation      (Y up; rotation/position from jlc_rotation.json)
  not-fitted.csv          every footprint JLC does not place, and why
  owner-parts.csv         the through-hole parts the owner buys with the order and solders by hand
"""
import csv, datetime, json, os, re, shutil, subprocess, sys, tempfile, zipfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REV = 'b' if 'B' in sys.argv[1:] else 'a'   # v1 is board B (STATE.md "v1 prep: three stages")
STEM = f'stimulus_{REV}'
PCB = os.path.join(ROOT, 'board', STEM + '.kicad_pcb')
NETLIST = os.path.join(HERE, 'out', 'netlist_XFMR.json')
OUT = os.path.join(HERE, 'out', 'fab_' + REV)
ROT = os.path.join(ROOT, 'checks', 'jlc_rotation.json' if REV == 'a' else f'jlc_rotation_{STEM}.json')
CHECK = '--check' in sys.argv
HAND = {   # through-hole: the owner solders these (STATE.md, 2026-12-08); bought with the order from LCSC
    'C6': 'film store 10 uF 500 V, 27.5 mm pitch: hand-soldered (through-hole)',
    'C6B': ('film store 6.8 uF 500 V' if REV == 'a' else 'film store 5 uF 600 V (#121)') + ', 27.5 mm pitch: hand-soldered (through-hole)',
    'J2': 'bench header 1x6 2.54 mm: hand-soldered (through-hole)',
    'J3': 'battery JST PH 2-pin: hand-soldered (through-hole); check pin 1 = BAT+ on the silk against the battery lead',
}
WIRES = {'T2': 'off-board output transformer: wire pads P1 P2 S2, no part', 'E2': 'electrode 2 wire pad, no part',
         'J4': 'GND wire pad (bleed resistor to P1; swap-in SCR cathode; swap-in diode anode), no part',
         'J5': 'SCR gate wire pad (swap-in SCR gate), no part'}
if REV == 'b':   # v1 dropped the swap pads (D4 fitted, gen_board_b.py DROP); the caps sit on the back, still hand-soldered
    del WIRES['J4'], WIRES['J5']
LAYERS = 'F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts'
FAB_WARN = ('hole_to_hole', 'copper_edge_clearance', 'drill_out_of_range', 'annular_width', 'hole_clearance')


def sh(*cmd, cwd=ROOT):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def refkey(r):
    a = r.rstrip('0123456789'); return (a, int(r[len(a):] or 0))


def main():
    why = []
    with tempfile.TemporaryDirectory() as td:
        j = os.path.join(td, 'drc.json')
        sh('kicad-cli', 'pcb', 'drc', '--format', 'json', '-o', j, PCB)
        d = json.load(open(j))
    err = [v for v in d['violations'] if v['severity'] == 'error']
    fabw = [v for v in d['violations'] if v['type'] in FAB_WARN]
    print(f"DRC: {len(err)} errors, {len(d['unconnected_items'])} unconnected, {len(fabw)} fab-relevant warnings")
    if err or d['unconnected_items'] or fabw:
        why.append('DRC')
    rc, out = sh('python3', 'checks/jlc_rotation.py', *([] if REV == 'a' else [PCB]))
    print(('ok   ' if rc == 0 else 'FAIL ') + (out.splitlines()[-1] if out else 'jlc_rotation'))
    if rc:
        why.append('jlc_rotation')
    if why:
        sys.exit(f'refused: {", ".join(why)} failed; no files written')

    T = pcbnew.ToMM
    board = pcbnew.LoadBoard(PCB)
    rot = json.load(open(ROT))
    parts = {p['ref']: p for p in json.load(open(NETLIST))['parts']}
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    nf = dict(WIRES)
    nf.update({r: 'not fitted: ' + parts[r]['why'][:80] for r in parts if parts[r].get('dnf') and r in fps})
    nf.update({r: 'M3 mounting hole, no part' for r in fps if r.startswith('H')})
    problems = []
    for ref, f in fps.items():
        placed, hand, nfit = ref in rot, ref in HAND, ref in nf
        if placed + hand + nfit != 1:
            problems.append(f'{ref}: placed={placed} hand={hand} not-fitted={nfit} (exactly one expected)')
        if (hand or nfit) and any(p.IsOnLayer(pcbnew.F_Paste) and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for p in f.Pads()):
            problems.append(f'{ref}: not placed by JLC but has solder paste')
        if placed and parts[ref]['lcsc'] != rot[ref]['lcsc']:
            problems.append(f'{ref}: LCSC {parts[ref]["lcsc"]} in the netlist, {rot[ref]["lcsc"]} in the rotation table')
    if problems:
        sys.exit('refused:\n  ' + '\n  '.join(problems))

    if CHECK:
        final, OUT_ = OUT, tempfile.mkdtemp()
    else:
        final, OUT_ = OUT, OUT
        if os.path.isdir(OUT): shutil.rmtree(OUT)
        os.makedirs(OUT)
    write(board, rot, parts, fps, nf, OUT_)
    if CHECK:
        sys.exit(compare(OUT_, final))


def undate(name, data):
    """Drop the creation-date lines KiCad writes (comments and the optional X2 CreationDate attribute) and pin the
    job file's date: they change every run and carry no fabrication meaning."""
    t = data.decode()
    if name.endswith('.gbrjob'):
        return re.sub(r'"CreationDate":\s*"[^"]*"', '"CreationDate": "2026-01-01T00:00:00"', t).encode()
    keep = [l for l in t.split('\n') if 'CreationDate' not in l and not l.startswith('G04 Created by KiCad')
            and not (l.startswith(';') and re.search(r'\d{4}-\d\d-\d\d|\d{4}/\d\d/\d\d', l))]
    return '\n'.join(keep).encode()


def strip(name, data):
    if name.endswith(('.gbr', '.drl', '.gbrjob')) or '.g' in name[-4:]:
        return [l for l in data.decode(errors='replace').splitlines()
                if 'CreationDate' not in l and 'TF.GenerationSoftware' not in l and not l.startswith(('; DRILL file', '; FORMAT', ';', 'G04 Created'))
                and '"CreationDate"' not in l]
    return data.decode(errors='replace').splitlines()


def compare(new, old):
    bad = []
    for n in sorted(os.listdir(new)):
        a, b = os.path.join(new, n), os.path.join(old, n)
        if not os.path.exists(b): bad.append(f'{n}: missing in gen/out/fab_{REV} (run gen/fab_a.py {REV.upper()})'); continue
        if n.endswith('.zip'):
            za, zb = zipfile.ZipFile(a), zipfile.ZipFile(b)
            if sorted(za.namelist()) != sorted(zb.namelist()): bad.append(f'{n}: different file list'); continue
            for m in za.namelist():
                if strip(m, za.read(m)) != strip(m, zb.read(m)): bad.append(f'{n}/{m} differs from the board')
        elif open(a, 'rb').read() != open(b, 'rb').read():
            bad.append(f'{n} differs from the board')
    shutil.rmtree(new)
    for b in bad: print('FAIL', b)
    print(f'fab files: {"match the board" if not bad else str(len(bad)) + " differ: run gen/fab_a.py " + REV.upper()}')
    return 1 if bad else 0


def write(board, rot, parts, fps, nf, OUT):
    T = pcbnew.ToMM
    with tempfile.TemporaryDirectory() as td:
        g = os.path.join(td, 'g'); os.makedirs(g)
        rc, out = sh('kicad-cli', 'pcb', 'export', 'gerbers', '--layers', LAYERS, '-o', g + '/', PCB)
        if rc: sys.exit('gerber export failed: ' + out[-300:])
        rc, out = sh('kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th',
                     '--excellon-units', 'mm', '-o', g + '/', PCB)
        if rc: sys.exit('drill export failed: ' + out[-300:])
        names = sorted(os.listdir(g))
        # byte-stable zip (round 1, CL1): no creation dates in the files, a fixed timestamp on every entry, sorted, so
        # the same board always gives the same hash and release.py's record matches what is uploaded
        with zipfile.ZipFile(os.path.join(OUT, STEM + '-gerbers.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
            for n in names:
                zi = zipfile.ZipInfo(n, date_time=(2026, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o644 << 16
                z.writestr(zi, undate(n, open(os.path.join(g, n), 'rb').read()))
    if not CHECK: print(f'gerbers: {len(names)} files')

    groups = {}
    for ref, r in rot.items():
        groups.setdefault(r['lcsc'], {'value': parts[ref]['value'].split(' (')[0], 'fp': parts[ref]['fp'].split(':')[1],
                                      'refs': []})['refs'].append(ref)
    with open(os.path.join(OUT, STEM + '-bom.csv'), 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
        for lcsc, gr in sorted(groups.items(), key=lambda kv: refkey(sorted(kv[1]['refs'], key=refkey)[0])):
            w.writerow([gr['value'], ','.join(sorted(gr['refs'], key=refkey)), gr['fp'], lcsc])
    with open(os.path.join(OUT, STEM + '-cpl.csv'), 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for ref in sorted(rot, key=refkey):
            f, r = fps[ref], rot[ref]
            if f.GetLayer() != pcbnew.F_Cu: sys.exit(f'{ref} is not on the top')
            x, y = T(f.GetPosition().x) + r['pos_shift_mm'][0], T(f.GetPosition().y) + r['pos_shift_mm'][1]
            w.writerow([ref, f'{x:.4f}', f'{-y:.4f}', 'Top', f'{r["cpl_rot"] % 360:.0f}'])
    with open(os.path.join(OUT, 'not-fitted.csv'), 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['Designator', 'Reason'])
        for ref in sorted(nf, key=refkey): w.writerow([ref, nf[ref]])
    # plain-text lists for a reviewer without KiCad (a chat model): every footprint and every net, board mm, Y down
    with open(os.path.join(OUT, STEM + '-parts.txt'), 'w') as fh:
        fh.write('# ref | value | LCSC | x mm | y mm | rot deg | fitted by  (board origin top-left, Y down; KiCad frame)\n')
        for ref in sorted(fps, key=refkey):
            f = fps[ref]; who = 'JLC' if ref in rot else 'owner' if ref in HAND else 'not fitted'
            fh.write(f"{ref} | {f.GetValue()} | {parts.get(ref, {}).get('lcsc', '')} | {T(f.GetPosition().x) - 50:.2f} | "
                     f"{T(f.GetPosition().y) - 50:.2f} | {f.GetOrientationDegrees() % 360:.0f} | {who}\n")
    nets = {}
    for f in fps.values():
        for pad in f.Pads():
            if pad.GetNetname(): nets.setdefault(pad.GetNetname(), []).append(f"{f.GetReference()}.{pad.GetNumber()}")
    with open(os.path.join(OUT, STEM + '-nets.txt'), 'w') as fh:
        fh.write(f'# net (class) : pads   classes: board/{STEM}.kicad_pro, rules: board/{STEM}.kicad_dru\n')
        for n in sorted(nets):
            nc = board.FindNet(n).GetNetClassName()
            fh.write(f"{n} ({nc}): {' '.join(sorted(nets[n], key=lambda x: refkey(x.split('.')[0])))}\n")
    with open(os.path.join(OUT, 'owner-parts.csv'), 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['Designator', 'Value', 'LCSC Part #', 'Qty', 'Note'])
        for ref in HAND: w.writerow([ref, parts[ref]['value'], parts[ref]['lcsc'], 1, HAND[ref]])
    rc, head = sh('git', 'rev-parse', '--short', 'HEAD')
    if not CHECK: print(f'wrote {os.path.relpath(OUT, ROOT)}: {len(rot)} placed parts in {len(groups)} BOM lines, '
          f'{len(HAND)} hand-soldered, {len(nf)} not fitted (commit {head}, {datetime.date.today()})')


if __name__ == '__main__':
    main()
