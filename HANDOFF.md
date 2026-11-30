# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Written 2026-11-30, checked against the repo, GitHub and the server at 23:54 UTC.

**Steps 3-6 are built, deployed and written down. Nothing is half-done.** Live release `876c135`
(https://ranch.flyboybyte.com, own-ranch sandbox at `/mine`). **No permission to deploy, push or start step 7 is
standing**: what the owner gave on 2026-11-30 was for steps 3-6 and is used up. This file grants nothing.

**The GitHub repo `flyboy-byte/fencecraft` is public (#83): anything pushed is published.** The commit that carries this
file was made locally and **not pushed**.

## 1. First five minutes
Read: this file, [PLAN.md](PLAN.md) §6-7, [AGENTS.md](AGENTS.md); then only your area (AGENTS.md has the table).

```sh
cd ~/projects/open-pasture
git status -sb && git fetch -q && git log --oneline -3 origin/main main
gh pr list --state open                  # Codex files audit PRs: read any before building (§3)
ssh flyboybyte 'cat /opt/open-pasture/DEPLOYED_COMMIT; systemctl is-active open-pasture-{engine,sim,agent,sandbox}'
```
| Expect | Value at writing |
|---|---|
| `origin/main` | `031c3ae` (docs after the release); local `main` one commit ahead (this handoff and `box_check.py`) |
| Open pull requests | none (#1-#45 merged or closed; branches kept) |
| Server | `876c135`, four services active, 0 restarts |
| Live ranch | 30 of 30 collars on fence v4, no open alerts, 0 feedback, one sandbox (someone's, sleeping) |
| Simulator on the server | running since 2026-11-30 20:34:31 UTC (kept through the step 5 and 6 deploys) |

Tests, only if you will change code:
```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 40
mkdir -p "$SCRATCH/bin" && ln -sfn /usr/bin/google-chrome-stable "$SCRATCH/bin/chromium"             # any temp dir
PATH="$SCRATCH/bin:$PATH" .venv/bin/python -m pytest -q                       # 154; 13-20 min; needs docker
```
Both passed on the code now deployed (nothing under `server`, `app`, `sim`, `firmware`, `base`, `deploy` or `tests`
changed after the tested commit `3ca4c0a`). `test_fence_delivery_pipeline` is flaky, about 1 in 25.

## 2. Working with the owner
- Often on a phone: **short, direct answers**. Tires of question rounds: don't open one unprompted.
- CHOSEN / LEANING = theirs; PROPOSED = Claude. Every decision has a why. Never invent theirs.
- Only PLAN says what's next (#79). Ask before deploying unless they have just said to.
- **Keep the project documented so they, or a later model, can audit and fix it** (2026-11-30: "keep documenting so[ ]I
  can audit"). The day's record: [work log](docs/audits/work-log-2026-11-30.md). Keep that habit: approvals in their
  words, commits, checks, what was not tested.
- When permission comes with conditions, meet each one and say which was not met. On 2026-11-30 one step 6 criterion
  was missed; Claude asked, and they said "finish and deploy it".
- They asked why step 6 wasn't live yet. Say early what is waiting and how long it will take.

## 3. What happened on 2026-11-30
| What | Release | Notes |
|---|---|---|
| Step 3: old sandboxes take database changes; deploys leave the sim running | `33917cc` | |
| Step 4: acres and fence length; water and gate marks (#88) | `c3829f2` | |
| Step 5: different cows on different fences (engine) | `4ea31ab` | |
| Step 6: **Move herd** (#87, #89) | `876c135` | one trial miss accepted by the owner |
| Codex audit, [PR #45](https://github.com/flyboy-byte/fencecraft/pull/45): three findings, all fixed in step 6 | `876c135` | [the audit](docs/audits/current-state-audit-2026-11-30.md), [what was done](docs/audits/work-log-2026-11-30.md) |
| Old pull requests #15-#44 closed on the owner's word | n/a | [per-PR record](docs/audits/claude-pr-review-2026-11-30.md#closed-2026-11-30) |

PR #45 appeared minutes after the others were closed and Claude did not see it until the owner asked. Hence the
`gh pr list` line above.

## 4. Found and not fixed (also PLAN §6b)
| Problem | Where | Fix idea |
|---|---|---|
| A move can start closing within one report interval of the switch, going by whichever half of the herd has reported since. Seen on the server at 19 of 30 across. Only cows across are fenced, so none are left outside. Offered to the owner as a small fix; no answer yet | `moves.tally` ("unknown" if `last_fix < begin`), `moves.advance` (`heard * 2 < total`) | wait one interval after `begin`, or count not-yet-heard as still to go. Then `tests/test_herd_move*.py` and a trial |
| The app's "N fenced in the new paddock" counts cows *given* the new fence, whether or not their collar runs it yet | `moves.tally` ("closed" = assigned), `app/web/move.js` | count running separately, or reword |
| With the old paddock not grazed, simulated moves took about a day, so the 24 h alert often fires | [trials](docs/scope/herd-move-scope.md) §5a | owner's call whether 24 h is right |

## 5. Move herd in one screen
Open the fence (old paddock + lane + new) → when 9 in 10 of the cows heard are across, give each one across the new
fence, later ones as they arrive → when all run it, it becomes the herd fence. Code: `server/engine/moves.py`,
`fences.assign` / `fences.promote`, `app/web/move.js`; state in `meta` (`herd_move`, `herd_move_log`). Rules and
limits: [engine.md](docs/design/engine.md) "Move herd". Tests: `test_herd_move.py` (hand-played collars),
`test_herd_move_sim.py` (real firmware, cows placed), `test_herd_move_phone.py`; behaviour:
`tools/herd_move_trial.py`.

**Firmware fact behind one audit finding:** a collar sent the fence it is already running answers "already have it"
and **keeps** any later fence it stored. To replace what a collar holds, send a new version (`collar.cpp`,
FENCE_COMMIT).

## 6. If the owner says step 7 (the demo ranch moves itself, herd-move H4)
Read from the code, not tried:
- The live sim's owner is `FakeOwner` (`sim/opsim/scenario.py`): daily it moves the front fence (a rectangle from the
  west edge to `front`, back to 200 m at the end), plus random edits, all by `submit(rings, zone_w, active_from)`.
- To walk the herd it must ask for a move instead: a new call beside `submit` in `BridgeBackend`
  (`sim/opsim/bridge.py`, to `POST /api/move`). The stand-in `SimBackend` has no engine: keep plain fences there.
- `BridgeBackend.flush` drops a request answered 409, which is what a move gets while another runs or a fence is
  still scheduled: handle that.
- Any other fence ends a move, so the random edits must wait while one runs. The sandbox already holds back all the
  sim's fences during a move (`sandbox_runner.RanchCommands`) and raises on a path it doesn't know: teach it the move
  call or the demo preset breaks in sandboxes.
- Changing `sim/opsim` changes the hash from `deploy/vps/sim-hash.sh`, so that deploy **restarts the live sim**
  (collars show "Check collar" for 1-3 min).
- The live engine already advances moves in its own jobs; the sim logs in with the owner password, which `POST
  /api/move` accepts.
- Done when (PLAN): a week on the live ranch, checked with `tools/vps-pull.sh`. Fix the early close (§4) first.

## 7. Deploying
Rehearse upgrade and rollback from the live release ([tools/README.md](tools/README.md); step 6's script:
`tools/rehearse/rehearse_step6.py`). Then:
1. On the box, **before** the next step replaces `~/open-pasture`:
   `sudo sh -c "umask 077; sudo -u postgres pg_dump -p 5432 -Fc openpasture > /var/backups/open-pasture/openpasture-pre-<what>-<date-time>.dump"`
   and `cp -a ~/open-pasture ~/open-pasture-<running commit>`.
2. Laptop: `deploy/vps/push.sh` (sends the checked-out `HEAD`; clean tree). Box:
   `bash ~/open-pasture/deploy/vps/install.sh ranch.flyboybyte.com`.
3. Check: services; the sim's `ActiveEnterTimestamp`; on the box
   `python3 ~/open-pasture/tools/rehearse/box_check.py` (there after the push; visitor access and a move in a test
   sandbox it deletes); collars and alerts after ~7 min (`tools/vps-pull.sh`); `/api/agent/ingest` 404 from outside.
4. Log it in the box's `~/security/hardening-log.md`; strike the PLAN row; add to the work log.

Rolling back from `876c135`: cancel any running move, send the herd a fence, then copy `~/open-pasture-4ea31ab/` back
to `~/open-pasture/` and run `install.sh` (no database step). Older targets: [deploy/vps](deploy/vps/README.md).

## 8. Left lying around
- Server, `/var/backups/open-pasture/` (root only): **five database dumps** (pre-sandbox, pre-step3, 4, 5 and 6, all
  2026-11-30). **They hold visitor addresses: never copy them off; delete all by 2026-12-30.** Also the old nginx site.
- Server home: old releases `~/open-pasture-6564171`, `-33fd433`, `-33917cc`, `-c3829f2`, `-4ea31ab`.
- Laptop, git-ignored `runs/`: trial results `herd-move-2026-11-30/engine-trial/results.json` and
  `engine-trial-incidents/results.json`; the first design experiment `herd-move-2026-11-30/exp.py`; check scripts in
  `deploy-checks-2026-11-30/` (about 600 MB, mostly the rehearsal virtualenvs `reh5` and `reh6`, safe to delete);
  `pt-*` test folders (also disposable); `vendor-research-2026-11-30/` (vendor screenshots, **never commit**).

## 9. Open with the owner (full table: PLAN.md §6a)
- #87-#89 are live and still Claude's proposals. Sandbox slots (#85, same): 2 at once, held 5 minutes.
- Safety rules #30-#35: "dumb"; which and why not said. Unchanged.
- Leanings: best-of-each apps (#74), believable cows (#77), admin login and autonomy (#69).
- Told on 2026-11-30: one Codex commit shows their personal email on a public branch. Whether to change that is theirs.

**Full features?** (they asked) No. Of 19 commercial flows
([commercial-app-screens](docs/research/commercial-app-screens.md) §4): 7 have, 4 partly, 8 missing. Steps 7-10 leave
out heat and calving, several users, pasture planning, a vendor-style moving fence, finding a cow from where you stand
and a longer heat map. No hardware exists. The demo link has been sent to nobody.

## 10. Facts a cold session would otherwise re-derive
- `ssh flyboybyte`; engine on 127.0.0.1:5763 behind nginx. Admin password in `/etc/open-pasture/env` (never print it).
- Dates in docs are the owner's local date (MST); the server logs in UTC.
- New sandboxes: 5 per address per day. Test from the box (its own address) to spare the owner's quota.
- Radio loss on the demo is high (30-60 %) just after a sim start, then a few percent to ~20 %.
- Rehearsals fail under a temp folder (the sandbox worker wants 1 GiB free) and with relative paths. An httpx client
  that has logged in keeps the owner's cookie: use a fresh one to test refusals.
- Herd trials: start by day (cows lie at night), keep the second trough within reach; 35-70 min per 3-day run; the two
  runs repeated gave the same results.
- Don't switch branches or edit server or app files while a test run is going.
- The harness refuses `rm -rf` on a shell-variable path: use new folder names. zsh doesn't split `$VAR`. Foreground
  `sleep` is blocked. `pkill -f` with a pattern from the same command line kills the shell.
- Cow fit: `python -m opsim.cattle.fit --try "<settings>" ...` (~10 min per 4 tries); real measures in
  `runs/data/cper/real_{trm,carm}.json`; never tune on CARM.
- Commit with the GitHub noreply address (the repo's git config does).

## Do not re-raise
Lambs; collar mass; species over the air; Heltec as the owner's pick; enclosure/collar layout; regulations; the
collaborator; where the server runs; anything past Scale 3. Sim cows are trained and don't bolt or trot. Calves never
get collars. Cattle first (#73). Sandbox identity is a browser id (#65). Settled 2026-11-30: repo public (#83), all
settings in the sandbox (#82), name Fencecraft (#10).
