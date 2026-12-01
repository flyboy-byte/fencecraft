# HANDOFF — Fencecraft

Written 2026-12-01 ~08:30 UTC. Live is `e8f1ccf` (all four services active); `main` is ahead only by docs.
**Read PLAN.md §7 first**: direction (the collar app is the product, on a realistic sim; faults and realism stay) and
three tracks: A app (first), F faults, R realistic cows. Owner granted full autonomy (#99): build, commit straight to
`main` (no PRs), deploy without asking. Deploy = `deploy/vps/push.sh` (refuses a dirty tree: commit first), backup
(`pg_dump` into /var/backups/open-pasture, root 600), `install.sh`, a line in the VPS `~/security/hardening-log.md`.
`box_check.py` makes a sandbox: 5 a day per address, 429 after.

## Shipped this session (2026-11-30/12-01)
PRs #46-#48 (Codex's independent sim, cow plan, realism framework) merged + audited; Q1-Q10 sim items (map water =
troughs, cow "why", hourly herd log, `tools/fleet.py`, viewer world editing, fences/gates); A1 learned the fence, A2
phone alert choices + "Hasn't moved", A3 offline last data, A4 groups with their own fence; F1 sandbox fault level,
F2 docs/sim/faults.md, F3 base held deaf after a sim restart until collars have a fix; sandboxes never sleep
(unwatched max 60x, 4 slots); heat-gated night make-up grazing. Scoreboard 65/81 -> 68/81 (`runs/score/`).

## Next
A5 cow page polish (learning chart, track by day); R: A8 walking distance back in band (seeds 1-2 over 7.5 km);
then Q4 cattle classes (C), calves stopped by fences. Rotate tracks.

## Known
- Move herd still moves everyone and ends group fences (documented in groups.py).
- Owner's sandbox sbx_169f8e3209de76c4: move to "/.." closing, #1029 not across; runs at 1x.
- Engine test `test_fence_delivery_pipeline` flakes under heavy CPU (passes alone).

## Housekeeping
VPS DB dumps hold visitor IPs: never copy off; delete all `pre-*`/older dumps by 2026-12-31.
