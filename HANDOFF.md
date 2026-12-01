# HANDOFF — Fencecraft

Written 2026-12-01 ~17:30 UTC. Live is `82089a5` (four services active), everything on `main` is deployed (incl. find-my-cow,
stray "null"/"false" text on the cow page). **Read PLAN.md §7 first**: direction (the collar app is the product, on a
realistic sim; faults and realism stay), tracks A app (first) / F faults / R realistic cows. Full autonomy (#99):
build, commit straight to `main` (no PRs), deploy without asking: **`deploy/vps/ship.sh "what changed"`** (push,
backup, install, live-commit check, hardening-log line). Each deploy restarts the sandbox worker (collars reboot):
batch. `box_check.py`/sandbox creation from the box: 5 a day per address (429 used up on 2026-12-01).

## Shipped 2026-12-01 (this stretch)
A5 cow page 14-day charts (tap a day = its track) · Move herd leaves grouped cows alone · A6 "Since you last looked"
(Alerts) · A7 move at 6 AM/6 PM · A8 collar health (More) · "Hasn't moved" needs 85 % of the rest to have moved ·
A9 strip grazing (`strips.py`) · A10 paddock "in 3 d"/"rested 12 d" · A11 animal record (tag, class, born, notes) ·
A12 weekly report (More → print/PDF) · A13 "330 m NE of you" on the cow page · F4 sandbox "Break something" drills
(base off, GPS off, reset, pulse fault, muddy panel) · `deploy/vps/ship.sh`. Tests: 199 passed (full run before F4
extras); engine/sandbox subsets pass after.

## Paddocks (owner, 2026-12-01, #100: "nail down paddocks way more")
Built: paddocks on the map everywhere (chips tinted herd/ready/resting/never), paddock page (`paddock.js`, stays,
notes, split), Fence-tab paddock cards, map top card "Herd in X · day 3 of 7 · then Y", rotation plan
(`rotation.py`: days per paddock, moves itself on, reuses the last lane between two paddocks, alert when stuck,
8-week strip), guided moves (`guide.py`, Move herd → "Guide them"; trials in docs/sim/guided-move.md: as safe as
open in 3 seeds after two safeguards, modestly fewer pulses, not faster), rest target per ranch, split a paddock,
drawing snaps (`snap.js`). Not tried in a live sandbox (quota): rotation, guide, split.

## In progress
~~R / A8 walking distance~~ done: thirst_trip_l 19, 72/81 (docs/sim/cow-fitting.md).

## Next
R: rest bouts (A4 lying bouts 5-6/day vs 7-15; 8 of 30 live cows lay still 16:45-00:45 local, which real cattle
don't through the dusk bout) · Q4 cattle classes · calves stopped by fences · F5 drills survive a worker restart ·
A: more commercial-app parity as ideas come; owner feedback first.

## Known
- `test_fence_delivery_pipeline` flakes under heavy CPU (passes alone).
- Strip grazing and drills were checked on the local ranch / tests, not in a live sandbox (quota).

## Housekeeping
VPS DB dumps hold visitor IPs: never copy off; delete all `pre-*`/older dumps by 2026-12-31.
