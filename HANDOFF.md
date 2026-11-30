# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Last updated 2026-11-30. **Steps 3-6 are live (release `876c135`), Move herd included.** Nothing is half-done. What
comes next is PLAN §7 (step 7, the demo moving itself, is next in the table); **nobody has given permission for it.**
Live: https://ranch.flyboybyte.com with sandbox (#84), history playback (#86), acres and water/gate marks (#88), Move
herd (#87, #89). Goal: real collars to sell; the demo and sim are the proving ground (#70). Hardware paused. **The
GitHub repo `flyboy-byte/fencecraft` is public (#83): anything pushed is published.**

The owner asked (2026-11-30) for work to stay **well documented so they, or a later model, can audit and fix it**:
[work log](docs/audits/work-log-2026-11-30.md) (approvals, commits, deploys, checks, weak spots). This file grants no
permission. The permission given for steps 5-6 and the "deploy it" for step 6 are used up.

## Verify first
```sh
cd ~/projects/open-pasture
git status -sb && git fetch -q && git log --oneline -3 origin/main
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 40 tests
mkdir -p "$SCRATCH/bin" && ln -sfn /usr/bin/google-chrome-stable "$SCRATCH/bin/chromium"          # SCRATCH: any temp dir
PATH="$SCRATCH/bin:$PATH" .venv/bin/python -m pytest -q          # 154 tests; 13-20 min, needs docker
gh pr list --state open                                          # none when written; Codex may open audit PRs: read them
tools/vps-pull.sh                                                # live data
ssh flyboybyte 'cat /opt/open-pasture/DEPLOYED_COMMIT; systemctl is-active open-pasture-{engine,sim,agent,sandbox}'
```
Expected: `main` = `origin/main`, a docs commit or so after `876c135`. Last checked 2026-11-30: 154 Python and 40
firmware tests passed. Box at 23:38 UTC: `876c135`, four services active, sim running since 20:34:31 UTC, 30 of 30
collars on fence v4, no open alerts, 0 safety violations, 0 feedback, one sandbox (someone's, sleeping).

## Found and not fixed
- **A herd move can start closing early:** within one report interval of the switch it goes by whichever half of the
  herd has reported since (`moves.tally`: others are "unknown" and left out of the share). Seen on the box at 19 of 30.
  Only cows across are fenced. Fix: wait an interval, or count not-yet-heard as still to go; then rerun
  `tests/test_herd_move*.py` and a trial.
- With the old paddock not grazed, simulated moves took about a day, so the 24 h alert often fires.
- Everything else known: PLAN §6b.

## Deploying (done four times on 2026-11-30; [deploy/vps](deploy/vps/README.md))
Rehearse upgrade and rollback ([tools/README.md](tools/README.md)). Dump the database to `/var/backups/open-pasture/`
(root only) and `cp -a ~/open-pasture ~/open-pasture-<commit>` on the box **before** `deploy/vps/push.sh` (it sends the
checked-out `HEAD`, clean tree); then `install.sh ranch.flyboybyte.com`. Check services, the sim's start time, a test
sandbox made from the box (delete it), live collars and alerts, `/api/agent/ingest` 404 from outside. Log it in the
box's `~/security/hardening-log.md`; update PLAN. Rolling back from `876c135`: cancel any running move, send the herd
a fence, then the old release (no database step).

## What went in today
As built: [engine.md](docs/design/engine.md). Move herd trials:
[herd-move-scope §5a](docs/scope/herd-move-scope.md). Codex's audit (PR #45) and what became of its findings: work
log. Pull requests #15-#45 are closed, branches kept.

## Open with the owner (full table: PLAN.md §6a)
- #87-#89: live, still Claude's proposals.
- Sandbox slots (#85, Claude's proposal): 2 at once, held 5 minutes.
- Safety rules #30-#35: "dumb"; which and why not said. Unchanged.
- Leanings: best-of-each apps (#74), believable cows (#77), admin login and autonomy (#69).
- The owner tires of question rounds: don't open one unprompted.

## Full features? (owner asked 2026-11-30)
**No.** Of the 19 flows in [commercial-app-screens](docs/research/commercial-app-screens.md) §4, after step 6: 7 have,
4 partly, 8 missing. Steps 7-10 leave out heat and calving, several users, pasture planning, a vendor-style moving fence, finding a cow from where you stand and a longer heat map. No hardware exists.

## Known gaps
- No long soak or crowd test of the sandbox or of `/api/history` (420 KB for all data so far, uncompressed).
- Move herd: one move and one whole herd; no schedule; nothing checks that calves are across; the live demo's daily
  fence would end a move there (step 7); with the old paddock not grazed, simulated moves took about a day.
- Playback: warnings are only counts, so only pulses have a time and place.
- On the demo, cows at the trough cover its map icon. Marks can't be moved or renamed.

## Left on the box
- `/var/backups/open-pasture/` (root only): database dumps pre-sandbox (14:43), pre-step3 (19:57), pre-step4 (20:33),
  pre-step5 (21:17), pre-step6 (23:34), all 2026-11-30 (**visitor IPs: never copy off; delete all by 2026-12-30**) and
  the old nginx site. Old releases `~/open-pasture-6564171`, `-33fd433`, `-33917cc`, `-c3829f2`, `-4ea31ab`.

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
