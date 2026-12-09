# Review tasks: round 2 (rev A bench board, after the round-1 fixes)

Written 2026-12-09. Round 1's list is in `audit/A-2026-12-09/TASKS.md` (repo) and was covered by Claude and ChatGPT.
In order of value. Record every task in `FINDINGS.md`, even one you skipped. File names are the pack's (`INDEX.md`).

**How to work:** start at TK1 and keep going without waiting. After each task, add its row to `FINDINGS.md`. With a
quarter of your budget left, stop starting tasks and finish the verdict and coverage.

| ID | Area | Question (answer it yes or no, with numbers) | Effort |
| --- | --- | --- | --- |
| TK1 | DRC | In KiCad 10, does DRC on `stimulus_a.kicad_pcb` (with its `.kicad_pro` and `.kicad_dru`) give 0 errors and 0 unconnected, and does moving a low-voltage part next to HV raise the HV-LV rule? | S with KiCad |
| TK2 | New pads | Do J4 (GND) and J5 (SCR gate) keep their clearances, and do the swap recipes in `handling-a.md` step 8 really take Q8 or D4 out of circuit? | S |
| TK3 | Schematic | Does `schematic_a.pdf` show the same parts and nets as `gen_sch.py` / `stimulus_a-nets.txt` and the board? Is it readable enough to debug from? | M |
| TK4 | Bring-up | Are the pass numbers in `bringup-a.md` right (divider ratio, OV cut, FIRE window, dump time), and is a 10 Ω 5 W resistor across P1-P2 a safe dummy load for Q8, D4 and the film caps? | M |
| TK5 | Provenance | Do `last_run.json`, the pack's files and the fab zip hash all belong to one commit? Does `fab_a.py --check` (or a hash) match? | S |
| TK6 | Round 1 | Is each round-1 finding marked fixed (AUDIT.md table) actually fixed in the files? | M |
| TK7 | These docs | What was missing or unclear, and what would have saved you time? | S |

Effort: S under 15 min, M 15-45 min (reading-only takes about twice as long).

### TK1. DRC in KiCad
- **Shell:** `kicad-cli pcb drc --severity-error --format json -o drc.json stimulus_a.kicad_pcb` (pack folder, the three
  KiCad files together). Then `python3 rules_fire.py stimulus_a.kicad_pcb` if pcbnew imports.
- **Without KiCad:** say so; compare `stimulus_a-drc.json` (our run) against the copper picture.
- **Done:** error and unconnected counts from your run, and whether the HV rules fired on a deliberate break.

### TK2. J4, J5 and the swap recipes
- J4 is GND at (56, 71) mm board coordinates, 10 mm left of P1; J5 is net GO (SCR gate) at (76, 79.5). Check copper gaps
  to HV/SW and that GO can't be touched by an HV arc path. Recipe: lift R35 (Q8 cathode then floats); new SCR A→P2,
  K→J4, G→J5. New diode: lift D4, cathode→P1, anode→J4. Is anything still in parallel (R32/R33/C13 on GO, D5/D6 on HV)?

### TK3. Schematic
- Ten A4 sheets, one per block, nets by global label name. Its generator self-check compares the sheets to
  `netlist_XFMR.json` pin for pin. Check a sample by hand: the SCR (Q8 K1 A2 G3), U2 (TLV7031 pins), T1 (1-4 primary,
  2-3 secondary), D7 (BAT54S).

### TK4. Bring-up plan
- Divider: 4 × 2.74 MΩ + 100 kΩ. OV cut at 330 V. FIRE accepted from ~5 ms (C8 100 nF × R14 10 kΩ pump decay) to ~0.4 s
  (C9 1 µF × R15 220 kΩ hold) after ARM stops. Dummy load: 312 V into 10 Ω (31 A peak, ~0.2 ms): BT151D ratings, D4
  ring-back, film cap dV/dt.

### TK5 to TK7
- TK5: hash `stimulus_a-gerbers.zip` and compare with `last_run.json`'s output hashes; check `head` there against the
  pack's commit. TK6: walk the Round 1 table in `AUDIT.md`. TK7: free text.
