# Docs index

**Reading path (#102):** [ROADMAP.md](../ROADMAP.md) (the road) → [PLAN.md](../PLAN.md) (where we are, what's next,
open items) → the doc for your area below. [SPEC.md](../SPEC.md) is what the system is; [decisions.md](decisions.md)
every decision and why; `HANDOFF.md` what is in progress right now. Superseded plans live in [history/](history/).

By phase of the road:
| Phase | Start with |
|---|---|
| 1 One engine | [sim/ranch-engine.md](sim/ranch-engine.md), then [sim/standalone.md](sim/standalone.md) and [sim/gap.md](sim/gap.md) |
| 2 The collar as it will ship | [design/firmware-spec.md](design/firmware-spec.md), [design/protocol-spec.md](design/protocol-spec.md), [hardware/hardware-options.md](hardware/hardware-options.md) (Wio L1, #101) |
| 3 The business in the engine | [business/business-plan.md](business/business-plan.md), [hardware/battery-estimate.md](hardware/battery-estimate.md) |
| 4 Show it | [audits/where-it-stands-2026-12-01.md](audits/where-it-stands-2026-12-01.md), [audits/monil-rancher-audit-2026-12-01.md](audits/monil-rancher-audit-2026-12-01.md), [research/competitor-openpasture-2026-12-01.md](research/competitor-openpasture-2026-12-01.md) |
| 5 Hardware | the "Paused hardware" list at the end |

Status words used in titles and rows: **as built** (describes code that exists), **spec** (what code must do),
**proposal** (Claude's, not decided), **scope** (lists what is unknown, decides nothing), **research digest**
(evidence gathered from outside), **background** (superseded; kept for history).

## Top level (repo root)
| File | What |
|---|---|
| `README.md` | Landing page |
| `SPEC.md` | One-page system spec, the source of truth |
| `ROADMAP.md` | The road: phases 0-6 in order and the rules of the road (#102). Read first |
| `AGENTS.md` | Rules and reading order for any coding agent (`CLAUDE.md` imports it) |
| `PLAN.md` | Where we are on the road, the next steps of the current phase, every open item (#102) |
| `HANDOFF.md` | What is in progress; replaced at each pause |
| `IDEAS.md` | Running idea log, dated, appended |

## [decisions.md](decisions.md)
Numbered log. CHOSEN / LEANING are the owner's; PROPOSED is Claude's; OPEN; PARKED. Every row has a Why.

## design/ — what we build to
| Doc | What | Status |
|---|---|---|
| [firmware-spec.md](design/firmware-spec.md) | Collar firmware: HAL, geofence, cue state machine, hard limits | spec v0.1 |
| [protocol-spec.md](design/protocol-spec.md) | LoRa frames, crypto, time slots, fence download | spec v0.1 |
| [data-model.md](design/data-model.md) | Backend tables and jobs | spec v0.1 |
| [engine.md](design/engine.md) | Base agent, engine and ranch app | as built |
| [backend-engine.md](design/backend-engine.md) | Why one Python engine, sized for a Pi 4 | proposal |
| [features.md](design/features.md) | Every feature: target and whether it is built | status 2026-11-28 |
| [system-integration.md](design/system-integration.md) | How the pieces work together | proposal |
| [electrical-architecture.md](design/electrical-architecture.md) | Power, signals, comms, cost end to end | proposal |
| [hardware-architecture.md](design/hardware-architecture.md) | Collar, base, repeater, test rig | proposal |
| [validation.md](design/validation.md) | How we prove it works | plan |

## sim/ — the simulator and the cows
| Doc | What | Status |
|---|---|---|
| [standalone.md](sim/standalone.md) | Independent NumPy-only world, runner/viewer, reproducible checkpoints, scoreboard and optional native-collar example (#96, #97) | as built on PR #46 |
| [ranch-engine.md](sim/ranch-engine.md) | One ranch engine: merge the two sims into one world with collars as parts, then plug a real Wio L1 in (hardware in the loop); steps E1-E6 | proposal (2026-12-01) |
| [gap.md](sim/gap.md) | **Start here for sim work.** Every known simulator gap: cows, world, sensors, fake owner, tooling, reuse; with an order (2026-11-30, #93) | gap list + proposal |
| [simulator.md](sim/simulator.md) | Plan: firmware, herd, GPS, radio and backend with no hardware | plan; how to run is `sim/README.md` |
| [faults.md](sim/faults.md) | Every simulated fault, its default rate, its knob and how much to trust it (mostly INF); sandbox fault levels | as built 2026-12-01 |
| [guided-move.md](sim/guided-move.md) | Guided moves: the fence closes in behind the herd; rules and trial results | as built 2026-12-01 |
| [cow-model.md](sim/cow-model.md) | How the cows work, the targets (A-G) and the scores | as built + targets |
| [cow-fitting.md](sim/cow-fitting.md) | Fitting the cows to real cattle: how, results, when to redo | as built |
| [realism-framework.md](sim/realism-framework.md) | Required dimensions of cattle realism, evidence by use, validation method and acceptance checklist | proposal (Codex, 2026-11-30) |
| [cow-development.md](sim/cow-development.md) | Current proposal for improving the animals themselves: baseline, decision diagnostics, specific experiments and evidence gates after PR #46 | proposal (Codex, 2026-11-30) |
| [cow-expansion-plan.md](sim/cow-expansion-plan.md) | Cow behaviour expansion plan: phases, data to get, gates | proposal |
| [movement-strategies.md](sim/movement-strategies.md) | How the collar judges movement: strategies tried (#54) | information, nothing decided |

Ranch files (every sim knob, presets): `sim/ranches/README.md`.

## hardware/ — hardware choices (board files live in the top-level `hardware/`)
| Doc | What | Status |
|---|---|---|
| [hardware-options.md](hardware/hardware-options.md) | Menu: collar, stimulus, base, repeater | proposal |
| [battery-estimate.md](hardware/battery-estimate.md) | Collar battery life from specs: mAh/day, days with no sun, solar cover (tools/battery_budget.py) | proposal, unmeasured |
| [phase1-bench-plan.md](hardware/phase1-bench-plan.md) | Cheap bench and field kit and tests | draft |

## scope/ — what is unknown, per subject (decide nothing)
| Doc | Subject |
|---|---|
| [app-backend-scope.md](scope/app-backend-scope.md) | Ranch app and backend |
| [app-gaps-scope.md](scope/app-gaps-scope.md) | Closing the gaps with commercial apps: area, water marks, learned view, alerts, offline, groups (2026-11-30) |
| [base-station-scope.md](scope/base-station-scope.md) | Base station power and uptime |
| [business-and-regulation-scope.md](scope/business-and-regulation-scope.md) | Business and regulation gaps |
| [collar-fit-scope.md](scope/collar-fit-scope.md) | Collar fit, loss, strap-off detection |
| [demo-operations.md](scope/demo-operations.md) | Public-demo resources, security, PWA/TWA, and longitudinal data |
| [firmware-update-scope.md](scope/firmware-update-scope.md) | Firmware update path |
| [herd-move-scope.md](scope/herd-move-scope.md) | Walking the herd to a new paddock (#75, #87): design, sim trial, build steps (2026-11-30) |
| [sim-land-scope.md](scope/sim-land-scope.md) | Land past the simulated field, so cows walk where a visitor draws; work on branch `sim-land-margin` (2026-11-30) |
| [demo-rotation-scope.md](scope/demo-rotation-scope.md) | Step 7: the demo walks its herd round three saved paddocks; why the first version couldn't work (2026-11-30) |
| [lora-network-scope.md](scope/lora-network-scope.md) | LoRa network vs existing designs; sensor network idea (#63) |
| [pulse-stage-evidence-scope.md](scope/pulse-stage-evidence-scope.md) | Pulse stage go/no-go evidence |
| [repeater-scope.md](scope/repeater-scope.md) | The repeater hop |
| [sandbox-scope.md](scope/sandbox-scope.md) | Sandbox ranches: per-visitor herds, speed, accounts (#64) |
| [slot-timing-scope.md](scope/slot-timing-scope.md) | Uplink slots vs GPS time |
| [stimulus-scope.md](scope/stimulus-scope.md) | Pulse stage scope and references |

## research/ — evidence from outside
| Doc | What |
|---|---|
| [original-scope.md](research/original-scope.md) | The first scope note (was `SCOPE.md` at the root) |
| [research.md](research/research.md) | Research notes |
| [prior-art-github.md](research/prior-art-github.md) | Open projects to reuse before building |
| [market-and-funding.md](research/market-and-funding.md) | Market, pricing, funding |
| [commercial-app-screens.md](research/commercial-app-screens.md) | Five vendors' app screens and flows against ours; how each moves a herd (2026-11-30) |
| [competitor-openpasture-2026-12-01.md](research/competitor-openpasture-2026-12-01.md) | openpasture / OpenCollar: who, collar prototype, $249 target and reservations, their simulator read in source against ours |
| [welfare-and-stimulus.md](research/welfare-and-stimulus.md) | Welfare and stimulus design evidence |
| [regulations.md](research/regulations.md) | Regulatory scope (PARKED) |
| [regulatory-and-ip.md](research/regulatory-and-ip.md) | Regulatory and IP digest |
| [ref/](research/ref/) | Competitor collar data and the owner's Monil photo |

## business/ — the business itself
| Doc | What | Status |
|---|---|---|
| [business-plan.md](business/business-plan.md) | What we sell, first buyers, price and unit economics against the market, gates G1-G5, next 90 days, risks | proposal (2026-12-01) |

## history/ — superseded plans, kept whole
| Doc | What |
|---|---|
| [plan-to-2026-12-01.md](history/plan-to-2026-12-01.md) | PLAN.md before the 2026-12-01 merge: dated done table, parity tables, tracks A/F/R/B-E, sim queue, older demo steps |
| [roadmap-to-2026-12-01.md](history/roadmap-to-2026-12-01.md) | ROADMAP.md before the rewrite: Scale 0-3 pictures, Order 1/2, the shocker track, chunks C1-C… |

## background/ — superseded (predate decision #22, own firmware)
[architecture.md](background/architecture.md), [system-architecture.md](background/system-architecture.md),
[mesh-limits.md](background/mesh-limits.md). Meshtastic content here is history, not spec.

## audits/ — reviews of the repo, kept as separate artifacts
| Doc | By | What |
|---|---|---|
| [standalone-cattle-sim-assessment-2026-11-30.md](audits/standalone-cattle-sim-assessment-2026-11-30.md) | Codex | Distance to an independent cattle simulator: existing core, coupling, behavioural evidence, checkpoint experiment and acceptance gates (#96) |
| [audits/standalone-sim-pr46-audit-2026-11-30.md](audits/standalone-sim-pr46-audit-2026-11-30.md) | Claude's audit of PR #46/#47: two viewer fixes, merge | current |
| [monil-rancher-audit-2026-12-01.md](audits/monil-rancher-audit-2026-12-01.md) | Claude | What a Monil user expects against our app (present / under / missing / over), the 2026-12-01 paddock build tried in a real sandbox, ordered proposals |
| [where-it-stands-2026-12-01.md](audits/where-it-stands-2026-12-01.md) | Claude | Is it useful yet: software half live, no collar, pulse board unbuilt, 0 interviews; what would make it useful fastest |
| [sim-and-moves-audit-2026-11-30.md](audits/sim-and-moves-audit-2026-11-30.md) | Claude | The simulator, Move herd and the day's work: fake-owner restart and edit-rate bugs, move edge cases, what the trials never tried |
| [work-log-2026-11-30.md](audits/work-log-2026-11-30.md) | Claude | Its own building work that day: approvals, commits, deploys, checks, weak spots. For audit |
| [claude-pr-review-2026-11-30.md](audits/claude-pr-review-2026-11-30.md) | Claude | Review of Codex's PRs #15-#44: bugs, drift from plan, merge advice; how they were closed |
| [current-state-audit-2026-11-30.md](audits/current-state-audit-2026-11-30.md) | Codex | Step 5 live snapshot, Step 6 cancellation, startup lock, and playback findings |
| [codex-audit.md](audits/codex-audit.md), [codex-feasibility-assessment.md](audits/codex-feasibility-assessment.md) | Codex | Audit and feasibility |
| [codex-pr-review.md](audits/codex-pr-review.md), [demo-integration-audit-2026-11-29.md](audits/demo-integration-audit-2026-11-29.md), [hosted-rollout-readiness-2026-11-30.md](audits/hosted-rollout-readiness-2026-11-30.md) | Codex | Notes written with the sandbox PRs, before the merge and deploy |
| [codex-repairable-collar-assessment.md](audits/codex-repairable-collar-assessment.md) | Codex | A repairable collar |
| [codex-response.md](audits/codex-response.md) | Claude | Response to the Codex audit |
| [gap-audit-2026-11-26.md](audits/gap-audit-2026-11-26.md) | Claude | Gaps in the v0.1 specs (#30-#42) |
| [repo-audit-2026-11-27.md](audits/repo-audit-2026-11-27.md) | Claude | Whole-repo audit (R1-R10) |
| [cow-audit-2026-11-27.md](audits/cow-audit-2026-11-27.md) | Claude | Cow model audit and real datasets |

Findings from another model are input to check, not fact.

## Paused hardware (#81)
Hardware work is paused, not cancelled (#58, #70). These files stay where they are and may be stale; check
[decisions.md](decisions.md) and `PLAN.md` before building from them:
- `hardware/stimulus/` (pulse board project)
- `hardware/` here: `hardware-options.md`, `phase1-bench-plan.md`
- `design/`: `electrical-architecture.md`, `hardware-architecture.md`; the hardware parts of `system-integration.md`
- `scope/`: `base-station`, `collar-fit`, `firmware-update`, `lora-network`, `pulse-stage-evidence`, `repeater`,
  `slot-timing`, `stimulus`, `business-and-regulation`

## Where a new doc goes
- **Pick the folder by job**, not by subject: building to it → `design/`; listing unknowns → `scope/`; outside
  evidence → `research/`; a review → `audits/`; the sim → `sim/`. Add a row here in the same commit.
- **Name:** lower-case-with-dashes. Scope docs end in `-scope.md`; audits end in the date (`-YYYY-MM-DD.md`); nothing
  else carries a date in its name.
- **First line:** `# Title (status, YYYY-MM-DD)` using a status word above.
- **Decisions live only in [decisions.md](decisions.md).** A doc that needs one links the row number; it never
  restates a decision as settled.
- **Superseded docs move to `background/`** with a line at the top saying what replaced them; never deleted.
- Data (downloads, run output) goes in `runs/` (git-ignored), never in `docs/`.
