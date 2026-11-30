# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Last updated 2026-11-30. **The sandbox is live** (#84): https://ranch.flyboybyte.com/mine. What's next: PLAN.md §7.
Goal: real collars to sell; the demo and sim are the proving ground (#70). Hardware paused. **The GitHub repo
`flyboy-byte/fencecraft` is public (#83): anything pushed is published.**

## Verify first
```sh
cd ~/projects/open-pasture
git status && git log --oneline -3   # clean, main = origin/main
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 40 tests
.venv/bin/python -m pytest -q        # 89 tests, ~7 min (needs docker; phone-browser tests skip without Chromium)
tools/vps-pull.sh                    # live data (needs sudo on the box)
ssh flyboybyte 'cat /opt/open-pasture/DEPLOYED_COMMIT; systemctl is-active open-pasture-{engine,sim,agent,sandbox}'
```

## What happened 2026-11-30
- **History playback and shock locations** (#86, `app/web/playback.js`, `GET /api/history`), deployed after the sandbox.
- Live now: `33fd433`. The full 89 passed just before a last map-tap fix; the 12 history, PWA and sandbox browser tests
  passed after it.
- Merged PRs #15, #17-#20, #22-#44 and #21's three audit docs into one commit (`11b7463`), with five fixes
  (PLAN.md §6b); then `d8f51ae` (About box says the live ranch is view only). Both deployed.
- Passed before the deploy: 40 firmware, 84 Python, the four review probes, and a rehearsal on installed releases:
  `6564171` -> new -> sandbox on -> rollback -> `6564171` -> new, no records lost.
- Live: 30 collars and fence v4 kept; `OP_SANDBOX=1` added; nginx merged by hand. Checked with 3 test visitors
  (isolated, live ranch refuses edits, admin edits, third queues) and a phone-width browser. Test ranches deleted.

## Left on the box
- `/var/backups/open-pasture/` (root only): pre-deploy database dump (**visitor IPs: never copy off; delete by
  2026-12-30**) and the old nginx site. Old release in `~/open-pasture-6564171`. Rollback: deploy/vps/README.md.
- Logged in `~/security/hardening-log.md`.

## Not done
- No long soak or crowd test. Nobody has tried it on their own phone yet (as far as recorded).
- Found at deploy: every engine restart restarts the sim (PLAN.md §6b).
- Probes in `runs/pr-review-2026-11-30/` are git-ignored; their cases are now tests in
  `tests/test_sandbox_deploy_fixes.py`.

## Open with the owner (full table: PLAN.md §6a)
- Close the 30 open PRs? (merged by hand, so GitHub still shows them open; #16 was not used)
- Sandbox slots (#85, Claude's proposal): 2 at once, held 5 minutes.
- Safety rules #30-#35: "dumb"; which and why not said. Unchanged.
- Leanings: best-of-each apps (#74), believable cows (#77), admin login and autonomy (#69).
- The owner tires of question rounds: don't open one unprompted.

## Live demo facts
- `ssh flyboybyte`, engine on 127.0.0.1:5763, nginx + Let's Encrypt. Link not sent to anyone.
- Admin password: `sudo grep OP_PASSWORD /etc/open-pasture/env` on the box. Visitor IP log 30 days (placeholder).
- Radio loss is high (30-60 %) just after a sim start, a few percent later.
- Dates in docs are the owner's local date (MST); the VPS logs in UTC.
- New sandboxes: 5 per address per day (the engine's limit).

## Facts a cold session would otherwise re-derive
- Fit tool: `python -m opsim.cattle.fit --try "<settings>" ...` (~10 min per 4 tries). Real measures in
  `runs/data/cper/real_{trm,carm}.json`. Never tune on CARM. A 40-cow sim week is ~13 min at 1 s steps.
- Phone browser tests: `pip install playwright`, `playwright install chromium` into a scratch
  `PLAYWRIGHT_BROWSERS_PATH`, symlink the binary as `chromium` on PATH.
- `test_fence_delivery_pipeline` is flaky (about 1 in 25).
- zsh doesn't split `$VAR` into words. Foreground `sleep` is blocked in Claude Code. `pkill -f` with a pattern from the
  same command line kills the shell.

## Do not re-raise
Lambs; collar mass; species over the air; Heltec as the owner's pick; enclosure/collar layout; regulations; the
collaborator; where the server runs; anything past Scale 3. Sim cows are trained and don't bolt or trot. Calves never
get collars. Cattle first (#73). Sandbox identity is a browser id (#65). Only PLAN says what's next (#79). Settled
2026-11-30: repo public (#83), all settings in the sandbox (#82), name Fencecraft (#10).
