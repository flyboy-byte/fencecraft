# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Last updated 2026-11-30. **Steps 3 and 4 are deployed (release `c3829f2`). Step 5 is built on the local branch
`step5-per-collar-fences`, not rehearsed, merged, pushed or deployed. Step 6 (Move herd) not started.** Live:
https://ranch.flyboybyte.com with sandbox (#84), history playback (#86), acres and water/gate marks (#88). Goal: real
collars to sell; the demo and sim are the proving ground (#70). Hardware paused. **The GitHub repo
`flyboy-byte/fencecraft` is public (#83): anything pushed is published.**

The owner asked (2026-11-30) for work to **stay well documented so later, more capable models can audit and fix it**,
and for a resume message giving permission for steps 5 and 6. How far that permission goes is whatever the owner's
message says; this file grants nothing.

## Verify first
```sh
cd ~/projects/open-pasture
git status -sb && git fetch -q && git log --oneline -3 origin/main main && git log --oneline main..step5-per-collar-fences
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 40 tests
mkdir -p "$SCRATCH/bin" && ln -sfn /usr/bin/google-chrome-stable "$SCRATCH/bin/chromium"          # SCRATCH: any temp dir
PATH="$SCRATCH/bin:$PATH" .venv/bin/python -m pytest -q   # main 124, step 5 branch 133; 7-15 min, needs docker
tools/vps-pull.sh                    # live data
ssh flyboybyte 'cat /opt/open-pasture/DEPLOYED_COMMIT; systemctl is-active open-pasture-{engine,sim,agent,sandbox}'
```
Expected: `main` is one docs commit (this handoff) ahead of `origin/main` `2733daa`; branch commits `0323025`, `f02fb61`
sit on `2733daa` and need `git rebase main` (no shared files). Last checked 2026-11-30: 40 firmware tests; 124 on
`main` and 133 on the branch all passed. Box: `c3829f2`, four services active, 30 collars on fence v4, one trough,
26.5 acres, no open alerts, 0 safety violations, 0 feedback, one sandbox (someone's, upgraded without error).

## Step 5: what is on the branch (as built: `docs/design/engine.md` on that branch)
`fence.herd` + table `collar_fence`; a fence can be made for some collars (`fences.create(..., collars=[ids])`,
`fences.assign`). Delivery, counts, late-fence alert, staged moves and each pulse's fence follow the collar's own fence;
a new herd fence ends every own fence. No API or app control makes one yet. No firmware change. Tests:
`tests/test_collar_fences.py` (9; 4 fail without per-collar sending; one runs the real firmware over the sim radio).

Left to do:
1. Rehearse upgrade and rollback from `c3829f2`. Copy `runs/deploy-checks-2026-11-30/rehearse_step4.py` and change its
   asserts from table `mark` to `collar_fence`.
2. Merge to `main`; update PLAN (status table, §3, §7), features.md, test counts; deploy (below). The sim should
   **keep running** this time (no file in `sim-hash.sh`'s list changes): check its `ActiveEnterTimestamp`.

## Step 6: Move herd ([herd-move-scope](docs/scope/herd-move-scope.md) §3, §4, §6 H2-H3; #87)
Build as proposed there: open the fence (current + lane + destination, one ring, at most 64 corners), each cow across
(inside by zone width + 5 m) gets the destination once 9 in 10 are across, later ones as they arrive; alert after 24 h;
Close now and Cancel; replaces the 2-6 fence staged move. Done when: sim runs show everyone across, nobody loose from a
close, no safety violation; cancel and a silent collar tested; phone-width test of make, watch, cancel.

Things H1 leaves for it (not in the scope doc):
- No `unassign` yet. Cancel needs one (delete the `collar_fence` rows and their old `delivery` answers; the desired
  list then sends the newest herd fence straight away).
- Finishing: probably set the destination's `herd` true and clear the rows, with no new download. It must be newer
  (`seq`) than the opened fence. Check this before relying on it.
- `moves.advance` is called by the sandbox runner only; `/api/move` is sandbox-only. The live demo moving itself is
  step 7, not step 6.
- The map draws only the herd fence; playback shows the herd fence even when following a cow with her own.
- **The 9-in-10-then-per-cow mix has never run in the sim.** Earlier trial: `runs/herd-move-2026-11-30/exp.py`
  (~8 min a run); step 6 should leave a repeatable version under `tests/` or `tools/`.

## Deploying (done twice today; [deploy/vps](deploy/vps/README.md))
Dump the database to `/var/backups/open-pasture/` (root only) and `cp -a ~/open-pasture ~/open-pasture-<commit>` on the
box **before** `deploy/vps/push.sh`; `push.sh` sends the checked-out `HEAD` and needs a clean tree; then `install.sh`.
Check: services, a test sandbox made from the box (delete it), live collars and alerts after ~7 min, `/api/agent/ingest`
404 from outside. Log it in the box's `~/security/hardening-log.md`. Strike the PLAN row.

## Open with the owner (full table: PLAN.md §6a)
- Herd-move defaults (#87): permission to build was given through the resume message; the individual defaults have not
  been confirmed one by one.
- #88 (paddock and mark choices): live, still Claude's proposal.
- Close the 30 open PRs? (merged by hand, so GitHub still shows them open; #16 was not used)
- Sandbox slots (#85, Claude's proposal): 2 at once, held 5 minutes.
- Safety rules #30-#35: "dumb"; which and why not said. Unchanged.
- Leanings: best-of-each apps (#74), believable cows (#77), admin login and autonomy (#69).
- The owner tires of question rounds: don't open one unprompted.

## Full features? (owner asked 2026-11-30)
**No.** Of the 19 flows in [commercial-app-screens](docs/research/commercial-app-screens.md) §4: 6 have, 5 partly, 8
missing. Steps 5-10 leave out heat and calving, several users, pasture planning, a vendor-style moving fence, finding a
cow from where you stand and a longer heat map. No hardware exists.

## Known gaps
- No long soak or crowd test of the sandbox or of `/api/history` (420 KB for all data so far, uncompressed).
- Playback: warnings are only counts, so only pulses have a time and place.
- On the demo, cows at the trough cover its map icon.
- Marks can't be moved or renamed and aren't in the GeoJSON export.

## Left on the box
- `/var/backups/open-pasture/` (root only): database dumps `openpasture-pre-sandbox-…-1443`,
  `openpasture-pre-step3-20261130-1957`, `openpasture-pre-step4-20261130-2033` (**visitor IPs: never copy off; delete
  all by 2026-12-30**) and the old nginx site. Old releases `~/open-pasture-6564171`, `-33fd433`, `-33917cc`.

## Live demo facts
- `ssh flyboybyte`, engine on 127.0.0.1:5763, nginx + Let's Encrypt. Link not sent to anyone.
- Admin password: `sudo grep OP_PASSWORD /etc/open-pasture/env` on the box. Visitor IP log 30 days (placeholder).
- Radio loss is high (30-60 %) just after a sim start, a few percent later.
- Dates in docs are the owner's local date (MST); the VPS logs in UTC.
- New sandboxes: 5 per address per day. Test from the box (its own address) to spare the owner's quota.

## Facts a cold session would otherwise re-derive
- Check scripts in git-ignored `runs/` (laptop only): `pr-review-2026-11-30/` and `deploy-checks-2026-11-30/`
  (`rehearse.py` from the pre-sandbox release, `rehearse_step3.py`/`rehearse_step4.py` from later ones; `livecheck.py`,
  `realshot.py`, `livehist.py`). A rehearsal takes a scratch folder holding `old/`, `new/` (`git archive`) and
  `old-venv/`, `new-venv/` (`pip install` of each), plus a Postgres container `fc-pg` on port 55439 (image
  `openpasture-db`, password `test`; remove it after).
- Vendor screenshots and store data: git-ignored `runs/vendor-research-2026-11-30/` (never commit).
- Don't switch branches while a test run is going: use `git worktree add` for the other branch (`vps-pull.sh` wants the
  main folder's `.venv`).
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
