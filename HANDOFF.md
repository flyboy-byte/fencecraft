# HANDOFF — Fencecraft

Written 2026-12-07 (before a compaction), Claude. Direction: [ROADMAP.md](ROADMAP.md). Plan: [PLAN.md](PLAN.md) §3.
**Everything open, with the owner's own list at the top: [docs/open-items.md](docs/open-items.md).**
Earlier versions of this file (each day's detail): git history.

## Next (start here)
- **Owner tries the wrapping fence** (move v8) in a private ranch: Guide the herd, Simulation settings, "Trial: fence
  wraps the herd". Built and unit-checked, **not trialled** against v6 (he stopped long runs; O102).
- **App polish** (O101): polish, not a redesign. Map screen first step done; then every screen at phone size.
- openpasture both ways is built ([opencollar](sim/docs/opencollar.md)). Their 20-minute move had not finished (6-7 of
  12 across), not looked into. Next there: the contribution. **Send nothing to openpasture without the owner's OK.**
- **Testing (owner, again 2026-12-07):** short checks only; no long sims or trials unless he asks.

## This week (owner, 2026-12-07; PLAN §3)
App ready to send to anyone (owner has no specific list; walk every screen at phone size); sim fully working with
openpasture; a bigger openpasture contribution and a write-up studying it; the project in three parts (FOSS /
openpasture / business: a **leaning**, #110); enclosures, fastening and form factor research by Saturday. Owner's order
for now: **collar and sim first**. Hardware waits for money; the GPS log waits for the board (Q15).

## Done 2026-12-07 (committed and pushed, NOT deployed)
- Track mode fixed, not dropped (the Wio L1 has no IMU and runs it): GPS Doppler must agree, and outward movement in the
  last 10 s (O64). Two lab jobs re-run: pulse-on-standing 7 → 0. Sanitizer and decoder fixes (O63, O65).
- Guided move says "Holding behind the old water..." and the 6 h alert matches (O100). The hold itself stays: passing
  the trough early sent thirsty cows back (2026-12-02 trial). **Don't re-propose releasing it.**
- `opsim.run --grazed-inside` makes cattle lean on the fence; lab pressure pairs use it (O71). One check: escapes
  0 → 46, pulses 49 → 800 (a stress setting).
- [docs/test-results.md](docs/test-results.md): every test on one page, for an outside audit.
- **Not checked:** board build (`tools/build_collar.sh`) since the collar change; full `tools/check.sh`; only
  firmware tests (51), `test_fence_fixtures.py` and the stall-alert test ran.
- Owner's phone sandbox data pulled to `runs/phone-sandbox-2026-12-07/` (local; not in the run catalog yet).

## Where things stand
- **Live `0b0297a`** (deployed 2026-12-05 evening). `main` is ahead by **code** (collar, sim, move message, decoder)
  and docs. Deploy only when the owner asks.
- **What's in it** (all in open-items Closed, O5-O62): escapes checked against the fence; lanes; training card counts;
  rotation fixes and the up-front walk-to-step-1 check; agent outbox cap; log out everywhere; fence evidence by collar
  time; phone alerts urgent-first with delivery status; tracks that break at gaps; spare-collar swap (tap list) and the
  private-ranch "Collar dies / Fit a spare" drills; grazing record CSV; firmware build at boot; group picker dialog.
- **Codex audits #74-#77 merged**, every finding acted on. Open from them: **O60** (a deleted paddock's stays leave the
  grazing record). No open PRs on 2026-12-05 (recheck).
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
  is local in `runs/lab/` (sorted in `runs/lab/audit/`). Track mode and the low-grass bug are fixed (above); still open: compare paddocks (O74), no pulse
  strength in the cow model (O70), O76 short-audio pulses, more GPS error leaving more charge. Lab stays off.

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
