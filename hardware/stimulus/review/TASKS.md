# Review tasks: round 1 (rev A bench board, first order)

Written 2026-12-09. In order of value: if you run short, the top ones matter most. Record every task in
`FINDINGS.md`, even one you skipped. File names are the pack's (`INDEX.md` maps each to its repo path).

**How to work:** start at TK1 and keep going without waiting. After each task, add its row to `FINDINGS.md`. With a
quarter of your budget left, stop starting tasks and finish the verdict and coverage.

| ID | Area | Question (answer it yes or no, with numbers) | Effort |
| --- | --- | --- | --- |
| TK1 | Fab files | Would JLC place every part right: position, rotation, part number, not-fitted list? | M |
| TK2 | HV safety | Is every copper gap between nets at least the IPC-2221B gap for the voltage between them, on the real copper? | M |
| TK3 | Pulse loops | Do the pulse current and the delivered-current shunt follow the intended paths with adequate copper? | M |
| TK4 | Netlist | Do pin numbers in the nets match each part's datasheet (SCR, MOSFETs, BJTs, ICs, diodes, T1)? | M |
| TK5 | Silk and hand parts | Can the owner wire it from the silkscreen alone, and solder C6, C6B, J2, J3 the right way round? | S |
| TK6 | These docs | What was missing or unclear here, and what would have saved you time? | S |

Effort: S under 15 min, M 15-45 min (reading-only takes about twice as long).

### TK1. Fab files against the board
- **Why:** a rotated polarised part or the SCR turned on its tab is the most likely first-order failure.
- **Files:** `stimulus_a-cpl.csv`, `stimulus_a-bom.csv`, `not-fitted.csv`, `owner-parts.csv`, `stimulus_a-parts.txt`,
  `jlc_rotation.json`, `jlc_rotation.py`, `easyeda/` cache, the `.kicad_pcb`.
- **Shell:** `python3 checks/jlc_rotation.py -v` (needs KiCad's pcbnew). Then check Q8, D2-D6, D10, D11, D20, U1-U3,
  U5, T1, J1 by hand: rotate the EasyEDA pads by the CPL rotation and see which of our pads each lands on.
- **Files only:** the CPL Y is negated (JLC's Y up). For each polarised part compare `rot` in parts.txt with the CPL
  rotation and the correction in jlc_rotation.json.
- **Done:** every BOM and CPL line marked right or wrong, with the check used.

### TK2. High-voltage clearance on the copper
- **Files:** `stimulus_a.kicad_dru`, `stimulus_a.kicad_pro`, the `.kicad_pcb`, `stimulus_a-nets.txt`, `gen_board_a.py`
  (CLASSES, PAIR_MIN, EXEMPT, NEAR, HV_ROUTES).
- **Shell:** `kicad-cli pcb drc --severity-all board/stimulus_a.kicad_pcb`; then break a rule on purpose in a copy to
  prove the rules fire.
- **Questions:** are the net voltages right (the divider chains step down 330 V in four; the transformer secondary SEC
  rings below ground)? Are the exemptions (inside T1, Q4, Q8, D3-D6; HV copper within 0.75 mm of T1's primary) honest?
  Is the GND pour around the HV area a creepage problem (uncoated board, bench humidity)?
- **Done:** a yes/no per class pair with the smallest gap measured.

### TK3. Pulse current paths
- **Files:** `stimulus_a-nets.txt`, renders, `gen_sch.py` (B9/B10/B11 parts R35, R36, R40, T2, E2), CANDIDATE.md.
- **Questions:** peak primary current (CANDIDATE.md, sim) through the 1.5 mm trunk, the 2 mm SW track, Q8, the 0 Ω R35
  and the GND pour back to C6: is anything under-sized for ~10-50 µs pulses? Does all delivered current pass R36 and
  none bypass it (an earlier netlist bypassed it)? Is the HIT peak detector (D10, C14, R38, D11) sensing the right node?
- **Done:** each loop traced pad to pad, with the narrowest copper named.

### TK4. Netlist against datasheets
- **Files:** `gen_sch.py` (every part has a reason and an LCSC number), `stimulus_a-nets.txt`, the BOM.
- **Done:** each multi-pin part: pin numbers match the datasheet, or the mismatch named.

### TK5. Silkscreen and hand-soldered parts
- **Files:** renders, `owner-parts.csv`, `gen_board_a.py` SILK.
- **Done:** each connector pin labelled; J3 polarity readable; C6/C6B polarity (film: none) and fit noted.

### TK6. These review docs
Tell us what was missing, wrong or slow here.
