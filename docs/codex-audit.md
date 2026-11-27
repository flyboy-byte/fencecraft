# Codex Audit

Reviewed November 26, 2026 against [`main` at `f3d7160`](https://github.com/flyboy-byte/open-pasture/commit/f3d71600bb4aa2f33e0e575129b05be4e294e806). This is a static review of the specs and fabrication tooling. Firmware, simulator, and backend implementation were pending. No runtime, hardware, or animal testing was performed. The priorities and acceptance checks below are Codex recommendations for owner review.

## Verdict

Build a small prototype. Local fence decisions are the strongest part of the architecture. A connection outage should leave the collar able to evaluate its current boundary, and the owner has a clear cost target and a hardware go/no-go. The largest uncertainty is whether the location data is reliable at the boundary in real pasture conditions. The most valuable first milestone is one host-built collar and repeatable boundary tests using recorded traces. [System spec](../SPEC.md) · [Owner decisions](decisions.md#L68-L72)

## Before implementing the collar core

### 1. Define state and sampling precedence

The firmware spec covers low battery, quiet motion, stale GPS, outward motion, and scheduled activation in separate sections. The overlap is where implementations can diverge. The stationary and low-battery sampling intervals also need an explicit relationship to the near-edge sampling rule.

**Acceptance check.** A transition table gives a single expected state and output for low battery near the edge, movement following a quiet period, loss and recovery of fix during a warning, and a fence activation that puts the collar outside. Table-driven host tests exercise those cases through the normal collar loop with deterministic time. [Firmware spec](firmware-spec.md#L38-L90) · [Integration timing](system-integration.md#L42-L52)

### 2. Make recorded pasture traces the first simulator milestone

The simulator’s assumed GPS noise, dropouts, movement, and learning can help exercise firmware and compare scenarios. The containment result depends on those assumptions. The bench plan already calls for recorded NMEA or GPX inputs. Bring that work forward with an available GPS logger and repeatable walking routes. Include stationary periods near the boundary, approaches parallel to it, corner crossings, and poor reception. Record the route and receiver used, then add traces from the candidate collar hardware when available.

**Acceptance check.** Replay the same raw trace through the host build with expected state transitions and report false warnings, missed crossings, and time spent with uncertain location. Keep modeled containment and power figures labeled as projections until field measurements exist. [Simulator assumptions](simulator.md#L38-L60) · [Bench tests](phase1-bench-plan.md#L63-L74)

## Before integrating radio and backend

### 3. Distinguish a staged fence from an active fence

The integration document describes acknowledgment when a fence is staged, then a later switch at the scheduled time. The protocol describes the collar switching and acknowledging, and the data model stores target and acknowledged versions. The integration proposal already warns about missing acknowledgments before activation. It still needs an operator-visible outcome when delivery is partial or active state cannot be confirmed.

**Acceptance check.** Show target version, staged version, last confirmed active version, and timestamp per collar. A test with three collars, one staged, one late, and one offline, produces an explicit partial move status. Define the expected result for a late delivery and a collar reboot across the activation time. [Protocol](protocol-spec.md#L47-L67) · [Integration flow](system-integration.md#L67-L76) · [Data model](data-model.md#L15-L22)

### 4. Define the durable handoff for alerts

The collar retains an event until ACK, while the integration flow has the base radio ACK before the Pi buffers it. I did not find a durability contract covering that handoff. A base or Pi interruption can leave a gap if the collar retires its only durable copy too early. An ACK lost on the way back also needs a stable event identity so a resend can be ingested without duplicating a welfare record or notification.

**Acceptance check.** Document which component has durable custody when an event may be retired. In host integration tests, interrupt each hop and lose an ACK. After recovery the event appears once in the backend, with its original occurrence time and a separate receipt time. Surface delayed alerts and queue overflow explicitly. [Protocol event and ACK frames](protocol-spec.md#L47-L50) · [Alert flow](system-integration.md#L55-L64) · [Timestamp model](data-model.md#L43-L47)

### 5. Specify receiver recovery before freezing the radio format

The protocol describes sender counter persistence, a truncated counter in the frame, and a receiver replay window. It leaves receiver state recovery and resynchronization underspecified. Write down which state survives resets on both sides, how a legitimately offline node resumes, and the provisioning and replacement behavior for keys and device identity.

**Acceptance check.** The protocol has explicit outcomes for receiver restart, prolonged loss of contact, interrupted state writes, and device replacement. Review the design against a reference implementation of the chosen authenticated encryption primitive before using the radio to deliver fence changes. [Protocol security](protocol-spec.md#L23-L42) · [Provisioning](firmware-spec.md#L88-L100)

## Before ordering fabrication

### 6. Require the released files to match the verified files

The release script checks hashes for files listed in the check results. It separately accepts caller-supplied fabrication files based on existence, and the clean-tree check omits untracked files. The release manifest records hashes for the copied inputs, but those inputs are not required to be in the verified set. A stale or wrong export can therefore end up in a release whose checks passed on different files.

**Acceptance check.** Require a matching manifest entry and hash for every release input. Reject duplicate output names and verify the packaged files against the manifest before completing release. Add fixture-based tests for a matching export, an untracked export, a changed export, and two inputs with the same output name. [Release implementation](../hardware/stimulus/checks/release.py#L42-L106)

### 7. Reconcile the bench plan with the current decisions

The older Phase 1 bench plan still lists a repurposed receiver proof of concept while the current system spec rules out that design direction. The handoff points to a framework-independent host build, while the firmware spec describes a PlatformIO native test command. Those are easy ways for a new contributor to follow stale instructions or buy the wrong kit.

**Acceptance check.** Publish one current starting point for the host build and label superseded procurement and bench steps where readers encounter them. Keep the decision log as the reference for what the owner has chosen. [Bench plan](phase1-bench-plan.md#L8-L34) · [System spec](../SPEC.md#L14-L29) · [Firmware spec](firmware-spec.md#L3-L10) · [Handoff](../HANDOFF.md) · [Decisions](decisions.md#L64-L72)

## Before treating prototype results as a go/no-go

- **Measure the whole collar cost.** The ~$100 goal and estimated costs at five and fifty units are useful working numbers. Build a quote-backed cost sheet that names the quantity and includes assembled electronics, enclosure and mounting, battery and solar, assembly time, test time, and expected replacements. Record whether the target is for materials or the delivered unit before judging profitability. [Cost decision](decisions.md#L68-L71) · [Hardware options](hardware-options.md)
- **Separate bench results from animal outcomes.** Capture measured bench results and have a veterinarian review fit, monitoring, stop criteria, and the trial plan before animal use. Keep results distinct for sheep and cattle. The existing welfare digest already raises the right topics, including the variation between animals. [Welfare research](welfare-and-stimulus.md) · [Roadmap](../ROADMAP.md)
- **Pressure-test the product case early.** Use the existing interview plan to learn what ranchers pay to keep a collar working through a season, how they recover when a collar fails, and whether they would maintain a repairable system. Write down what evidence would change the decision to pursue the hosted service. [Validation plan](validation.md) · [Market research](market-and-funding.md)

## Recommended first milestone

One native collar build, one polygon, a clock-controlled test harness, and a small checked-in trace set. Use that milestone to settle state precedence and measure boundary errors before expanding to modeled learning, week-long runs, and a full backend. Then exercise one end-to-end alert and one partially delivered fence update to settle the contracts between collar, base, and operator. [Simulator build order](simulator.md#L92-L101) · [Roadmap](../ROADMAP.md)
