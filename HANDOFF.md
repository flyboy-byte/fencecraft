# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Last updated 2026-11-30. **Live: sandbox (#84) and history playback (#86)** at https://ranch.flyboybyte.com, release
`33fd433`. Nothing half-done. What's next: PLAN.md §7. Goal: real collars to sell; the demo and sim are the proving
ground (#70). Hardware paused. **The GitHub repo `flyboy-byte/fencecraft` is public (#83): anything pushed is
published.**

## Verify first
```sh
cd ~/projects/open-pasture
git status && git log --oneline -3   # clean, main = origin/main
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 40 tests
.venv/bin/python -m pytest -q        # 89 tests, ~7 min (needs docker; phone-browser tests skip without Chromium)
tools/vps-pull.sh                    # live data (needs sudo on the box)
ssh flyboybyte 'cat /opt/open-pasture/DEPLOYED_COMMIT; systemctl is-active open-pasture-{engine,sim,agent,sandbox}'
```
Commits after `33fd433` are docs only. Checked at this pause: four services active, health ok, all 30 collars grazing
inside, 0 sandboxes, 0 feedback.

## What happened 2026-11-30
| Commit | What |
|---|---|
| `11b7463` | Sandbox: PRs #15, #17-#20, #22-#44 and #21's audit docs in one commit, with five fixes (PLAN.md §6b) |
| `d8f51ae` | About box says the live ranch is view only |
| `33fd433` | Owner's request: tap a cow for each pulse (time, spot, fence then); History plays the herd back; phone layout gives the map more room (`app/web/playback.js`, `GET /api/history`, `tests/test_history.py`) |

- Sandbox, before deploy: 40 firmware, 84 Python, four review probes, and a rehearsal on installed releases
  (`6564171` -> new -> sandbox on -> rollback -> old -> new, no records lost). Live: `OP_SANDBOX=1` added, nginx merged
  by hand, checked with 3 test visitors and a phone-width browser.
- Playback: the full 89 passed just before a last map-tap fix; the 12 history, PWA and sandbox browser tests passed
  after it. Tried on a copy of live data and on the live site at phone width. The owner hasn't reported on it yet.

## Open with the owner (full table: PLAN.md §6a)
- Close the 30 open PRs? (merged by hand, so GitHub still shows them open; #16 was not used)
- Sandbox slots (#85, Claude's proposal): 2 at once, held 5 minutes.
- Safety rules #30-#35: "dumb"; which and why not said. Unchanged.
- Leanings: best-of-each apps (#74), believable cows (#77), admin login and autonomy (#69).
- The owner tires of question rounds: don't open one unprompted.

## Known gaps
- Every engine restart restarts the sim (`Requires=` in its unit): each deploy reboots the collars for a few minutes,
  although `install.sh` prints "sim left running". Not fixed (PLAN.md §6b).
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
