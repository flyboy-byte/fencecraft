# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Last updated 2026-11-30. **Live: sandbox (#84) and history playback (#86)** at https://ranch.flyboybyte.com, release
`33fd433`. Vendor research and the app-gap plan are written and pushed. **Next: build PLAN.md §7 step 3** (owner:
"push it in prep to compact then we'll start building"). Nothing half-built. Goal: real collars to sell; the demo and
sim are the proving ground (#70). Hardware paused. **The GitHub repo `flyboy-byte/fencecraft` is public (#83): anything
pushed is published.**

## Verify first
```sh
cd ~/projects/open-pasture
git status && git log --oneline -3   # clean, main = origin/main
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 40 tests
.venv/bin/python -m pytest -q        # 89 tests, ~7 min (needs docker; phone-browser tests skip without Chromium)
tools/vps-pull.sh                    # live data (needs sudo on the box)
ssh flyboybyte 'cat /opt/open-pasture/DEPLOYED_COMMIT; systemctl is-active open-pasture-{engine,sim,agent,sandbox}'
```
Commits after `33fd433` are docs only. Last checked 2026-11-30: 40 firmware and 89 Python tests passed, `vps-pull`
showed 30 collars on fence v4, 0 escapes, 0 safety violations, 0 feedback; four services active and health ok at push.

## Build next: step 3, groundwork ([app-gaps-scope](docs/scope/app-gaps-scope.md) §0)
| Fix | Where | Done when |
|---|---|---|
| Existing sandboxes take database changes | `server/engine/db.py` `create_schema` runs only from `migrate_live` and `sandbox.new_schema` (`sandbox.py` ~83; reset makes a new schema). New table names also go in `RANCH_TABLES` (db.py) and `deploy/vps/rollback-live.sql` | a test upgrades an old sandbox; rollback rehearsal still passes |
| A deploy stops restarting the sim | `deploy/vps/open-pasture-sim.service` `Requires=open-pasture-engine.service`; `install.sh` already restarts the sim only when sim code changed. Check the agent buffers while the engine is down | sim uptime unchanged by a deploy |

Then step 4 (acres, water and gate marks), 5 (per-collar fences), 6 (**Move herd**). Table: PLAN.md §7.
No go-ahead to deploy has been given for the new work: ask when step 3 is tested.

## What happened 2026-11-30
| Commit | What |
|---|---|
| `11b7463` | Sandbox: PRs #15, #17-#20, #22-#44 and #21's audit docs in one commit, with five fixes (PLAN.md §6b) |
| `d8f51ae` | About box says the live ranch is view only |
| `33fd433` | Tap a cow for each pulse (time, spot, fence then); History plays the herd back (`app/web/playback.js`, `GET /api/history`, `tests/test_history.py`). Owner hasn't reported on it |
| this push | Docs only: [vendor screens against ours](docs/research/commercial-app-screens.md), [herd-move-scope](docs/scope/herd-move-scope.md), [app-gaps-scope](docs/scope/app-gaps-scope.md), PLAN §7 build order |

## Herd move (#87, **proposed, not agreed**)
Open the fence to the new paddock; once 9 in 10 are across, close behind each cow that has arrived, the rest as they
arrive; alert after 24 h. No firmware change. **The 9-in-10-then-per-cow mix was not run in the sim** (step 6 checks
it). Trial script and 36 saved runs: `runs/herd-move-2026-11-30/` (`exp.py <way> <seed> <outdir> <grass left 0-1>` from
the repo root, ~8 min a run on one core; `sum.py runs/herd-move-2026-11-30` lists results). Vendor research installed
no app; Merck/Vence and some Nofence pages refused reading.

## Open with the owner (full table: PLAN.md §6a)
- Herd-move defaults (#87): the threshold, the 24 h alert, replacing the staged move, "schedule" = a start time.
- Close the 30 open PRs? (merged by hand, so GitHub still shows them open; #16 was not used)
- Sandbox slots (#85, Claude's proposal): 2 at once, held 5 minutes.
- Safety rules #30-#35: "dumb"; which and why not said. Unchanged.
- Leanings: best-of-each apps (#74), believable cows (#77), admin login and autonomy (#69).
- The owner tires of question rounds: don't open one unprompted.

## Known gaps
- Every engine restart restarts the sim (step 3 above); `install.sh` still prints "sim left running".
- No long soak or crowd test of the sandbox or of `/api/history` (420 KB for all data so far, uncompressed).
- Playback: warnings are only counts, so only pulses have a time and place. The "fence then" is the ranch's fence; a
  collar may lag it by one report after a move.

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
  `tests/test_sandbox_deploy_fixes.py`) and `deploy-checks-2026-11-30/` (`rehearse.py` upgrade/rollback,
  `livecheck.py` three visitors, `realshot.py` app on a `vps-pull` copy with screenshots, `livehist.py` live history).
  They expect a scratch folder and a Postgres container `fc-pg` on port 55439 (image `openpasture-db`, password `test`).
- Phone browser tests: `pip install playwright`, `playwright install chromium` into a scratch
  `PLAYWRIGHT_BROWSERS_PATH`, symlink the binary as `chromium` on PATH.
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
