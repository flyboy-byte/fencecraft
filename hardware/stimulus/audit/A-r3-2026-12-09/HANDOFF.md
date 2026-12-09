## Hand-off (2026-12-09: rev A bench board, round 3, confirming the round-2 fixes)
- **Round 3 is a confirmation round.** Round 2 (an independent Claude) said "almost: yes after six small fixes, none of
  which touches the layout". The copper is unchanged since round 2 (`stimulus_a.kicad_pcb` sha256 starts 5f5ad726e288,
  as in round 2's pack). What changed is listed in `changelog-a.md` and the Round 2 table in `AUDIT.md`.
- **Check first:** (1) the DRC rules file `stimulus_a.kicad_dru`, rewritten after round 2 found two real rule bugs:
  is "LV" now truly "none of the named classes", are the part exemptions limited to the part's own nets, are the
  same-class rules (HV-HV 2.5 mm, MVn-MVn 0.6 mm) justified by the voltage map? With KiCad: run DRC and
  `rules_fire.py` (6 cases). (2) the wired schematic `schematic_a.pdf` (block diagram on page 1): can you follow the
  charger loop, the dividers, the OV cut, the dump and the SCR gate, and are the node voltages right? (3) the
  bring-up plan's numbers: OV cut 327 V nominal (317-337 V), ARM 40 kHz / 1.7 µs, the 150 V first stage. (4) the
  handling and swap recipes after the F2, F4 and F6 fixes.
- **Known and accepted (don't re-report):** everything in the Round 1 and Round 2 tables marked fixed or accepted; the
  three physical blockers; the CPL rotations are checked by `jlc_rotation.py` and must also be looked at in JLC's
  preview by the owner before paying (ORDERS.md step 4).
- **Everything else from round 2's brief still holds** (below).

