# Review tasks: v1 layout, round 1

Written 2026-12-10 by Claude. v1 is the one pulse board we will order (owner, 2026-12-10). Its files carry the letter
**B** (`board/stimulus_b.kicad_pcb`, `gen/gen_board_b.py`) because the 95 × 83 bench design (rev A, never ordered)
used A. Circuit: rev A's (audited E1-E12, layout rounds 1-4) plus F1 (1 A fuse) and D4 = S5MC, laid out at
68 × 60 mm (2.68 × 2.36 in) for the collar's top unit. Store: C6 10 µF 500 V + C6B 5 µF 600 V PP film, both on the
back.

**State:** generated and checked (`checks/last_run.json`, 18/18 pass); **not independently reviewed** (you, now),
**no fab files yet** (there is no `fab_b.py`; rev A's fab path is `gen/fab_a.py`), not released, not ordered.

Note the commit you review (`git rev-parse --short HEAD`). Record every task in
`audit/FINDINGS-B-round1-<you>-<date>.md` (copy `FINDINGS-TEMPLATE.md`). Severity and evidence rules: `README.md`.

| ID | Area | Question (answer yes or no, with the line or numbers) | Effort |
| --- | --- | --- | --- |
| TK1 | Netlist | Does the board carry exactly `gen/out/netlist_XFMR.json`, minus T1B and C4B (not fitted)? Every net, every pad; F1 on VBAT → VBAT_T1; D4 an SMC S5MC. Any pad left unconnected that the netlist joins, or joined that it doesn't? | M |
| TK2 | HV clearance | Do `board/stimulus_b.kicad_dru`'s rules (HV-LV 2.5 mm, HV-edge 2.5 mm, HV-screw 3.65 mm, HV-under-caps) cover every HV/MV copper feature, both layers, including pads, zone fills and the SUP class (VBAT, VBAT_T1, GND)? Find one HV gap under its rule that DRC misses. | M |
| TK3 | Pulse loop | Trace the discharge loop: C6/C6B (net HV) → T2's pad P1 → primary → pad P2 (net SW) → the SCR → GND → back to the caps. Loop area, narrowest copper, via count in it. Is it fit for the sim's ~262 A worst peak (`review/v1-engineering-log-2026-12-10.md`) at ~20-50 µs, ≤ 1 Hz? | M |
| TK4 | Ground | Is GND one piece on both layers with no thin necks in the return of the pulse loop or the gate drive? Check the generator's fixes: GND stubs and vias (`gnd_vias`) and the fixed R29 → U5 pin 3 track (`r29_to_u5`). | M |
| TK5 | Back-side parts | C6 and C6B are THT film caps on B.Cu, 24.5 and 20 mm tall. Can JLC assemble them there (or must they be hand-soldered), and does anything on the top side sit over their leads? Is the "HV-under-caps" rule what keeps HV copper from under their bodies? | S |
| TK6 | Mechanical | Stack height ~34 mm (C6 24.5 under, board 1.6, J2 ~8.5 above). Do the mounting holes, the wire edge (J1, J3, the T2 lead) and the stack match the top unit v1 CAD (`../collar/cad/top-unit-v1.json`, 75 × 141 × 58 mm)? | S |
| TK7 | Checks | Do the v1 checks in `checks/checks.json` test v1 (not rev A's files)? The charger-sim check's name says 6.8 µF while v1's store is 10 + 5 µF: stale name or stale sim? | S |
| TK8 | Gaps before order | List what must exist before v1 can be released (fab generator, schematic PDF, assembly and bring-up docs, CPL/BOM checks) and anything in rev A's docs that is wrong for v1. | S |
| TK99 | Open | Anything else, especially circuit theory the layout changed (parasitic inductance in the pulse loop, creepage on the back side, the T2 lead exit). | — |

Effort: S under 15 min, M 15-45 min.
