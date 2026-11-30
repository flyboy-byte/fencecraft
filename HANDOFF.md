# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Last updated 2026-11-30. **Next: put the sandbox live (#84).** Goal: real collars to sell; the demo and sim are the
proving ground (#70). Hardware paused. **The GitHub repo `flyboy-byte/fencecraft` is public (#83): anything pushed is
published.**

## The go
Owner, 2026-11-30: "prep to compact then we'll go right into deploying the sandbox ya".
- Claude's reading, told to the owner: go for combining, fixing, testing, merging to `main` and deploying, without
  another check in between. Stop if a test or the rollback rehearsal fails, or if the box needs a change beyond this
  deploy.
- The owner had just been told the next step fixes five problems first. Don't deploy the PRs unfixed.

## Verify first
```sh
cd ~/projects/open-pasture
git status && git log --oneline -3   # clean, main = origin/main
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 40 tests
.venv/bin/python -m pytest -q        # main: 39 tests, ~6.5 min (needs docker)
gh pr list --limit 40                # 30 open, #15-#44; check for newer commits since 2026-11-30
tools/vps-pull.sh                    # live data before the deploy (needs sudo on the box)
```

## Steps
Read `docs/audits/claude-pr-review-2026-11-30.md` first (bugs, evidence, merge order).

1. Branch `sandbox` from `main`. Merge `origin/codex/demo-research-archive` (holds #17-#26), then these `origin/codex/`
   branches: `research-sql-budget sandbox-operator-status hosted-demo-workload-check research-archive-coverage
   ranch-snapshot-status csv-export-capacity sandbox-cgroup-headroom research-scenario-provenance twa-asset-links
   partition-cache-budget staged-move-confirmed-hold fast-forward-completion installed-engine-presets
   repairable-collar-assessment`. They merged with each other cleanly; expect doc conflicts with `main` (`PLAN.md`,
   `decisions.md`, `IDEAS.md`, `docs/README.md`, `SPEC.md`): keep `main`'s rows, add theirs.
   From #21 copy only its three `docs/audits/` files (not its `HANDOFF.md`). Skip #16.
2. Fix the five:
   | # | Where | Fix (PROPOSED, Claude) | Probe |
   |---|---|---|---|
   | 1 | `server/engine/db.py` `migrate_live` | start cleanly or stop clearly when old `public` ranch tables sit beside `ranch_live`; write a reverse script | `rollback.py` |
   | 2 | `server/engine/sandbox_runner.py` `Supervisor.tick` | a running ranch keeps its slot until idle or a minimum time; others see that they're waiting; maybe more slots | `three.py` |
   | 3 | `sandbox_settings.py` ranges; the runner's `except` branch | no 0 for `cows.forage_pull`, `cows.memory_half_life_d`, `gps.tau_s`, `gps.bad_every_h`; retry with backoff | `fuzz.py` |
   | 4 | `server/engine/sandbox.py` | each visit extends `expires_at` and the cookie | new test |
   | 5 | `deploy/vps/install.sh`, README | nginx update and sandbox service as written steps | rehearse |

   Probes are in `runs/pr-review-2026-11-30/` (git-ignored); run them with the branch's venv. Arguments:
   `rollback.py <pg-admin-url> <repo>`, `three.py <pg-admin-url> <repo>`, `fuzz.py <repo>`, `mem.py <repo> std|big`.
   Postgres: docker image `openpasture-db`, started as in `tests/conftest.py`.
3. Test: firmware, full pytest, probes, and rehearse rollback. Browser phone tests skip without `playwright` and a
   `chromium` on PATH: `pip install playwright`, `playwright install chromium` into a scratch
   `PLAYWRIGHT_BROWSERS_PATH`, symlink it as `chromium`. `test_fence_delivery_pipeline` is flaky on `main` too (1 in 25).
4. Merge as **one squash commit** authored with the GitHub noreply address (the PR commits use a personal one). Push.
5. Deploy (below). 6. Update `PLAN.md`, `features.md`, `engine.md`, `README.md`, this file.
Closing the PRs (and #16, #21): ask the owner.

## Deploy
Read `~/projects/extraction/docs/flyboybyte-vps-architecture.md` before touching the box, and Codex's checklist
(`docs/audits/hosted-rollout-readiness-2026-11-30.md`, from #21).

Checked 2026-11-30: commit `6564171`; engine, sim, agent active; no sandbox service yet; 4 cores, 5.7 GB memory
available, 45 GB disk free, 2 GB swap; health 200. Passwordless sudo worked then; if it asks for a password, ask the
owner to run `vps-sudo`.

1. `tools/vps-pull.sh`. Dump the database **on the box** (port from `pg_lsclusters`, database `openpasture`), readable
   only by its owner. It holds visitor IPs: never copy it off. Keep the old release (`git archive 6564171`).
2. `deploy/vps/push.sh`, then `ssh flyboybyte 'bash ~/open-pasture/deploy/vps/install.sh ranch.flyboybyte.com'`.
   Engine start moves the live tables to `ranch_live`. The sim restarts too (collars show "Check collar" for 1-3 min).
3. Compare live data: 30 collars, fence version, new reports arriving.
4. Add `OP_SANDBOX=1` to `/etc/open-pasture/env` (append; never print the file). Leave `OP_DEMO_RESEARCH` unset.
   Restart the engine; `systemctl enable --now open-pasture-sandbox`. This makes the live ranch view only (#76).
5. nginx: `/etc/nginx/sites-available/ranch.flyboybyte.com` is certbot-edited and `install.sh` won't replace it. Copy
   the new limits from `deploy/vps/nginx-site.conf` by hand, keep the certbot lines, save a copy first, `nginx -t`.
6. Check on the public address: two browsers each make a ranch, can't see each other's, live ranch refuses edits,
   admin can still edit, a third visitor behaves, memory and restarts of the worker, `tools/vps-pull.sh` again.
7. Log box changes in the VPS's `~/security/hardening-log.md`. Never touch sshd, authorized_keys, ufw or sudoers.

Rollback after step 2 needs the reverse script or the dump: the old engine alone shows an empty ranch.

## After the sandbox is live (PLAN.md §7)
Research commercial apps' screens (#74) · design walking the herd (#75; the PRs only step between saved fences) · finish
the sandbox · cows' warnings stop doubling (B2, #77) · finish the rename to Fencecraft (README and decisions use it;
code, paths, demo and most docs don't).

## Open with the owner (full table: PLAN.md §6a)
- Safety rules #30-#35: "dumb"; which and why not said. Unchanged.
- From the PRs: whether staged moves stand in for walking the herd; keep research collection and Android prep.
- Leanings: best-of-each apps (#74), believable cows (#77), admin login and autonomy (#69).
- The owner tires of question rounds: don't open one unprompted.

## Live demo facts
- https://ranch.flyboybyte.com, `ssh flyboybyte`, engine on 127.0.0.1:5763, nginx + Let's Encrypt. Link not sent to anyone.
- Admin password: `sudo grep OP_PASSWORD /etc/open-pasture/env` on the box. Visitor IP log 30 days (placeholder).
- The sim restarts only when `sim/opsim`, `sim/ranches` or firmware changed (comments count; `FORCE_SIM=1` forces).
  Radio loss is 30-50 % in the first hour after a start, ~4 % after.
- Dates in docs are the owner's local date (MST); the VPS logs in UTC.

## Facts a cold session would otherwise re-derive
- Fit tool: `python -m opsim.cattle.fit --try "<settings>" ...` (~10 min per 4 tries). Real measures in
  `runs/data/cper/real_{trm,carm}.json`. Never tune on CARM. A 40-cow sim week is ~13 min at 1 s steps.
- zsh doesn't split `$VAR` into words. Foreground `sleep` is blocked in Claude Code. `pkill -f` with a pattern from the
  same command line kills the shell.

## Do not re-raise
Lambs; collar mass; species over the air; Heltec as the owner's pick; enclosure/collar layout; regulations; the
collaborator; where the server runs; anything past Scale 3. Sim cows are trained and don't bolt or trot. Calves never
get collars. Cattle first (#73). Sandbox identity is a browser id (#65). Only PLAN says what's next (#79). Settled
2026-11-30: repo public (#83), all settings in the sandbox (#82), name Fencecraft (#10).
