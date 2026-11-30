# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Last updated 2026-11-30. **Goal: real collars to sell; the software demo and sim are the proving ground (#70).** Now:
sandbox and believable cows (#78). Hardware paused. **The GitHub repo is public (#83): anything pushed is published.**
`PLAN.md` is the whole picture; this page is how to pick it up.

## Verify first
```sh
cd ~/projects/open-pasture
git status && git log --oneline -3   # clean, main = origin/main
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 40 tests
.venv/bin/python -m pytest -q        # 39 passed, ~6.5 min (needs docker)
tools/vps-pull.sh                    # live data and report (needs sudo on the box)
```

## Where everything is lined out
| Question | File |
|---|---|
| Direction, status, parity, expectations, open items, what's next, backlog, gates | `PLAN.md` (§1-§9) |
| Every feature, built or not | `docs/design/features.md` |
| Decisions and why | `docs/decisions.md` (#1-#83) |
| Codex's open PRs: bugs, drift, merge advice | `docs/audits/claude-pr-review-2026-11-30.md` |
| Sandbox design, phases, tasks, open questions | `docs/scope/sandbox-scope.md` |
| Hardware picture, later | `ROADMAP.md`; paused docs listed in `docs/README.md` |

## What happened since 2026-11-28
- The owner had Codex build ahead: PRs #15-#44, mostly the hosted sandbox, stacked on `main` at `8beecff`. All open.
- Claude reviewed them 2026-11-30: merge cleanly; 40 firmware tests and 70 of 71 Python tests pass (the one failure is
  flaky on `main` too); **five fixes before deploy** (PLAN §6b). Nothing merged. VPS still runs commit 6564171.
- Owner confirmed: repo public (#83), all 150 settings (#82), name Fencecraft (#10).

## Next (order: PLAN.md §7)
0. **Waits for the owner's go:** combine #17-#20 and #22-#44, fix the five, merge once, dump the database, deploy.
   Don't take #21's `HANDOFF.md`; close #16 and #21 only when the owner agrees.
1. Research the commercial apps' screens from public pages (#74; sandbox-scope §3b). Not started.
2. Design walking the herd (#75); the PRs only step between saved fences.
3. Finish what is left of the sandbox (scope §10).
4. Cows: warnings stop doubling over a week (B2), then what a rancher would notice on screen (#77). Can run beside 1-3.
Then finish the rename (README and decisions say Fencecraft; code, paths, demo and most docs don't).

## Open with the owner (full table: PLAN.md §6a)
- **Safety rules #30-#35:** "dumb"; which and why not said. Unchanged.
- From the PRs: whether staged moves stand in for walking the herd; keep research collection and Android prep.
- Leanings to confirm when they matter: best-of-each apps (#74), believable cows (#77), admin login and autonomy (#69).
- The owner is tiring of question rounds ("Idk just log the state"): don't open another round unprompted.

## Live demo
- https://ranch.flyboybyte.com. Engine, sim (30 collars, daily strip grazing) and agent on the VPS (`ssh flyboybyte`),
  nginx + Let's Encrypt. Checked 2026-11-28: services active, no collar outside or in safe mode, 0 feedback. Link not sent
  to anyone.
- Admin password: `sudo grep OP_PASSWORD /etc/open-pasture/env` on the box. Visitor IP log 30 days (placeholder).
  Feedback: `GET /api/feedback` (admin), also in the vps-pull report. Box-level changes go in the VPS's
  `~/security/hardening-log.md`.
- Redeploy: `deploy/vps/push.sh`, then `ssh flyboybyte 'bash ~/open-pasture/deploy/vps/install.sh ranch.flyboybyte.com'`.
  The sim restarts only when sim/opsim, sim/ranches or firmware changed (comments count; FORCE_SIM=1 forces). Collars
  then recover in ~1-3 min; radio loss is 30-50 % in the first hour after a start, ~4 % after.
- Dates in docs are the owner's local date (MST); the VPS logs in UTC.

## Open findings (more in PLAN.md §6b)
- ACTIVITY, LOG and TIME_BEACON messages are not built, so activity, heat and calving alerts need new work.
- GPS error near the line raises false escape alerts. Radio loss 5.8 % at 100 collars.
- Pulse target ~0.7 J (docs) vs firmware cattle ceiling 450 mJ (R7).
- Norway Nofence raw GPS (doi:10.18710/TUCMOJ) needs a browser download into `runs/data/nofence-no/`.

## Facts a cold session would otherwise re-derive
- The laptop rebooted 2026-11-27 evening: local ranch (`tools/local-ranch.sh status`, :8800) and Docker port
  publishing not re-checked since.
- Fit tool: `python -m opsim.cattle.fit --try "<settings>" ...` (3 seeds x 7 days, 5 s steps, ~10 min per 4 tries).
  Real measures in `runs/data/cper/real_{trm,carm}.json`. Never tune on CARM.
- A 40-cow sim week at 1 s steps is ~13 min; at 5 s ~3 min.
- zsh doesn't split `$VAR` into words. Foreground `sleep` is blocked in Claude Code. `pkill -f` with a pattern from the
  same command line kills the shell.

## Do not re-raise
Lambs; collar mass; species over the air; Heltec as the owner's pick; enclosure/collar layout; regulations; the
collaborator; where the server runs; anything past Scale 3. Sim cows are trained and don't bolt or trot. Calves never
get collars. Cattle first (#73). The name is Fencecraft, the repo is public on purpose, all settings are exposed (#10, #82,
#83). Sandbox identity is a browser id (#65). Only PLAN says what's next (#79).
