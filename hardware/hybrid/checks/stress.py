#!/usr/bin/env python3
"""Stress budget: every fitted part's worst stresses against its ratings, in each operating state, plus temperature.

  python3 checks/stress.py BOARD.kicad_pcb          table + verdict; exit 1 on any FAIL
  python3 checks/stress.py BOARD.kicad_pcb --write  also writes the table into parts_research.md (STRESS markers)

Why [reported: HV pulse board, 2026-12-09]: a reverse clamp diode across a discharge store was chosen as "the store
can't go negative" and only its voltage was checked. In the discharge it carried the whole freewheel current (262 A
peak, and the full store energy with an open load). A probe of each part's current in the sim found it, not the layout
audits. So: for every part ask what it carries in each state (current, power, energy, dv/dt), not only what it blocks.

Fill the rows below (one per part, refs that share a part on one row). Each stress number is arithmetic from the
circuit or a named sim output: write the working in the source column. A part on the board with no row FAILs, so a
new part forces a row. Parts with no rating that applies (a test point) get a row with no checks.
Levels (PROPOSED defaults, agree them in REQUIREMENTS.md): normal <= 80 % of the working rating OK, 80-100 % RISK,
over 100 % FAIL; the fault state must stay under the absolute / overload / surge rating or FAIL. A continuous rating
applied to a short pulse is kind 'pulse' and can only reach RISK: find the pulse rating (surge curve, I2t, Zth) to
clear it.
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicadtext

TEMP_REQ = (-40, 85)            # the board's temperature requirement, deg C (REQUIREMENTS.md)
STATES = ('normal', 'fault')    # name the two columns for this board, e.g. ('12 V run', 'load dump 38.9 V clamp')
SKIP_PREFIX = ('H', 'TP', 'MH', 'FID', 'LOGO', 'G')   # references that are not parts (holes, test points, fiducials)

R = []


def row(refs, part, temp, tsrc, checks):
    """checks: [(what, rating, unit, normal, fault, kind, source)]. kind: 'abs' one absolute rating for both states;
    'v<overload>' a working rating with an overload rating for the fault state (e.g. 'v750'); 'pulse' see above;
    fault None means no separate fault case. rating None = not found yet (RISK until it is)."""
    R.append(dict(refs=refs.split(), part=part, temp=temp, tsrc=tsrc, checks=checks))


# ---------------- rows (example; replace with the board's parts) ----------------
# row("D1", "SMBJ24CA TVS", (-55, 150), "datasheet p.1",
#     [("VWM", 24, "V", 14.4, None, "abs", "14.4 V max battery; fault = clamp, its own job"),
#      ("Ppk 10/1000 us", 600, "W", 0, 38.9 * 12, "abs", "38.9 V clamp x 12 A surge (ISO 16750-2 test B, 2 ohm)")])
# row("R5", "1k 1206 250 mW", (-55, 155), "datasheet",
#     [("P", 0.25, "W", 0.03, (38.9 - 17.1) ** 2 / 1000, "abs", "(clamp - zener) ^ 2 / R for the 400 ms dump")])


def level(n, f, rating, kind):
    if rating is None:
        return 'RISK'
    nr = n / rating
    fr = 0 if f is None else (f / float(kind[1:]) if kind.startswith('v') else f / rating)
    if kind == 'pulse':
        return 'OK' if nr <= 0.8 and fr <= 0.8 else 'RISK'
    if nr > 1.0 or fr > 1.0:
        return 'FAIL'
    return 'OK' if nr <= 0.8 else 'RISK'


def fitted(pcb):
    """References of footprints that are assembled: not DNP, not excluded from the BOM, not a hole or a test point."""
    text = open(pcb).read()
    out = set()
    for m in kicadtext._FP.finditer(text):
        body = m.group(2)
        ref = re.search(r'(?:\(property "Reference" "|\(fp_text reference "?)([^"\s)]+)', body)
        if not ref or ref.group(1).startswith(('#', 'REF')):
            continue
        r = ref.group(1)
        if re.search(r'\(dnp( yes)?\)|exclude_from_bom|\(attr[^)]*\bdnp\b', body) or re.match(rf"({'|'.join(SKIP_PREFIX)})\d", r):
            continue
        out.add(r)
    return out


def main():
    if len(sys.argv) < 2:
        return print(__doc__) or 2
    board = fitted(sys.argv[1])
    covered = {r for x in R for r in x['refs']}
    lines, worst, rank = [], 'OK', {'OK': 0, 'RISK': 1, 'FAIL': 2}
    for x in R:
        t = x['temp']
        tl = '-' if t is None else ('OK' if t[0] <= TEMP_REQ[0] and t[1] >= TEMP_REQ[1] else 'FAIL')
        checks = x['checks'] or [('(none)', None, '', 0, None, 'abs', 'no rating applies')]
        for i, (what, rating, unit, n, f, kind, src) in enumerate(checks):
            lv = 'OK' if what == '(none)' else level(n, f, rating, kind)
            if i == 0 and tl == 'FAIL':
                lv = 'FAIL'
            worst = max(worst, lv, key=rank.get)
            temp = '' if i else ('-' if t is None else f"{t[0]}..{t[1]} C ({x['tsrc']})")
            rt = '?' if rating is None else f'{rating:g}'
            pct = '?' if not rating else f'{100 * n / rating:.0f} %'
            lines.append(f"| {' '.join(x['refs']) if i == 0 else ''} | {x['part'] if i == 0 else ''} | {temp} | {what} | "
                         f"{rt} {unit} | {n:.3g} | {'-' if f is None else f'{f:.3g}'} | {pct} | {lv} | {src} |")
    table = (f'| Refs | Part | Temp (req. {TEMP_REQ[0]}..{TEMP_REQ[1]} C) | Stress | Rating | {STATES[0]} | {STATES[1]} | '
             f'{STATES[0]} / rating | Level | Source / working |\n|---|---|---|---|---|---|---|---|---|---|\n' + '\n'.join(lines))
    print(table)
    missing = sorted(board - covered)
    if missing:
        print('\nparts on the board with no stress row:', ' '.join(missing))
        worst = 'FAIL'
    if '--write' in sys.argv:
        a, b = '<!-- STRESS:start -->', '<!-- STRESS:end -->'
        block = f'{a}\n## Stress budget (generated by `checks/stress.py`; do not edit by hand)\n\n{table}\n{b}'
        s = open('parts_research.md').read() if os.path.exists('parts_research.md') else ''
        s = re.sub(re.escape(a) + '.*?' + re.escape(b), lambda _: block, s, flags=re.S) if a in s else s.rstrip('\n') + '\n\n' + block + '\n'
        open('parts_research.md', 'w').write(s)
    n_risk = sum('| RISK |' in l for l in lines)
    print(f"\n{'PASS' if worst != 'FAIL' else 'FAIL'} stress budget: {len(lines)} checks, {len(covered & board)} of "
          f"{len(board)} parts, {n_risk} RISK" + (f', {len(missing)} parts without a row' if missing else ''))
    return 1 if worst == 'FAIL' else 0


if __name__ == '__main__':
    sys.exit(main())
