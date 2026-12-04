# HANDOFF — Fencecraft

Written 2026-12-04 (late), Claude. Direction: [ROADMAP.md](ROADMAP.md); the plan: [PLAN.md](PLAN.md) §3 (redone today).
Folds in Codex's handoff (PR #70, closed) and audit #68. The previous handoff, with run names and the engine timeline:
[at `2afe9e2`](https://github.com/flyboy-byte/fencecraft/blob/2afe9e20eb44343f5246f077271a4dbfd4f89004/HANDOFF.md).

## Where things stand
- **Owner, 2026-12-04:** engine/sim push stopped; the work now is **audits and UI**. No long runs or trials unless asked.
- **Plan redone** (PLAN §3): A one trusted phone move workflow → B Monil-audit UI → C app/engine bugs from #68 →
  D study tools that can't lie → E release → F OpenPasture paddock + two-core replay. Owner answers today: merge #69
  and #68; experiments (v7, move report rates) **sandbox-only, enforced in the API** (A3); scope is everything in #68;
  OpenPasture after the UI work.
- **Merged today:** #69 (move card: scheduled / observed / confirmed apart, collars to check, controls wait for fresh
  data; rotation stay starts after the move) with my test fixes (`a343336`); #68 (audit report). Old engine queue
  archived: [docs/history/plan-queue-to-2026-12-04.md](docs/history/plan-queue-to-2026-12-04.md).
- **Live `8792a08` (deployed 2026-12-04 evening):** the app redesign, #69, guided rotation moves. Check: 297 passed, 1
  failed (settings count, fixed test-only in `8792a08`; rerun stopped by the owner). The stuck live herd was re-fenced
  in North-east and the rotation restarted from there (PLAN §3 E). Since: `b4cc613` (editors, playback), not deployed.
- **UI redesign** (owner: "polished per competition"): system in `app/docs/design.md`; preview loop = a local static
  server that forwards GET /api to the live ranch (read-only), screenshots at 390 px.
- Checked today on the merge: engine move/rotation tests and the new phone card at 390/412 px pass. Quick suite passes
  except `test_all_knobs_file_is_current` (fixed today: ALL-KNOBS regenerated for `gnss_mode`).

## Trip-wires
- **Phone tests need a `chromium` on PATH.** This laptop has only `/usr/bin/google-chrome-stable` (and Playwright's
  copy in `~/.cache/ms-playwright`). With Chrome linked as `chromium`, two phone tests fail on `main` too, before #69:
  `test_phone_saves_paddocks_and_moves_the_herd_between_them` ("Herd is here" not shown) and
  `test_timed_out_snapshot_frees_the_next_read`. Not diagnosed; PLAN A5.
- **Testing a PR worktree:** the venv's editable install imports `engine` from the main checkout. Set
  `PYTHONPATH=$PWD/server:$PWD/sim:$PWD/base` in the worktree or you test main's code.
- `<details>` toggle events fire after the click; a render straight after a click loses the open state (the move
  card's "Move controls"). The test waits for it; a real user won't hit it often.
- Stopped runs `runs/v7-margin-2026-12-04` and `runs/ranch-year-gnss1-2026-12-04` resume with the same `--out`, but
  their cache key doesn't cover the binary (D1). Don't resume them before D1.

## Next
Start at PLAN §3 A3 (refuse v7/report-rate outside a sandbox), then A5 (full-stack phone walk). Short loop per item:
one fixture, one acceptance case plus a failure or restart case, the real UI at phone width, PostGIS at the boundary.

## The big picture (from Codex's #70, kept)
An affordable, open, self-hostable cattle virtual fence you buy once and repair in the field. While hardware is paused,
one simulated ranch (collar core, land, cattle, weather, radio, faults) is the proving ground: it runs the app and
firmware, estimates ranch-year needs, and is the public demo and private sandboxes. The normal ranch should feel like a
tool for someone managing cattle on a phone; the sandbox adds scenario settings, fast-forward, faults and simulator truth
behind the same workflows. The collar owns fence decisions; cattle choose where to walk.
