## Hand-off (2026-12-09: rev A bench board, round 2 after the round-1 fixes)
- **Round 2 is a re-check, not a fresh audit.** Round 1 (Claude + ChatGPT) said "not yet": provenance, no swap path for
  the SCR/D4, no drawn schematic or wiring/assembly docs. What changed since then is in `changelog-a.md`; how each finding
  was handled is in `AUDIT.md` (Round 1 table). The board is now 95 × 83 mm (was 75 mm tall).
- **Check first in round 2:** (1) open the board in KiCad (if you can) and run DRC yourself: neither round-1 reviewer could;
  (2) the new pads J4 (GND, 10 mm left of P1) and J5 (SCR gate): clearance, and whether the swap recipes in
  `handling-a.md` step 8 really isolate Q8 and D4; (3) the drawn schematic `schematic_a.pdf` against `gen_sch.py` and the
  board; (4) the bring-up plan `bringup-a.md` (multimeter only, owner's choice): are the pass numbers right, is the
  dummy 10 Ω primary load safe for the SCR, D4 and the film caps; (5) the fab zip hash: rerun `fab_a.py --check` or
  hash the zip against `last_run.json`.
- **Round 1's brief, still valid:**
  - **What this is:** the first PCB of the Fencecraft collar pulse stage, architecture A only (CANDIDATE.md): one Li-ion
  cell, flyback charger (TDK ATB3225 flash transformer, `T1`) to ~312 V on a 16.8 µF film store (C6 + C6B), OV cut at
  330 V, TVS backup, ARM detect, bleed/dump, FIRE interlock, BT151D SCR (`Q8`) switching the store into an **off-board**
  output transformer on wire pads (T2: P1 = HV, P2 = SW, S2 = secondary return through the 0.1 Ω shunt R36). A bench
  board: driven from a 6-pin header (J2) or the collar cable (J1). Not for animals. Nothing has been built.
  - **Files:** fab set (`stimulus_a-gerbers.zip`, `-bom.csv`, `-cpl.csv`, `not-fitted.csv`, `owner-parts.csv`), plain-text
  `stimulus_a-parts.txt` and `stimulus_a-nets.txt`, the KiCad board, project and DRC rules, the generators
  (`gen_board_a.py` layout, `fab_a.py` fab files, `gen_sch.py` parts/nets with a reason per part), `jlc_rotation.py`
  and its output, CANDIDATE.md, the renders.
  - **How it was made:** placement table and HV copper by hand in `gen_board_a.py`; Freerouting for the low-voltage nets;
  a grid finisher for what it left; GND pours both sides with stitching vias. Voltage classes: HV (~330 V) / MV1-MV3
  (divider chain steps) / PWR / LV, pairwise clearances in `stimulus_a.kicad_dru` (IPC-2221B B2 external uncoated, as
  transcribed: 0.6 / 1.25 / 2.5 mm for ≤100 / ≤300 / ≤500 V), exemptions only inside T1, Q4, Q8, D3-D6.
  - **Check first, highest value:** (1) the CPL rotations and positions (polarised and tab parts), (2) HV clearance and
  creepage on the actual copper, including the exemptions, (3) the pulse current loop (C6 → trunk → T2 P1 … P2 → Q8 →
  R35 → GND pour → C6) and the shunt loop (S2 → R36 → GND, E2 → R40 → GND): widths, thermal spokes, whether the 0.1 Ω
  shunt really sees the delivered current, (4) the netlist against the parts' datasheets (pin numbers), (5) silkscreen
  and the hand-solder parts.
  - **Known and accepted (don't re-report):** everything marked fixed or accepted in round 1 (AUDIT.md "Round 1", in
  this pack as `AUDIT.md`), including CL2: HV gaps inside rated parts are thin on a bare board, so the handling sheet
  says coat the HV side or stay at or below 150 V. Also: the three physical blockers in CANDIDATE.md (transformer, SCR/D4 surge,
  insulation) are bench questions this board exists to answer; J1/J3 JST rated −25 °C (bench board); ATB3225 NRND; the
  film caps' 3D model is a placeholder (KNSCHA lists no datasheet); C2999533's footprint is inferred (no EasyEDA data);
  the IPC table is transcribed, not checked against the standard; Freerouting output differs run to run.
  - **Outside models:** write your report as FINDINGS.md (from FINDINGS-TEMPLATE.md), findings as proposals. Don't
  edit design files.


