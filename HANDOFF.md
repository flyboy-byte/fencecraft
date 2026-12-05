# HANDOFF — Fencecraft

Written 2026-12-04 (late), Claude. Direction: [ROADMAP.md](ROADMAP.md). Plan: [PLAN.md](PLAN.md) §3.
**Everything open, with the owner's own list at the top: [docs/open-items.md](docs/open-items.md).**
The day's release-by-release history: this file [at `39b79d8`](https://github.com/flyboy-byte/fencecraft/blob/39b79d8/HANDOFF.md).

## Where things stand
- **Live `8b6bb91`** (check 355 passed, none skipped). After it, `main` has only docs, one test
  (`tests/test_ship.py`) and `tools/release.sh` (check-only run on `7462efa`: 358 passed): nothing the server runs.
- Shipped 2026-12-04: UI redesign and desktop layout, training week, audit #68 fixes, phone walk, year-long private
  ranches that start with the herd inside and rest when unwatched, GPS battery mode in the simulated ranches,
  Codex #71-#73 merged (with fixes), deploys that fail on a dead service.
- Next: the owner's items (`docs/open-items.md`, "Owner's list": M1 Gallagher, M2 GPS accuracy). The owner said "let's
  move some stuff along"; G1 and G3 were being set up and **stopped for compaction: neither has run**.
  - G1 setup found: GPS error is the ranch file's `[gps] sigma_m` (default 1.5; also `tau_s`, `white_m`); static
    paddock via `--plan static --size/--zone-w`; `summary.json` `decision` has audio, pulses, escapes, containment;
    a sim hour takes ~6 s at 40 cows, 12 cores. Write the expected result down before running.
  - G3: read Gallagher's warranty page and find the independent ES-1 study (both still unread).

## To release
`tools/release.sh "what changed"` (about 11 minutes; `--check-only` first if unsure). Needs a clean `main` level with
origin, `.venv`, Docker, `runs/zephyr`, `runs/opencollar-de11033`, and `ssh flyboybyte`. Then verify: the site, the
four services, and that live collars report. Update the live commit here and in PLAN. Only when the owner asks.
- A deploy restarts collars and sandboxes: don't ship within 15 minutes of sharing the link.
- Rollback is manual ([deploy/vps/README.md](deploy/vps/README.md)); a restore has never been rehearsed (O2).

## Trip-wires
- **Codex shares the repo** and opens PRs against `main` quickly: `git fetch; gh pr list` before merging or releasing.
- Phone tests look for `chromium`; `tools/check.sh` lends Chrome that name. One run by hand needs the same.
- Any new commit reruns a resumed trial from scratch; old manager journals are refused (use a fresh one).
- Testing (owner): few tests while working; one full run before a deploy, plus audits and reasoning.
- Never print values from `/etc/open-pasture/env`. Database dumps hold visitor IPs: never copy them off the box.
- Cow research (paused): `runs/f8-reason-2026-12-04/`; `forage_by_intake` is off by default (O22).

## The big picture (from Codex's #70)
An affordable, open, self-hostable cattle virtual fence you buy once and repair in the field. While hardware is paused,
one simulated ranch (collar core, land, cattle, weather, radio, faults) is the proving ground: it runs the app and
firmware, estimates ranch-year needs, and is the public demo and private sandboxes. The collar owns fence decisions;
cattle choose where to walk.
