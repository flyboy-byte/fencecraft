#!/usr/bin/env python3
"""DRC record tied to the exact board: every severity, with the sha256 of the board, project and rules files.

  python3 checks/drc_record.py [board/stimulus_a.kicad_pcb]   -> checks/out/stimulus_a-drc-record.json

Round 2 F5: the error-level report carried a time and KiCad's version but no board hash, and `missing_courtyard` is
ignored in the project although the part exemptions depend on courtyards. This lists every footprint without a front
courtyard and fails if one of the exempt parts (T1, Q4, Q8, D3-D6) is among them, or if there is any DRC error or
unconnected item. Warnings are recorded, not failed.
"""
import collections, hashlib, json, os, subprocess, sys, tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'board', 'stimulus_a.kicad_pcb'))
EXEMPT = ['T1', 'Q4', 'Q8', 'D3', 'D4', 'D5', 'D6']   # as gen/gen_board_a.py
OUT = os.path.join(HERE, 'out', os.path.splitext(os.path.basename(PCB))[0] + '-drc-record.json')
FLAGS = ['--all-track-errors', '--severity-all']   # written into the record (round 4 R4-4)
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()


def main():
    base = os.path.splitext(PCB)[0]
    with tempfile.TemporaryDirectory() as td:
        j = os.path.join(td, 'd.json')
        subprocess.run(['kicad-cli', 'pcb', 'drc', *FLAGS, '--format', 'json', '-o', j, PCB], capture_output=True)
        d = json.load(open(j))
    ver = subprocess.run(['kicad-cli', 'version'], capture_output=True, text=True).stdout.strip()
    b = pcbnew.LoadBoard(PCB)
    no_cy = sorted(f.GetReference() for f in b.GetFootprints() if f.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() == 0 and f.GetCourtyard(pcbnew.B_CrtYd).OutlineCount() == 0)   # back-side parts (board B's C6/C6B) have B_CrtYd
    count = collections.Counter(f"{v['severity']}:{v['type']}" for v in d['violations'])
    rec = {'board': os.path.basename(PCB), 'sha256': {os.path.basename(base + e): sha(base + e) for e in ('.kicad_pcb', '.kicad_pro', '.kicad_dru')},
           'kicad': ver, 'drc_flags': FLAGS, 'script_sha256': sha(os.path.abspath(__file__)), 'errors': sum(v['severity'] == 'error' for v in d['violations']),
           'unconnected': len(d['unconnected_items']), 'by_type': dict(sorted(count.items())),
           'footprints_without_courtyard': no_cy, 'violations': d['violations']}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(rec, open(OUT, 'w'), indent=1)
    bad = [r for r in EXEMPT if r in no_cy]
    ok = rec['errors'] == 0 and rec['unconnected'] == 0 and not bad
    warn = sum(v for k, v in count.items() if k.startswith('warning'))
    print(f"drc record: {rec['errors']} errors, {rec['unconnected']} unconnected, {warn} warnings; no courtyard: "
          f"{', '.join(no_cy) or 'none'}{' (EXEMPT PART: ' + ', '.join(bad) + ')' if bad else ''}; board {rec['sha256'][os.path.basename(PCB)][:12]}")
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
