# Docs index

**Reading path (#102):** [ROADMAP.md](../ROADMAP.md) (the road) → [PLAN.md](../PLAN.md) (where we are, what's next,
open items) → the **room** you're working in. [SPEC.md](../SPEC.md) is what the system is; [decisions.md](decisions.md)
every decision and why (its "Live now" list first); `HANDOFF.md` what is in progress right now;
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
| [decisions.md](decisions.md) | every decision, its status and why |
| [system-integration.md](system-integration.md) | how the rooms fit: the chain from collar to app |
| [business/business-plan.md](business/business-plan.md) | what we sell, price, gates, next 90 days, risks |
| [business/validation.md](business/validation.md) | questions for ranchers, success measure |
| [business/business-and-regulation-scope.md](business/business-and-regulation-scope.md) | business and regulation unknowns (parked) |
| [history/](history/) | superseded plans and the pre-#22 background, kept whole |

## research/ — evidence from outside
| Doc | What |
|---|---|
| [original-scope.md](research/original-scope.md) | The first scope note (was `SCOPE.md` at the root) |
| [research.md](research/research.md) | Research notes |
| [prior-art-github.md](research/prior-art-github.md) | Open projects to reuse before building |
| [market-and-funding.md](research/market-and-funding.md) | Market, pricing, funding |
| [commercial-app-screens.md](research/commercial-app-screens.md) | Five vendors' app screens and flows against ours; how each moves a herd (2026-11-30) |
| [sim-prior-art-2026-12-01.md](research/sim-prior-art-2026-12-01.md) | Other livestock, grazing, LoRa and device simulators: what to borrow (Renode, movement-model fitting, intake equations, radio checks); mostly unverified |
| [competitor-openpasture-2026-12-01.md](research/competitor-openpasture-2026-12-01.md) | openpasture / OpenCollar: who, collar prototype, $249 target and reservations, their simulator read in source against ours |
| [welfare-and-stimulus.md](../hardware/docs/welfare-and-stimulus.md) | Welfare and stimulus design evidence |
| [regulations.md](research/regulations.md) | Regulatory scope (PARKED) |
| [regulatory-and-ip.md](research/regulatory-and-ip.md) | Regulatory and IP digest |
| [ref/](research/ref/) | Competitor collar data and the owner's Monil photo |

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
Hardware work is paused, not cancelled (#58, #70). These may be stale; check [decisions.md](decisions.md) and
`PLAN.md` before building from them: the pulse board room ([hardware/](../hardware/README.md)); in the collar room,
`hardware-options`, `phase1-bench-plan`, `electrical-architecture`, `hardware-architecture`, `collar-fit`,
`firmware-update`, `lora-network`, `slot-timing`; in the base room, `base-station` and `repeater`.

## Where a new doc goes
In the room it belongs to (`<room>/docs/`), with a row in that room's README. Only docs that span rooms (business, research, audits, decisions) go in this folder, with a row here. A superseded doc moves to `history/`.
