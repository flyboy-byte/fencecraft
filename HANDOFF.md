# HANDOFF — Fencecraft

Written 2026-12-02. Direction: [ROADMAP.md](ROADMAP.md); current phase and next steps: [PLAN.md](PLAN.md).

## Latest (Claude, 2026-12-03 evening): work queue items rebuilt solid; runs left going
- **Owner, 2026-12-03:** every list item built to full scope and solid; "fast" means less testing, never thinner code.
  The work queue (PLAN §3) was rewritten with an honest state per item.
- `main` = the commit after `6d1ae51` (pushed); live still `7801f72`. Nothing deployed.
- **Left running when the session closed (local CPU; read the files, don't rerun):**
  - `runs/f6-2026-12-03/new.txt` and `old.txt`: F6 step check, this code against the code before (pooled, 6 seeds).
  - `runs/live-trial-2026-12-03/new.txt` and `live7801.txt` (+ `results.json` in the folders): the live ranch's
    layout on this code and on the live code `7801f72`. Does the first move finish with F7?
  - `runs/check-final.log` and `runs/receipts/<commit>.json`: the one full test pass (`tools/check.sh`).
- **Result in (live code 7801f72 run locally, 2 seeds):** the first move to South-west **finished in about 1 h** on
  both seeds. So the live ranch's stall is **not** explained by trough choice, and F7 is not shown to be its fix.
  Seed 1's *second* move (to North-west) then sat at 0 of 27 across for most of 2 days; seed 2's finished. Next
  session: compare with `new.txt`, then look at what is different on the live box (its herd stood east of x=300 inside
  the old strip fence `sim owner` v6 when the rotation began; the local run starts from a static owner's fresh fence).
- **Results in (2026-12-04):**
  - **Full check on `4d4a0f6`: 1 failed, 274 passed, 8 skipped (Chromium); firmware passed. Not OK.** check.sh keeps
    only its last lines, so the failing test's name is not saved: run `.venv/bin/pytest -q -x` to find it, fix, rerun.
  - **F6:** pooled 6 seeds, 1 s vs 5 s: this code 3.5 % worst (km a day), the code before 3.8 %. Both inside 5 %: step
    size was already fine pooled; the change is neutral. F6 can be marked done on this evidence.
  - **Live layout, this code (`new.txt`):** first move done in ~1 h on both seeds (as on the live code), but the
    *second* move (to North-west) stuck at 0 across on **both** seeds (live code: seed 1 stuck, seed 2 finished in
    2.1 h). So the second move is the real problem here, and F7 may make it worse. Look at why nobody crosses into
    North-west (the herd sits in South-west; `timeline` in `runs/live-trial-2026-12-03/*/results.json`).
- **Next:** read those; fix anything the check finds; then v7 tuning (`herd_move_trial.py --water front`), F2 rerun
  after F7, F8, F14 (Codex #58 gates). Collar warn-on-time-to-line waits on the owner's v7 decision.
- Scratch worktrees in the session scratchpad (`base` at `01effeb`, `live` at `7801f72`) can be removed with
  `git worktree prune` once the runs are read.
- Trip-wires: zsh doesn't split `$VAR`; `pkill -f` with a pattern can match its own shell; `tools/build_site.py`
  takes an output dir; a new ranch table goes in `db.py` RANCH_TABLES and `deploy/vps/rollback-live.sql`.

## Earlier (Claude, 2026-12-02 late): W1-W4 done
- **Live `7801f72`** (check: 255 passed, 8 Chromium skips, firmware 45; receipt OK; 4 services active). `main` is ahead
  by the simulator speed-up (`sim/opsim/fast.py`, byte-identical output) and docs: deploy with the next batch after a
  fresh `tools/check.sh`.
- **W2** (`bec504f`): F4 F5 F9 F10 F12 F15-F19, and F13: live ranch runs `sim/ranches/live.toml` + engine rotation
  (4 paddocks x 2 days). Its first move was still "waiting for 27 to be across" at this handoff: look at it first
  (after 24 h it alerts "Not everyone has moved").
- **W3:** `sim/docs/move-evidence.md`. No published move times or cues per move; the owner has not read it yet.
- **W4:** downlink interference (F28 R2); `tools/airtime.py` and the table in guided-move.md "Move mode numbers".
- **F1 gate: not passed** (seed 3). Cause: not the move, a collar in SAFE 11 h after it finished. PROPOSED, not
  applied: judge only ask-to-complete. The owner was unsure what that meant ("leave it for now"): don't push it.
- **F2:** cow scores 23/28 on seeds 1-3 (cow-model §9). `--seed` changes only the A runs.
- **Owner calls:** keep the guided move and perfect it (#107); report rate stays open until mesh and battery tests
  (#108).
- **Not done:** F3 (battery over a sandbox wake) and the W2 phone walk at 412 px.
- **Testing without waiting hours:** build-sheets "Testing a guided-move change". Long runs are not hung just because
  the parent processes show no CPU: check the `opsim.run` grandchildren and `status.json`.
- **Owner wants:** plain words, short answers; they said they were lost in the test-gate detail.

## Earlier (Claude, 2026-12-02 evening): W1 live as `5b83434`
- F21 fresh base reserves counters; F23 drills apply once; F26 `tools/check.sh` + receipts; drill lock `0x4F53`.

## Earlier (Claude, 2026-12-02 afternoon)
- **Full audit, then "fix all":** one commit and one deploy, live `5b1b0fb`; 240 passed / 8 skipped, firmware 42.
  - Report: `docs/audits/claude-full-audit-2026-12-02.md`.
  - Codex PRs #56-#59 merged.
- **Start here next:** PLAN §3 "Work queue", W1-W8, in the order the owner confirmed. Each batch is one test run and
  one deploy, and updates the manual (F25). Item detail is in §4b. Move system v7 (the owner's push-fence design,
  studies W3, numbers W4, build W5) is in `sim/docs/guided-move.md` "Move system v7: the plan".
  Owner's picks:
  - pulse rule kept;
  - report rate picked by the numbers;
  - a lagging cow is still in the old paddock: her own fence closing in (a), or a guiding algorithm (b, needs the
    owner);
  - v7 improves the guided move, it is not a new mode;
  - F1 gate: v6 against an open move;
  - F13: an engine rotation on the live ranch;
  - F11 flag OK;
  - F7: cows learn to avoid;
  - F5: "Day N, 7:33 AM";
  - F14 last.
  The owner is short on credits: no subagents.
- **Owner's manual:** `docs/manual.md`, truth tables for the collar, fences, moves, alerts and drills.
- **Website:** https://flyboy-byte.github.io/fencecraft/, built from `site/` plus the manual by `tools/build_site.py`,
  deployed by `.github/workflows/pages.yml`.
- **Cow re-score, seed 1 after the fixes:** 23 of 28 pass; B2 1.82, B4 1.43, G1 0.153, A2 and A4 still miss.
  Recorded in cow-model §9.
- **Codex #60-#64:** merged and scoped as F15-F23. Two of them find gaps in today's own fixes, so do those first:
  - F21: a brand-new base has no counter reservation.
  - F23: a drill retried after a rollback can hit a second collar.
- **Repo cleaned 2026-12-02 (owner OK'd):** only `main` remains locally and on GitHub.
  - Removed Codex's 9 temporary worktrees.
  - Deleted the merged branches, plus 32 branches from closed PRs (their commits stay on the PRs).
  - Removed 44 stale local `pr/*` refs.

## Where the work stands (Claude, merged 2026-12-02)
- **Owner's order (2026-12-01):** lane A (engine E1-E4), then lane D (guided move). Bar for the Monil demo: "impress
  them, needs to be complete". **Both lanes done** and live: E1 one world (`Runner.world`), E2 collars as parts
  (strap-break / refit drills), E3 fault timeline (`sim/opsim/faults.py`), E4 sandbox "Inside the collar" card and
  "Show the simulator on the map", Off fence / Back on (#106, `FENCE_OFF` 0x16), guided move v6 (per-cow trends; the
  map draws arrows and the back line), with Codex's containment and battery repairs below on top.
- **Next: the owner's pick.** Candidates: the Monil-audit demo items (training card, "pulse paused" alert, rotation
  checks when a plan is made), or the collar half of the merged design (warn on time to the line). Not built, owner's
  call: direction cues with no line (#97).
- A guided move needs water in the new paddock, or the old-water rule holds the back line (seen live 2026-12-01).
- Claude's independent check of `6934f08`: full suite **225 passed, 8 skipped**, firmware 41 (2026-12-02).

## Current work (Codex, 2026-12-02)
Owner asked Codex to keep building toward the whole ranch engine that runs the collars, preserving the intent of
features found faulty in the audit. This batch repairs guided moves and physical battery persistence, and adds the
physical cell's totals to the sandbox collar inspector. Committed straight to `main`, no PRs. **Deployed 2026-12-02
as `6934f08`**, all four services active; health OK, base online with zero backlog, collar reports received after restart.
Live battery checkpoint checked: `(30, 5)` float64, all finite. New phone UI files served (cache `pasture-61`). Source rollback copy: `~/open-pasture-b1dde70-pre-continuity` on the VPS.

- Guided cuts never discard a disconnected component. The encoded polygon must contain every participating cow's
  last fix; predicted paths are checked against ground being removed. The existing trend margin stays in force,
  without an extra polygon-margin requirement in a different direction. Final completion waits for collar reports.
- Battery state is a physical part separate from firmware flash: float64 charge, energy counters and their charge
  reference survive worker resume. CPU resets preserve cells. Old checkpoints still load but start at `soc0` once
  because old energy history was never recorded. The sandbox card now shows used/solar mAh and fault leak mA.
- Existing cow destinations, firmware cue/pulse safeguards, protocol and model parameters are unchanged.

## Validation
- Full database-backed candidate suite: **223 passed, 8 skipped**. Read its summary; final changes then checked with
  **31 engine/geometry tests** and **26 native/sandbox/move tests**, plus **41 firmware tests**. Browser checks used
  synthetic fixtures at 390 px: waiting for the last collar, finished state and physical battery card, no JS errors
  or horizontal overflow. These are UI-component checks, not a new live sandbox trial.
- First two long move attempts failed the existing no-loose-cow gate; they were not deployed. Their results and
  rationale remain in [guided-move.md](sim/docs/guided-move.md), with ignored artifacts in
  `runs/engine-continuity-2026-12-01/`. Third attempt **passed** the same seeds/settings and unchanged gate: no loose cows/escapes/violations, pulses
  34/31/30 versus v4 ceilings 39/40/52; all collars confirmed at 13.33/13.67/6.33 h.
- Tests used an isolated temporary PostgreSQL/PostGIS cluster on the VPS, **not the live database**, no Docker.
  It and its scratch were stopped and removed after saving synthetic artifacts locally. For a future native test
  cluster: use UTF-8 and the SSH user's actual role (`ubuntu`). SSH forwarding is prohibited; run tests there.
- Deploy used `ship.sh`; DB backup stays on the VPS: `pre-20261202T133631Z.dump`. Existing checkpoints loaded;
  the new checkpoint format is being written. Physical cell totals were checked in the phone UI using a synthetic fixture.

## Remaining / trip-wires
- This is physical battery continuity, **not exact native replay**: firmware/radio RAM and pulse-capacitor charge
  still restart; general checkpoint/database crash-clock reconciliation remains open. Firmware GPS/sleep policy is
  still Phase 2. Do not claim a hardware-tested collar or measured business numbers.
- Keep the engine direction (#102), cows choosing their own movement (#97), and software first (#104). Do not
  turn audit fixes into removing guided moves or faults, or restart independent cow-model expansion.
- Deploying restarts sandbox collars. Earlier `test_fence_delivery_pipeline` can flake under heavy CPU.
- VPS backups can hold visitor IPs: never copy off; delete old `pre-*` dumps by 2026-12-31.
