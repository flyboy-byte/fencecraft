# HANDOFF — Fencecraft

Written 2026-12-04 (night), Claude. Direction: [ROADMAP.md](ROADMAP.md); the plan: [PLAN.md](PLAN.md) §3 (redone
2026-12-04 around audits and UI; the owner then asked for everything: UI, audit fixes, sim, competitor parity).
Previous handoff with the engine timeline: [at `2afe9e2`](https://github.com/flyboy-byte/fencecraft/blob/2afe9e20eb44343f5246f077271a4dbfd4f89004/HANDOFF.md).

## Where things stand
- **Live `8b6bb91`** (2026-12-04 late, check 355 passed; `tests/test_ship.py` was committed after it and run alone).
- **#73 merged (Codex audit: rancher rollout, parity, OpenPasture).** Fixed from it: `ship.sh` fails if a service is
  down or the base isn't reporting, and prunes dumps only after success. Open for the owner: require a check receipt to
  deploy (today it only warns); rehearse a restore; its three-task 15-minute rancher session; The
  OpenPasture notes are **prep for later, not contributing now** (owner, 2026-12-04): don't offer or send anything.
- Earlier live `392d84d` (2026-12-04 late, check 355 passed). Herd-row fix is live. **#72 merged (Codex)** plus one fix: a named opening time ("at 6 AM") that has slipped past its notice
  cutoff is previewed again instead of silently sending the next day.
- Earlier live `74872c5` (2026-12-04 late, check 354 passed). **#71 merged (Codex)** plus two fixes (retired cohort collar no longer holds training; a week already in
  exposure keeps its counts). Note: any new commit now reruns a resumed trial from scratch; old manager journals are
  refused (use a fresh one).
- Earlier live `aa2d36c` (2026-12-04 evening, check 345 passed). Earlier `10f87c7`: Private ranches now start with the herd inside the
  paddock (Big rangeland and Colorado yearlings did not): fresh ones of both read back with 0 outside alerts.
- **Live `48d1647`** (deployed 2026-12-04, check 340 passed, none skipped). Everything below dated earlier that says
  "not deployed" is now live.
- **Sandbox disk (done 2026-12-04):** a ranch nobody watches rests after 3 of its own days (`UNWATCHED_MAX_S`).
  Old database dumps deleted (45, two kept); ship.sh now keeps the three newest.
- **GPS battery mode (owner "do it all", 2026-12-04):** `gnss_mode = 1` in the five simulated ranch files. The firmware's
  own default is still 0. No ranch-year battery number for it yet (`tools/ranch_year.py`, an overnight run).
- **Live `4eef5f9`** (check: 308 passed, 11 skipped = browser tests without Chromium; firmware 49; board build OK).
  Deployed tonight in three steps: `8792a08` (redesign, #69), `7ac98d1` (more UI), `4eef5f9` (below).
- **UI redesign** (owner: "polished per competition"): every screen on one design system, `app/docs/design.md`.
  Preview loop: a local static server forwarding `/api` reads to the live ranch; `owner` mode fakes `/api/me` so editors
  open (writes refused); `sandbox` mode forwards a visitor's own sandbox calls (made 2 sandboxes on live; they expire).
- **PLAN §3 done tonight:** A1-A3 (A3: v7 and move-time report rates 403 on the live ranch API), B1 training week
  (`engine/training.py`, Herd tab card), B2-B6, C1-C5 (manager bound to one ranch; skip-from-pause runs jobs; one
  OpenCollar bank; live-layout trial sampling), D1-D3 (trial key on input content + libopsim bytes; ranch-year
  complete/incomplete/failed and exit 1; bases line from the resolved herd).
- **Live herd fixed by hand:** all 30 had walked into North-east under an old open move; North-east sent as the herd
  fence, rotation restarted from there, 68 stale alerts marked seen. Collars caught up within one report.
- **Cow side (owner asked tonight):** B2 (warnings rise 2.08x over the week) and G1 (near-line use 0.15) read as one
  cause: warning-spot avoidance too strong (`memory_avoid` 2.5). Running one reasoned check on fit seed 4 (2.5 vs 1.0)
  in `runs/f8-reason-2026-12-04/`. Result: weaker avoidance (1.0) made B2 worse (1.78 → 3.41), G1 0.14 → 0.22: not the
  cause. Grass inside stays ~7 t/ha, so cows chase a 15 % grass edge they'd ignore. New opt-in `forage_by_intake` (off by
  default); result (seed 4): `forage_by_intake` with avoid 2.5 brings B2 into band (1.78 → 1.26, warnings flat) but G1 falls
  (0.14 → 0.04: cows stay off the line entirely); with avoid 1.0, B2 1.93, G1 0.10. So B2's rise was the grass pull
  (fixed by intake); G1 is a separate miss (real cattle use the line strip more). Next: reason about G1 alone, then one
  check; not adopted yet (needs seeds 1-3 and the A scoreboard per the F8 rule).
  Per the F8 fit rule: pick on seeds 4-6, score once on 1-3.

## Open (PLAN §3)
- **Deployed (owner hit it on a phone):** a private ranch ended after 60 days and the app only said
  "wait for fresh data". Cap now 365 days (`RUN_DAYS`); an ended run says so, with Start over in the top bar. Ranches
  already ended stay ended until Start over.
- A5 done 2026-12-04 (`tests/test_phone_walk.py`). The other phone tests (history, marks, PWA, sandbox recovery) have
  not run with a browser since the redesign: the next full check runs them for the first time, expect stale wording.
- **Testing (owner, 2026-12-04):** fewer tests while working; lean on one big overnight run, audits and reasoning.
- UI leftovers done 2026-12-04: desktop (tabs down the left, centred pages), settings help text, herd rows.
- C2 and D4 done 2026-12-04.
- F: OpenPasture paddock fixture, OpenCollar timed sounds, two-core replay.
- Product questions for the owner from #68's parity table: shared ranch roles/invites, offline herd data.

## Trip-wires
- **Phone tests** look for `chromium`; `tools/check.sh` lends Chrome that name. Running one by hand needs the same.
- **Release check in a worktree:** `git worktree add --detach <dir> HEAD`, symlink `.venv` and `runs/zephyr`, run
  `PYTHONPATH=$PWD/server:$PWD/sim:$PWD/base:$PWD/tools tools/check.sh`, **remove the `.venv` link** before `ship.sh`
  (push.sh refuses a dirty tree, untracked included).
- D1 changed job names: old trial folders (`runs/v7-margin-2026-12-04`, `runs/ranch-year-gnss1-2026-12-04`) rerun
  from scratch if resumed.

## The big picture (from Codex's #70, kept)
An affordable, open, self-hostable cattle virtual fence you buy once and repair in the field. While hardware is paused,
one simulated ranch (collar core, land, cattle, weather, radio, faults) is the proving ground: it runs the app and
firmware, estimates ranch-year needs, and is the public demo and private sandboxes. The collar owns fence decisions;
cattle choose where to walk.
