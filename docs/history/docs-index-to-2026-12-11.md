> **Archived 2026-12-11** (docs simplification, owner). A verbatim snapshot: engineering evidence and reasoning as written then. Links inside are as they were. Not current: read the live file instead.

# Docs index

**Reading path (#102):** [ROADMAP.md](../ROADMAP.md) (the road) → [PLAN.md](../PLAN.md) (where we are, what's next,
open items) → the **room** you're working in. [SPEC.md](../SPEC.md) is what the system is; [decisions.md](decisions.md)
every decision and why (its "Live now" list first); `PLAN.md` where it stands, what's next and where the last session stopped;
[CONTRIBUTING.md](../CONTRIBUTING.md) how to set up, where things go and how outside audits are filed.

## Rooms
The repo is built from rooms. Each room holds its code, its docs (in its own `docs/` folder) and a README in the same
shape: what it is · run it · pieces · talks to · state · docs. The sim room runs all of them together.
| Room | Folder | What | Road phase |
|---|---|---|---|
| Collar | [firmware/](../firmware/README.md) | the collar firmware: fence, cues, limits, radio; board layer for the Wio L1 next | 2 |
| Base | [base/](../base/README.md) | the Pi base agent and base radio | 2, 5 |
| Engine | [server/](../server/README.md) | ingest, API, fences, moves, rotations, alerts, sandboxes | 1, 3 |
| App | [app/](../app/README.md) | the rancher's phone app | 4 |
| Sim | [sim/](../sim/README.md) | the ranch engine: world, cows, every room at once (harness, business sim, demo) | **1 (now)**, 3 |
| Pulse board | [hardware/](../hardware/README.md) | the stimulus board, the go/no-go (#50); paused | 5 |
| Deploy | [deploy/](../deploy/README.md) | VPS and Compose | — |
| Tools | [tools/](../tools/README.md) | fleet digest, trials, battery budget, rehearsals, codecs | — |
Tests: `tests/` (Python, all rooms) and `firmware/common/tests/` (C++).

## Across rooms (this folder)
| Doc | What |
|---|---|
| [test-results.md](test-results.md) | **What we tested, what it found, what it changes** (one page; start here for any audit) |
| [build-sheets.md](build-sheets.md) | ready-to-build sheets for the next work batches (PLAN §3 work queue): files, change, test first, traps |
| [manual.md](manual.md) | how it all works, for the owner: truth tables for the collar, fences, moves, alerts, drills. Published as the [website](https://flyboy-byte.github.io/fencecraft/manual.html) from `site/` |
| [decisions.md](decisions.md) | every decision, its status and why |
| [agent-roles.md](agent-roles.md) | who does what among Claude, Codex, ChatGPT and the owner; lanes; Codex quick start and starter tasks (PROPOSED) |
| [design-review-2026-12-08.md](design-review-2026-12-08.md) | the owner's design review: where each subsystem leans and why (radio, board, power, GNSS, enclosure, repair, business). Reasoning, not rulings |
| [system-integration.md](system-integration.md) | how the rooms fit: the chain from collar to app |
| [business/business-plan.md](business/business-plan.md) | what we sell, price, gates, next 90 days, risks |
| [rancher-walkthrough.md](business/rancher-walkthrough.md) | A 15-minute kit for showing the demo to a rancher: three tasks, questions, what to write down |
| [business/validation.md](business/validation.md) | questions for ranchers, success measure |
| [business/business-and-regulation-scope.md](business/business-and-regulation-scope.md) | business and regulation unknowns (parked) |
| [history/](history/) | superseded plans, the old idea log, older audits, on-hold cow plans and the pre-#22 background, kept whole |

## research/ — evidence from outside
| Doc | What |
|---|---|
| [prior-art-github.md](research/prior-art-github.md) | Open projects to reuse before building |
| [market-and-funding.md](research/market-and-funding.md) | Market, pricing, funding |
| [collar-electrodes-2026-12-10.md](research/collar-electrodes-2026-12-10.md) | Where commercial cattle collars put the electrodes: chains from a top housing (eShepherd, Nofence, Vence, Corral), belt (Halter) |
| [overnight-compute-2026-12-10.md](research/overnight-compute-2026-12-10.md) | What overnight local runs can and cannot tell us, and how to run `tools/overnight.py` |
| [commercial-app-screens.md](research/commercial-app-screens.md) | Five vendors' app screens and flows against ours; how each moves a herd (2026-11-30) |
| [engine-process-2026-12-01.md](research/engine-process-2026-12-01.md) | How PX4, ArduPilot, Gazebo, Zephyr, CARLA and Renode organise development: growth order, scenario tests, CI, starting points (parked, #105) |
| [engine-prior-art-2026-12-01.md](research/engine-prior-art-2026-12-01.md) | Engines that run real software in a simulated world (BabbleSim, PX4 SITL/HITL, ArduPilot, Gazebo, Factorio): 8 patterns for the ranch engine |
| [sim-prior-art-2026-12-01.md](research/sim-prior-art-2026-12-01.md) | Other livestock, grazing, LoRa and device simulators: what to borrow (Renode, movement-model fitting, intake equations, radio checks); mostly unverified |
| [competitor-openpasture-2026-12-01.md](research/competitor-openpasture-2026-12-01.md) | openpasture / OpenCollar: who, collar prototype, $249 target and reservations, their simulator read in source against ours |
| [welfare-and-stimulus.md](../hardware/docs/welfare-and-stimulus.md) | Welfare and stimulus design evidence |
| [openpasture-first-contribution-prep.md](research/openpasture-first-contribution-prep.md) | Their quickstart mismatch, rechecked, with a draft fix; not sent |
| [regulations.md](research/regulations.md) | Regulatory scope (PARKED) |
| [regulatory-and-ip.md](research/regulatory-and-ip.md) | Regulatory and IP digest |
| [ref/](research/ref/) | Competitor collar data and the owner's Monil photo |

## audits/ — current reviews (older ones: [history/audits/](history/audits/))
Everything open: [PLAN.md](../PLAN.md) (older full list in [history](history/open-items-to-2026-12-07.md)).
GPS accuracy and Gallagher parity: [research/gps-and-gallagher-parity-2026-12-04.md](research/gps-and-gallagher-parity-2026-12-04.md).
The test lab's first day (what the long runs found, what they can and can't decide, what to measure first): [research/lab-first-day-2026-12-06.md](research/lab-first-day-2026-12-06.md); its data dictionary: `tools/lab/DATA.md`.
- **Every past test run, in one archive:** `python tools/runs_archive.py` builds `runs/archive/`: one SQLite database, a bundle of result files and a data card. Published copy (public, simulated data): [release runs-archive-2026-12-07](https://github.com/flyboy-byte/fencecraft/releases/tag/runs-archive-2026-12-07); get it with `gh release download runs-archive-2026-12-07`. What each run folder was for and whether it still counts: [tools/runs_catalog.toml](../tools/runs_catalog.toml).
- **[Lab audit brief](research/lab-audit-brief-2026-12-07.md)** (2026-12-07, lab now off; audited the same day): what to audit, results so far, where the data is, traps in it.
- [Lab preliminary triage](research/lab-preliminary-triage-2026-12-06.md): what looks real and what looks like a sim problem (O69-O71).

Auditing? Start at [audits/README.md](audits/README.md): what kind of review is wanted, how to work, the report shape ([TEMPLATE.md](audits/TEMPLATE.md)) and what happens to findings (Triage).
| Doc | By | What |
|---|---|---|
| [codex-sim-owner-scope-2026-12-02.md](audits/codex-sim-owner-scope-2026-12-02.md) | Codex | Scope a ranch-manager owner alongside scripted stress tests: bounded observations, existing engine workflows, field work, takeover, replay and evaluation gates |
| [codex-state-weather-validation-2026-12-02.md](audits/codex-state-weather-validation-2026-12-02.md) | Codex | Full current-state reassessment; weather scope, measured validation costs, end-to-end skip gap and candidate additions for the owner |
| [opus-lab-2026-12-07.md](audits/opus-lab-2026-12-07.md) | Claude Opus | Test lab audit: track mode pulses standing cattle (firmware), low-grass and compare setup bugs, cow model has no pulse strength; OpenCollar comparison is a tie on inside |
| [codex-fence-and-alert-delivery-2026-12-05.md](audits/codex-fence-and-alert-delivery-2026-12-05.md) | Codex | Reproduced fence confirmation rollback, missing outside alerts and an escape omitted from phone delivery |
| [v1 order assessment, Codex](../hardware/stimulus/audit/FINDINGS-B-assess-codex-2026-12-11.md) | Codex | yes-after; C1 T4★ plateau doesn't prove the OV cut (wording), C2 stage-1 stop could reach 152 V (now 130 V), C3 closed by the Wio drive |
| [v1 assessment pass 2, Codex](../hardware/stimulus/audit/FINDINGS-B-assess-codex-pass2-2026-12-11.md) | Codex | S1: the FIRE interlock has a startup gap; the firmware never fires then, no copper change |
| [v1 assessment, Claude self-review](../hardware/stimulus/audit/FINDINGS-B-assess-claude-2026-12-11.md) | Claude | No new order-killer; collar 312 V target and 3 s timeout can latch SAFE on a good board (firmware, set from bring-up); pinmap and bring-up wording fixed |
| [Board B Q1/R35 release delta](../hardware/stimulus/audit/FINDINGS-B-delta-codex-2026-12-11.md) | Codex | Exact 92ce20b vs dcd34dc copper/assembly delta; unchanged routing, matching re-release, R35 dimensional-envelope risk |
| [v1 bench driver and discharge evidence](../hardware/stimulus/audit/FINDINGS-B-bench-observability-codex-2026-12-11.md) | Codex | Missing FIRE edge, dump-masked final reading, flat-readback charging and stage-1 voltage error budget |
| [Challenge to v1 readiness table](../hardware/stimulus/audit/FINDINGS-B-readiness-codex-2026-12-11.md) | Codex | Row-by-row verification, conditional rework, lamp-swap counterexample and dummy-load inductance |
| [Pulse-board first-order pre-mortem](../hardware/stimulus/audit/FINDINGS-B-premortem-codex-2026-12-11.md) | Codex | Actual Wio drive predicts charge faults; HIT simulation uses the wrong shunt; component/assembly claims checked against upload files |
| [Multiple ranch radio sites](audits/codex-multi-site-radio-2026-12-11.md) | Codex | Radio addressing, overlapping coverage and per-site health |
| [codex-radio-firmware-sim-2026-12-02.md](audits/codex-radio-firmware-sim-2026-12-02.md) | Codex | Radio topology and firmware-in-sim gaps; native medium/authentication/version probes, relay contracts and proposed acceptance gates |
| [codex-observation-recovery-2026-12-02.md](audits/codex-observation-recovery-2026-12-02.md) | Codex | Reproduced escape-alert ordering, warning backfill inflation and false learning confidence with pending pulse history |
| [First-ranch clocks](audits/codex-first-ranch-clocks-2026-12-10.md) | Codex | Native base to PostGIS, second-day report loss and delayed-upload freshness |
| [codex-ranch-records-2026-12-02.md](audits/codex-ranch-records-2026-12-02.md) | Codex | Reproduced cross-group paddock attribution, stale battery forecast improvement and false report all-clear after failed health read |
| [Pulse safety accounting](audits/codex-pulse-budget-2026-12-11.md) | Codex | Native fault injection: partial discharges bypass budgets; failed history saves reset the daily cap after reboot |
| [Proportionality of protections and review](audits/proportionality-claude-2026-12-11.md) | Claude (self-review) | Hardware layers proportionate; excess in firmware diagnostics as hard limits (OVERVOLT latch inside the OV window), the bench lamp on the charger margin, and desk review past diminishing returns |
| [Off fence durability](audits/codex-off-fence-durability-2026-12-11.md) | Codex | Reproduced an acknowledged Off fence command reverting after a failed save and reboot |
| [codex-fence-version-lifetime-2026-12-02.md](audits/codex-fence-version-lifetime-2026-12-02.md) | Codex | Synthetic wrap-boundary reproduction: reused version deletes a live group fence and misreads an old report as confirmation |
| [codex-radio-counter-loss-2026-12-02.md](audits/codex-radio-counter-loss-2026-12-02.md) | Codex | Native proofs of counter/nonce reuse before first persisted observation and after lost-USB transmission exceeds a reservation |
| [codex-sandbox-drill-rollback-2026-12-02.md](audits/codex-sandbox-drill-rollback-2026-12-02.md) | Codex | Reproduced one GPS drill affecting two collars after checkpoint save and DB rollback; operation-id/reconciliation proposals |
| [codex-engine-completeness-opencollar-2026-12-02.md](audits/codex-engine-completeness-opencollar-2026-12-02.md) | Codex | Engine completion gaps and actual OpenCollar C firmware integration; pinned host proof, no Rust or board execution |
| [codex-adapter-scope-rancher-readiness-2026-12-02.md](audits/codex-adapter-scope-rancher-readiness-2026-12-02.md) | Codex | Actual OpenCollar adapter slices/contracts/gates; rancher workflows, state-trust gaps and live demo evidence |
| [where-it-stands-2026-12-01.md](audits/where-it-stands-2026-12-01.md) | Claude | Is it useful yet: software half live, no collar, pulse board unbuilt, 0 interviews |
| [monil-rancher-audit-2026-12-01.md](audits/monil-rancher-audit-2026-12-01.md) | Claude | What a Monil user expects against our app; the paddock build tried in a real sandbox; ordered proposals |
| [codex-gallagher-parity-2026-12-05.md](audits/codex-gallagher-parity-2026-12-05.md) | Codex | Gallagher accuracy, pricing and warranty evidence, with reproduced replacement-collar and track-gap findings |
| [codex-rancher-and-openpasture-readiness-2026-12-05.md](audits/codex-rancher-and-openpasture-readiness-2026-12-05.md) | Codex | Rancher rollout gates, parity, release checks, and verified OpenPasture contribution opportunities |
| [codex-december-update-2026-12-05.md](audits/codex-december-update-2026-12-05.md) | Codex | December update audit covering training, trial evidence, manager recovery, sandbox lifecycle and OpenPasture |
| [codex-intent-readiness-parity-2026-12-04.md](audits/codex-intent-readiness-parity-2026-12-04.md) | Codex | Product intent, parity, the 34-commit implementation batch, and release and field evidence gaps |
| [current-state-audit-2026-11-30.md](audits/current-state-audit-2026-11-30.md) | Codex | Code-level audit of the state on 2026-11-30 (its three findings fixed with step 6) |
| [Wio field evidence](audits/codex-wio-field-evidence-2026-12-10.md) | Codex | Sensor validity, alert recovery and the effect of grazing geometry on power |
| [Physical collar design gaps](audits/codex-physical-collar-design-2026-12-11.md) | Codex | Charging compatibility, strap mechanics and installed sound |
| [V1 enclosure assembly clearances](audits/codex-v1-enclosure-assembly-2026-12-11.md) | Codex | Fit allowances and inert assembly mock-up |
| [V1 enclosure closure](audits/codex-v1-enclosure-closure-2026-12-11.md) | Codex | Serviceable face seal, vent and thermal cycling |
| [Paddock and move geometry](audits/codex-paddock-move-geometry-2026-12-11.md) | Codex | Reproduced strip, split and fallback gaps, with workflow comparison |
| [codex-engine-moves-2026-12-01.md](audits/codex-engine-moves-2026-12-01.md) | Codex | Reproduced guided-move geometry losses and battery charge reset across worker resume; proposals only |
| [codex-collar-base-recovery-2026-12-02.md](audits/codex-collar-base-recovery-2026-12-02.md) | Codex | Reproduced counter reuse across base restarts, unauthenticated collar-slot exhaustion and ambiguous fence-active observations |
| [codex-cows-world-engine-2026-12-02.md](audits/codex-cows-world-engine-2026-12-02.md) | Codex | Reproduced calf/wall containment failures, false cue-learning credit and loss of edited world parts in engine checkpoints |
| [claude-full-audit-2026-12-02.md](audits/claude-full-audit-2026-12-02.md) | Claude | Full audit: built vs promised, phone walkthrough, cows, engine; fixed same day (PLAN §4b) |
| [Phone walk and board validity](audits/codex-walk-field-validity-2026-12-10.md) | Codex | Paired motion-mode replays and GPS reference counterexamples |
| [codex-training-evidence-2026-12-05.md](audits/codex-training-evidence-2026-12-05.md) | Codex | Reproduced settling warnings counted as evidence of turning back on sound, with proposed telemetry and UI checks |
| [First-lot business evidence](audits/codex-first-lot-business-2026-12-11.md) | Codex | Kit contribution, prototype cost, yield and replacement evidence |
| [claude-three-part-thesis-2026-12-07.md](audits/claude-three-part-thesis-2026-12-07.md) | Claude | ChatGPT PRs #78/#79 worked through: FOSS, openpasture and business as three projects; sim stops being the business simulator; 1-2 J above Nofence's 0.7 J; device-message seam; proposed reorder of PLAN Next |
| [Rev B product fit](audits/codex-rev-b-product-fit-2026-12-10.md) | Codex | Usable cavity, underside fit, balance and first-100 cost sensitivity |
| [WAN recovery and fresh events](audits/codex-wan-recovery-fresh-events-2026-12-11.md) | Codex | Reproduced event delay behind routine rows after WAN recovery |
| [Worn collar RF installation](audits/codex-worn-collar-rf-2026-12-11.md) | Codex | Antenna fit, link budget baseline and physical range comparison |
New audits: `audits/<model>-<topic>-<YYYY-MM-DD>.md` and a row here ([CONTRIBUTING.md](../CONTRIBUTING.md)).
## Paused hardware (#81)
Hardware work is paused, not cancelled (#58, #70). These may be stale; check [decisions.md](decisions.md) and
`PLAN.md` before building from them: the pulse board room ([hardware/](../hardware/README.md)); in the collar room,
`hardware-options`, `phase1-bench-plan`, `electrical-architecture`, `hardware-architecture`, `collar-fit`,
`firmware-update`, `lora-network`, `slot-timing`; in the base room, `base-station` and `repeater`.

## Where a new doc goes
In the room it belongs to (`<room>/docs/`), with a row in that room's README. Only docs that span rooms (business, research, audits, decisions) go in this folder, with a row here. A superseded doc moves to `history/`.
