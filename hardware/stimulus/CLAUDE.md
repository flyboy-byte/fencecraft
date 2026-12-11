# Pulse board room

A PCB project run with the `pcb-design` skill (KiCad, Freerouting, JLCPCB/LCSC). The parent rules apply
(`../../AGENTS.md`): provenance labels, one state file, the owner's word for orders.

## Each session
1. Load the `pcb-design` skill before part choice, schematic, placement, routing, checks, renders, fab files, audit,
   ordering or bring-up.
2. Read `STATE.md`. Work the current v1 stage only (#129); it ends when its exit condition is met, not when more docs exist.
3. When something changes, update `STATE.md` (and `../../PLAN.md` if it matters project-wide). No HANDOFF file (#114).

## Rules that prevent real mistakes
- Facts about a built board come only from `fab/<rev>/` or the board itself; name the file. Drafts and `archive/` are
  never evidence.
- Revision letters are never reused; used letters are in `STATE.md` ("Revisions used", read by `checks/release.py`).
- Every number names its source (datasheet, `parts_research.md`, a measured file, or *scaled* / *inferred*).
  Physical sizes in mm and inches.
- KiCad files are generated from code. Before regenerating, run `checks/drift.py check` and ask before overwriting any
  edit it lists.
- Pin assignments live only in `pinmap.csv`; run `checks/pinmap.py gen` after changing it.
- Wiring instructions use silkscreen terminal numbers and labels, never reference designators.
- Run `checks/run_all.py` after a design change; it writes STATE.md's checks table (don't edit that by hand).
- Fab files reach `fab/` only through `checks/release.py`. Nothing is "ready to order" without a release and the
  readiness table (`docs/readiness-v1.md`). Orders go in `ORDERS.md`; mistakes caught in `LESSONS.md`.
- Work as code and commands, never GUI clicks. After a placement or routing change, export a picture and look at it.
- Cue behaviour and dose counts are open until hardware (#135): no board choice may depend on them.

Folder map: `README.md`.
