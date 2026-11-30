# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Last updated 2026-11-30. **Step 4 (acres, water and gate marks) is deployed** (release `c3829f2`, pushed). **Step 5
(per-collar fences) is committed on the local branch `step5-per-collar-fences`, not merged, pushed or deployed.** Live:
https://ranch.flyboybyte.com with sandbox (#84) and history playback (#86). Goal: real collars to sell; the demo and sim
are the proving ground (#70). Hardware paused. **The GitHub repo `flyboy-byte/fencecraft` is public (#83): anything
pushed is published.**

## Verify first
```sh
cd ~/projects/open-pasture
git status && git fetch -q && git status -sb && git log --oneline -6   # see what is pushed
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 40 tests
.venv/bin/python -m pytest -q        # 124 tests, ~7 min (needs docker; 6 phone-browser tests skip without Chromium)
tools/vps-pull.sh                    # live data (needs sudo on the box)
ssh flyboybyte 'cat /opt/open-pasture/DEPLOYED_COMMIT; systemctl is-active open-pasture-{engine,sim,agent,sandbox}'
```
Checked 2026-11-30: 40 firmware tests; on `main`, all 124 Python tests with Chrome linked as `chromium` on PATH (133 on
the step 5 branch). Box after the step 4 deploy: `c3829f2`, four services active, no restarts, 30 collars on fence v4,
one trough marked, 26.5 acres, no open alerts, 0 safety violations, 0 feedback, one visitor sandbox (upgraded, no
error).

## Step 4: what changed (`570059f`)
| Change | Where | Shown by |
|---|---|---|
| Acres and fence length from the collar's metre frame, in `validate` and every fence | `fences.measure` | `test_marks.py` (against PostGIS on the ellipsoid) |
| Marks table, API, owner-only on the live ranch, own per sandbox, 200 at most | `server/engine/marks.py`, `schema.sql` | `test_marks.py` |
| "No water inside this fence" once water is marked | `fences.check` | `test_marks.py`, `test_marks_phone.py` |
| App: size while drawing and dragging, size on the fence card and move preview, marks card and map icons | `app/web/{fence,map,marks,app,ui}.js` | `test_marks_phone.py` (390 px) |
| Sim marks its troughs once per ranch; waits 5 s after a server error | `sim/opsim/{run,bridge,backend}.py`, `sandbox_runner.py` | `test_marks.py`, `test_sandbox_runner.py`, `test_e2e.py` |

Choices made while building are #88 (PROPOSED). Rehearsal passed (`rehearse_step4.py`): live release -> new (old
sandbox and live ranch gain the table at engine start, one trough each, not doubled by a second sim start) -> back ->
`rollback-live.sql` -> new.

## Next
1. Finish step 5 on its branch: rehearse upgrade and rollback from `c3829f2`, then the owner's go to merge, push and
   deploy. Read "Before rolling back to a release from before per-collar fences" in deploy/vps/README.md (on the branch).
2. Step 6 (**Move herd**, herd-move H2-H3). Table: PLAN.md §7. A new table needs `schema.sql`, `RANCH_TABLES` and
   `rollback-live.sql` (`test_upgrade.py` checks the lists match).

The owner asked 2026-11-30 whether the app has full features: **no.** Of the 19 flows in
[commercial-app-screens](docs/research/commercial-app-screens.md) §4, with step 4: 6 have, 5 partly, 8 missing. Steps
5-10 leave out heat and calving, several users, pasture planning, a vendor-style moving fence, finding a cow from where
you stand and a longer heat map. No hardware exists. The owner asked for work to stay well documented so a later, more
capable model can audit and fix it.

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
- No long soak or crowd test of the sandbox or of `/api/history` (420 KB for all data so far, uncompressed).
- Playback: warnings are only counts, so only pulses have a time and place. The "fence then" is the ranch's fence; a
  collar may lag it by one report after a move.
- The sim's retry on a 500 from the engine doesn't wait (PLAN §6b).

## Left on the box
- `/var/backups/open-pasture/` (root only): database dumps `openpasture-pre-sandbox-…-1443`,
  `openpasture-pre-step3-20261130-1957` and `openpasture-pre-step4-20261130-2033` (**visitor IPs: never copy off; delete
  all by 2026-12-30**) and the old nginx site. Old releases in `~/open-pasture-6564171`, `-33fd433` and `-33917cc`.
  Rollback: deploy/vps/README.md.
- Deploys logged in `~/security/hardening-log.md`. Deploy steps: deploy/vps/README.md (`push.sh`, then `install.sh`).

## Live demo facts
- `ssh flyboybyte`, engine on 127.0.0.1:5763, nginx + Let's Encrypt. Link not sent to anyone.
- Admin password: `sudo grep OP_PASSWORD /etc/open-pasture/env` on the box. Visitor IP log 30 days (placeholder).
- Radio loss is high (30-60 %) just after a sim start, a few percent later.
- Dates in docs are the owner's local date (MST); the VPS logs in UTC.
- New sandboxes: 5 per address per day. Test from the box (its own address) to spare the owner's quota.

## Facts a cold session would otherwise re-derive
- Vendor screenshots and store data: git-ignored `runs/vendor-research-2026-11-30/` (never commit).
- Never delete with a shell variable path (`rm -rf $X/...`): the harness refuses it; use new folder names.
- Check scripts in git-ignored `runs/` (laptop only): `pr-review-2026-11-30/` (probes; their cases are now
  `tests/test_sandbox_deploy_fixes.py`) and `deploy-checks-2026-11-30/` (`rehearse.py` upgrade/rollback from the
  pre-sandbox release, `rehearse_step3.py` and `rehearse_step4.py` from the live one, `livecheck.py` three visitors, `realshot.py` app on a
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
