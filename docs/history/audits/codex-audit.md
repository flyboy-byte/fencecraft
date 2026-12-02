# Codex Audit

Reviewed November 26, 2026 against [`main` at `f3d7160`](https://github.com/flyboy-byte/open-pasture/commit/f3d71600bb4aa2f33e0e575129b05be4e294e806). This is a static review of the specs and fabrication tooling. Firmware, simulator, and backend implementation were pending. No runtime, hardware, or animal testing was performed. The priorities and acceptance checks below are Codex recommendations for owner review.

A follow-up checked [`main` at `b49d8fd`](https://github.com/flyboy-byte/open-pasture/commit/b49d8fdf63f27d98cf634b01bd814186ce23328c). The native firmware core and partial simulator now exist. The [handoff](../../../HANDOFF.md) says the implementation re-hashes reporting slots each interval, which addresses the fixed-slot concern in finding 12. The per-collar delivery metrics still apply. The backend and full simulator run were still listed as pending at that snapshot.

## Verdict

Build a small prototype. Local fence decisions are the strongest part of the architecture. A connection outage should leave the collar able to evaluate its current boundary, and the owner has a clear cost target and a hardware go/no-go. The largest uncertainty is whether the location data is reliable at the boundary in real pasture conditions. The most valuable first milestone is one host-built collar and repeatable boundary tests using recorded traces. [System spec](../../../SPEC.md) · [Owner decisions](../../decisions.md#L68-L72)

## Before implementing the collar core

### 1. Define state and sampling precedence

The firmware spec covers low battery, quiet motion, stale GPS, outward motion, and scheduled activation in separate sections. The overlap is where implementations can diverge. The stationary and low-battery sampling intervals also need an explicit relationship to the near-edge sampling rule.

**Acceptance check.** A transition table gives a single expected state and output for low battery near the edge, movement following a quiet period, loss and recovery of fix during a warning, and a fence activation that puts the collar outside. Table-driven host tests exercise those cases through the normal collar loop with deterministic time. [Firmware spec](../../../firmware/docs/firmware-spec.md#L38-L90) · [Integration timing](../../system-integration.md#L42-L52)

### 2. Make recorded pasture traces the first simulator milestone

The simulator’s assumed GPS noise, dropouts, movement, and learning can help exercise firmware and compare scenarios. The containment result depends on those assumptions. The bench plan already calls for recorded NMEA or GPX inputs. Bring that work forward with an available GPS logger and repeatable walking routes. Include stationary periods near the boundary, approaches parallel to it, corner crossings, and poor reception. Record the route and receiver used, then add traces from the candidate collar hardware when available.

**Acceptance check.** Replay the same raw trace through the host build with expected state transitions and report false warnings, missed crossings, and time spent with uncertain location. Keep modeled containment and power figures labeled as projections until field measurements exist. [Simulator assumptions](../../../sim/docs/simulator.md#L38-L60) · [Bench tests](../../../firmware/docs/phase1-bench-plan.md#L63-L74)

## Before integrating radio and backend

### 3. Distinguish a staged fence from an active fence

The integration document describes acknowledgment when a fence is staged, then a later switch at the scheduled time. The protocol describes the collar switching and acknowledging, and the data model stores target and acknowledged versions. The integration proposal already warns about missing acknowledgments before activation. It still needs an operator-visible outcome when delivery is partial or active state cannot be confirmed.

**Acceptance check.** Show target version, staged version, last confirmed active version, and timestamp per collar. A test with three collars, one staged, one late, and one offline, produces an explicit partial move status. Define the expected result for a late delivery and a collar reboot across the activation time. [Protocol](../../../firmware/docs/protocol-spec.md#L47-L67) · [Integration flow](../../system-integration.md#L67-L76) · [Data model](../../../server/docs/data-model.md#L15-L22)

### 4. Define the durable handoff for alerts

The collar retains an event until ACK, while the integration flow has the base radio ACK before the Pi buffers it. I did not find a durability contract covering that handoff. A base or Pi interruption can leave a gap if the collar retires its only durable copy too early. An ACK lost on the way back also needs a stable event identity so a resend can be ingested without duplicating a welfare record or notification.

**Acceptance check.** Document which component has durable custody when an event may be retired. In host integration tests, interrupt each hop and lose an ACK. After recovery the event appears once in the backend, with its original occurrence time and a separate receipt time. Surface delayed alerts and queue overflow explicitly. [Protocol event and ACK frames](../../../firmware/docs/protocol-spec.md#L47-L50) · [Alert flow](../../system-integration.md#L55-L64) · [Timestamp model](../../../server/docs/data-model.md#L43-L47)

### 5. Specify receiver recovery before freezing the radio format

The protocol describes sender counter persistence, a truncated counter in the frame, and a receiver replay window. It leaves receiver state recovery and resynchronization underspecified. Write down which state survives resets on both sides, how a legitimately offline node resumes, and the provisioning and replacement behavior for keys and device identity.

**Acceptance check.** The protocol has explicit outcomes for receiver restart, prolonged loss of contact, interrupted state writes, and device replacement. Review the design against a reference implementation of the chosen authenticated encryption primitive before using the radio to deliver fence changes. [Protocol security](../../../firmware/docs/protocol-spec.md#L23-L42) · [Provisioning](../../../firmware/docs/firmware-spec.md#L88-L100)

## Before ordering fabrication

### 6. Require the released files to match the verified files

The release script checks hashes for files listed in the check results. It separately accepts caller-supplied fabrication files based on existence, and the clean-tree check omits untracked files. The release manifest records hashes for the copied inputs, but those inputs are not required to be in the verified set. A stale or wrong export can therefore end up in a release whose checks passed on different files.

**Acceptance check.** Require a matching manifest entry and hash for every release input. Reject duplicate output names and verify the packaged files against the manifest before completing release. Add fixture-based tests for a matching export, an untracked export, a changed export, and two inputs with the same output name. [Release implementation](../../../hardware/stimulus/checks/release.py#L42-L106)

### 7. Reconcile the bench plan with the current decisions

The older Phase 1 bench plan still lists a repurposed receiver proof of concept while the current system spec rules out that design direction. The handoff points to a framework-independent host build, while the firmware spec describes a PlatformIO native test command. Those are easy ways for a new contributor to follow stale instructions or buy the wrong kit.

**Acceptance check.** Publish one current starting point for the host build and label superseded procurement and bench steps where readers encounter them. Keep the decision log as the reference for what the owner has chosen. [Bench plan](../../../firmware/docs/phase1-bench-plan.md#L8-L34) · [System spec](../../../SPEC.md#L14-L29) · [Firmware spec](../../../firmware/docs/firmware-spec.md#L3-L10) · [Handoff](../../../HANDOFF.md) · [Decisions](../../decisions.md#L64-L72)

## Before treating prototype results as a go/no-go

- **Measure the whole collar cost.** The ~$100 goal and estimated costs at five and fifty units are useful working numbers. Build a quote-backed cost sheet that names the quantity and includes assembled electronics, enclosure and mounting, battery and solar, assembly time, test time, and expected replacements. Record whether the target is for materials or the delivered unit before judging profitability. [Cost decision](../../decisions.md#L68-L71) · [Hardware options](../../../firmware/docs/hardware-options.md)
- **Separate bench results from animal outcomes.** Capture measured bench results and have a veterinarian review fit, monitoring, stop criteria, and the trial plan before animal use. Keep results distinct for sheep and cattle. The existing welfare digest already raises the right topics, including the variation between animals. [Welfare research](../../../hardware/docs/welfare-and-stimulus.md) · [Roadmap](../../../ROADMAP.md)
- **Pressure-test the product case early.** Use the existing interview plan to learn what ranchers pay to keep a collar working through a season, how they recover when a collar fails, and whether they would maintain a repairable system. Write down what evidence would change the decision to pursue the hosted service. [Validation plan](../../business/validation.md) · [Market research](../../research/market-and-funding.md)

## Public evidence and claims to revise

### 8. Narrow the claim about electrical stimulus hardware

The spec says no open livestock stimulus design exists. The project’s own prior-art table already lists a counterexample to the broader reading. The 2016 OpenFence project page describes a GPS livestock collar with audio and electrical cues and reports assembled prototype collar boards. Its IEEE Maker Project entry describes stereo audio, so the public descriptions differ in scope. Gallagher eShepherd also has published patent disclosures about wearable livestock stimulus hardware. This establishes prior public work, while the availability of a complete buildable package, its hardware license, and independent validation are separate questions. I did not verify a complete, permissively licensed and independently validated electrical stimulus assembly suitable for this project’s sheep and cattle variants. The Codeberg AgOpenCollar repository cited in the prior-art notes could not be independently inspected through the web search, so its hardware contents and licensing remain unverified here. [Current spec](../../../SPEC.md#L99-L101) · [Repository prior-art notes](../../research/prior-art-github.md) · [OpenFence project](https://hackaday.io/project/10725-openfence-digital-livestock-fencing) · [IEEE Maker Project](https://transmitter.ieee.org/makerproject/view/eee65) · [Gallagher wearable collar patent disclosure](https://patents.google.com/patent/WO2021016653A1/en)

**Suggested spec wording.** “Public livestock stimulus prototypes and patent disclosures exist. We have yet to verify a complete, openly licensed stimulus hardware package with validation for our target species and use.” Record separately for each candidate whether design files, firmware, license terms, and test evidence were verified.

### 9. Add a closer competitor and a second name collision

The public openpasture project at openpasture.dev describes self-hostable grazing software and an OpenCollar initiative with local geofence logic and a documented device protocol. It identifies its software as AGPL-3.0 and says the hardware license is undecided. The overlap includes repairability and operator control, so those features alone are a weaker differentiator than the current repo suggests. Compare what each project has shipped, which species it supports, and whether the radio and cost assumptions fit the ranch. Include this separate name collision before settling on a public name. [openpasture project](https://openpasture.dev/) · [OpenCollar overview](https://openpasture.dev/opencollar) · [Existing name collision](../../../README.md)

### 10. Qualify standards and commercial energy comparisons

IEC identifies 60335-2-76 as a standard for electric fence energizers that electrify or monitor fence wires. Its scope description gives no basis for inferring that a wearable prototype is safe because a nominal energy number falls below a fence-energizer limit. The repo also gives commercial pulse-energy figures without a measurement definition in the spec. The UK Animal Welfare Committee report presents different figures for a commercial system, which makes edition, collar model, and measurement basis important. The exact relationship between the repo figures and the report was not verified. Cite the specific manufacturer document and model, and identify whether each figure means stored energy, delivered energy under a stated test condition, or a published maximum. Keep the comparison separate from the evidence supporting animal use. [System spec](../../../SPEC.md#L19-L21) · [Welfare digest](../../../hardware/docs/welfare-and-stimulus.md) · [IEC scope](https://webstore.iec.ch/en/publication/60232) · [UK Animal Welfare Committee report](https://assets.publishing.service.gov.uk/media/633ed5038fa8f52a63d40a78/awc-opinion-virtual-fencing-221005.pdf)

### 11. Define where virtual fencing can be used and what happens when it fails

The repo proposes a physical fence for early trials and a buffer near water and gates. Carry those constraints into the operator workflow. An offline base, an escaped animal, and unreliable GPS each need an explicit operator response. The published welfare literature recommends physical exterior boundaries where animals could otherwise reach roads or public areas. The UK committee also says to keep essentials such as water and shade away from virtual boundaries because GPS can drift. [Current fence checks](../../../server/docs/data-model.md#L50-L52) · [Welfare research](https://pmc.ncbi.nlm.nih.gov/articles/PMC7940360/) · [Animal Welfare Committee opinion](https://www.gov.uk/government/publications/awc-opinion-on-the-welfare-implications-of-using-virtual-fencing-for-livestock/opinion-on-the-welfare-implications-of-using-virtual-fencing-to-contain-move-and-monitor-livestock)

**Acceptance check.** A trial checklist identifies the physical perimeter and access to water and shade, who responds when telemetry is stale or an animal escapes, how staff recover animals, and who can stop the trial. Track outcomes per animal alongside herd averages. The sheep study cited by the simulator does report that 19% of audio cues were followed by electrical stimulus in a small group. Use that as a study observation and vary the assumed response across simulation runs. [Sheep study](https://pmc.ncbi.nlm.nih.gov/articles/PMC5867519/) · [Simulator](../../../sim/docs/simulator.md#L38-L52)

## Additional fleet reliability checks

### 12. Measure per-collar coverage under slot contention

The proposed hash maps a given collar to the same reporting slot each interval. Collars that share a slot can repeatedly contend, despite the timing jitter. The headline airtime estimate covers routine STATUS traffic and does not establish per-collar delivery under correlated alerts, scheduled fence downloads, or repeater forwarding.

**Acceptance check.** Simulate a known same-slot pair and a herd reconnecting after an outage while a fence update is pending. Track the longest report gap per collar, tail alert latency, and missed activation deadlines. Use those results to decide whether fixed slot assignment needs a recovery mechanism. [Medium access and airtime estimate](../../../firmware/docs/protocol-spec.md#L15-L21) · [Airtime and fence delivery](../../../firmware/docs/protocol-spec.md#L60-L67)

### 13. Record events even when device time or position is unknown

The EVENT frame specifies GPS time and position even for GPS_LOST. The backend time model assumes GPS event time. A brief loss of fix may still leave a reliable clock, while a cold start can leave the collar with neither a verified time nor a fresh position. The format needs to represent each case explicitly.

**Acceptance check.** Distinguish occurrence time, receipt time, and their validity. Mark last-known positions with their age. Exercise a cold boot with no fix, a short dropout with a reliable clock, and a delayed upload. The map should show uncertainty and an old event should never make the device appear newly located. [EVENT frame](../../../firmware/docs/protocol-spec.md#L45-L54) · [Backend timestamps](../../../server/docs/data-model.md#L43-L47)

## Architecture judgment

| Design idea | Judgment | What would change the decision |
| --- | --- | --- |
| Collar owns the fence decision | Keep it. This removes connectivity from the control loop for the last valid fence. The integration claim that internet loss can never affect containment goes too far. Changes can be delayed and people can lose visibility when animals escape. | Test the last valid fence through loss of base and backhaul. Expose the active version and the age of telemetry to operators. [Integration](../../system-integration.md#L100-L124) |
| Simulator runs the production core | Keep it. Reusing the core makes state transitions and failure tests meaningful. A herd responding according to its programmed learning model provides weak evidence for actual containment. | Report invariant checks, recorded-trace results, and modeled outcomes separately. Test sensitivity to pessimistic assumptions and reserve absolute containment claims for field evidence. [Simulator](../../../sim/docs/simulator.md#L24-L60) |
| Own LoRa protocol | Plausible for local coverage and small frames. It also makes the project responsible for retries, durable delivery, provisioning, and diagnostics. The collar’s local decision loop does not depend on the transport choice. | Keep the transport interface narrow and settle the delivery contract before building repeaters. Measure per-collar report gaps and fence delivery on the ranch before treating the range and capacity assumptions as settled. [Protocol](../../../firmware/docs/protocol-spec.md#L3-L21) |
| One backend process and PostgreSQL/PostGIS | Sensible for a first site. Keeping a single process reduces components, but ingest, API, and background jobs now share a failure domain. Spatial validation and history give PostGIS a concrete job. | Test a slow history job and a temporary database outage while the base is ingesting. Verify bounded buffering and recovery before splitting services. [Backend proposal](../../../server/docs/backend-engine.md#L15-L46) |
| Same product on a Pi and in the cloud | Keep a shared data model and API. Prove a ranch-local deployment on the existing Pi first. The integration doc describes both local-first and cloud-front defaults, which imply different outage behavior. | Pick one reference deployment for the prototype and document which screens, alerts, and fence edits work during an internet outage. Add hosted deployment after that contract works. [Deployment alternatives](../../system-integration.md#L87-L117) |

## Medium-depth design follow-up

### 14. Prove a fence survives the map-to-collar round trip

The backend stores polygon and multipolygon geometry, the collar works in local east/north decimeters, and the transport carries signed 16-bit vertex deltas. A polygon that passes validation on the server can still change when projected and rounded. The specs leave the delta reference, coordinate range, and the handling of collapsed edges and holes open. CRC protects the received bytes. Geometry also needs validation in the coordinates the collar actually uses.

**Acceptance check.** Define a shared encoding contract and golden fixtures for a normal paddock, an exclusion, an edge that collapses during quantization, and a delta outside the supported range. Compare the map preview of the encoded geometry with the collar's classification at representative points. Keep the current fence if a candidate cannot be represented and validated. [Backend geometry](../../../server/docs/data-model.md#L15-L19) · [Fence validation](../../../server/docs/data-model.md#L49-L52) · [Collar geometry](../../../firmware/docs/firmware-spec.md#L35-L47) · [Wire format](../../../firmware/docs/protocol-spec.md#L45-L53)

## Recommended first milestone

One native collar build, one polygon, a clock-controlled test harness, and a small checked-in trace set. Use that milestone to settle state precedence and measure boundary errors before expanding to modeled learning, week-long runs, and a full backend. Then exercise one end-to-end alert and one partially delivered fence update to settle the contracts between collar, base, and operator. [Simulator build order](../../../sim/docs/simulator.md#L92-L101) · [Roadmap](../../../ROADMAP.md)
