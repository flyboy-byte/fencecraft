# HANDOFF — Fencecraft

Written 2026-11-30 MST. Active task: continue PR #46 on `docs/standalone-cattle-simulator-decision`.
The owner requested this after the land repair. Main’s deployed fix and no-steering rule (#97) are merged here.
Work now follows PLAN.md §7 for the independent simulator (#96). The deployment below is completed context.
Owner authorized assessment, repair, direct push/deploy using the existing native VPS workflow, **no PR**.
Owner then requested no Docker; the Docker-backed full test run was interrupted, not completed.

## Current fix

Read [land fix](docs/scope/sim-land-scope.md). The old 600 x 400 m physical perimeter blocked the owner's `dif2`
destination. Land margin, grass migration, actual bounds in the map/API, validation and hosted grid limits are built.
The owner’s ranch and move are preserved. Deployed `1bce301` at 2026-12-01 03:42 UTC via push.sh/install.sh;
four services active, 30 live collars on fence v5. VPS-only database/state backups and retained old release are
listed in the scope doc. Owner sandbox verified running with expanded `sim_land`, same `dif2` move/opened fence 2;
worker memory about 62 MB. No PR used. Owner #97: do not direct cows toward a requested paddock; natural discovery
time is expected, not a bug. No movement steering was added.

## Verification

35 existing targeted tests passed; later land/upgrade checks passed with one phone test setup race corrected.
Final Docker-free selection: 17 passed. Firmware: 40 tests, no failed checks. Compile/JS syntax checks passed.
Docker-free Chromium phone map check passed; screenshots inspected. Full suite stopped after 36 passes on owner request.
The local copy contains only the simulated sandbox schema and state, not visitor tables; under ignored
`runs/land-fix-2026-11-30/`. The saved destination is physically inside the new bounds. Cows choose their own movement (#97); a completed
move is not forced or promised. Live boundary API regression passed; temporary test ranch deleted.

## Separate work

PR #46 records the independent simulator decision and assessment on `docs/standalone-cattle-simulator-decision`.
It is separate from this repair. Do not merge that PR as part of this deploy.

## 5. Deploying next time
As before ([tools/README.md](tools/README.md), [deploy/vps/README.md](deploy/vps/README.md)): rehearse, dump the database,
`cp -a ~/open-pasture ~/open-pasture-<running>`, `deploy/vps/push.sh`, `install.sh ranch.flyboybyte.com`,
`python3 ~/open-pasture/tools/rehearse/box_check.py`, log in `~/security/hardening-log.md`. Rollback from `a16e034`:
copy `~/open-pasture-876c135/` back and run `install.sh`; no database step (the paddock table stays, ignored).

## 6. Left lying around
- Server `/var/backups/open-pasture/`: **six dumps** (pre-sandbox, steps 3-6, pre-paddocks). Visitor addresses: never
  copy off; **delete all by 2026-12-30**. Old releases in `~`: `-6564171 -33fd433 -33917cc -c3829f2 -4ea31ab -876c135`.
- Laptop `runs/` (git-ignored): `deploy-checks-2026-11-30/reh5 reh6 reh7` (rehearsal virtualenvs, large, disposable),
  trial results under `herd-move-2026-11-30/`, `vendor-research-2026-11-30/` (**never commit**). Docker container
  `fc-pg` (rehearsal database) may still be running: `docker rm -f fc-pg`.

## 7. Facts a cold session would otherwise re-derive
- Sim speed: 612x per core on the laptop, 410x on the server (30 cows). The sandbox worker runs all awake ranches in one
  process.
- The live demo's strip owner sends its move 30 min ahead; a Move herd is refused (409) while a scheduled fence waits.
- `ssh flyboybyte`; engine on 127.0.0.1:5763; live tables in schema `ranch_live`. Admin password in
  `/etc/open-pasture/env` (never print it).
- Dates in docs are the owner's local date (MST); the server logs UTC.
- zsh: `"$R/$v[dev]"` is an array index; write `"${R}/${v}[dev]"`.

## Do not re-raise
Lambs; collar mass; species over the air; Heltec as the owner's pick; enclosure/collar layout; regulations; the
collaborator; where the server runs; anything past Scale 3. Sim cows are trained and don't bolt or trot. Calves never
get collars. Cattle first (#73); no sheep for OpenCollar (owner, 2026-11-30). Settled: repo public (#83), all settings in
the sandbox (#82), name Fencecraft (#10), saved paddocks (#90), sandbox own clock (#91), live demo real time (#92),
GPL-3.0-or-later (#9).
