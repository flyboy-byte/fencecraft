#!/usr/bin/env python3
"""Drawn schematic for pulse board A (round 1, "the biggest gap"): one KiCad sheet per block, merged into one PDF.

  python3 gen/gen_sch_kicad_a.py          generate sheets, PDF and self-check (needs kicad-cli, pdfunite)
  python3 gen/gen_sch_kicad_a.py --check  self-check the existing sheets only

Input: gen/out/netlist_XFMR.json (from gen/gen_sch.py, the source of truth). Output: board/sch_a/<block>.kicad_sch and
board/sch_a/schematic_a.pdf. Symbols come from KiCad's installed libraries, embedded in each sheet; T1, T2 get their pin
numbers remapped to the footprint's (TDK ATB3225: primary 1-4, secondary 2-3; T2 wire pads P1 P2 S2). Nets are global
labels placed on the pin ends (no wires), GND is a power symbol, so a net is the same name on every sheet. Not-fitted
parts are drawn and marked DNP. UUIDs are derived from names, so a rerun gives the same files.
Self-check: each sheet's netlist, joined by net name, must equal the JSON netlist pin for pin. ERC per sheet is not a
check here: a standalone sheet always reports power pins not driven (GND and VBAT come from other sheets) and library
links outside this project (2026-12-09: 1-2 such errors per sheet, nothing else).
Don't hand-edit the sheets; change gen_sch.py (circuit) or this file (drawing).
"""
import json, math, os, re, subprocess, sys, tempfile, uuid, xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NETLIST = os.path.join(HERE, 'out', 'netlist_XFMR.json')
OUT = os.path.join(ROOT, 'board', 'sch_a')
LIBS = '/usr/share/kicad/symbols'
NS = uuid.UUID('3b0a9f1e-6c44-4f1b-8d1e-5a2b7c9e0a11')

BLOCKS = [
    ('B1', 'B1 interface: collar connector J1, bench header J2, battery J3, bulk caps'),
    ('B2', 'B2 charger: flyback switch Q1, transformer T1, rectifier D3 (T1B, C4B not fitted)'),
    ('B3', 'B3 store C6+C6B, freewheel D4, TVS ceiling D5 D6, overvoltage cut U2/U3'),
    ('B4', 'B4 ARM detect: charge pump; the charger runs only while ARM toggles'),
    ('B5', 'B5 dump Q4 and the store-charged lamp D20'),
    ('B6', 'B6 VCAP sense: divider to the MCU ADC (J2 pin 5)'),
    ('B7', 'B7 FIRE one-shot and interlock'),
    ('B8', 'B8 output SCR Q8 (swap pads J4/J5 on sheet B9)'),
    ('B9', 'B9 output: T2 off-board transformer pads P1 P2 S2, electrode E2, bench pads J4 J5'),
    ('B11', 'B11 delivery sense: shunt R36, peak hold to HIT (J2 pin 6)'),
]
TITLE = 'Fencecraft pulse board A (rev A, bench only)'


def symbol_for(p):
    """(lib, name, rotation, pin renumbering {lib number: board number}) for one part."""
    ref, v, fp = p['ref'], p['value'], p['fp']
    if ref.startswith('R'): return 'Device', 'R', 90, None
    if ref.startswith('C'):
        return ('Device', 'C_Polarized', 90, None) if 'CP_' in fp else ('Device', 'C', 90, None)
    if ref == 'D7': return 'Diode', 'BAT54S', 0, None
    if ref.startswith('D'):
        if 'LED' in v: return 'Device', 'LED', 0, None
        if 'BAT54' in v: return 'Device', 'D_Schottky', 0, None
        if 'SMBJ' in v or 'BZT' in v: return 'Device', 'D_Zener', 0, None
        return 'Device', 'D', 0, None
    if ref in ('Q1', 'Q4'): return 'Transistor_FET', 'BSS138', 0, None
    if ref == 'Q8': return 'Device', 'Q_SCR_KAG', 0, None
    if ref.startswith('Q'): return 'Transistor_BJT', 'MMBT3904', 0, None
    if ref in ('U1', 'U5'): return '74xGxx', '74LVC1G17', 0, None
    if ref == 'U2': return 'Comparator', 'TLV7031DBV', 0, None
    if ref == 'U3': return 'Reference_Voltage', 'LM4040DBZ-2.0', 0, None
    if ref == 'T1': return 'Device', 'Transformer_1P_1S', 0, {'1': '1', '2': '4', '3': '2', '4': '3'}
    if ref == 'T1B': return 'Connector_Generic', 'Conn_01x08', 0, None
    if ref == 'T2': return 'Connector_Generic', 'Conn_01x03', 0, {'1': 'P1', '2': 'P2', '3': 'S2'}
    if ref == 'J1': return 'Connector_Generic_MountingPin', 'Conn_01x06_MountingPin', 0, None
    n = len(p['pins'])
    return 'Connector_Generic', f'Conn_01x{n:02d}', 0, None


# ---------------------------------------------------------------------------------------------------------------
# S-expressions (from wideband-work/work/gen/gen_carrier_sch.py, same author)
# ---------------------------------------------------------------------------------------------------------------
class Q(str):
    """A quoted string."""


def parse(text):
    toks = re.findall(r'"(?:\\.|[^"\\])*"|\(|\)|[^\s()"]+', text)
    stack = [[]]
    for t in toks:
        if t == '(':
            stack.append([])
        elif t == ')':
            node = stack.pop(); stack[-1].append(node)
        elif t.startswith('"'):
            stack[-1].append(Q(t[1:-1].replace('\\"', '"').replace('\\\\', '\\')))
        else:
            stack[-1].append(t)
    return stack[0][0]


def dump(node, ind=0):
    if not isinstance(node, list):
        return '"%s"' % node.replace('\\', '\\\\').replace('"', '\\"') if isinstance(node, Q) else node
    if all(not isinstance(x, list) for x in node):
        return '(' + ' '.join(dump(x) for x in node) + ')'
    head = [x for x in node if not isinstance(x, list)]
    out = '(' + ' '.join(dump(x) for x in head)
    for x in node:
        if isinstance(x, list):
            out += '\n' + '\t' * (ind + 1) + dump(x, ind + 1)
    return out + '\n' + '\t' * ind + ')'


def find(node, tag):
    return [x for x in node if isinstance(x, list) and x and x[0] == tag]


def uid(*names):
    return Q(str(uuid.uuid5(NS, '/'.join(names))))


def f(v):
    return ('%.4f' % v).rstrip('0').rstrip('.')


_libcache = {}


def lib_symbol(lib, name):
    if lib not in _libcache:
        _libcache[lib] = {s[1]: s for s in find(parse(open(f'{LIBS}/{lib}.kicad_sym').read()), 'symbol')}
    sym = [x for x in _libcache[lib][name]]
    ext = find(sym, 'extends')
    if ext:
        parent = lib_symbol(lib, ext[0][1])
        props = {p[1]: p for p in find(sym, 'property')}
        merged = []
        for x in parent:
            if isinstance(x, list) and x[0] == 'property' and x[1] in props:
                merged.append(props.pop(x[1]))
            elif isinstance(x, list) and x[0] == 'symbol':
                merged.append([x[0], Q(x[1].replace(parent[1].split(':')[-1] + '_', name + '_', 1))] + x[2:])
            else:
                merged.append(x)
        sym = merged[:merged.index(next(m for m in merged if isinstance(m, list)))] + list(props.values()) + \
            [m for m in merged if isinstance(m, list)]
    sym = [x for x in sym]
    sym[1] = Q(f'{lib}:{name}')
    return sym


def renumbered(sym, remap, new_id):
    """A deep copy of a library symbol with pin numbers changed (the drawing stays)."""
    s = parse(dump(sym))
    s[1] = Q(new_id)
    base_old = sym[1].split(':')[-1]
    for sub in find(s, 'symbol'):
        sub[1] = Q(sub[1].replace(base_old + '_', new_id.split(':')[-1] + '_', 1))
        for p in find(sub, 'pin'):
            num = find(p, 'number')[0]
            num[1] = Q(remap.get(num[1], num[1]))
    return s


def sym_pins(symnode):
    out = {}
    base = symnode[1].split(':')[-1]
    for sub in find(symnode, 'symbol'):
        m = re.fullmatch(re.escape(base) + r'_(\d+)_(\d+)', sub[1])
        if not m or m.group(2) not in ('0', '1') or int(m.group(1)) not in (0, 1):
            continue
        for p in find(sub, 'pin'):
            at = find(p, 'at')[0]
            out[find(p, 'number')[0][1]] = (float(at[1]), float(at[2]))
    return out


def font(size=1.27):
    return ['effects', ['font', ['size', f(size), f(size)]]]


def prop(name, value, x, y, hide=False, ang=0, just=None):
    p = ['property', Q(name), Q(value), ['at', f(x), f(y), str(ang)]]
    if hide:
        p.append(['hide', 'yes'])
    p.append(font() + ([['justify', just]] if just else []))
    return p


# ---------------------------------------------------------------------------------------------------------------
X0, Y0, DX, DY, COLS = 33.02, 50.8, 55.88, 25.4, 5     # A4: 5 columns, 6 rows of cells


def sheet(block, title, parts, page, pages):
    libsyms, have, items = [], {}, []

    def need(lib, name, remap, ref):
        key = f'{lib}:{name}' if not remap else f'fencecraft:{ref}_{name}'
        if key not in have:
            s = lib_symbol(lib, name)
            if remap: s = renumbered(s, remap, key)
            libsyms.append(s); have[key] = s
        return key, have[key]

    gnd_id, gnd = need('power', 'GND', None, '')
    n = 0
    for p in parts:
        lib, name, rot, remap = symbol_for(p)
        lib_id, sym = need(lib, name, remap, p['ref'])
        pins = sym_pins(sym)
        missing = set(p['pins']) - set(pins)
        assert not missing, f"{p['ref']}: symbol {lib_id} has no pin {missing}"
        big = p['ref'][0] in 'UTJ'
        col, row = n % COLS, n // COLS
        n += 1 if not big else 2 if col < COLS - 1 else 1
        x, y = X0 + col * DX + (DX / 2 if big and col < COLS - 1 else 0), Y0 + row * DY
        a = math.radians(rot)
        ext = max([abs(py) for _, py in pins.values()] + [2.54]) if rot == 0 else 2.54
        ends = {}
        for num, (px, py) in pins.items():
            ends[num] = (round(x + px * math.cos(a) - py * math.sin(a), 4),
                         round(y - px * math.sin(a) - py * math.cos(a), 4))
        key = p['ref']
        node = ['symbol', ['lib_id', Q(lib_id)], ['at', f(x), f(y), str(rot)], ['unit', '1'], ['body_style', '1'],
                ['exclude_from_sim', 'no'], ['in_bom', 'yes'], ['on_board', 'yes'], ['in_pos_files', 'yes'],
                ['dnp', 'yes' if p['dnf'] else 'no'], ['uuid', uid('sym', key)],
                *(two := [prop('Reference', p['ref'], x, y - ext - 1.27, ang=rot), prop('Value', p['value'][:24], x, y + ext + 1.27, ang=rot)]
                  if len(pins) == 2 else
                  [prop('Reference', p['ref'], x - 3.81, y + ext + 3.81, just='right'), prop('Value', p['value'][:24], x - 3.81, y + ext + 6.35, just='right')]),
                prop('Footprint', p['fp'], x, y, True), prop('Datasheet', '', x, y, True),
                prop('Description', p.get('why', ''), x, y, True)]
        if p.get('lcsc'):
            node.append(prop('LCSC', p['lcsc'], x, y, True))
        for num in sorted(pins):
            node.append(['pin', Q(num), ['uuid', uid('pin', key, num)]])
        node.append(['instances', ['project', Q('sch_a'), ['path', Q('/' + uid('sheet', block)), ['reference', Q(p['ref'])], ['unit', '1']]]])
        items.append(node)
        for num, (ex, ey) in ends.items():
            net = p['pins'].get(num)
            if net is None or net.startswith('NC_'):
                items.append(['no_connect', ['at', f(ex), f(ey)], ['uuid', uid('nc', key, num)]])
            elif net == 'GND':
                dx, dy = ex - x, ey - y   # the symbol points away from the part, so it never sits on the part's text
                grot = (90 if dx > 0 else 270) if abs(dx) >= abs(dy) else (0 if dy > 0 else 180)
                items.append(['symbol', ['lib_id', Q(gnd_id)], ['at', f(ex), f(ey), str(grot)], ['unit', '1'], ['body_style', '1'],
                              ['exclude_from_sim', 'no'], ['in_bom', 'no'], ['on_board', 'no'], ['dnp', 'no'],
                              ['uuid', uid('gnd', key, num)], prop('Reference', f'#PWR{len(items):03d}', ex, ey + 6, True),
                              prop('Value', 'GND', ex, ey + 3.8, True), ['pin', Q('1'), ['uuid', uid('gndpin', key, num)]],
                              ['instances', ['project', Q('sch_a'), ['path', Q('/' + uid('sheet', block)),
                               ['reference', Q(f'#PWR{block}{key}{num}')], ['unit', '1']]]]])
            else:
                dx, dy = ex - x, ey - y
                ang = (0 if dx > 0 else 180) if abs(dx) >= abs(dy) else (270 if dy > 0 else 90)
                just = 'left' if ang in (0, 90) else 'right'
                items.append(['global_label', Q(net), ['shape', 'passive'], ['at', f(ex), f(ey), str(ang)],
                              ['fields_autoplaced', 'yes'], ['effects', ['font', ['size', '1.27', '1.27']], ['justify', just]],
                              ['uuid', uid('lbl', key, num)],
                              ['property', Q('Intersheetrefs'), Q('${INTERSHEET_REFS}'), ['at', f(ex), f(ey), '0'],
                               ['hide', 'yes'], font()]])
    items.append(['text', Q(title), ['exclude_from_sim', 'no'], ['at', '15.24', '27.94', '0'],
                  ['effects', ['font', ['size', '2.2', '2.2'], ['bold', 'yes']], ['justify', 'left']], ['uuid', uid('title', block)]])
    items.append(['text', Q('Nets connect by label name across all sheets. Source: gen/gen_sch.py (reasons for every value). '
                            'DNP = not fitted.'), ['exclude_from_sim', 'no'], ['at', '15.24', '33.02', '0'],
                  ['effects', ['font', ['size', '1.27', '1.27']], ['justify', 'left']], ['uuid', uid('note', block)]])
    sch = ['kicad_sch', ['version', '20260306'], ['generator', Q('eeschema')], ['generator_version', Q('10.0')],
           ['uuid', uid('sheet', block)], ['paper', Q('A4')],
           ['title_block', ['title', Q(TITLE)], ['date', Q('2026-12-09')], ['rev', Q('A')],
            ['comment', '1', Q(title)], ['comment', '2', Q(f'Sheet {page} of {pages}; generated by gen/gen_sch_kicad_a.py')]],
           ['lib_symbols'] + libsyms] + items + \
          [['sheet_instances', ['path', Q('/'), ['page', Q(str(page))]]], ['embedded_fonts', 'no']]
    return dump(sch) + '\n'


def main():
    d = json.load(open(NETLIST))
    os.makedirs(OUT, exist_ok=True)
    pdfs = []
    with tempfile.TemporaryDirectory() as td:
        for i, (b, title) in enumerate(BLOCKS, 1):
            parts = [p for p in d['parts'] if p['block'] == b]
            path = os.path.join(OUT, f'{b}.kicad_sch')
            open(path, 'w').write(sheet(b, title, parts, i, len(BLOCKS)))
            pdf = os.path.join(td, f'{i:02d}.pdf')
            r = subprocess.run(['kicad-cli', 'sch', 'export', 'pdf', '-o', pdf, path], capture_output=True, text=True)
            if r.returncode: sys.exit(f'PDF export failed for {b}: {r.stderr[-400:]}')
            pdfs.append(pdf)
        subprocess.run(['pdfunite', *pdfs, os.path.join(OUT, 'schematic_a.pdf')], check=True)
    print('wrote', os.path.relpath(OUT, ROOT), f'({len(BLOCKS)} sheets, schematic_a.pdf)')
    return selfcheck()


def selfcheck():
    d = json.load(open(NETLIST))
    want = {}
    for p in d['parts']:
        for num, net in p['pins'].items():
            if not net.startswith('NC_'):   # no-connect pins: drawn with an X, on no net
                want.setdefault(net, set()).add((p['ref'], num))
    got = {}
    with tempfile.TemporaryDirectory() as td:
        for b, _ in BLOCKS:
            xml = os.path.join(td, f'{b}.xml')
            subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', xml,
                            os.path.join(OUT, f'{b}.kicad_sch')], capture_output=True, check=True)
            for net in ET.parse(xml).getroot().iter('net'):
                name = net.get('name').lstrip('/')
                nodes = {(n.get('ref'), n.get('pin')) for n in net.iter('node') if not n.get('ref').startswith('#')}
                if name.startswith('unconnected-') or name.startswith('Net-('):
                    if name.startswith('Net-(') and nodes: got.setdefault('?' + name, set()).update(nodes)
                    continue
                got.setdefault(name, set()).update(nodes)
    bad = 0
    for net in sorted(set(want) | set(got)):
        if want.get(net, set()) != got.get(net, set()):
            bad += 1
            print(f'FAIL {net}: missing {sorted(want.get(net, set()) - got.get(net, set()))} '
                  f'extra {sorted(got.get(net, set()) - want.get(net, set()))}')
    print(f'schematic self-check: {len(want)} nets, {bad} problems')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(selfcheck() if '--check' in sys.argv else main())
