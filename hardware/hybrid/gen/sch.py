#!/usr/bin/env python3
"""Drawn schematic of the hybrid pulse stage (#143): one KiCad sheet per block, merged into one PDF.

Copied 2026-12-12 from hardware/stimulus/gen/gen_sch_kicad_a.py (v1's generator) and changed here only; nothing is
imported from v1. Changes: the hybrid netlist (gen/out/netlist.json, both boards), the series SCR pair Q8 + Q8B and the
trigger SCR Q9, the output sheet split into B9 (main board: store, L1, trigger stage, link pads JH) and H (the potted
trigger head: T3, DH1, DT1, E1, JK), v1's sheet notes about T2 and J4/J5 removed, no block-diagram cover page.

  python3 gen/sch.py          generate sheets, PDF and self-check (needs kicad-cli, pdfunite)
  python3 gen/sch.py --check  self-check the existing sheets only

Output: board/sch/<block>.kicad_sch and board/sch/schematic_hybrid.pdf. Nets are global labels on the pin ends, GND a
power symbol, so a net has the same name on every sheet (JH and JK carry the same four nets: they are the wires).
Self-check: the sheets' netlist, joined by net name, must equal the JSON netlist pin for pin.
Don't hand-edit the sheets; change gen/netlist.py (circuit) or this file (drawing).
"""
import collections, json, math, os, re, subprocess, sys, tempfile, uuid, xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NETLIST = os.path.join(HERE, 'out', 'netlist.json')
REV = 'hybrid'
OUT = os.path.join(ROOT, 'board', 'sch')
LIBS = '/usr/share/kicad/symbols'
NS = uuid.UUID('3b0a9f1e-6c44-4f1b-8d1e-5a2b7c9e0a11')

BLOCKS = [
    ('B1', 'B1 interface: collar connector J1 (VBAT, GND, ARM, FIRE, VCAP, HIT), bulk caps'),
    ('B2', 'B2 charger: flyback switch Q1, transformer T1, rectifier D3 (T1B, C4B not fitted)'),
    ('B3', 'B3 store top-up path: freewheel D4, TVS ceiling D5 D6, overvoltage cut U2'),
    ('B4', 'B4 ARM detect: charge pump; the charger runs only while ARM toggles'),
    ('B5', 'B5 dump Q4 and the store-charged lamp D20'),
    ('B6', 'B6 VCAP sense: divider to the MCU ADC'),
    ('B7', 'B7 FIRE one-shot and interlock'),
    ('B8', 'B8 series SCR pair: Q8 (upper, floating gate drive DU1 R32U R33U C13U) and Q8B (lower)'),
    ('B9', 'B9 main-board output: store C15 + C15B, L1, trigger stage Q9 C16 C16B D30, link pads JH to the head'),
    ('H', 'H trigger head (potted, kV): trigger coil T3, 12 kV diodes DH1 DT1, electrode 1 E1, link pads JK'),
    ('B11', 'B11 delivery sense: shunt R36, peak hold to HIT'),
]
HEAD = {'DH1', 'DT1', 'T3', 'E1', 'JK'}
TITLE = 'Fencecraft hybrid pulse stage (research #143, not v1, not ordered)'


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
    if ref in ('Q8', 'Q8B', 'Q9'): return 'Device', 'Q_SCR_KAG', 0, None   # BT151D: 1 K, 2 A (tab), 3 G
    if ref == 'T3': return 'Device', 'Transformer_1P_1S', 0, {'1': 'P1', '2': 'P2', '3': 'S1', '4': 'S2'}
    if ref in ('JH', 'JK'): return 'Connector_Generic', 'Conn_01x04', 0, {'1': 'P1', '2': 'P2', '3': 'S1', '4': 'S2'}
    if ref.startswith('L'): return 'Device', 'L', 90, None
    if ref.startswith('Q'): return 'Transistor_BJT', 'MMBT3904', 0, None
    if ref in ('U1', 'U5'): return '74xGxx', '74LVC1G17', 0, None
    if ref == 'U2': return 'Comparator', 'MCP65R41', 0, None   # same pinout as the fitted TP2021 (1 Out, 2 V-, 3 +, 4 -, 5 Vref, 6 V+)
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


def pin_out(symnode):
    """{number: outward unit vector in the library's frame (y up)}: a pin's angle points from its end to the body."""
    out = {}
    base = symnode[1].split(':')[-1]
    for sub in find(symnode, 'symbol'):
        m = re.fullmatch(re.escape(base) + r'_(\d+)_(\d+)', sub[1])
        if not m or m.group(2) not in ('0', '1') or int(m.group(1)) not in (0, 1):
            continue
        for p in find(sub, 'pin'):
            ang = math.radians(float(find(p, 'at')[0][3]))
            out[find(p, 'number')[0][1]] = (-round(math.cos(ang)), -round(math.sin(ang)))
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
# Layout: (x, y, rotation) per part on an A4 sheet, mm, y down; snapped to the 1.27 mm grid. Wires are routed between
# pins of the same net on the sheet (Manhattan, avoiding other nets' pins and wires); GND and VBAT are power symbols;
# a net that also lives on another sheet gets one global label (LABEL_AT picks the pin, else its first pin);
# connector pins and LABEL_ALL nets get a label at every pin, no wires. Round 2 F1: "draw the wires".
# Rotations: R/C 0 = vertical, pin 1 on top; 90 = horizontal, pin 1 left; 270 = pin 1 right. Diodes 0 = cathode
# left; 180 = cathode right; 270 = cathode on top; 90 = cathode below. LED 90 = anode on top.
LAYOUT = {
    'B1': {'J1': (60.96, 80.01, 0), 'F1': (88.9, 69.85, 90),
           'C1': (111.76, 87.63, 0), 'C2': (137.16, 87.63, 0), 'C3': (162.56, 87.63, 0)},
    'B2': {'C4': (40.64, 69.85, 90), 'R1': (54.61, 73.66, 0), 'D1': (74.93, 73.66, 270), 'Q2': (67.31, 85.09, 0),
           'U1': (93.98, 69.85, 0), 'R2': (110.49, 69.85, 90), 'Q1': (124.46, 69.85, 0), 'R3': (127.0, 78.74, 0),
           'R4': (120.65, 92.71, 270), 'D2': (134.62, 55.88, 270), 'C5': (121.92, 52.07, 270), 'R5': (121.92, 41.91, 270),
           'T1': (160.02, 64.77, 0), 'R201': (180.34, 59.69, 90), 'R203': (175.26, 50.8, 180), 'R200': (175.26, 80.01, 0),
           'R202': (180.34, 69.85, 90), 'D3': (194.31, 59.69, 180)},
    'B3': {'C6': (30.48, 64.77, 0), 'C6B': (53.34, 64.77, 0), 'D4': (76.2, 64.77, 270), 'D5': (96.52, 64.77, 270),
           'D6': (96.52, 72.39, 270), 'R6': (127.0, 64.77, 0), 'R7': (127.0, 72.39, 0), 'R8': (127.0, 80.01, 0),
           'R9': (127.0, 87.63, 0), 'R10': (127.0, 95.25, 0), 'U2': (152.4, 91.44, 0), 'C20': (149.86, 111.76, 0),
           'R12': (167.64, 91.44, 90), 'Q3': (176.53, 91.44, 0)},
    'B4': {'R13': (40.64, 69.85, 90), 'C7': (55.88, 69.85, 90), 'D7': (78.74, 64.77, 0), 'C8': (96.52, 72.39, 0),
           'R14': (106.68, 72.39, 0), 'D8': (124.46, 60.96, 180), 'C9': (137.16, 68.58, 0), 'R15': (147.32, 68.58, 0)},
    'B5': {'R16': (63.5, 60.96, 0), 'R17': (63.5, 68.58, 0), 'Q4': (60.96, 77.47, 0),
           'R18': (38.1, 60.96, 0), 'R19': (38.1, 68.58, 0), 'R20': (38.1, 76.2, 0), 'R21': (38.1, 83.82, 0),
           'D9': (45.72, 91.44, 270), 'C10': (58.42, 91.44, 0), 'Q5': (76.2, 106.68, 0), 'R22': (66.04, 106.68, 90),
           'R400': (99.06, 60.96, 0), 'R410': (99.06, 68.58, 0), 'R420': (99.06, 76.2, 0), 'R430': (99.06, 83.82, 0),
           'D20': (99.06, 91.44, 90)},
    'B6': {'R23': (50.8, 60.96, 0), 'R24': (50.8, 68.58, 0), 'R25': (50.8, 76.2, 0), 'R26': (50.8, 83.82, 0),
           'R27': (50.8, 91.44, 0), 'C11': (63.5, 91.44, 0)},
    'B7': {'R290': (48.26, 69.85, 90), 'C12': (60.96, 69.85, 90), 'R28': (38.1, 73.66, 0), 'R29': (68.58, 73.66, 0), 'Q6': (78.74, 85.09, 0),
           'R30': (60.96, 85.09, 90), 'U5': (93.98, 69.85, 0), 'R31': (111.76, 69.85, 90), 'Q7': (120.65, 69.85, 0),
           'R271': (106.68, 77.47, 0)},
    'B8': {'DU1': (78.74, 60.96, 180), 'R32U': (99.06, 60.96, 90), 'Q8': (124.46, 60.96, 0), 'C13U': (99.06, 74.93, 0),
           'R33U': (111.76, 74.93, 0),
           'R32': (99.06, 92.71, 90), 'Q8B': (124.46, 92.71, 0), 'C13': (99.06, 106.68, 0), 'R33': (111.76, 106.68, 0),
           'R34': (144.78, 106.68, 0)},
    'B9': {'C15': (38.1, 68.58, 0), 'C15B': (58.42, 68.58, 0), 'L1': (78.74, 60.96, 90),
           'R205': (96.52, 64.77, 0), 'R205B': (96.52, 80.01, 0), 'C16': (109.22, 92.71, 0), 'C16B': (121.92, 92.71, 0),
           'D30': (134.62, 92.71, 270), 'Q9': (162.56, 99.06, 0), 'R206': (142.24, 104.14, 90), 'R207': (152.4, 110.49, 0),
           'JH': (190.5, 80.01, 0), 'E2': (40.64, 99.06, 0), 'R39': (55.88, 102.87, 0)},
    'H': {'JK': (50.8, 76.2, 0), 'T3': (93.98, 80.01, 0), 'DH1': (134.62, 66.04, 180), 'DT1': (134.62, 88.9, 180),
          'E1': (165.1, 76.2, 0)},
    'B11': {'R36': (45.72, 73.66, 0), 'D10': (55.88, 69.85, 180), 'C14': (66.04, 73.66, 0), 'R38': (73.66, 73.66, 0),
            'R37': (83.82, 69.85, 90), 'D11': (93.98, 73.66, 270)},
}
LABEL_AT = {'B3': {'HV': ('C6', '1')}, 'B5': {'HV': ('R18', '1')}, 'B2': {'HV': ('D3', '1')}}
LABEL_ALL = {'B3': {'VREF'}, 'B9': {'E2'}}
TEXT_LEFT = {'B2': {'R1'}, 'B3': {'R6', 'R7', 'R8', 'R9', 'R10'}, 'B5': {'R18', 'R19', 'R20', 'R21', 'R400', 'R410', 'R420', 'R430'},
             'B6': {'R23', 'R24', 'R25', 'R26', 'R27'}}
# Volts at the nodes that matter (from ../archive/rev-a/board-a-guide.md, net voltage map): (x, y, text)
NOTES = {
    'B2': [(40.64, 100.33, 'Each ARM edge starts one charge cycle; Q2 ends it at 0.8 A in T1\'s primary (R3 0.75 ohm).'),
           (40.64, 104.14, 'DRAIN: about 35 V while charging (4.2 + 312/10.2) plus the spike, clamped by D2, C5, R5. Q1 is rated 60 V.'),
           (40.64, 107.95, 'SA / SB / SEC: up to HV at the end of charge, about -43 V while Q1 is on. HV: up to 333 V (the OV cut, 345 V worst case).'),
           (40.64, 111.76, 'R200, R201 fitted set T1\'s polarity; R202, R203 (DNP) reverse it. T1B and C4B (second-source charger in'),
           (40.64, 115.57, 'gen_sch.py) have no footprint on this board and are not drawn.')],
    'B3': [(25.4, 53.34, 'HV 312 V target; OV cut 333 V (322-345 V worst case)'), (129.54, 68.58, 'OV1 248 V'),
           (129.54, 76.2, 'OV2 166 V'), (129.54, 83.82, 'OV3 83 V'), (129.54, 89.66, 'OVD 1.248 V'),
           (99.06, 68.58, 'TVM'),
           (30.48, 116.84, 'At the cut U2 output goes high, Q3 pulls ACIN low: the charger stops whatever ARM does. TVM: about HV/2.'),
           (30.48, 120.65, 'U2 (TP2021) has its own 1.248 V reference (pin 5 to pin 4) and runs from VBAT, so the cut works with ARM stopped.')],
    'B5': [(25.4, 53.34, 'HV 312 V'), (101.6, 64.77, 'LC1 234 V'), (101.6, 72.39, 'LC2 157 V'), (101.6, 80.01, 'LC3 79 V'),
           (40.64, 64.77, 'GF1 238 V'), (40.64, 72.39, 'GF2 164 V'), (40.64, 80.01, 'GF3 89 V'), (66.04, 64.77, 'DM1'),
           (30.48, 116.84, 'Q4 dumps the store through R16+R17 (20 k) when CHGS falls: about 1 s after ARM stops.'),
           (30.48, 120.65, 'While ARM runs, CHGS holds Q5 on and DG low. The lamp chain bleeds ~78 uA; D20 lit = store charged.')],
    'B6': [(53.34, 64.77, 'VS1 235 V'), (53.34, 72.39, 'VS2 157 V'), (53.34, 80.01, 'VS3 80 V'), (25.4, 53.34, 'HV 312 V'),
           (30.48, 116.84, 'VCAP = store / 133.8: 312 V reads 2.33 V, 30 V reads 0.22 V, 442 V (fault) 3.30 V.')],
    'B7': [(30.48, 116.84, 'A FIRE edge gives one ~120 us gate pulse at VBAT level (U5 Schmitt, C12 x R29). A held level does nothing.'),
           (30.48, 124.46, 'R290 limits the edge current so Q6 can hold FT low against it (sim/interlock_fix.cir).'),
           (30.48, 120.65, 'Q6 holds FT low while CHGF is up: no FIRE while the charger runs.')],
    'B8': [(30.48, 116.84, 'Q8 and Q8B in series in the return: one shorted SCR alone still blocks the store '
                           '(sim/hybrid.py: DC fault 0.000 mA with the pair,'),
           (30.48, 120.65, '16.4 mA with one SCR shorted). Q8 floats on SWM: its gate drive comes through DU1, R32U, R33U, C13U.')],
    'B9': [(30.48, 116.84, 'HV: store C15 + C15B, 12.2 uF at 312 V (0.59 J). L1 feeds it to the head as HVL. TP: ~170 V tap, clamped by'),
           (30.48, 120.65, 'D30 (SMBJ150A); Q9 fires C16 + C16B into the coil primary through JH (TP, TA). Main board <= 442 V worst case.')],
    'H': [(30.48, 116.84, 'kV only on this board, potted. T3 (MODE 90-150-0, ~1:26) lifts OUT to kV (sim open air 6.95 kV) to break the'),
          (30.48, 120.65, 'hair; the store then follows through DH1. DH1 and DT1: YFW CL04-12, 12 kV each. JK wires to JH on the main board.')],
    'B11': [(30.48, 116.84, 'RET across the shunt R36; HIT holds the peak for the MCU ADC.')],
}
POWER_NETS = {'GND': ('power', 'GND'), 'VBAT': ('power', '+BATT')}
G = 1.27


def snap(v):
    return round(round(v / G) * G, 4)


def seg_points(a, b):
    return [a, b]


def on_seg(p, a, b, strict=False):
    """p on the axis-aligned segment a-b (strict: not at its ends)."""
    (px, py), (ax, ay), (bx, by) = p, a, b
    eq = lambda u, v: abs(u - v) < 1e-3
    if eq(ax, bx) and eq(px, ax) and min(ay, by) - 1e-3 <= py <= max(ay, by) + 1e-3:
        return not (strict and (eq(py, ay) or eq(py, by)))
    if eq(ay, by) and eq(py, ay) and min(ax, bx) - 1e-3 <= px <= max(ax, bx) + 1e-3:
        return not (strict and (eq(px, ax) or eq(px, bx)))
    return False


def overlap(a, b, c, d):
    """Collinear overlap of more than a point between two axis-aligned segments."""
    if abs(a[0] - b[0]) < 1e-3 and abs(c[0] - d[0]) < 1e-3 and abs(a[0] - c[0]) < 1e-3:
        lo, hi = max(min(a[1], b[1]), min(c[1], d[1])), min(max(a[1], b[1]), max(c[1], d[1]))
        return hi - lo > 1e-3
    if abs(a[1] - b[1]) < 1e-3 and abs(c[1] - d[1]) < 1e-3 and abs(a[1] - c[1]) < 1e-3:
        lo, hi = max(min(a[0], b[0]), min(c[0], d[0])), min(max(a[0], b[0]), max(c[0], d[0]))
        return hi - lo > 1e-3
    return False


def crosses_box(a, b, box):
    x0, y0, x1, y1 = box
    if abs(a[0] - b[0]) < 1e-3:
        return x0 < a[0] < x1 and min(a[1], b[1]) < y1 and max(a[1], b[1]) > y0
    return y0 < a[1] < y1 and min(a[0], b[0]) < x1 and max(a[0], b[0]) > x0


def sheet(block, title, parts, page, pages, offsheet):
    libsyms, have, items = [], {}, []

    def need(lib, name, remap, ref):
        key = f'{lib}:{name}' if not remap else f'fencecraft:{ref}_{name}'
        if key not in have:
            s = lib_symbol(lib, name)
            if remap: s = renumbered(s, remap, key)
            libsyms.append(s); have[key] = s
        return key, have[key]

    lay = LAYOUT.get(block, {})
    pinends = []          # (net, (x, y), ref, pin, outward direction (dx, dy), is_connector)
    boxes = {}
    n = 0
    for p in parts:
        lib, name, rot0, remap = symbol_for(p)
        lib_id, sym = need(lib, name, remap, p['ref'])
        pins = sym_pins(sym)
        missing = set(p['pins']) - set(pins)
        assert not missing, f"{p['ref']}: symbol {lib_id} has no pin {missing}"
        if p['ref'] in lay:
            x, y, rot = lay[p['ref']]
        else:   # not laid out: a grid cell low on the sheet (and say so)
            print(f'  {block}: {p["ref"]} has no layout entry; placed on the spare grid')
            x, y, rot = 40.64 + (n % 6) * 30.48, 132.08 + (n // 6) * 15.24, rot0; n += 1
        x, y = snap(x), snap(y)
        a = math.radians(rot)
        ends = {num: (snap(x + px * math.cos(a) - py * math.sin(a)), snap(y - px * math.sin(a) - py * math.cos(a)))
                for num, (px, py) in pins.items()}
        xs, ys = [e[0] for e in ends.values()], [e[1] for e in ends.values()]
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
        if bx1 - bx0 < 1: bx0, bx1 = x - 1.27, x + 1.27
        else: bx0, bx1 = bx0 + 1.0, bx1 - 1.0
        if by1 - by0 < 1: by0, by1 = y - 1.27, y + 1.27
        else: by0, by1 = by0 + 1.0, by1 - 1.0
        boxes[p['ref']] = (bx0, by0, bx1, by1)
        key = p['ref']
        tall = (by1 - by0) > (bx1 - bx0)
        rot_t = rot % 180          # 180 would print upside down: KiCad keeps 0 readable
        shown = p['value'].replace(' (K=1)', '')[:32]
        left = p['ref'] in TEXT_LEFT.get(block, set())
        # field angles are stored relative to the symbol: giving each the symbol's rotation shows it horizontal
        if len(pins) <= 2 and tall:
            tx, j = (bx0 - 1.5, 'right') if left else (bx1 + 1.5, 'left')
            texts = [prop('Reference', p['ref'], tx, y - 1.0, just=j, ang=rot_t), prop('Value', shown, tx, y + 1.6, just=j, ang=rot_t)]
        elif len(pins) <= 2:
            texts = [prop('Reference', p['ref'], x, by0 - 1.8, ang=rot_t), prop('Value', shown, x, by1 + 2.2, ang=rot_t)]
        elif p['ref'].startswith('Q'):
            texts = [prop('Reference', p['ref'], x + 4.6, y - 1.0, just='left', ang=rot_t), prop('Value', shown, x + 4.6, y + 1.6, just='left', ang=rot_t)]
        elif p['ref'].startswith('T'):
            texts = [prop('Reference', p['ref'], x, by1 + 2.4, ang=rot_t), prop('Value', shown, x, by1 + 4.8, ang=rot_t)]
        else:
            texts = [prop('Reference', p['ref'], bx1 + 1.0, by0 - 1.0, just='left', ang=rot_t), prop('Value', shown, bx1 + 1.0, by0 + 1.6, just='left', ang=rot_t)]
        node = ['symbol', ['lib_id', Q(lib_id)], ['at', f(x), f(y), str(rot)], ['unit', '1'], ['body_style', '1'],
                ['exclude_from_sim', 'no'], ['in_bom', 'yes'], ['on_board', 'yes'], ['in_pos_files', 'yes'],
                ['dnp', 'yes' if p['dnf'] else 'no'], ['uuid', uid('sym', key)], *texts,
                prop('Footprint', p['fp'], x, y, True), prop('Datasheet', '', x, y, True),
                prop('Description', p.get('why', ''), x, y, True)]
        if p.get('lcsc'):
            node.append(prop('LCSC', p['lcsc'], x, y, True))
        for num in sorted(pins):
            node.append(['pin', Q(num), ['uuid', uid('pin', key, num)]])
        node.append(['instances', ['project', Q('sch_' + REV), ['path', Q('/' + uid('sheet', block)), ['reference', Q(p['ref'])], ['unit', '1']]]])
        items.append(node)
        outs = pin_out(sym)
        for num, (ex, ey) in ends.items():
            vx, vy = outs[num]          # library frame, y up -> rotate by the symbol, then flip y for the sheet
            d = (round(vx * math.cos(a) - vy * math.sin(a)), -round(vx * math.sin(a) + vy * math.cos(a)))
            pinends.append((p['pins'].get(num), (ex, ey), key, num, d, p['ref'][0] in 'JE' or p['ref'] == 'T2'))

    def power(net, pt, d, key):
        lib, name = POWER_NETS[net]
        pid, _ = need(lib, name, None, '')
        # GND points down at 0, +BATT up at 0; turn each to point away from the part
        if net == 'GND': rot = {(0, 1): 0, (0, -1): 180, (1, 0): 90, (-1, 0): 270}[d]
        else: rot = {(0, -1): 0, (0, 1): 180, (-1, 0): 90, (1, 0): 270}[d]
        items.append(['symbol', ['lib_id', Q(pid)], ['at', f(pt[0]), f(pt[1]), str(rot)], ['unit', '1'], ['body_style', '1'],
                      ['exclude_from_sim', 'no'], ['in_bom', 'no'], ['on_board', 'no'], ['dnp', 'no'],
                      ['uuid', uid('pwr', key)], prop('Reference', '#PWR', pt[0], pt[1] + 6, True),
                      prop('Value', net, pt[0] + d[0] * 7.0, pt[1] + (d[1] * 4.6 if d[1] else 0), net == 'GND'),
                      ['pin', Q('1'), ['uuid', uid('pwrpin', key)]],
                      ['instances', ['project', Q('sch_' + REV), ['path', Q('/' + uid('sheet', block)), ['reference', Q('#PWR' + key.replace('.', ''))], ['unit', '1']]]]])

    def glabel(net, pt, d, key):
        ang = {(1, 0): 0, (-1, 0): 180, (0, 1): 270, (0, -1): 90}[d]
        just = 'left' if ang in (0, 90) else 'right'
        items.append(['global_label', Q(net), ['shape', 'passive'], ['at', f(pt[0]), f(pt[1]), str(ang)],
                      ['fields_autoplaced', 'yes'], ['effects', ['font', ['size', '1.27', '1.27']], ['justify', just]],
                      ['uuid', uid('lbl', key)],
                      ['property', Q('Intersheetrefs'), Q('${INTERSHEET_REFS}'), ['at', f(pt[0]), f(pt[1]), '0'], ['hide', 'yes'], font()]])

    # nets on this sheet
    bynet = {}
    for net, pt, ref, num, d, conn in pinends:
        if net is None or net.startswith('NC_'):
            items.append(['no_connect', ['at', f(pt[0]), f(pt[1])], ['uuid', uid('nc', ref, num)]])
        elif net in POWER_NETS:
            power(net, pt, d, f'{ref}.{num}')
        elif conn or net in LABEL_ALL.get(block, set()):
            glabel(net, pt, d, f'{ref}.{num}')
        else:
            bynet.setdefault(net, []).append((pt, ref, num, d))
    pin_pts = {(pt, net) for net, pt, *_ in pinends}
    wires = []            # (net, a, b)

    def conflicts(net, segs, own):
        hard, soft = 0, 0
        for a, b in segs:
            for (pt, n2) in pin_pts:
                if n2 != net and on_seg(pt, a, b): hard += 1
            for n2, c, d in wires:
                if n2 == net: continue
                if overlap(a, b, c, d) or on_seg(c, a, b) or on_seg(d, a, b) or on_seg(a, c, d) or on_seg(b, c, d): hard += 1
            for r, box in boxes.items():
                if r not in own and crosses_box(a, b, box): soft += 1
        return hard, soft

    labelled = set()
    for net, ps in bynet.items():
        # Prim's tree over the pin ends, Manhattan length
        pts = [q[0] for q in ps]; own = {q[1] for q in ps}
        done, todo, edges = [pts[0]], pts[1:], []
        while todo:
            a, b = min(((u, v) for u in done for v in todo), key=lambda e: abs(e[0][0] - e[1][0]) + abs(e[0][1] - e[1][1]))
            edges.append((a, b)); done.append(b); todo.remove(b)
        fail = False
        for a, b in edges:
            if a == b: continue
            cands = []
            if abs(a[0] - b[0]) < 1e-3 or abs(a[1] - b[1]) < 1e-3:
                cands.append([(a, b)])
            cands += [[(a, (b[0], a[1])), ((b[0], a[1]), b)], [(a, (a[0], b[1])), ((a[0], b[1]), b)]]
            for k in range(1, 8):
                for s in (k, -k):
                    xm = snap((a[0] + b[0]) / 2 + s * 2.54); ym = snap((a[1] + b[1]) / 2 + s * 2.54)
                    cands.append([(a, (xm, a[1])), ((xm, a[1]), (xm, b[1])), ((xm, b[1]), b)])
                    cands.append([(a, (a[0], ym)), ((a[0], ym), (b[0], ym)), ((b[0], ym), b)])
            best = None
            for c in cands:
                c = [(u, v) for u, v in c if u != v]
                h, sft = conflicts(net, c, own)
                if h == 0:
                    score = sft * 100 + sum(abs(u[0] - v[0]) + abs(u[1] - v[1]) for u, v in c) + 5 * len(c)
                    if best is None or score < best[0]: best = (score, c)
            if best is None:
                fail = True; break
            for u, v in best[1]: wires.append((net, u, v))
        if fail:   # no clean path: drop this net's wires and label every pin
            wires[:] = [w for w in wires if w[0] != net]
            for pt, ref, num, d in ps: glabel(net, pt, d, f'{ref}.{num}')
            labelled.add(net); print(f'  {block}: {net} labelled at every pin (no clean wire path)')
            continue
        if net in offsheet:
            at = LABEL_AT.get(block, {}).get(net)
            # the flag goes on a pin where no wire leaves outward, so it never sits on a wire
            touching = {q[0] for q in ps if sum(r[0] == q[0] for r in ps) > 1}
            free = [q for q in ps if q[0] not in touching and not any(n2 == net and q[0] in (u, v) and
                                             ((v if u == q[0] else u)[0] - q[0][0]) * q[3][0] + ((v if u == q[0] else u)[1] - q[0][1]) * q[3][1] > 0
                                             for n2, u, v in wires)]
            q = next((q for q in ps if at and (q[1], q[2]) == at), free[0] if free else None)
            mine = [(u, v) for n2, u, v in wires if n2 == net]
            if q is None and mine:   # every pin end is taken: the flag stands on the middle of the longest wire
                u, v = max(mine, key=lambda w: abs(w[0][0] - w[1][0]) + abs(w[0][1] - w[1][1]))
                glabel(net, (snap((u[0] + v[0]) / 2), snap((u[1] + v[1]) / 2)), (0, -1) if abs(u[1] - v[1]) < 1e-3 else (-1, 0), f'{net}.mid')
            else:
                q = q or ps[0]
                glabel(net, q[0], q[3], f'{q[1]}.{q[2]}')
        else:   # a local name on the longest wire of the net, so it reads (and nets) by name
            mine = [(u, v) for n2, u, v in wires if n2 == net]
            if mine and max(abs(u[0] - v[0]) + abs(u[1] - v[1]) for u, v in mine) >= 7:
                u, v = max(mine, key=lambda w: abs(w[0][0] - w[1][0]) + abs(w[0][1] - w[1][1]))
                mx, my = snap((u[0] + v[0]) / 2), snap((u[1] + v[1]) / 2)
                vert = abs(u[0] - v[0]) < 1e-3
                items.append(['label', Q(net), ['at', f(mx), f(my), '90' if vert else '0'], ['fields_autoplaced', 'yes'],
                              ['effects', ['font', ['size', '1.0', '1.0']], ['justify', 'left', 'bottom']], ['uuid', uid('llbl', block, net)]])
            # else: the pins touch end to end (a divider chain); the sheet's notes give the node its voltage
    for i, (net, a, b) in enumerate(wires):
        items.append(['wire', ['pts', ['xy', f(a[0]), f(a[1])], ['xy', f(b[0]), f(b[1])]],
                      ['stroke', ['width', '0'], ['type', 'default']], ['uuid', uid('wire', block, net, str(i))]])
    # junctions: a wire end or pin end on the inside of a wire of the same net, or three or more ends at one point
    ends = collections.Counter()
    for net, a, b in wires: ends[(a, net)] += 1; ends[(b, net)] += 1
    for (pt, net) in pin_pts: ends[(pt, net)] += 1
    junc = set()
    for (pt, net), c in ends.items():
        if c >= 3 or any(n2 == net and on_seg(pt, a, b, strict=True) for n2, a, b in wires):
            if any(n2 == net and (on_seg(pt, a, b)) for n2, a, b in wires): junc.add(pt)
    for pt in sorted(junc):
        items.append(['junction', ['at', f(pt[0]), f(pt[1])], ['diameter', '0'], ['color', '0', '0', '0', '0'], ['uuid', uid('junc', block, str(pt))]])
    for i, (x, y, t) in enumerate(NOTES.get(block, [])):
        items.append(['text', Q(t), ['exclude_from_sim', 'no'], ['at', f(x), f(y), '0'],
                      ['effects', ['font', ['size', '1.27', '1.27']], ['justify', 'left']], ['uuid', uid('vnote', block, str(i))]])
    items.append(['text', Q(title), ['exclude_from_sim', 'no'], ['at', '15.24', '27.94', '0'],
                  ['effects', ['font', ['size', '2.2', '2.2'], ['bold', 'yes']], ['justify', 'left']], ['uuid', uid('title', block)]])
    items.append(['text', Q('Flags name nets that continue on other sheets. Source: gen/netlist.py (the reason for every value). '
                            'DNP = not fitted.'), ['exclude_from_sim', 'no'], ['at', '15.24', '33.02', '0'],
                  ['effects', ['font', ['size', '1.27', '1.27']], ['justify', 'left']], ['uuid', uid('note', block)]])
    sch = ['kicad_sch', ['version', '20260306'], ['generator', Q('eeschema')], ['generator_version', Q('10.0')],
           ['uuid', uid('sheet', block)], ['paper', Q('A4')],
           ['title_block', ['title', Q(TITLE)], ['date', Q('2026-12-12')], ['rev', Q('research')],
            ['comment', '1', Q(title)], ['comment', '2', Q(f'Sheet {page} of {pages}; generated by gen/sch.py')]],
           ['lib_symbols'] + libsyms] + items + \
          [['sheet_instances', ['path', Q('/'), ['page', Q(str(page))]]], ['embedded_fonts', 'no']]
    return dump(sch) + '\n'


NOT_ON_BOARD = {'T1B', 'C4B'}   # v1's second-source charger parts: in the netlist as not fitted, no footprint


def sheet_of(p):
    return 'H' if p['ref'] in HEAD else ('B9' if p['block'].startswith('B9') else p['block'])


def main():
    d = json.load(open(NETLIST))
    parts_all = [dict(p, block=sheet_of(p)) for p in d['parts'] if p['ref'] not in NOT_ON_BOARD]
    os.makedirs(OUT, exist_ok=True)
    pdfs = []
    with tempfile.TemporaryDirectory() as td:
        for i, (b, title) in enumerate(BLOCKS, 1):
            parts = [p for p in parts_all if p['block'] == b]
            offsheet = {n for p in parts_all if p['block'] != b for n in p['pins'].values()}
            path = os.path.join(OUT, f'{b}.kicad_sch')
            open(path, 'w').write(sheet(b, title, parts, i, len(BLOCKS), offsheet))
            pdf = os.path.join(td, f'{i:02d}.pdf')
            # no property pop-ups: they are PDF JavaScript, which some viewers and mail filters block (round 2 F8)
            r = subprocess.run(['kicad-cli', 'sch', 'export', 'pdf', '--exclude-pdf-property-popups', '-o', pdf, path],
                               capture_output=True, text=True)
            if r.returncode: sys.exit(f'PDF export failed for {b}: {r.stderr[-400:]}')
            pdfs.append(pdf)
        subprocess.run(['pdfunite', *pdfs, os.path.join(OUT, 'schematic_hybrid.pdf')], check=True)
    print('wrote', os.path.relpath(OUT, ROOT), f'({len(BLOCKS)} sheets, schematic_hybrid.pdf)')
    return selfcheck()


def selfcheck():
    """Each net KiCad finds (named or not, across all sheets) must hold exactly the pins of one net in the JSON netlist,
    and a named one must carry that net's name. Unnamed nets are the divider-chain nodes whose pins touch end to end."""
    d = json.load(open(NETLIST))
    want = {}
    for p in d['parts']:
        if p['ref'] in NOT_ON_BOARD: continue
        for num, net in p['pins'].items():
            if not net.startswith('NC_'):   # no-connect pins: drawn with an X, on no net
                want.setdefault(net, set()).add((p['ref'], num))
    home = {pin: net for net, pins in want.items() for pin in pins}
    got = {}
    with tempfile.TemporaryDirectory() as td:
        for b, _ in BLOCKS:
            xml = os.path.join(td, f'{b}.xml')
            subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', xml,
                            os.path.join(OUT, f'{b}.kicad_sch')], capture_output=True, check=True)
            for net in ET.parse(xml).getroot().iter('net'):
                name = net.get('name').lstrip('/')
                nodes = {(n.get('ref'), n.get('pin')) for n in net.iter('node') if not n.get('ref').startswith('#')}
                if not nodes or name.startswith('unconnected-'): continue
                key = (b, name) if name.startswith('Net-(') else name
                got.setdefault(key, set()).update(nodes)
    bad, seen = 0, set()
    for key, nodes in got.items():
        homes = {home.get(n, '?') for n in nodes}
        net = next(iter(homes))
        named = not isinstance(key, tuple)
        if len(homes) != 1 or net == '?' or nodes != want[net] or (named and key != net):
            bad += 1
            print(f'FAIL {key}: pins {sorted(nodes)} belong to {sorted(homes)}')
        seen.add(net)
    for net in sorted(set(want) - seen):
        bad += 1; print(f'FAIL {net}: on no sheet')
    print(f'schematic self-check: {len(want)} nets, {bad} problems')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(selfcheck() if '--check' in sys.argv else main())
