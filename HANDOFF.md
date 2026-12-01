# HANDOFF — Fencecraft

Written 2026-11-30 MST. `main` has PRs #46 (independent cattle simulator), #47 (cow plan) and #48 (realism framework)
merged, plus Claude's audit (`docs/audits/standalone-sim-pr46-audit-2026-11-30.md`, two viewer fixes). Nothing new
deployed: live is `1bce301` (land fix, 2026-12-01 03:42 UTC), four services active, 30 collars on fence v5.

## Direction (#98, owner)
Progress over ceremony. Build features from the queue in PLAN.md §7 (Q1 water marks become real troughs, Q2 tap a
cow to see why, Q3 daily rhythm, Q4 cattle classes, Q5 viewer real speed). Each ships with something to watch and a
quick self-check; the owner gives feedback. Full suite and rehearsal only before a deploy (deploy still needs a yes).
Cows choose their own movement (#97): never steer them toward a paddock.

## In flight
Full A/C scoreboard baseline started 2026-11-30 from worktree `~/projects/op-audit` (detached at `6375e28`), output
`~/projects/op-audit/runs/score/baseline-6375e28/`. Copy the pass counts into PLAN.md §7, then remove the worktrees
`../op-audit` and `../op-46`.

## Housekeeping
DB dumps on the VPS hold visitor IPs: never copy off; delete by 2026-12-30 (pre-land dump by 2026-12-31).
