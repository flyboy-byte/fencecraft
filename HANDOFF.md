# HANDOFF — Fencecraft

Written 2026-12-05 (evening), lab section 2026-12-07, Claude. Direction: [ROADMAP.md](ROADMAP.md). Plan: [PLAN.md](PLAN.md) §3.
**Everything open, with the owner's own list at the top: [docs/open-items.md](docs/open-items.md).**
Earlier versions of this file (each day's detail): git history.

## Where things stand
- **Live `0b0297a`** (deployed 2026-12-05 evening, owner: "merge and deploy"). Check on that commit: 375 passed, none
  skipped, firmware 50, board built. Live after: four services active, 30 collars reporting, base online, site 200.
  `main` is ahead only by docs. Earlier today: `4dcceda` (midday). Before: `8b6bb91` (2026-12-04).
- **What's in it** (all in open-items Closed, O5-O62): escapes checked against the fence; lanes; training card counts;
  rotation fixes and the up-front walk-to-step-1 check; agent outbox cap; log out everywhere; fence evidence by collar
  time; phone alerts urgent-first with delivery status; tracks that break at gaps; spare-collar swap (tap list) and the
  private-ranch "Collar dies / Fit a spare" drills; grazing record CSV; firmware build at boot; group picker dialog.
- **Codex audits #74-#77 merged**, every finding acted on. Open from them: **O60** (a deleted paddock's stays leave the
  grazing record). No open PRs at writing.
- **Owner's questions:** open-items "Waiting on your answer". Q1 (release) and Q2 (merge) done. Still open: Q3-Q14,
  each with the default in use; key ones Q13 (GPS mode 1 as firmware default), Q11 (firmware change for false warnings
  near the line), Q14 (private-ranch limits: 5 new a day per address; owner pass?).
- **O6** (try private-ranch features live) was blocked by the 5-a-day limit for the laptop's address on 2026-12-05.
- Research done: G1/G1b ([gps-and-gallagher-parity](docs/research/gps-and-gallagher-parity-2026-12-04.md),
  `tools/gps_sweep.py`), GPS mode 1 battery ([battery-estimate](firmware/docs/battery-estimate.md), O28), Gallagher
  five-year costs checked against the UC extension primer ([business-plan](docs/business/business-plan.md)).
  Rancher demo kit: [rancher-walkthrough](docs/business/rancher-walkthrough.md). No rancher has tried it yet (O39).

- **Run archive** (2026-12-07): all of `runs/` (the lab and every earlier sim, trial, score and ranch-year) is in
  `runs/archive/fencecraft-runs.sqlite` with a data card `runs/archive/README.md`; rebuild with `python tools/runs_archive.py`.
  Published as release `runs-archive-2026-12-07` (owner chose public, 2026-12-07; checked for paths, IPs, emails and
  tokens first). What each folder means lives in git, in `tools/runs_catalog.toml`.
- **The lab is OFF** (owner, 2026-12-07) and must stay off: units disabled and moved to `runs/lab/systemd-disabled/`.
  **Audited 2026-12-07:** [opus-lab](docs/audits/opus-lab-2026-12-07.md) (brief: [lab-audit-brief](docs/research/lab-audit-brief-2026-12-07.md)). Data
  is local in `runs/lab/` (sorted in `runs/lab/audit/`). Top items: track mode pulses standing cattle (firmware, O64);
  low grass and compare paddocks were lab bugs; the cow model has no pulse strength. Owner picks fixes; lab stays off.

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
