# HANDOFF — Fencecraft

Written 2026-12-01 evening. Live is `c6ba38c` (four services active). `main` is ahead only by a test fix and docs:
nothing to deploy. **Read PLAN.md §7 first**, then §6 "Open from 2026-12-01".

Working rules: the collar app is the product, on a realistic sim; faults and realism stay. Full autonomy (#99): build,
commit straight to `main` (no PRs), deploy with **`deploy/vps/ship.sh "what changed"`** (push, backup, install,
live-commit check, hardening-log line). **Read the pytest summary line before shipping** (a red run went out
2026-12-01). Each deploy restarts the sandbox worker (collars reboot): batch. Sandbox creation from the box: 5 a day
per address. Local check: `tools/local-ranch.sh up 10` (restart it after Python changes); Playwright Chromium is
installed (the scripts used were throwaway, in the scratchpad).

## Next session: audits (owner, 2026-12-01)
"New session moves into audits for what a rancher who uses Monil expects to see, as well as current state, underbuilt
or overbuilt etc." So:
1. **A Monil rancher's expectations.** Start from `docs/research/ref/monil-cattle-collar.md` (+ .json, owner's photo)
   and `docs/research/commercial-app-screens.md` (Monil section ~line 77, table §6). Re-read Monil's public pages if
   needed (web-fetch agent). List what a Monil user does daily/weekly in the app and expects to find; tag each claim
   DOCUMENTED / REPORTED / INFERRED.
2. **Walk our app as that rancher** on the live demo and a sandbox (phone width, Playwright screenshots): find each
   expectation, mark present / underbuilt / missing, and where we're **overbuilt** (features a Monil user wouldn't
   look for, or that add clutter).
3. **Current-state audit** of what was built 2026-12-01 (below): bugs, rough edges, things only tested in code. Try
   the not-yet-live-checked features in a real sandbox first (PLAN §6 table).
4. Write `docs/audits/monil-rancher-audit-2026-12-0X.md` (+ a row in `docs/README.md`); feed findings into PLAN §6/§7
   as ordered work. Findings are proposals; the owner picks.

## Built 2026-12-01 (all live)
App: cow page 14-day charts, animal record, "330 m NE of you"; Alerts "Since you last looked"; collar health; weekly
report; timed moves (6 AM/PM); Move herd skips groups; strip grazing (`strips.py`); sandbox drills ("Break something").
Paddocks (#100, owner: "nail down paddocks way more"): chips on the map everywhere (herd/ready/resting/never),
paddock page (`paddock.js`: stays, notes, split), paddock cards in the Fence tab, map top card "Herd in X · day 3 of 7",
rotation plan + 8-week strip (`rotation.py`), guided moves (`guide.py`, trials in docs/sim/guided-move.md), rest target
per ranch, split a paddock, drawing snaps (`snap.js`).
Cows: water trips 12 -> 19 L: scoreboard 68 -> 72/81 (A8 distance, A11 drinking now in band).

## Known
- `test_fence_delivery_pipeline` flakes under heavy CPU (passes alone).
- Paused R work: rest bouts (A2/A4), calves slowing mothers (C3), E re-score.

## Housekeeping
VPS DB dumps hold visitor IPs: never copy off; delete all `pre-*`/older dumps by 2026-12-31.
