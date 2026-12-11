# Scope the simulated ranch owner

Date: 2026-12-02. Author: Codex. Audited source: `6c2261a`.
Status: **PROPOSED (Codex)** for the owner's consideration. This report scopes work and gives an opinion;
it does not amend PLAN, ROADMAP, SPEC or decisions, implement a manager, or deploy anything.

## My assessment

The simulated owner is a high-value next layer for the engine: it connects collar reliability to the question
"what work does a person still have to do?" It can expose failures that isolated firmware tests miss:
an accepted move never finishes, a quiet collar goes unchecked, or an apparent equipment saving creates
more field visits. It also gives the demo a reason for what is happening on the ranch.

I would start with an explicit, deterministic management policy with a decision log and a small set of
actions. Introduce bounded variation in response time and availability after that baseline works.
I would defer an LLM-driven manager, financial optimization, autonomous equipment purchasing and detailed
human herding. Those add assumptions before we can explain the basic management loop.

Preserve the scripted stress owner. Its deliberately awkward edits are useful test inputs. Add an explicitly
selected ranch-manager policy alongside it, using the same world and production engine workflows.
These are roles in one simulator, with one active management authority per herd; not another ranch engine.

## Current behavior and limits

| Finding | Source/evidence | Implication and how to check |
|---|---|---|
| Timed fence expansion plus random edits | `sim/opsim/scenario.py:171–233`: advances the front, adds/removes exclusions, sometimes shrinks onto animals | Useful adversarial driver; no forage, water, alert or labor decision model. Inspect its inputs and branches. |
| Owner receives ground truth | `sim/opsim/run.py:450–451` passes `herd.x`; `scenario.py:228–229` uses its 90th percentile | Appropriate for a labeled stress scenario. A practical management policy must use reported/observed information. Probe below varies hidden positions. |
| Stops advancing at the end of the field | `scenario.py:205–213` | Does not by itself create repeatable whole-ranch rotations. Probe below confirms no new fence at the edge. |
| Existing bridge submits raw fences | `sim/opsim/bridge.py:187–193`, `:209–230` | New manager should request existing move/rotation operations and observe their results. Current bridge sets `accept_warnings=True`; this cannot serve as a universal management warning policy. |
| Engine already manages real moves and rotations | `server/engine/moves.py:236–262`, `:362–400`; `server/engine/rotation.py:100–163` | Reuse confirmation, water/lane checks, pending states and completion. Do not implement another move closer in the owner. |
| Visitor override is partly established | `server/engine/sandbox_runner.py:100–103`; `server/engine/api.py:939–940` | Preserve the protection that prevents automatic fencing from replacing visitor actions; extend it to explicit manager pause/resume and pending tasks. |
| Current owner persistence is small | `scenario.py:191`, `sim/opsim/state.py:23` | Saves front/exclusion/next move, not a future task ledger, observation history or complete owner replay state. New management actions need persistent identities and reconciliation. |
| Land model limits management claims | `sim/opsim/world.py:74–79`, `:158–165` | Grass is modeled; regrowth is simple, water sources lack a depletion balance. Do not infer validated carrying capacity, drought economics or water reliability from it. |

The first three behaviors were exercised in a scratch probe against the actual `FakeOwner` class. They
describe its current scope; they are not claims that this deliberately adversarial owner is defective.
State-trust, drill-retry and radio-counter findings in existing audits remain dependencies, not new findings here.

## Smallest useful manager

**Inputs → policy → command → confirmation → follow-up.** Run that cycle on ranch simulation time.
The manager proposes intent and the engine remains authoritative for fence/move/rotation execution.

### 1. Give the owner a bounded view of the ranch

Each observation carries its source, observed/received times, quality and expiry rule. The policy receives
an immutable observation object, not `Runner`, `Herd`, `Pasture` or database connection access.

| Available knowledge | First useful representation | Forbidden shortcut |
|---|---|---|
| Land, paddocks, lanes and water locations | Saved ranch records with known/unknown status | Reading hidden water supply or every terrain cell as freshly inspected |
| Cattle and collars | Reported location, age/quality, fitted identity, reported fence, alerts | True position, thirst, destination or exact hidden fault cause |
| Grazing condition | Dated field inspection/estimate and its error bounds | Exact live biomass array available everywhere |
| Weather | Present observations and a separately dated forecast, if supplied | Future world weather or perfect rainfall knowledge |
| Equipment | Reported health and findings from completed inspections | FaultBook entries or automatically knowing a panel is muddy |
| Work capacity | Availability calendar, outstanding tasks and configured resources | Instant visits or unlimited simultaneous labor |

Ground truth remains available to the evaluator and scripted fault injector. A field visit may reveal a
bounded piece of it through a modeled inspection. If forecast, sensor or inspection data is absent, retain
"unknown" and use the configured fallback; do not invent evidence.

### 2. Begin with a small policy and reuse the engine

Start with the saved paddock rotation as a management baseline. Existing engine rotation owns the ordinary
schedule. The manager can inspect progress, pause/request changes, respond to warnings and arrange checks.
The currently chosen ranch layout remains the baseline; this scope chooses no new paddock count or dwell time.

The first policy should:

- Evaluate only on new information or a scheduled decision time; avoid submitting fences every world tick.
- Recognize that a submitted command, an accepted operation, a running move and confirmed completion are
  different outcomes. Track command id and engine operation id through that lifecycle.
- Explain a deferred decision: missing water evidence, unknown lane, stale reports, active move, unavailable
  labor, owner takeover or another engine validation result.
- Apply an explicit warning policy. Never globally accept warnings or force completion because a timer expired.
  Existing collar safeguards and engine validation remain in force.
- For an incomplete move, review reported state, wait within configured bounds, then request inspection or
  human attention. Do not move cow coordinates, select cow destinations, bypass confirmation or automatically
  invoke a dangerous close operation to make a score improve.
- Triage a small set of observed problems: missing reports, pending fence delivery, low reported battery and
  an unresolved move. Diagnose through checks rather than knowing the injected failure.

Grazing-aware changes come next: use dated forage estimates, occupancy history, water knowledge and forecast
uncertainty to recommend the next eligible paddock or defer a change. Thresholds are scenario parameters
awaiting rancher feedback; this report sets no agronomic prescriptions. Keep a fixed-rotation comparison.

### 3. Make field work consume time and have physical consequences

Start with three task types: inspect herd/collar, inspect base/network, and service an identified component.
Each has an id, reason, target, eligibility, travel/service duration, assigned worker/resource, status and result.
Travel can initially use explicit scenario estimates; label them rather than claim realistic road routing.

Tasks queue, start when resources are available, and complete on the simulation clock. An inspection produces
an observation; a repair changes the modeled component only after the task completes successfully. Reading
or acknowledging an alert does not heal a device. Replacing a collar preserves cow identity and records the
device swap. Cleaning a panel can address modeled dirt; it must not fix a failing battery by clearing all faults.

Physical task effects need their own simulation adapter, separate from ranch API commands. This adapter may
change the serviced component after its preconditions are met; the policy cannot arbitrarily edit FaultBook.
When a fault lacks a modeled remedy, record a request for human intervention and an unresolved outcome.
If software cannot resolve a cow move, that remains visible; no automatic teleport or invented successful herding.

Record worker minutes, travel estimate, materials and unresolved work. Optional money conversion uses explicit
scenario rates with provenance; it is not a measured cost per head or a price decision.

### 4. Persist and explain the owner

One durable decision record should contain: simulation time, policy/version, observation references and age,
reason, alternatives/defer reason, requested action, request id, engine acknowledgement/operation id,
task result and follow-up deadline. Log waiting and escalation as well as successful actions.

Checkpoint the manager's knowledge, policy state/RNG, calendar, task/resource reservations and pending command
identities. Reconcile an ambiguous request against the engine before retrying; prefer existing operation
identities or an explicit idempotency contract. A DB transaction plus separate world checkpoint is not atomic
by assumption. The drill rollback audit already demonstrates why that boundary matters.

Human takeover pauses manager command creation, reconciles/cancels queued intentions, and preserves already
accepted engine work unless the human explicitly cancels it. In-progress physical tasks have explicit
cancelability and partial-result rules. Resume requires an explicit handback and fresh observation. The
manager never competes with the visitor or the engine's rotation executor for fence ownership.

## Candidate slices and gates

These are independently reviewable proposals, not amendments to the owner's work queue.

| Slice | Deliverable | Gate before expanding it |
|---|---|---|
| A — Observation and decision journal | Bounded observation contract, shadow policy that records intended actions, replayable journal | Same observations produce the same decisions even when hidden cow/fault state changes |
| B — Manage one rotation | Use existing saved paddocks, rotation/move operations and their results; pause/override | Complete a normal cycle; handle stale collars, missing lane/water knowledge and rejected requests without duplicate moves |
| C — Follow-up and field tasks | Availability, inspections, one genuine service action, task persistence | Outage is observed, checked and repaired with elapsed time; restart cannot duplicate work or heal prematurely |
| D — Grazing/weather response | Dated estimates, configurable response policy, forecast input | Paired runs against fixed rotation; future weather inaccessible; unknown inputs and model limits explicit |
| E — Ranch-year workload | Long runs with failures, variable availability and optional scenario costs | Short scenarios already pass; report distributions, uncertainty and unresolved work, with no unvalidated profitability claim |

I would prioritize A–C. They improve testing and the demo while making few claims about cattle production.
D depends on better resource/weather observations. E should consume reliable shorter scenarios rather than
become the first place management correctness is tested. Radio health and repair tasks can later reuse the
node identities/trace proposed in the radio/firmware audit.

## Evaluation to define before building

Use paired scenarios with frozen initial world, seeds, firmware, faults, observation rules and policy parameters.
Write expected actions and prohibited actions before the run. Keep known scripted stress scenarios unchanged.
Do not tune the world or cattle to help a manager finish moves; preserve the existing movement-choice rule.

| Scenario | Required evidence |
|---|---|
| Normal rotation with slow cows | One accepted transition at a time; next dwell begins from engine arrival; no fabricated arrival |
| Missing collar reports during a move | Policy records uncertainty and follows its review/escalation rule; no false all-clear |
| Missing lane or unverified water | Visible deferral/rejected-operation reason; no bypass or endless rapid command retry |
| Base outage versus one quiet collar | Checks reflect available observations and can initially be wrong; no direct hidden-fault lookup |
| Panel service with unavailable worker | Queue and time consumption are visible; energy recovery only follows completed physical service |
| Takeover while a request is in flight | Accepted result reconciled; no duplicate fence action; manager remains paused until handback |
| Crash before/after command or task completion | One logical action/effect after reconciliation; pending state remains explainable |
| Same reports, different hidden truth | Identical manager decisions until a new permitted observation distinguishes the worlds |
| Changed forecast or forage estimate | Policy records which dated evidence changed the choice; fixed-rotation comparator retained |

Report management interventions, labor/travel, alert-to-observation/action/resolution delays, move confirmations,
deferred decisions and reasons, unserved tasks, collar energy, and existing welfare/containment results.
Separate failures, false alarms, missed conditions and work merely postponed beyond the run. No single combined
score should reward reduced labor by hiding unresolved animals or overriding safety requirements.
Targets and numerical tolerances need a recorded pre-run choice; this report supplies no invented rancher norms.

## Evidence and validation limits

Source inspection and three controlled probes of the current FakeOwner only. The report does not demonstrate
a ranch-management policy, repair flow, full engine rotation or realistic labor/economics. No database, native
firmware, full Python suite or browser run was needed or claimed for this report-only change.

From the audited checkout, save the appendix as `/tmp/owner-probe.py`, then use the repository environment:

```sh
PYTHONPATH="$PWD/sim" .venv/bin/python /tmp/owner-probe.py
```

The probes use a minimal pasture and fake submit callback. A forced RNG selects the deliberate adversarial
shrink so the hidden-position dependency is isolated; no incidence or real-world behavior is inferred.

```python
from types import SimpleNamespace
import numpy as np
from opsim.scenario import FakeOwner

pasture = SimpleNamespace(width=500.0, height=400.0)
sent = []
def submit(rings, zone_w, active_from):
    sent.append((rings, active_from))
    return len(sent)

owner = FakeOwner(pasture, np.random.default_rng(7), move_days=1, edits_per_week=0)
owner.initial(0, submit)
owner.tick(86400, np.array([450.0, 460.0]), submit)
assert len(sent) == 2 and owner.front == 240.0
print(f"scheduled front={owner.front}; submissions={len(sent)}; no report/confirmation input")

class ShrinkRng:
    def random(self): return 0.0
    def choice(self, choices): return 'shrink_onto_animals'

fronts = []
for positions in ([200.0, 250.0, 300.0], [350.0, 400.0, 450.0]):
    owner = FakeOwner(pasture, ShrinkRng(), first_front=400)
    owner.initial(0, submit)
    owner.tick(60, np.array(positions), submit)
    fronts.append(owner.front)
assert fronts == [280.0, 430.0]
print(f"forced adversarial shrink: hidden positions change fronts to {fronts}")

owner = FakeOwner(pasture, np.random.default_rng(7), move_days=1, first_front=460, edits_per_week=0)
owner.initial(0, submit)
before = len(sent)
owner.tick(86400, np.array([450.0, 460.0]), submit)
assert len(sent) == before and owner.front == 460.0
print(f"field end: additional submissions={len(sent) - before}; front={owner.front}")
print(f"saved owner fields={sorted(owner.save_state())}")
```

Observed output:

```text
scheduled front=240.0; submissions=2; no report/confirmation input
forced adversarial shrink: hidden positions change fronts to [280.0, 430.0]
field end: additional submissions=0; front=460
saved owner fields=['exclusion', 'front', 'next_move']
```

