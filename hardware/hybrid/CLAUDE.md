# Hybrid pulse board room (research, #143)

A PCB research project run with the `pcb-design` skill. Parent rules apply (`../../AGENTS.md`): provenance labels,
one state file, the owner's word for orders and spend.

## Each session
1. Load the `pcb-design` skill before part choice, schematic, placement, routing, checks, renders, fab files, audit,
   ordering or bring-up.
2. Read `STATE.md`, then `README.md`. Work the current stage only.
3. When something changes, update `STATE.md` (and `../../PLAN.md` one line if it matters project-wide).

## Rules that keep it separate
- **Never import from or edit `../stimulus/` (v1) from here, and never carry a hybrid change into v1** without the
  owner and a row in `docs/decisions.md` (#143). Copy what you need, and say where it came from and when.
- Facts about a built board come only from `fab/<rev>/` or the board itself. Nothing is ordered.
- Every number names its source (DOC, SIM, INF). Physical sizes in mm and inches.
- Netlist from code: `gen/netlist.py`. KiCad files, when they exist, are generated too; `checks/drift.py check`
  before regenerating.
- Pin assignments live only in `pinmap.csv` (a copy of v1's interface, 2026-12-12).
- Fab files reach `fab/` only through `checks/release.py`.
- Cue behaviour and dose counts are open until hardware (#135): no board choice may depend on them.
