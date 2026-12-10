# E1 hand-off: the whole circuit, a theory pass (2026-12-09)

**Scope:** every block (B1-B11) as a circuit, from the cell to the electrodes. This audit sets the frame for E2-E12
(`ENGINEERING-AUDIT.md`), which go deeper one subsystem at a time, so breadth matters more than depth here. Point out
where depth is needed rather than stopping to do it.

**Where the design's claims are:**
- `schematic_a.pdf`: block diagram on page 1, one sheet per block with node voltages (also as `B*.kicad_sch`).
- `gen_sch.py`: every part's value with the reason for it, in comments. `netlist_XFMR.json` is the netlist it makes.
- `board-a-guide.md`: the node-voltage and current table, and each part's job.
- `CANDIDATE.md` and `DESIGN.md`: why this architecture (candidate A: flyback, film store, SCR into a step-up
  transformer), its FMEA rows and its open blockers. `BLOCKS.md`: every block's options and the data round.
- Sims (ngspice through Python; `INDEX.md` lists them): `charger.py` (flyback timing, `f_sched`), `system.py` (seven
  safety sequences through the whole circuit), `output_stage.py`, `xfmr_sat.py`. Their results in `*.json`.
- `bringup-a.md` and `handling-a.md`: how the bench board would be powered and handled.
- `SPEC.md` (the project's system spec) and `stimulus-scope.md` (the stimulus safety rules).

**Known and open (don't re-report as new; do say if they are worse than we think):**
- Three physical blockers no paper can close: the output transformer T2 (ratio, insulation, size: no part chosen;
  a fence-energiser spare is the proposed first measurement), the SCR's surge at the real ~280 A pulse, and delivered
  energy and waveform into a real animal load.
- J1 (JST GH) and J3 (JST PH) are rated -25 °C; the bench board accepts that.
- Parts the catalogue flags: C1/C2 (CL21A226MAQNNNE) listed obsolete; T1 (TDK ATB322524-0110) "not recommended for new
  designs"; C6 (KNSCHA MPD106K2HFSKN5V8P0, 10 µF film) has no datasheet on file (its rating is our claim, from the part
  name only). Several are second-source clones (BT151D FUXINSEMI, LM4041 HGSEMI, 74LVC1G17 TECH PUBLIC): use their own
  datasheets, not the originals'.
- The 1 J cap is nominal; ~1.07 J at tolerance is accepted (#113).
