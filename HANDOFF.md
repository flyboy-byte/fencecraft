# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Last updated 2026-11-30. **Live: steps 3, 4 and 5 (release `4ea31ab`). Step 6 (Move herd) is built and tested on the
local branch `step6-move-herd`, not merged, pushed or deployed: Claude asked the owner for a yes first (below).**
Live: https://ranch.flyboybyte.com with sandbox (#84), history playback (#86), acres and water/gate marks (#88). Goal:
real collars to sell; the demo and sim are the proving ground (#70). Hardware paused. **The GitHub repo
`flyboy-byte/fencecraft` is public (#83): anything pushed is published.**

The owner asked (2026-11-30) for work to stay **well documented so they, or a later model, can audit and fix it**:
[work log](docs/audits/work-log-2026-11-30.md). This file grants no permission.

## Waiting on the owner
Claude asked for "go" to: deploy step 6 with one trial miss accepted (one cow, 4 minutes outside her new fence, in 1 of
8 runs; the step's done line says "nobody loose from a close"), including the three fixes for Codex's audit, and to
merge [PR #45](https://github.com/flyboy-byte/fencecraft/pull/45) (docs only).

Earlier permission, from the owner's resume message, for steps 5 and 6 only: merge, push and deploy if all tests pass,
an upgrade and rollback rehearsal passes, the database is dumped and the old release kept, and the live site is checked
and logged; stop on any failure or any firmware or safety-rule change.

## Verify first
```sh
cd ~/projects/open-pasture
git status -sb && git fetch -q && git log --oneline origin/main..step6-move-herd
firmware/build/op_tests                                                                   # 40 tests
mkdir -p "$SCRATCH/bin" && ln -sfn /usr/bin/google-chrome-stable "$SCRATCH/bin/chromium"  # SCRATCH: any temp dir
PATH="$SCRATCH/bin:$PATH" .venv/bin/python -m pytest -q          # 154 on the branch; 13-20 min, needs docker
ssh flyboybyte 'cat /opt/open-pasture/DEPLOYED_COMMIT; systemctl is-active open-pasture-{engine,sim,agent,sandbox}'
```
Last checked: branch tests 154 and firmware 40 passed; `tools/rehearse/rehearse_step6.py` passed from `4ea31ab`.
Box at 21:49 UTC: `4ea31ab`, four services active, 30 of 30 collars on fence v4, no open alerts, 0 safety violations.

## To finish step 6 (after a yes)
1. `git checkout main && git merge --ff-only step6-move-herd`; merge PR #45 (it touches PLAN.md and docs/README.md:
   expect to resolve those by hand), push.
2. Deploy ([deploy/vps](deploy/vps/README.md)): on the box, dump the database to `/var/backups/open-pasture/` (root
   only) and `cp -a ~/open-pasture ~/open-pasture-4ea31ab`; `deploy/vps/push.sh`; `install.sh ranch.flyboybyte.com`.
   The sim should **keep running** (check `ActiveEnterTimestamp`: 20:34:31 UTC).
3. Check: services, `/api/move` anonymous 200 but `POST` 403, a test sandbox from the box with a move (delete it),
   collars and alerts after ~7 min (`tools/vps-pull.sh`), `/api/agent/ingest` 404 outside. Log it in the box's
   `~/security/hardening-log.md`; strike PLAN §7 step 6; update the work log, features.md and this file.
4. Rolling back: cancel any running move first, send the herd a fence, then the old release.

A trial rerun was started to time-stamp the two runs where a cow got outside
(`runs/herd-move-2026-11-30/engine-trial-incidents/results.json`, field `incidents`): add what it shows to
herd-move-scope §5a.

## What step 6 is
As built: [engine.md](docs/design/engine.md) "Move herd". Choices: #87 (proposal the owner let be built) and #89
(Claude's, made while building). Trials: [herd-move-scope §5a](docs/scope/herd-move-scope.md). Old pull requests
#15-#44 were closed on the owner's word, branches kept.

## Open with the owner (full table: PLAN.md §6a)
- #87-#89: live or about to be, still Claude's proposals.
- Sandbox slots (#85, Claude's proposal): 2 at once, held 5 minutes.
- Safety rules #30-#35: "dumb"; which and why not said. Unchanged.
- Leanings: best-of-each apps (#74), believable cows (#77), admin login and autonomy (#69).
- The owner tires of question rounds: don't open one unprompted.

## Full features? (owner asked 2026-11-30)
**No.** Of the 19 flows in [commercial-app-screens](docs/research/commercial-app-screens.md) §4, after step 4: 6 had,
5 partly, 8 missing (not recounted since Move herd). Steps 7-10 leave out heat and calving, several users, pasture
planning, a vendor-style moving fence, finding a cow from where you stand and a longer heat map. No hardware exists.

## Known gaps
- No long soak or crowd test of the sandbox or of `/api/history` (420 KB for all data so far, uncompressed).
- Move herd: one move and one whole herd; no schedule; nothing checks that calves are across; the live demo's daily
  fence would end a move there (step 7); with the old paddock not grazed, simulated moves took about a day.
- Playback: warnings are only counts, so only pulses have a time and place.
- On the demo, cows at the trough cover its map icon. Marks can't be moved or renamed.

## Left on the box
- `/var/backups/open-pasture/` (root only): database dumps pre-sandbox (14:43), pre-step3 (19:57), pre-step4 (20:33),
  pre-step5 (21:17), all 2026-11-30 (**visitor IPs: never copy off; delete all by 2026-12-30**) and the old nginx site.
  Old releases `~/open-pasture-6564171`, `-33fd433`, `-33917cc`, `-c3829f2`.

## Live demo facts
- `ssh flyboybyte`, engine on 127.0.0.1:5763, nginx + Let's Encrypt. Link not sent to anyone.
- Admin password: `sudo grep OP_PASSWORD /etc/open-pasture/env` on the box (never print it). Visitor IP log 30 days
  (placeholder).
- Radio loss is high (30-60 %) just after a sim start, a few percent to ~20 % later.
- Dates in docs are the owner's local date (MST); the VPS logs in UTC.
- New sandboxes: 5 per address per day. Test from the box (its own address) to spare the owner's quota.

## Facts a cold session would otherwise re-derive
- Rehearsals: [tools/README.md](tools/README.md). Files under a temp folder fail (the sandbox worker wants 1 GiB
  free), paths must be absolute, and logging in leaves a cookie on the httpx client.
- Laptop-only check scripts in git-ignored `runs/deploy-checks-2026-11-30/` (`livecheck.py`, `realshot.py`,
  `livehist.py`).
- Vendor screenshots and store data: git-ignored `runs/vendor-research-2026-11-30/` (never commit).
- Trials: start at a daytime hour (cows lie at night), keep the second trough within reach; ~35-70 min per 3-day run.
- Don't switch branches or edit server or app files while a test run is going.
- The harness refuses `rm -rf` on a shell-variable path: use new folder names instead.
- `test_fence_delivery_pipeline` is flaky (about 1 in 25).
- Fit tool: `python -m opsim.cattle.fit --try "<settings>" ...` (~10 min per 4 tries). Real measures in
  `runs/data/cper/real_{trm,carm}.json`. Never tune on CARM. A 40-cow sim week is ~13 min at 1 s steps.
- zsh doesn't split `$VAR` into words. Foreground `sleep` is blocked in Claude Code. `pkill -f` with a pattern from the
  same command line kills the shell.
- Commit with the GitHub noreply address (the repo's git config already does).

## Do not re-raise
Lambs; collar mass; species over the air; Heltec as the owner's pick; enclosure/collar layout; regulations; the
collaborator; where the server runs; anything past Scale 3. Sim cows are trained and don't bolt or trot. Calves never
get collars. Cattle first (#73). Sandbox identity is a browser id (#65). Only PLAN says what's next (#79). Settled
2026-11-30: repo public (#83), all settings in the sandbox (#82), name Fencecraft (#10).
