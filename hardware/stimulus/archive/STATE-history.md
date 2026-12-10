# STATE history (moved out of STATE.md on 2026-12-10, owner "Go for it" on the cleanup)

Kept as written. Nothing here steers work; the current state is `../STATE.md`.

## Old status lines, newest first
~~Status (2026-12-09, after the engineering audit): **Rev A bench board; E1-E12 done (`review/ENGINEERING-AUDIT.md`, summary at the end), no BLOCKER; F1 (1 A fuse) added and D4 swapped to S5MC with the owner's yes; 12 checks pass; not released, not ordered.** Next: the owner's call on the order gate (an independent review of E1-E12) or the order.~~
~~Status (2026-12-09, after round 4): **Rev A bench board, 95 × 83 mm (3.74 × 3.27 in); four layout/document audit rounds done, all findings fixed or accepted; NOT ordering yet (owner, #118): the electrical engineering audit series comes first (`review/ENGINEERING-AUDIT.md`, E1-E12, datasheets in each pack, no testing). Not released, not ordered.**~~
~~Status (2026-12-09, after round 1): **Rev A bench board, 95 × 83 mm, round-1 findings fixed and the documentation set written; round 2 not yet run; not released, not ordered.** Owner 2026-12-08: "just make the pulse board ... figure out how to order it". Board: `board/stimulus_a.kicad_pcb` from `gen/gen_board_a.py`; fab: `gen/fab_a.py` → `gen/out/fab_a/` (byte-stable). Docs: schematic `board/sch_a/schematic_a.pdf`, `docs/` (guide, assembly, handling, bring-up, pin check, changelog). Next: audit round 2 (ideally a reviewer who can open KiCad), then `checks/release.py A ...`, then the owner orders (ORDERS.md). Order gate vs use gate: PLAN.md. Older picture (six options): `options/README.md`, BLOCKS.md.~~
~~Status (2026-12-09): **Rev A bench board laid out, routed and DRC-clean; fab files built and checked; not released, not ordered.** Owner 2026-12-08: "just make the pulse board ... figure out how to order it" (candidate A only, XFMR netlist). Board: `board/stimulus_a.kicad_pcb` from `gen/gen_board_a.py`; fab files: `gen/fab_a.py` → `gen/out/fab_a/`. Next: one audit round (AUDIT.md), then `checks/release.py A ...`, then the owner orders (steps in ORDERS.md). Older picture (six options): `options/README.md`, BLOCKS.md.~~
~~Status (2026-12-08): Stage 1, collar pulse stage, six output options + MARXE, none chosen, nothing built.~~

## Skill check (2026-12-09, owner asked "are you following the PCB skill pretty close?")
No. Checked against the pcb-design skill's stages:
- **Stage 1 Requirements: not met.** `REQUIREMENTS.md` still says "Not answered by the owner yet"; the risk probes
  (battery, power conversion, switching a load, high voltage) were never asked; the bring-up tests live in
  `docs/bringup-a.md`, not agreed in `REQUIREMENTS.md`.
- **Stage 2 Parts: not met.** `parts_research.md` has 4 rows, two of them stale (C_STORE is a 33 µF electrolytic that
  is not on the board). The board has 44 BOM lines. No datasheet was read part by part; they were first downloaded
  on 2026-12-09 (`datasheets/`, git-ignored). No part stress budget (the skill's "budget every part" check).
- Stage 0 (perfboard proof) was skipped; stages 4 and 7 (owner approves the fit check and renders) are not recorded.
- Nothing in the table below was ever marked done, yet layout, fab files and four audit rounds went ahead. The
  reviewers had no datasheets because stage 2 was never done.
**So:** back to stage 1, then stage 2, before any more review. The E-series (`review/ENGINEERING-AUDIT.md`) waits; the
E1 pack was built but is not to be sent (owner: "we're not ready for another review").

*(2026-12-10 note: this skill check is history. Stage 1 and 2 of the v1 prep (STATE "v1 prep: three stages") replaced it; parts and datasheets were worked through in the E-series and P1-P17.)*
