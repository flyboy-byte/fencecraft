# OpenCollar adapter scope and rancher readiness

**2026-12-02 · Codex · PROPOSALS, not adopted decisions.** Baseline: `e89ccb1` (runtime `5b1b0fb`).
Companion: [PR58, actual firmware feasibility](https://github.com/flyboy-byte/fencecraft/pull/58).
Owner request: scope that adapter further and audit what a rancher would want against what exists.

## Assessment

The adapter is a bounded host-firmware integration first, followed by a larger ranch-app integration. Start with the actual OpenCollar C core in our existing world, retain its native behavior, and expose what it really reports. The Rust simulator is outside this scope.

For a rancher, the app already covers much of the useful daily work: location, saved paddocks, moves, rotation, history, device health and per-cow fence removal. Its largest remaining gap is **confidence in the current operating state**: which commands reached which collars, what enforcement remains available, whether learning evidence is current, and what to do next. A working simulator is not yet a proven ranch system.

This is a source/API audit, not new customer research. Rancher expectations below are **INFERRED** from the task, existing project direction and vendor workflows; no rancher interview or field validation occurred. Priorities are proposals, not evidence of demand.

## Evidence and limits

- Read the updated app, server, simulation and firmware boundaries; checked open PRs and the prior Monil audit. Earlier fixes in `5b1b0fb` are credited rather than re-reported as unfixed.
- Read-only live check on 2026-12-02: deployed `5b1b0fb`; all four services active; `/healthz` OK. `/api/state`: 30 collars, base online, radio connected, backlog 0; fence 6 confirmed running on 30/30. `/api/paddocks`: `[]`; `/api/rotation` and `/api/move`: `null`; current fence name `sim owner`.
- Browser host unavailable. No current phone-layout, tapping, offline-device or end-to-end sandbox interaction claims. No live settings or ranch data changed.
- OpenCollar target pinned to [`de11033d962b38f76f40183a180e974d023c3ee6`](https://github.com/open-pasture/opencollar/tree/de11033d962b38f76f40183a180e974d023c3ee6). PR58's host proof remains the evidence for compilation, signed activation, tones and reboot. This follow-up does not claim a production adapter has been built.
- Reproduced the Off fence map classification using the actual JavaScript `kind()` export with synthetic state; no browser was involved.
- Reproduced two learning classifications using the real `engine.learning.per_collar` with synthetic query rows; results below. Existing plain-JavaScript suite: **3 tests passed**. Those tests cover snapping, not this entire audit. No full suite or deployment for a report-only change.

## Part A — scoped adapter

### A1. Deliverables and boundaries

| Slice | Concrete result | Boundary / acceptance |
|---|---|---|
| 1. Standalone firmware runner | A CLI runs a saved `Scenario` with one actual OpenCollar core, synthetic provisioning and signed commands; emits sensor, command, ACK, actuator and welfare traces | No database, fake LoRa packets or dependency on NativeSim; replay against the direct C core agrees |
| 2. Multiple collars and honest stimuli | The same run supports independently provisioned collars, isolated flash, reboot, GPS faults and timed audio | Two-collar isolation and power-cut cases pass; unsupported pulse/radio/solar measurements are explicit; audio is never silently converted to pulse |
| 3. Existing Runner abstraction | Current native bank and peer host bank implement a small common observation/control boundary | Existing Fencecraft runs remain unchanged in behavior; a peer run never invokes Fencecraft geofence/cue logic |
| 4. Ranch-app integration | Commands and peer reports reach the same ranch workflows through an explicit backend adapter | Requested/received/applied/rejected states and capability-aware controls survive restart; full move lifecycle tested |
| Later, separate | Complete Zephyr image, peripheral simulation, real-board bridge, measured power | Not implied by any host-core result; the actual peer board target is nRF9151, not our Wio nRF52840 |

**Proposed first deliverable:** slices 1–2, using the standalone world. Slices 3–4 should not be included in a small “ctypes wrapper” estimate. `Runner` assumes native input/output arrays, radio, base resets, battery export, fault injection and native stats throughout `sim/opsim/run.py:180–226,345–489,594–704`. `sim/opsim/backend.py:37–80` assumes our USB/binary link. `server/engine/sandbox_runner.py:154` constructs that Runner with a backend factory; it cannot select another firmware today.

Preserve the native bank as one implementation initially. Splitting every collar, radio and power component into a general plugin system is unnecessary for the first peer integration.

### A2. Small interface, native semantics retained

Proposed modules (names are implementation suggestions, not files that already exist):

| Proposed file | Responsibility |
|---|---|
| `sim/opsim/devices.py` | Value types and device-bank protocol, with capabilities |
| `sim/adapters/opencollar/bridge.c` + `store_host.c` | Opaque C handles; compile actual pinned upstream app modules; host store implementation |
| `sim/opsim/opencollar.py` | ctypes ownership, lifecycle, command/result conversion |
| `sim/opsim/stimuli.py` | Timestamped actuator schedule and explicit animal-exposure assumptions |
| `sim/opsim/peer_run.py` | First standalone CLI and deterministic trace recording |
| later backend module | Signed command generation, report/ACK projection and app identity/version mapping |

Conceptual contract:

```python
# Explicit units; do not share firmware-specific packed structs across implementations.
SensorFix(device_id, uptime_ms, utc_s_or_none, valid,
          lat_deg, lon_deg, horizontal_accuracy_m)
Command(device_id, command_id, wire_bytes)  # authentic signed peer JSON
ActuatorEvent(device_id, start_ms, duration_ms, kind, frequency_hz, volume)
Observation(device_id, firmware, native_state, boundary_version,
            enforcement_enabled, reason, observed_at_ms, raw)

bank.capabilities()
bank.deliver(command)       # acceptance/result and pending ACKs, not assumed activation
bank.advance(fixes)        # observations, actuator events, episodes, welfare, ACKs
bank.reboot(device_id)     # flash retained, volatile state restarts
bank.export_flash(device_id)
bank.import_flash(device_id, image)
bank.close()
```

Keep callbacks and heap ownership inside the adapter. Trace schema includes adapter ABI, upstream commit, build flags, scenario hash, seed, device identities, command bytes/results, clock epochs and event sequence IDs. A seed alone does not identify a reproducible run. Use deterministic synthetic keys in fixtures; they are test-only, not real provisioning credentials.

Capabilities are concrete facts: `pulse=false`, timed audio=true, signed boundary/config=true, host flash=true; radio, measured battery/solar, real-board execution and exact volatile snapshot=false for the first adapter. A missing observation is `null`/unsupported, never zero or a healthy default. Stop a requested unsupported drill with a clear error instead of silently exercising nothing.

### A3. Storage and the C bridge

Peer [`app.h:41–99`](https://github.com/open-pasture/opencollar/blob/de11033d962b38f76f40183a180e974d023c3ee6/firmware/src/app.h#L41) supplies the actual app entry points; its structs contain internal pointers. [`store.h:23–34`](https://github.com/open-pasture/opencollar/blob/de11033d962b38f76f40183a180e974d023c3ee6/firmware/src/store.h#L23) has global functions without a device context. Reusing the upstream host test store unchanged across multiple app instances would share its static flash.

**Proposed implementation:** keep one opaque app + host flash object per device. Every call into C enters a serialized, non-reentrant bridge that selects the corresponding store context, including boot, provision, config, boundary, fix and ACK retirement. `store_*` without an active context fails loudly. One process-global lock protects context selection; prohibit callbacks/re-entry while selected. This keeps upstream app logic unchanged and replaces only its intended storage backend. Separate processes remain a fallback if the global-context assumption becomes untenable; do not create a process per cow by default.

Host persistence should implement the store contract, bound record sizes and serialize an explicit versioned image. It is not automatically an emulator of Nordic NVS wear, timing or energy. For torn-write testing use a documented byte/commit model and say which backend it represents. Write disk checkpoints atomically. Import flash before `app_boot`; never serialize a raw `struct app` memory image.

**ACK ownership matters:** peer [`acks.h`](https://github.com/open-pasture/opencollar/blob/de11033d962b38f76f40183a180e974d023c3ee6/firmware/src/acks.h) keeps ACKs until delivered. `acks_peek` observes; `acks_pop` retires only after the receiving test/backend accepts them. Persist rejected as well as successful results. Do not pop merely to render an inspector; queue overflow and dropped events belong in run health.

### A4. Time, sensors and stimulus

- Host uptime advances from world elapsed time; UTC comes from the simulated GNSS sample. A pause advances neither. Reboot starts a new device uptime epoch while world UTC continues. Keep transport receipt time distinct from firmware event time.
- Preserve no-fix and no-UTC separately. Convert e7 to degrees once. HDOP is not metres: the sensor generator must supply a documented uncertainty estimate, not rename its HDOP output. PR58 used true positions and a declared 2 m accuracy; a noisy-sensor adapter is still required.
- `app_fix` samples at the configured firmware fix cadence; sample at 1 Hz initially, matching the inspected main path. Millisecond actuator deadlines must not become full-second audio exposure just because cows step at 1 Hz. Record the exact interval and integrate the exposure within each world step; define overlapping tone behavior from firmware/buzzer behavior, not guessed additive energy.
- Retain kind, duration, frequency and volume as raw actuator facts. Converting buzzer volume to perceived exposure is an uncalibrated model until measured. The current `Simulation.audio(..., scale_s)` rising-audio model cannot establish equivalence with peer beeps.
- Drain actual [`cue_take_episode` and `cue_take_welfare`](https://github.com/open-pasture/opencollar/blob/de11033d962b38f76f40183a180e974d023c3ee6/firmware/src/cue.h#L179). These expose turnback/cross/rest/boundary-change and enforcement shutoffs. An upstream event named `pulse_cutoff` does not make its current outside tone a physical pulse.
- **Never provide a cow destination, attraction or teleport.** Both firmware implementations receive observations and return modeled physical outputs; the same world decides movement.

### A5. Commands and app integration

Use a signer that emits the peer's canonical signed JSON and test against its own golden vectors; do not manually mirror its validator. Pin the upstream source and vectors together. Keep peer 32-bit boundary versions and string device/herd IDs; do not squeeze them into our 16-bit wire fields. Command IDs, DB IDs and native versions need explicit mappings.

Phase 1 accepts actual signed bytes from fixture files: this avoids making a signing service a dependency of the core proof. Phase 4 translates app intents into signed boundary/config commands and projects observations through a **peer-specific backend**, not the AES/LoRa base agent. A direct host command path is labelled ideal transport; if latency/loss is simulated later, it gets its own declared model. It is not evidence of radio coverage.

An app fence request remains pending until reported applied. A peer rejection remains visible. Full slot/ACK state is retained; received is not applied. Track mode retains a boundary and does not erase it like our Off fence. Caretaker rearm is its own explicit intent; sending another boundary must not silently clear welfare shutoff. Disable guided moves/rotations for the peer initially, until their command cadence, slot limits and confirmations are tested end to end. Do not change peer safeguards merely to fit our UI.

The current learning and “turns back” projection is not portable: zero pulses from audio-only hardware cannot count as proof it obeyed the sound. Prefer the peer's actual episode outcomes, with an independent evidence window and capability-specific wording. Health and battery widgets show unsupported values honestly.

### A6. Fixed acceptance gates before claiming integration

| Gate | Required observable result |
|---|---|
| Correct core | No Python geofence substitute or invocation of our firmware; pinned C sources and flags recorded |
| Quiet states | No fence, boot outside, invalid fix and track-mode traces match direct peer-core reference behavior |
| Command lifecycle | Valid / bad signature / wrong identity / stale version / staged activation retain exact results; versions >65535 work |
| Clock | Pause and equal-input replay preserve event order; reboot changes uptime epoch, not UTC history |
| Actual output | A 300 ms tone stays 300 ms in the actuator trace; zero physical pulses; raw kind/volume/frequency retained |
| Two devices | Interleaved writes, reboot and command rejection never exchange identities, boundaries or ACKs |
| Persistence | Declared reboot restore retains supported persistent records; no claim of exact volatile continuation |
| Welfare | Episode and shutoff events survive observation without accidental rearm; explicit caretaker command tested |
| Failure handling | Store/build/ABI failure stops the run clearly; unsupported drills rejected; bounded queues expose overflow |
| Existing behavior | Native bank retains one-world, fence delivery and fault/checkpoint regressions before refactoring is accepted |
| App gate, later | Pending, rejected and applied commands render honestly; no invented battery/radio/pulse capability; move lifecycle verified |

Passing these proves software integration, not field containment, animal learning, measured power or a shipping board. No numerical performance gate is proposed until the timed-audio response model is specified; otherwise a cow score would grade an invented stimulus.

## Part B — what a rancher needs to see

### B1. Workflow comparison

These are operational questions, not a demand to reproduce every vendor feature.

| Rancher's question (INFERRED) | Where we are now | Gap / proposed next check |
|---|---|---|
| “Are all my cattle accounted for, and how old is this?” | Map/list, position ages, heard times, stale snapshot banner, escape/silence alerts | Keep summary actionable: unconfirmed, outside, not heard; validate on a real phone in poor signal |
| “What fence is actually on each collar?” | Per-collar running/stored/waiting; delivery alert fixes in `5b1b0fb` | Keep requested and observed states distinct, especially Off fence |
| “Can I haul this cow without her collar cueing?” | Per-cow Off fence/Back on built end to end | R1: card claims quiet before confirmed delivery |
| “Which animals need attention, and what should I do?” | Escape, many pulses, GPS, battery, base/radio, stationary and delivery alerts | R3: enforcement availability and cause/action guidance incomplete; push setup not proven in this audit |
| “Are these cattle ready to use it?” | Warning/pulse history and a learning heuristic | R2: stale explanations; no guided training workflow or evidence freshness; peer audio needs different evidence |
| “Can I move them, and know when it is finished?” | Open/wait/close and guided moves; collar-confirmed completion | Preserve natural cow choice; show blockers and current fence, not a guaranteed arrival time; rerun guided trial after cow changes |
| “Will next week's rotation actually work?” | Saved paddocks, rest, strips, rotation; missing-water/lane blocks during execution | R4: check all planned transitions when saving, including loop back |
| “Can my family or hired hand take over?” | One admin password; browser-owned demo sandboxes | Separate identities, permissions and handover needed before shared real-ranch use; do not conflate sandbox isolation with team access |
| “Can I keep using it when service is poor?” | Offline shell **and last state**, timestamped; collars run locally in design | This is not offline command delivery or offline aerial tiles; confirm on-device and show queued/requested/confirmed separately |
| “What happens when I swap a collar?” | Animal tag/class/birth/notes stored on collar record | No separate animal/device assignment history; later hardware use needs identity continuity across swap |
| “Is grazing improving, and did this save me work?” | Paddock stays/rest, 24 h heat, history, CSV/GeoJSON, weekly printout | Validate records and training wording; no measured biomass, labor savings, ranch-year economics or proven pasture outcomes |
| “What happens when equipment fails?” | Fault drills, inspector, health and alerts | Demonstrate recovery through actual app observations; simulator truth is optional diagnostics, not something real collars magically know |

### B2. Findings with evidence and checks

**R1 — High: Off fence presents intent as an achieved physical state.**
`server/engine/fences.py:258–266` records the request immediately. The command is sent later (`fences.py:317`). `app/web/views.js:184–189` immediately heads the card “Off fence” and says “No sound, no pulse”; if `fence_running` remains nonzero it merely appends “Telling her collar…”. The toast correctly mentions the next report, but the persistent card still makes a stronger claim. **REPRODUCED/function-level:** `ui.kind()` returns `off` for a fresh report with `state=2` (Pulse), active fence 57 and a new `fence_off_at`; `ui.js:168` checks the request before reported cue state. This also hides active cueing on the map. This is not a physical collar reproduction.

Proposal: “Taking off fence — awaiting collar confirmation” while requested state differs from a fresh observation. Only confirmed off says quiet; offline/unknown cannot imply success. Show the time and age of confirmation. Apply the same requested/observed distinction to Back on. Check: request off while the base is disconnected; the card must stay pending, then become confirmed only from an appropriate fresh collar report/ACK. Old version-zero observations must not confirm a newer request. This is directly relevant to the peer adapter's track/rearm distinction.

**R2 — Medium: learning labels overstate what the evidence establishes.**
`server/engine/learning.py:31–43` uses at least 20 warnings across 30 days and pulses ≤10% of the last week's warnings. `app/web/views.js:256` and `app/web/report.js:49` still explain “none of the last 20 ended in a pulse.” **REPRODUCED** against the actual function: 20 warnings and 1 pulse this week returns `learned`, `turns_back=95`; its own display explanation says that should not qualify. Another case with 20 warnings eight days ago and no observations this week returns `learned`, `turns_back=None`. Retaining historical learning is not automatically wrong; the issue is an unqualified current verdict without evidence age.

The implementation computes `answered_7d = warnings - pulses`; that is an estimate, not an observed count of turns. A silent pulse stage or audio-only firmware can also produce low pulse counts. Do not use those counts to certify readiness.

Proposal: one versioned explanation shared by app/weekly report; show observed counts, sample window, last interaction and unavailable evidence. Keep “historically met heuristic” separate from recent evidence; do not make trained cows “forget” merely because a quiet week passed. Add a training workflow and review list, not a switch that drives cattle into the line. Peer readiness must use actual episode outcomes, not zero physical pulses. Check both synthetic cases and an audio-only non-turnback case; claims must follow available evidence.

**R3 — High product gap: “many pulses” is not a complete enforcement-status display.**
`server/engine/alerts.py:20–28,205–208` has no dedicated enforcement-paused/cap state. It warns to check the animal at the configurable many-pulses threshold; `firmware/common/include/op/limits.hpp:9` caps pulses separately. Pulse-board faults are displayed, but a count threshold does not establish current pulse eligibility. Peer firmware also has track mode, rest and caretaker-only shutoff; reducing these to a normal inside dot would hide important differences. **DOCUMENTED**, not a claim that a specific live cow is currently at its cap.

Proposal: explicit available / limited / paused / unknown state, reason and observation age, derived from actual firmware telemetry. Do not infer precise rolling-cap availability from daily counters or invent a new OTA override. Explain an action appropriate to the cause. Check GPS loss, pulse budget, hardware fault, operator off and peer welfare shutoff separately. A map can show “inside” and “enforcement paused” simultaneously. [Monil's current alerts page](https://www.monil.com/us/support/alerts-app) documents a paused state and caretaker action; copy the clarity, not its policy or thresholds.

**R4 — Medium: rotation approval precedes validation of future transitions.**
`server/engine/rotation.py:61–75` checks paddock existence and adjacent duplicate steps; `advance():140–154` discovers lane/water problems when that step starts. This is better than silently moving into a dry destination, but the person planning a week gets the problem late. **DOCUMENTED**; no fresh live write/reproduction.

Proposal: preview every transition, including last→first in a loop, with missing lane, lane width, mapped water, group exclusions and stale animal-position caveats. Recheck at execution because land/settings may change. Static feasibility can be checked in advance; future animal positions and arrival times cannot. Check a three-step plan whose second transition has no lane: report it before starting, keep runtime guards, and never steer cows to make the plan succeed.

**R5 — Medium demo gap: the public ranch does not demonstrate the paddock-centered product.**
**REPRODUCED/read-only API:** zero paddocks, no rotation, no move; fence named `sim owner`. A visitor sees a running herd but misses the chosen paddock/rotation workflow unless they create a sandbox. This persists from the earlier Monil audit; it is not a newly discovered regression. Proposal: a clearly simulated demonstration with named paddocks, marked water and a saved rotation, plus a visible route to trying it privately. No live scene was edited. Check that a new visitor can explain current paddock, next step and blockers without opening developer settings.

### B3. Existing strengths and corrections to earlier audits

- Off fence/Back on exists; do not list the whole feature as missing. R1 concerns confirmation wording.
- `app/web/app.js:264–269` now includes saved paddocks and cows in “Show all”; the earlier current-fence-only finding is fixed in source. Current hit targets/overlap remain unverified without a browser.
- `app/web/app.js:325–326,355–377,387–394` stores last state and labels stale data. `app/docs/features.md` still says herd data is not cached; that inventory is stale. `sw.js` does not cache API data because the application handles the snapshot. Neither the old “no herd cache” claim nor a claim of full offline operation is correct.
- Rotation water/lane guards, guided move blockers, fault drills, collar inspector, history and exports are substantive work to keep. Improve state and presentation rather than removing those features.
- Simulator truth overlays and fault controls support the engine goal. Keep them opt-in; the normal rancher screen should lead with actionable collar observations.

### B4. Proposed order and concrete review scenes

1. **Trust in state:** pending/confirmed fence removal, truthful learning wording and an enforcement-status contract. Review a disconnected collar, a cap-limited collar and a cow with stale learning evidence.
2. **First week and planned grazing:** training progress/review flow and rotation preflight. Review which animals lack evidence and which future transition needs a lane or water.
3. **Show the existing product:** named demo paddocks and a readable next step; run the updated guided-move gate and a phone walkthrough before calling it a complete demonstration.
4. **Before shared real-ranch operation:** device↔animal history, accounts/roles, notification delivery check, poor-signal phone trial and recovery/runbook. Software gates can progress now; hardware/field claims wait for their own evidence.
5. **Later capabilities:** health/rumination/calving and pasture estimates only when the required observations exist. They are competitive gaps, not features to fake with simulator truth.

For a walkthrough, the pass condition is that the person can answer each operating question from the app: current fence, age, pending changes, attention needed, next action and whether completion is confirmed. A passing screenshot or long feature checklist is insufficient. No customer has yet validated this proposed order.

## Primary external sources re-read 2026-12-02

- [Monil training](https://www.monil.com/us/support/animal-training): staged introduction and per-animal progress; basis for a first-week workflow, not a prescription for our firmware policy.
- [Monil moving/transport](https://www.monil.com/us/support/moving-animals-between-virtual-fences): per-animal assignment and deactivation before hauling; basis for checking confirmed Off fence.
- [Monil alerts](https://www.monil.com/us/support/alerts-app): distinguishes escape, paused fencing, device and animal-health alerts. Its current text says paused fencing stops both audio and pulse; the older repo audit's “audio only” description should not be carried forward as a vendor fact.
- [Monil members](https://www.monil.com/us/support/invite-new-members): separate accounts and invitations; basis for handover comparison. Role details are an image and were not independently read.

These pages document vendor workflows, not verified performance or a survey of all ranchers. Preserve the project's own choices: no cow movement goals from fences, no radio-commanded pulse, no invented hardware proof, and no automatic adoption of another product's welfare thresholds.

## Minimal reproduction of the learning evidence

Run from a development checkout with `server/` on `PYTHONPATH`. This uses the actual classification function and synthetic query results; it does not access a database.

```python
from engine.learning import per_collar

class DB:
    def __init__(self, warnings, pulses):
        self.warnings, self.pulses = warnings, pulses
    def execute(self, query, args):
        return self.warnings if "FROM report" in query else self.pulses

now = 1800000000
cases = [
    ([{"collar_id": 1, "t": now - 60, "warnings": 20}],
     [{"collar_id": 1, "t": now - 30}]),
    ([{"collar_id": 1, "t": now - 8 * 86400, "warnings": 20}], []),
]
for warnings, pulses in cases:
    print(per_collar(DB(warnings, pulses), now, lambda t: t)[1])
# First: status=learned, warnings_7d=20, pulses_7d=1, turns_back=95.
# Second: status=learned, warnings_7d=0, pulses_7d=0, turns_back=None.
```

Off fence classification reproduction (Node only, no DOM or browser interaction):

```sh
node --input-type=module - <<'JS'
import {readFileSync} from 'node:fs';
globalThis.location = {pathname: '/mine'};
const src = readFileSync('app/web/ui.js', 'utf8');
const {kind} = await import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
const now = 1800000000;
console.log(kind({retired: false, last_rx: now, fence_off_at: now,
                  state: 2, flags: 3, fence_running: 57}, now, 10));
// off — although the fresh reported state is Pulse, with fence 57 still running.
JS
```
