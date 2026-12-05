# HANDOFF — Fencecraft

Written 2026-12-05 (morning), Claude. Direction: [ROADMAP.md](ROADMAP.md). Plan: [PLAN.md](PLAN.md) §3.
**Everything open, with the owner's own list at the top: [docs/open-items.md](docs/open-items.md).**
The day's release-by-release history: this file [at `39b79d8`](https://github.com/flyboy-byte/fencecraft/blob/39b79d8/HANDOFF.md).

## Where things stand
- **Live `4dcceda`** (deployed 2026-12-05 midday; check 372 passed, none skipped, firmware 50, board built). Before: live `8b6bb91` (check 355 passed, none skipped). After it, `main` has only docs, one test
  (`tests/test_ship.py`) and `tools/release.sh` (check-only run on `7462efa`: 358 passed): nothing the server runs.
- Shipped 2026-12-04: UI redesign and desktop layout, training week, audit #68 fixes, phone walk, year-long private
  ranches that start with the herd inside and rest when unwatched, GPS battery mode in the simulated ranches,
  Codex #71-#73 merged (with fixes), deploys that fail on a dead service.
- **Not deployed, built 2026-12-04 night** (owner: "keep going in a big way"), each in `docs/open-items.md` Closed:
  escape alert checks her fix against the fence (O14, O54); lane corners snap (O16); training card per cow, credited
  only after the switch (O15, O52) and kept on a phone screen (O50); lanes drawn from the rotation plan, shown on the
  map, deletable (O17, O51); hand move during a rotation no longer stalls it (O18); agent outbox cap (O9); log out
  everywhere (O8); fence evidence by collar time (O53); phone bundles never hide an escape (O55); tracks break at GPS
  gaps (O56); spare collar swap (O57). Codex audits #74-#76 drove O52-O57.
- **Also not deployed, built 2026-12-05** (owner: "anything with questions move to open, keep going"): phone status
  per alert and fence confirmation age (O58); grazing record export (O13); firmware dates pre-fix events (O34) and
  says its build at boot (O33); overlapping paddock chips hide (O19); manual tab by tab, glossary, alerts and exports;
  rancher demo kit (`docs/business/rancher-walkthrough.md`); `tools/gps_sweep.py` and the G1b result (strip width
  matters on its own; GPS error drives false warnings, not containment); arm64 readiness checked (O35).
- Full check on `797a69f`: **370 passed, none skipped**, firmware 50, board built. Ready: `tools/release.sh "note"` when the owner says (Q1).
- **Questions for the owner: `docs/open-items.md` "Waiting on your answer", Q1-Q14**, each with the default in use.
- O28 done (2 seeds): GPS mode 1 doubles winter battery life; escapes up on both seeds; owner's call Q13.
- O5 seen live: the 10x private ranch went to "resting" by 09:31Z.
- 2026-12-05 midday: O59 built (private ranches: "Collar dies", "Fit a spare collar"; native `opsim_collar_kill`,
  collar ids kept in the checkpoint). Two tests passed: `test_one_world.py -k spare`, `test_sandbox_runner.py -k spare`.
  Not in a browser, not deployed; the full check needs a rerun before release (native and sandbox code changed after 797a69f).
  Codex #74's cost table checked against the extension primer and added to the business plan. Q14 (sandbox limits) added.
  Then: "Put a spare collar on her" is a tap list (newest first) and "Put a group here" a tap dialog (`choose` in
  ui.js), both seen in a browser at 390 px.
- **Deployed `4dcceda` 2026-12-05 midday** (owner: "deploy it"). After it, not deployed: Codex #77's 8 findings fixed
  (O62 in open-items), O61, dead collars marked in sandbox truth. SW cache `pasture-93`. Touched test files pass
  (test_engine, test_w2, test_one_world -k spare, test_manager, test_audit_2026_12_02, phone walk/herd move);
  full check not rerun.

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
