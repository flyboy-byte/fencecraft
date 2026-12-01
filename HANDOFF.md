# HANDOFF — Fencecraft (folder still `open-pasture`) (replaced at each pause point, not appended)

Written 2026-11-30 evening MST (2026-12-01 ~02:45 UTC), checked against the repo, GitHub and the server.

**Deployed and pushed. Nothing is half-done.** Live release `a16e034` (https://ranch.flyboybyte.com, sandbox at
`/mine`). The owner's "Deploy all when done" was for this batch and is used up: **no standing permission to deploy or to
start step 7.** The repo is public and now **GPL-3.0-or-later** (#9): anything pushed is published.

## 1. First five minutes
Read: this file, [PLAN.md](PLAN.md) §6-7, [AGENTS.md](AGENTS.md); for sim work [docs/sim/gap.md](docs/sim/gap.md).
```sh
cd ~/projects/open-pasture
git status -sb && git fetch -q && git log --oneline -3 origin/main main
gh pr list --state open                  # another model may have filed an audit: read it first
ssh flyboybyte 'cat /opt/open-pasture/DEPLOYED_COMMIT; systemctl is-active open-pasture-{engine,sim,agent,sandbox}'
```
| Expect | Value at writing |
|---|---|
| `origin/main` | the commit carrying this file (pushed with it) |
| Server | `a16e034`, four services active; sim restarted 2026-12-01 02:37:22 UTC |
| Live ranch | 30 collars, fence v5 (the strip moved forward, 30 acres, on at 03:07 UTC); no saved paddocks on the live ranch |

Tests: firmware `ninja -C firmware/build && firmware/build/op_tests` (40); Python `.venv/bin/python -m pytest -q`
(about 175, 8-20 min, docker, Chrome on PATH as `chromium`). Last full run: 165 passed + 2 failed on `58164c0`, both
fixed (a new table missing from `RANCH_TABLES` and `rollback-live.sql`) and their 18 tests rerun; the full suite was not
rerun after.

## 2. What happened 2026-11-30 evening
1. [Sim and moves audit](docs/audits/sim-and-moves-audit-2026-11-30.md), then the owner: "Fix all that".
2. Fixed: sim owner kept across restarts (it used to pull the live fence back), edits as often as set (off on the demo,
   #94), strip holds at the field's end; Move herd needs two reports inside and an interval after the switch, names
   silent cows, counts collars running the new fence (#95); sandbox rotation stops once a visitor fences; herd list
   counts 24 h; replay starts with every cow.
3. Owner's choices by multiple choice: **saved paddocks** (#90) and Move herd from a paddock (lane only if needed);
   **sandbox on its own clock**, "Day N", up to 240x (#91); live demo stays real time (#92); deploy at the end.
4. Owner: effort goes into the **simulator** (#93): [gap list](docs/sim/gap.md). The "other repository" is
   **OpenCollar** (openpasture.dev/opencollar; Apache-2.0, sheep first, Zephyr/LTE-M): gap.md U1-U5.
5. Licence: owner "gpl3 for now. switch it": `LICENSE` is GPL-3.0-or-later, pushed. Claude had offered MPL-2.0 for the
   sim so OpenCollar could take code; not chosen.
6. Step 7 rescoped: [demo-rotation-scope](docs/scope/demo-rotation-scope.md) (three paddocks side by side; the strip
   plan can't show a move). Not started.
Full record: [work log](docs/audits/work-log-2026-11-30.md) "Evening".

## 2b. Unfinished: land past the field (branch `sim-land-margin`, pushed, not merged)
The owner's sandbox move could never finish: his new paddock was drawn past the 600 x 400 m simulated field, behind an
invisible fence. "thats wrong and needs a fix". Code started on the branch; read
[sim-land-scope](docs/scope/sim-land-scope.md) for what is done and what is left. **Session ended here (out of credits).**

## 3. Open with the owner
- Step 7: owner "idk" (2026-11-30). Not started; don't push it. Defaults in demo-rotation-scope §9.
- Sim order in gap.md §4 (scoreboard first). Sheep for OpenCollar: "no sheep no" (owner, 2026-11-30); cattle first stays.
- Licence detail: AGPL for a hosted server, CERN-OHL-S for hardware (#9 notes).
- Still open from before: safety rules #30-#35 "dumb", believable cows #77, autonomy #69, sandbox slots #85.
- UI ideas given earlier, not built: one-line top bar, wording ("pulses" vs "shocks", "Fence running: 4", km vs mi,
  "More" = history), compact herd list, cow panel track, shorter first visit, desktop layout.

## 4. Weak spots (also in the work log)
- Rollback of `a16e034` was checked at the collars only (the rehearsal's sped-up sim moves its clock back on restart).
- A live sim run faster than real time and restarted goes back in time; harmless at 1x, but every sped-up rehearsal
  that restarts the sim hits it. Worth making the sim's clock never go backwards (gap.md T5).
- Sandboxes made before `a16e034` keep their real-date clock; only the "Day N" display counts from their start.
- "Day N" assumes Mountain time for every preset.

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
