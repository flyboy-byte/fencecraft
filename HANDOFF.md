# HANDOFF — Fencecraft

Written 2026-12-01 MST. Live is `0dc92e1` (deployed 2026-12-01 ~07:10 UTC); `main` is ahead only by a test update.
Direction and the three tracks (A app first, F faults, R realistic cows) are in **PLAN.md §7**: read that first.
Owner granted full autonomy (#99): build, commit straight to `main`, deploy without asking (backup + box_check; the
box_check sandbox quota is 5 a day per address, 429 after that).

## Next
A2: choose which alert types push (welfare ones locked on) + "hasn't moved" alert (app-gaps §4). Then F1 fault level.

## In flight
Full A/C scoreboard baseline started 2026-11-30 in worktree `~/projects/op-audit` (detached at `6375e28`), output
`~/projects/op-audit/runs/score/baseline-6375e28/`. When done: copy pass counts into PLAN.md §7, re-score with the
night make-up change (`709a847`), then remove worktrees `../op-audit` and `../op-46`.

## Owner's sandbox (sbx_169f8e3209de76c4)
Move to "/.." closing: 29/30 across, #1029 still on the old side. Its "Check collar"s were sandbox-worker restarts
rebooting collars (my deploys), now shown as "Waiting for GPS".

## Housekeeping
DB dumps on the VPS hold visitor IPs: never copy off; delete by 2026-12-31. Several `pre-*` dumps were added this
session (all root 600).
