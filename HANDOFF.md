# HANDOFF — Fencecraft

Written 2026-11-30 MST. `main` has PRs #46 (independent cattle simulator), #47 (cow plan) and #48 (realism framework)
merged, plus Claude's audit (`docs/audits/standalone-sim-pr46-audit-2026-11-30.md`, two viewer fixes). Live is
`81e3b27` (2026-12-01 06:30 UTC): Q1 map water troughs, Q2 cow reasons, Q5 viewer speed, Q6 hourly herd log, Q7
`python tools/fleet.py` (digest of every ranch). Owner granted full autonomy incl. deploys (#99).

## Direction (#98, owner)
Progress over ceremony. Next in PLAN.md §7: Q3 daily rhythm, Q4 cattle classes, then more. Each ships with something to watch and a
quick self-check; the owner gives feedback. Deploy without waiting (backup + box_check).
Cows choose their own movement (#97): never steer them toward a paddock.

## In flight
Full A/C scoreboard baseline started 2026-11-30 from worktree `~/projects/op-audit` (detached at `6375e28`), output
`~/projects/op-audit/runs/score/baseline-6375e28/`. Copy the pass counts into PLAN.md §7, then remove the worktrees
`../op-audit` and `../op-46`.

## Housekeeping
DB dumps on the VPS hold visitor IPs: never copy off; delete by 2026-12-30 (pre-land dump by 2026-12-31).
