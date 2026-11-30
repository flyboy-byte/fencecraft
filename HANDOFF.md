# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Last updated 2026-11-30. **PLAN.md §7 step 3 is built and tested, not deployed.** Waiting for the owner's go to deploy
(and push). Nothing half-built. Live: sandbox (#84) and history playback (#86) at https://ranch.flyboybyte.com, release
`33fd433`. Goal: real collars to sell; the demo and sim are the proving ground (#70). Hardware paused. **The GitHub
repo `flyboy-byte/fencecraft` is public (#83): anything pushed is published.**

## Verify first
```sh
cd ~/projects/open-pasture
git status && git fetch -q && git status -sb && git log --oneline -5   # clean; see whether step 3 is pushed
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 40 tests
.venv/bin/python -m pytest -q        # 107 tests, ~7 min (needs docker; 5 phone-browser tests skip without Chromium)
tools/vps-pull.sh                    # live data (needs sudo on the box)
ssh flyboybyte 'cat /opt/open-pasture/DEPLOYED_COMMIT; systemctl is-active open-pasture-{engine,sim,agent,sandbox}'
```
Checked 2026-11-30: 40 firmware tests; 102 Python passed and 5 skipped, then the browser test files passed (11) with
Chrome linked as `chromium` on PATH. Box: `33fd433`, four services active, sim up since 15:08:41 UTC 2026-11-30.

## What step 3 changed (`64083d9`, `ebf6eb8`)
| Change | Where | Shown by |
|---|---|---|
| Engine start applies `schema.sql` to every unexpired sandbox, one transaction each; one that fails is marked `error` (app offers reset), the rest and the live ranch run | `server/engine/db.py` `upgrade_sandboxes` | `tests/test_upgrade.py` (3 of its 4 fail without the call) |
| Sim unit `Wants=` the engine, not `Requires=` | `open-pasture-sim.service` | `test_deploy_units.py`; user-level systemd: same sim PID across an engine restart, also when the unit is swapped under a running sim |
| Sim restart hash covers `tools/opcodec`, build file, `pyproject.toml`, sim unit | `deploy/vps/sim-hash.sh` | `test_deploy_units.py` |
| Code copied with final owner and mode, so the running sim can always read it | `install.sh` | chmod flags tried locally; **not run on the box** |
| Engine stopped mid-run (a deploy): agent buffers, sim waits and resends the fence move | `tests/test_e2e.py` | passed |

Rehearsals 2026-11-30, both passed: pre-sandbox release -> new -> `rollback-live.sql` -> new (`rehearse.py`); live
release -> new -> back, sim process untouched with the engine down 30 s at 120x (`rehearse_step3.py`).

## Next
1. **Deploy step 3 once the owner says so** ([deploy/vps](deploy/vps/README.md)): dump the database and keep the running
   release on the box, `push.sh`, owner runs `vps-sudo`, `install.sh`. The sim restarts once this time (new hash). Run
   `install.sh` again and check the sim's `ActiveEnterTimestamp` is unchanged; then strike step 3 in PLAN §7, log it in
   the box's `~/security/hardening-log.md`.
2. Then step 4 (acres, water and gate marks), 5 (per-collar fences), 6 (**Move herd**). Table: PLAN.md §7.

## Herd move (#87, **proposed, not agreed**)
Open the fence to the new paddock; once 9 in 10 are across, close behind each cow that has arrived, the rest as they
arrive; alert after 24 h. No firmware change. **The 9-in-10-then-per-cow mix was not run in the sim** (step 6 checks
it). Trial script and 36 saved runs: `runs/herd-move-2026-11-30/` (`exp.py <way> <seed> <outdir> <grass left 0-1>` from
the repo root, ~8 min a run on one core; `sum.py runs/herd-move-2026-11-30` lists results). Vendor research installed
no app; Merck/Vence and some Nofence pages refused reading.

## Open with the owner (full table: PLAN.md §6a)
- Deploy and push step 3.
- Herd-move defaults (#87): the threshold, the 24 h alert, replacing the staged move, "schedule" = a start time.
- Close the 30 open PRs? (merged by hand, so GitHub still shows them open; #16 was not used)
- Sandbox slots (#85, Claude's proposal): 2 at once, held 5 minutes.
- Safety rules #30-#35: "dumb"; which and why not said. Unchanged.
- Leanings: best-of-each apps (#74), believable cows (#77), admin login and autonomy (#69).
- The owner tires of question rounds: don't open one unprompted.

## Known gaps
- No long soak or crowd test of the sandbox or of `/api/history` (420 KB for all data so far, uncompressed).
- Playback: warnings are only counts, so only pulses have a time and place. The "fence then" is the ranch's fence; a
  collar may lag it by one report after a move.
- The sim's retry on a 500 from the engine doesn't wait (PLAN §6b).

## Left on the box
- `/var/backups/open-pasture/` (root only): pre-sandbox database dump (**visitor IPs: never copy off; delete by
  2026-12-30**) and the old nginx site. Old release in `~/open-pasture-6564171`. Rollback: deploy/vps/README.md.
- Deploys logged in `~/security/hardening-log.md`. Deploy steps: deploy/vps/README.md (`push.sh`, then `install.sh`).

## Live demo facts
- `ssh flyboybyte`, engine on 127.0.0.1:5763, nginx + Let's Encrypt. Link not sent to anyone.
- Admin password: `sudo grep OP_PASSWORD /etc/open-pasture/env` on the box. Visitor IP log 30 days (placeholder).
- Radio loss is high (30-60 %) just after a sim start, a few percent later.
- Dates in docs are the owner's local date (MST); the VPS logs in UTC.
- New sandboxes: 5 per address per day. Test from the box (its own address) to spare the owner's quota.

## Facts a cold session would otherwise re-derive
- Check scripts in git-ignored `runs/` (laptop only): `pr-review-2026-11-30/` (probes; their cases are now
  `tests/test_sandbox_deploy_fixes.py`) and `deploy-checks-2026-11-30/` (`rehearse.py` upgrade/rollback from the
  pre-sandbox release, `rehearse_step3.py` from the live one, `livecheck.py` three visitors, `realshot.py` app on a
  `vps-pull` copy with screenshots, `livehist.py` live history). Rehearsals take a scratch folder holding `old/`,
  `new/` (`git archive`) and `old-venv/`, `new-venv/` (`pip install` of each), plus a Postgres container `fc-pg` on
  port 55439 (image `openpasture-db`, password `test`; removed after use).
- Phone browser tests: `/usr/bin/google-chrome-stable` symlinked as `chromium` on PATH is enough.
- `test_fence_delivery_pipeline` is flaky (about 1 in 25).
- Fit tool: `python -m opsim.cattle.fit --try "<settings>" ...` (~10 min per 4 tries). Real measures in
  `runs/data/cper/real_{trm,carm}.json`. Never tune on CARM. A 40-cow sim week is ~13 min at 1 s steps.
- zsh doesn't split `$VAR` into words. Foreground `sleep` is blocked in Claude Code. `pkill -f` with a pattern from the
  same command line kills the shell.
- Commit with the GitHub noreply address (set author and committer email).

## Do not re-raise
Lambs; collar mass; species over the air; Heltec as the owner's pick; enclosure/collar layout; regulations; the
collaborator; where the server runs; anything past Scale 3. Sim cows are trained and don't bolt or trot. Calves never
get collars. Cattle first (#73). Sandbox identity is a browser id (#65). Only PLAN says what's next (#79). Settled
2026-11-30: repo public (#83), all settings in the sandbox (#82), name Fencecraft (#10).
