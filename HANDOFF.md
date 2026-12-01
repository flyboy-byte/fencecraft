# HANDOFF — Fencecraft (folder still `open-pasture`)

Written 2026-11-30 (MST), after Codex's standalone-cattle-simulator assessment.

## 1. Current owner direction

Owner: "i need to make good cows. and a open sim thats just encloses the cows in. that makes it its own thing".
He confirmed a standalone open cattle simulator: physically enclosed pasture, believable cattle, their world,
clock, viewer and evidence. Fencecraft becomes an optional collar integration (#96).
Assessment completed. The owner then requested a PR and explicitly required this to be written as an actual
decision. Decision #96 is the selected architecture and current priority; SPEC.md states its requirements, and
PLAN.md §7 records the delivery sequence. This PR changes documentation only.

Read PLAN.md §7, decision #96 and
[the assessment](docs/audits/standalone-cattle-sim-assessment-2026-11-30.md).
The assessment records the code evidence and completion gates; only PLAN.md orders future work.

## 2. What was established

Audited code `61dc3dc` on main. The working tree became clean during the read-only code audit before these doc edits;
land-margin work seen at initial orientation was no longer in the checked-out code. Its separate scope remains
`docs/scope/sim-land-scope.md`; do not claim that feature is shipped based on this session.

- Herd/Pasture/Weather already run without firmware or engine. Measured: 12 adults, six calves, one simulated hour,
  all finite and inside physical bounds; neither firmware nor engine modules imported.
- Normal runner, clock, viewer schema, logs, state and package are still Fencecraft-oriented.
- Exact save/resume is broken: Herd.save omits RNG, elapsed `t_s` and scheduling `_last`.
  In the local comparison, restoring after one hour reset elapsed time to zero; after another minute adult positions
  differed by up to 31.45 m. Existing save test only checks selected arrays immediately after loading.
- Two targeted existing world tests passed (`saved_herd or trained_cow`). No full suite/calibration/browser check.
- A 15/20, E 6/9 are historical 2026-11-27 scores, not new scores. C class evaluation remains undocumented.
- Basic social following exists; general physical gates/barriers and route finding do not. Physical perimeter is
  rectangular clipping/reflection; grass/water/weather are simple models.
- No open PRs found with `gh pr list` during orientation.

## 3. Files changed

Assessment added under docs/audits and indexed. Direction recorded in docs/decisions.md (#96), SPEC.md, IDEAS.md,
PLAN.md and this handoff. Application code was not changed. No new repository/name/license was selected.

## 4. Deployment context (historical, not rechecked this session)

Prior handoff reported live release `a16e034` at https://ranch.flyboybyte.com (`/mine` sandboxes), four services active,
last sim restart 2026-12-01 02:37:22 UTC; 30 collars on fence v5. Repo GPL-3.0-or-later and public.
Prior full Python run had two failures fixed with their 18 tests rerun, but no subsequent full-suite rerun.
Previous evening work: docs/audits/work-log-2026-11-30.md and docs/audits/sim-and-moves-audit-2026-11-30.md.
Remaining known clock issues: sped-up live sim restart can go backwards; old sandboxes keep real-date clocks;
Day N assumes Mountain time. These were not fixed by this assessment.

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
