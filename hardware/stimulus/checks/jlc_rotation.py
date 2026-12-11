#!/usr/bin/env python3
"""JLC places each part with its EasyEDA footprint, whose zero rotation and origin differ from KiCad's per package
(pcb-design skill, fab-files reference). Adapted from flyboy-byte/wideband-work checks/jlc_rotation.py (same author,
GPL repo). For every SMD part with an LCSC number this measures, from the EasyEDA data:
  1. the rotation correction: the turn of EasyEDA's footprint that puts each of its pads on our pad with the same pin
     function (paired by pin name where both sides name it, by the cathode band for bare-numbered diodes, else number);
  2. the origin offset left after that turn (written as a CPL position correction);
  3. pin names: EasyEDA's name on each pad against ours (PIN_FN below; this board has no .kicad_sch, its netlist is
     gen/out/netlist_XFMR.json).

  python3 checks/jlc_rotation.py [-v] [--fetch] [board]   writes checks/jlc_rotation.json (board A) or
                                                          checks/jlc_rotation_<board>.json (designator -> CPL rotation)

EasyEDA data is cached in checks/easyeda/<LCSC>.json (public part data; --fetch gets missing ones with curl). Exit 1 on: a
part with no data, no quarter turn that fits clearly better than the others, an origin offset over MAX_OFFSET, or a pad
we can't pair. Rotation sense: KiCad's; JLC's CPL taken to be the same [INFERRED: JLC's placement preview is the check].
"""
import json, math, os, re, subprocess, sys, time, urllib.request, xml.etree.ElementTree as ET

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
_args = [a for a in sys.argv[1:] if not a.startswith('-')]   # optional board path (board B: board/stimulus_b.kicad_pcb)
PCB = os.path.abspath(_args[0]) if _args else os.path.join(HERE, '..', 'board', 'stimulus_a.kicad_pcb')
NETLIST = os.path.join(HERE, '..', 'gen', 'out', 'netlist_XFMR.json')
CACHE = os.path.join(HERE, 'easyeda')
_stem = os.path.splitext(os.path.basename(PCB))[0]
OUT = os.path.join(HERE, 'jlc_rotation.json' if _stem == 'stimulus_a' else f'jlc_rotation_{_stem}.json')   # board A keeps its name (fab_a.py reads it)
VERBOSE = '-v' in sys.argv
MODULE = False
UNIT = 0.254          # EasyEDA footprint unit: 10 mil
MAX_OFFSET = 2.0      # mm; smaller offsets go into the CPL position
REPORT_OFFSET = 0.1   # mm; listed
# Pin names that mean the same, normalised (upper case, letters and digits only)
SAME = [{'VI', 'IN', 'VIN', 'INPUT'}, {'VO', 'OUT', 'VOUT', 'OUTPUT'}, {'K', 'CATHODE', 'KATHODE'}, {'A', 'ANODE'}, {'B', 'BASE'}, {'E', 'EMITTER'}, {'C', 'COLLECTOR'},
        {'S', 'SOURCE'}, {'D', 'DRAIN'}, {'G', 'GATE'}]
# Parts whose EasyEDA symbol pin names are wrong: pair by pad number, and don't compare names
# Parts whose EasyEDA footprint numbers its pads the other way from our KiCad footprint over the same land pattern:
# our pad -> EasyEDA pad, by position. Only for parts where the physical contact on each land is the same either way.
PAD_MAP = {
    # CJT A1257WR-S-6P (J1, GH-compatible): EasyEDA puts pin 1 at the end where JST's SM06B footprint has pin 6, over an
    # identical land pattern (signal row -1.6/-1.85 mm, mounting tabs on the far side). Paired by number it asked for a
    # 180 deg turn with the tabs 3.45 mm off their pads (2026-12-09). The contact on each land, and so the cable wire it
    # meets, is the same either way; only the printed numbering differs.
    'C225129': {'1': '6', '2': '5', '3': '4', '4': '3', '5': '2', '6': '1'},
}
BAD_EASYEDA_NAMES = {
    'C126712': 'TP2021-TR: EasyEDA names pin 4 GND; the 3PEAK datasheet pin table says -In (pin 2 is V-)',
}
_UNUSED = {
    'C5446': 'XC6206P332MR: EasyEDA names pin 2 Vin and pin 3 Vout; the SOT-23 pinout is 1 VSS, 2 VOUT, 3 VIN as in KiCad '
             '(REPORTED, a datasheet-extraction wiki, 2026-10-24; the Torex PDF is still to read), and upstream\'s CPL '
             'agrees with the number pairing',
}


def fetch(lcsc):
    path = os.path.join(CACHE, lcsc + '.json')
    if os.path.exists(path):
        return json.load(open(path))
    if '--fetch' not in sys.argv:
        return None
    os.makedirs(CACHE, exist_ok=True)
    # easyeda.com's CDN answers curl; it refused a browser-like user agent (2026-10-24, morning) and later Python's own
    # urllib too (403, same day), so fetch with curl
    url = f'https://easyeda.com/api/products/{lcsc}/components?version=6.5.42'
    r = subprocess.run(['curl', '-sf', '--max-time', '20', url], capture_output=True, text=True)
    if r.returncode:
        print(f'{lcsc}: fetch failed (curl exit {r.returncode})')
        return None
    d = json.loads(r.stdout)
    time.sleep(3)
    if d.get('success'):
        json.dump(d, open(path, 'w'))
        return d
    return None


def easyeda_pads(d):
    if d.get('pcbparts'):   # cached from the pcbparts parts server (mm, y down, origin at EasyEDA's)
        return {n: tuple(v) for n, v in d['pads'].items()}
    pk = d['result']['packageDetail']['dataStr']
    ox, oy = float(pk['head']['x']), float(pk['head']['y'])
    pads = {}
    for s in pk['shape']:
        if s.startswith('PAD~'):
            f = s.split('~')
            pads[f[8]] = ((float(f[2]) - ox) * UNIT, (float(f[3]) - oy) * UNIT)
    return pads


def easyeda_cathode(d, pads):
    """The pad nearest EasyEDA's cathode band: the top-silkscreen solid region (layer 3) on two-pin diode footprints."""
    if d.get('pcbparts'):
        return None
    pk = d['result']['packageDetail']['dataStr']
    ox, oy = float(pk['head']['x']), float(pk['head']['y'])
    for s in pk['shape']:
        f = s.split('~')
        if f[0] == 'SOLIDREGION' and f[1] == '3':
            nums = [float(v) for v in re.findall(r'-?\d+\.?\d*', f[3])]
            xs, ys = nums[0::2], nums[1::2]
            cx, cy = (sum(xs) / len(xs) - ox) * UNIT, (sum(ys) / len(ys) - oy) * UNIT
            return min(pads, key=lambda n: math.hypot(pads[n][0] - cx, pads[n][1] - cy))
    # No filled band: a band drawn as silk lines across the body between the pads (C173425 BZT52 draws two)
    (p1, q1), (p2, q2) = list(pads.values())[:2]
    horiz = abs(p1 - p2) > abs(q1 - q2)
    lo, hi = sorted((p1, p2) if horiz else (q1, q2))
    marks = []
    for s in pk['shape']:
        f = s.split('~')
        if f[0] == 'TRACK' and f[2] == '3':
            v = [float(x) for x in f[4].split()]
            xs, ys = [(x - ox) * UNIT for x in v[0::2]], [(y - oy) * UNIT for y in v[1::2]]
            along, across = (xs, ys) if horiz else (ys, xs)
            if max(along) - min(along) < 0.2 and max(across) - min(across) > 0.8 and lo < sum(along) / len(along) < hi:
                marks.append(sum(along) / len(along))
    if marks:
        m = sum(marks) / len(marks)
        if abs(m - (lo + hi) / 2) > 0.2:      # a line in the middle says nothing about the side
            return min(pads, key=lambda n: abs((pads[n][0] if horiz else pads[n][1]) - m))
    return None


def easyeda_pin_names(d):
    if d.get('pcbparts'):
        return dict(d['names'])
    names = {}
    for s in d['result']['dataStr']['shape']:
        if s.startswith('P~'):
            seg = s.split('^^')
            num = seg[0].split('~')[3]
            name = seg[3].split('~')[4] if len(seg) > 3 else ''
            names[num] = name
    return names


def norm(n):
    # '+' / '-' alone (some LED symbols, e.g. Lite-On C94868) mean anode / cathode; stripped, they paired by pad number and
    # turned the LED round (caught 2026-12-09)
    if n.strip() in ('+', '-'): return 'A' if n.strip() == '+' else 'K'
    return re.sub(r'[^A-Z0-9]', '', re.sub(r'_\d+$', '', n.upper()))


def rot(p, deg):
    """KiCad's orientation sense in y-down board coordinates (counter-clockwise on screen)."""
    a = math.radians(deg)
    return (p[0] * math.cos(a) + p[1] * math.sin(a), -p[0] * math.sin(a) + p[1] * math.cos(a))


# Pin functions by package convention in gen/gen_sch.py: D() puts the cathode on pad 1; NPN() is 1 B 2 E 3 C.
PIN_FN = {
    **{r: {"1": "K", "2": "A"} for r in ("D1", "D2", "D3", "D4", "D5", "D6", "D8", "D9", "D10", "D11", "D20")},
    **{r: {"1": "B", "2": "E", "3": "C"} for r in ("Q2", "Q3", "Q5", "Q6")},
    "Q7": {"1": "B", "2": "E", "3": "C"},       # SS8050 NPN C2150, emitter follower on the SCR gate
    "Q1": {"1": "G", "2": "S", "3": "D"}, "Q4": {"1": "G", "2": "S", "3": "D"},
    "Q8": {"1": "K", "2": "A", "3": "G"},       # BT151D SCR, DPAK: tab = anode
    # 74LVC1G17 SOT-23-5, Diodes datasheet p.1 (Codex readiness review 2026-12-11: U1/U5 had no functions, so the name
    # comparison skipped them). U2 (TP2021) stays out: its EasyEDA names are wrong (BAD_EASYEDA_NAMES), checked by hand
    **{r: {"1": "NC", "2": "A", "3": "GND", "4": "Y", "5": "VCC"} for r in ("U1", "U5")},
}


def schematic_pins():
    pins = {}
    for p in json.load(open(NETLIST))["parts"]:
        for n in p["pins"]:
            pins[(p["ref"], n)] = PIN_FN.get(p["ref"], {}).get(n, "")
    return pins


def lcsc_of():
    return {p["ref"]: p["lcsc"] for p in json.load(open(NETLIST))["parts"] if not p.get("dnf")}


def main():
    T = pcbnew.ToMM
    board = pcbnew.LoadBoard(PCB)
    sch = schematic_pins()
    global LCSC
    LCSC = lcsc_of()
    problems, table = [], {}
    order = {}
    if MODULE:
        import csv
        if not os.path.exists(MODULE_BOM):
            print('no out/module/module-bom.csv: run gen/module_fab.py first')
            return 77
        for r in csv.DictReader(open(MODULE_BOM)):
            for d in r['Designator'].split(','):
                order[d] = r['LCSC']
    for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
        ref = fp.GetReference()
        lcsc = LCSC.get(ref, '')
        pads = [p for p in fp.Pads() if p.GetNumber()]
        if not lcsc or not pads or any(p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD for p in pads):
            continue
        d = fetch(lcsc)
        if not d:
            problems.append(f'{ref} {lcsc}: no EasyEDA data (run with --fetch)')
            continue
        ours = {}
        for p in pads:
            r = p.GetFPRelativePosition()
            ours.setdefault(p.GetNumber(), []).append((T(r.x), T(r.y)))
        ours = {n: (sum(q[0] for q in v) / len(v), sum(q[1] for q in v) / len(v)) for n, v in ours.items()}
        theirs = easyeda_pads(d)
        names = {} if lcsc in BAD_EASYEDA_NAMES else easyeda_pin_names(d)
        if lcsc in BAD_EASYEDA_NAMES:
            print(f'  {ref}: EasyEDA pin names not used: {BAD_EASYEDA_NAMES[lcsc]}')
        # Pair our pads with theirs: by pin name when both name the pin with letters, else by number
        def canon(n):
            n = norm(n)
            for g in SAME:
                if n in g:
                    return min(g)
            return n
        their_by_name = {}
        for num, nm in names.items():
            if re.search('[A-Z]', norm(nm)) and num in theirs:
                their_by_name.setdefault(canon(nm), []).append(num)
        pair, how = {}, {}
        for n in ours:
            sname = canon(sch.get((ref, n), ''))
            cands = their_by_name.get(sname, []) if re.search('[A-Z]', sname) else []
            if len(cands) == 1 and ref[0] not in 'RC':
                pair[n], how[n] = cands[0], 'name'
            elif n in theirs:
                pair[n], how[n] = n, 'number'
        if lcsc in PAD_MAP:
            pair = {n: PAD_MAP[lcsc][n] for n in ours if n in PAD_MAP[lcsc] and PAD_MAP[lcsc][n] in theirs}
            how = {n: 'map' for n in pair}
        # A diode whose EasyEDA pins are only numbered: pair by the cathode band instead
        sk = [n for n in ours if canon(sch.get((ref, n), '')) == 'CATHODE']
        if ref[0] == 'D' and len(ours) == 2 and sk and not their_by_name:
            band = easyeda_cathode(d, theirs)
            if band:
                other_ours = [n for n in ours if n != sk[0]][0]
                other_theirs = [n for n in theirs if n != band][0]
                pair = {sk[0]: band, other_ours: other_theirs}
                how = {sk[0]: 'band', other_ours: 'band'}
        unpaired = sorted(set(ours) - set(pair))
        if unpaired:
            print(f'  {ref}: our pads {unpaired} have no EasyEDA pad (EasyEDA pads {sorted(theirs)}); fitted on the rest')
        if len(pair) < 2:
            problems.append(f'{ref} {lcsc}: fewer than 2 pads paired')
            continue
        if any(pair[n] != n for n in pair):
            print(f'  {ref}: paired by pin name: ' + ', '.join(f'our {n} = EasyEDA {pair[n]}' for n in sorted(pair) if pair[n] != n))
        common = sorted(pair)
        theirs = {n: theirs[pair[n]] for n in common}
        # Shape fit after centring both pad sets, for each quarter turn
        def centre(pts):
            return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        # Thermal tabs (a pad over 3x the median area) vary most between libraries; leads follow the package drawing, so
        # the fit and the origin are measured on the leads when there are at least two
        area = {p.GetNumber(): T(p.GetSize(pcbnew.F_Cu).x) * T(p.GetSize(pcbnew.F_Cu).y) for p in pads}
        med = sorted(area[n] for n in common)[len(common) // 2]
        leads = [n for n in common if area[n] <= 3 * med]
        if len(leads) >= 2 and len(leads) < len(common):
            print(f'  {ref}: tab pad(s) {sorted(set(common) - set(leads))} left out of the fit and origin')
            common = leads
        co, ct = centre([ours[n] for n in common]), centre([theirs[n] for n in common])
        fits = []
        for c in (0, 90, 180, 270):
            err = 0.0
            for n in common:
                tx, ty = rot((theirs[n][0] - ct[0], theirs[n][1] - ct[1]), c)
                err = max(err, math.hypot(tx - (ours[n][0] - co[0]), ty - (ours[n][1] - co[1])))
            fits.append((err, c))
        fits.sort()
        err, c = fits[0]
        # EasyEDA's land patterns are often longer, so pad centres sit up to about 0.5 mm further out: the best turn has
        # to fit within 0.8 mm and beat the next one by 0.5 mm (a wrong quarter turn is off by a pad pitch or more)
        # Only a two-terminal part fits either way round; a transistor with its tab left out also has two leads in the fit
        # but is not symmetric (it folded a TO-252's 180 into 0 until 2026-10-24)
        two_pin = len(common) == 2 and len(pads) == 2
        polar = ref[0] == 'D' and not all(re.fullmatch(r'A?\d', norm(sch.get((ref, n), '')) or '') for n in common)
        if err > 0.8:
            problems.append(f'{ref} {lcsc}: no quarter turn puts EasyEDA pads on ours (best {c} deg, {err:.2f} mm off)')
        elif fits[1][0] < err + 0.5 and not (two_pin and fits[1][1] == (c + 180) % 360):
            problems.append(f'{ref} {lcsc}: ambiguous: {fits[0][1]} and {fits[1][1]} deg fit within 0.5 mm')
        if two_pin and not polar:
            c = min(c, (c + 180) % 360)   # a resistor or capacitor fits either way round: keep the smaller turn
        # Origin: where EasyEDA's origin lands in our footprint's frame after the turn; JLC centres the part there, so the
        # CPL position is our origin moved by this vector (turned with the footprint)
        ox, oy = rot((-ct[0], -ct[1]), c)
        vx, vy = co[0] + ox, co[1] + oy
        off = math.hypot(vx, vy)
        if off > MAX_OFFSET:
            problems.append(f'{ref} {lcsc}: origin offset {off:.2f} mm after the turn')
        # Pin names on the paired pads, for the record (a pairing by number of named pins that disagree is a failure)
        mism = []
        for n in common:
            a, bname = canon(sch.get((ref, n), '')), canon(names.get(pair[n], ''))
            if ref[0] in 'RC' or not a or not bname or a == bname:
                continue
            if re.fullmatch(r'A?(\d)', a) and re.fullmatch(r'\d', bname) and a[-1] == bname:
                continue              # A1/A2 against 1/2: a bidirectional TVS
            if how.get(n) == 'band':
                continue              # polarity settled by the cathode band above
            if len(a) >= 2 and len(bname) >= 2 and (a.startswith(bname) or bname.startswith(a)):
                continue              # PF0 / PF0OSCIN, VSSA / VSS: the same pin, one name longer
            if ref[0] == 'D' and a == 'CATHODE' and bname == 'C':
                continue              # EasyEDA names a diode's cathode C
            if a == 'V' and ref[0] == 'U':
                continue              # an op-amp symbol's V+ / V- lose their sign in norm(): not comparable
            if {a, bname} == {'G', 'IN'}:
                continue              # a smart switch's IN drawn with a MOSFET symbol's G
            mism.append(f'pad {n}: schematic {a}, EasyEDA {bname}')
        if mism:
            problems.append(f'{ref} {lcsc}: pin names: ' + '; '.join(mism))
        bx, by = rot((vx, vy), fp.GetOrientationDegrees())
        kicad_rot = fp.GetOrientationDegrees() % 360
        table[ref] = {'lcsc': lcsc, 'kicad_rot': kicad_rot, 'correction': c, 'cpl_rot': (kicad_rot + c) % 360,
                      'fit_mm': round(err, 3), 'origin_offset_mm': round(off, 3), 'pins': len(common),
                      'pos_shift_mm': [round(bx, 3), round(by, 3)] if off > REPORT_OFFSET else [0.0, 0.0],
                      'paired_by': sorted(set(how.values())), 'polarized': polar}
        if VERBOSE or c not in (0,) or mism or off > REPORT_OFFSET:
            print(f'  {ref:4s} {lcsc:8s} {(d.get("source", "")[:22] if d.get("pcbparts") else d["result"]["title"][:22]):22s} correction {c:3d}  CPL {table[ref]["cpl_rot"]:5.0f}'
                  f'  fit {err:.2f} mm  offset {off:.2f} mm' + (f'  PIN NAMES: {mism}' if mism else ''))
    json.dump(table, open(OUT, 'w'), indent=1, sort_keys=True)
    if MODULE:
        # Upstream's CPL against the measurement: rotation and position (position = footprint origin, Y negated, plus the
        # measured shift, which for upstream's files is what JLC would need; a difference means their CPL or ours is off)
        import csv
        cpl = {r['Designator']: r for r in csv.DictReader(open(MODULE_CPL))}
        T = pcbnew.ToMM
        fps = {f.GetReference(): f for f in board.GetFootprints()}
        agree = 0
        for ref, t in sorted(table.items()):
            r = cpl.get(ref)
            if not r:
                problems.append(f'{ref}: measured, but not in the module CPL'); continue
            dr = (float(r['Rotation']) - t['cpl_rot']) % 360
            if dr in (180.0,) and not t['polarized'] and ref[0] in 'RCL':
                dr = 0.0
            f = fps[ref]
            ex, ey = T(f.GetPosition().x) + t['pos_shift_mm'][0], -(T(f.GetPosition().y) + t['pos_shift_mm'][1])
            dpos = math.hypot(float(r['Mid X']) - ex, float(r['Mid Y']) - ey)
            if dr or dpos > 0.3:
                problems.append(f'{ref} {t["lcsc"]}: upstream CPL rotation {float(r["Rotation"]):.0f}, measured {t["cpl_rot"]:.0f}'
                                f' (off {dr:.0f} deg); position off {dpos:.2f} mm')
            else:
                agree += 1
        print(f'module order CPL (out/module: upstream rev C plus CPL_FIX): {agree} of {len(table)} measured parts agree in '
              f'rotation and position')
    for p in problems:
        print('FAIL', p)
    print(f'jlc rotation: {len(table)} parts measured, {sum(t["correction"] != 0 for t in table.values())} need a '
          f'correction, {len(problems)} problem(s)')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
