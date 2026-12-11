# Radio expansion and firmware in the ranch simulator

Date: 2026-12-02. Author: Codex. Source: `799f991`.
Status: **PROPOSALS for the owner's larger plan**, not adopted decisions or implementation work.
Scope: own collar/base/repeater firmware, radio medium, and the same ranch scenarios running on simulated,
emulated and real devices. No product code, deployment, PLAN, ROADMAP, SPEC or decisions changed.

## Assessment

The useful expansion is a ranch network whose actual device firmware runs inside the world. It should answer:
where does another repeater help, how long does a fence update take to reach every collar, what happens when a
node fails, and what does that cost in battery and equipment? The current direct-link simulator cannot yet
answer those questions for relays.

Keep the existing bounded star-plus-repeaters direction as the first candidate. General mesh and moving
collar relays are separate options to evaluate, not prerequisites or silently adopted requirements.
The owner's request to expand the mesh side does not settle routing, key ownership or equipment choices.

The existing C++ core already controls GNSS power, fix intervals, reporting and wake deadlines. Expanding
firmware fidelity means exercising and completing those policies against hardware-shaped models, then running
the board build through the same scenarios. It does not require replacing them with Python policies.

## What exists

| Area | Verified source state | Limit on the claim |
|---|---|---|
| Collar/base behavior | Portable C++ core; same core linked into `libopsim`; host tests | Not a built Wio board image or hardware measurements |
| GNSS/scheduling | Core controls receiver on/off, near-fence continuous fixes, timeout/retry and wake deadlines | Host timing and modeled acquisition; not measured board sleep/interrupt behavior |
| Medium | Distance/path-loss, sampled shadowing, airtime, uplink capture/collisions, base busy, downlink window checks | One base, no repeater nodes; downlink interference incomplete |
| Delivery | Fence chunks/commit/confirmation; event ACK waits for Pi storage | Relay path scheduling and durable forwarding not implemented |
| Power/faults | Collar loads, battery/solar, modeled stimulus stage, GPS/base/panel/cell faults and CPU resets | Relay/base energy and board flash failures absent |
| Persistence | Collar NV and physical battery plus world checkpoint | Not an exact snapshot of native radio/firmware RAM and in-flight packets |

Sources: `firmware/CMakeLists.txt:13`, `firmware/common/src/collar.cpp:148`,
`firmware/common/src/collar.cpp:550`, `firmware/sim/sim.cpp:162`,
`firmware/common/src/base_radio.cpp:146`, `sim/opsim/state.py:18`, `firmware/README.md`.

## Findings and candidate additions

### R1 — Topology is hard-coded to a single base; repeater placement cannot be evaluated

**VERIFIED by source.** `firmware/sim/sim.cpp:162–179` owns one `BaseRadio`; uplinks target it at
`:206–222`, using distance from the origin. Downlinks target one collar at `:495–509`.
`firmware/sim/opsim.h:57–75` has no node/link/repeater API. `base_radio.cpp:143` always reports
zero in the USB "via repeater" field. The forwarding mode described in `firmware/docs/protocol-spec.md:6–7`
is unbuilt, rather than an existing mesh with a range setting to increase.

**Proposal:** named radio endpoints with positions and roles, placed through the same world part registry.
Separate medium delivery from the firmware's forwarding decisions. Start with a base, a fixed powered repeater
and collars; allow a bounded second hop only after one hop is verified. Include antenna/placement inputs and
persistent terrain obstruction as explicit, uncertain model inputs. A packet needs a received power at each
potential receiver, not just at its intended destination.

**How to check:** a fixed scenario with a collar outside direct coverage must fail direct delivery, succeed
through the placed repeater, fail again when it loses power, then recover without duplicating application
events. Replay with identical inputs and seed. No claim of physical coverage until field calibration.

### R2 — Downlink medium delivery skips interference checks

**REPRODUCED at medium level; not a live-ranch reproduction.** Uplinks inspect overlapping transmissions
and base busy at `firmware/sim/sim.cpp:270–282`; downlinks at `:283–288` inspect only received power and
start time in the receive window. There is no equivalent downlink collision or receiver-transmitting check.
This can overstate fence/ACK delivery as network traffic increases.

The isolated probe in the appendix calls the real `World::resolve()` with synthetic transmissions. A
downlink is queued both alone and alongside another overlapping uplink. It is also queued in a deliberately
constructed receiver-transmitting state. This establishes missing checks; it does not establish that all such
states are reachable through today's scheduler. Interferer power at the collar is not represented, so the
probe cannot calculate the physical probability of loss.

**Proposal:** receiver-specific interference, half-duplex state and reception progress shared by all node
roles. Define preamble acquisition, capture and RX timeout behavior explicitly. A frame that starts within
the window but ends after it currently succeeds too; whether that is correct depends on the chosen radio's
packet-in-progress behavior and must not be "fixed" from an arbitrary whole-frame-window assumption.

**How to check:** control delivery; equal/strong/weak interference at the receiver; own TX overlap; window
boundaries; overlapping relay transmissions. Assert the declared model's outcomes and drop reasons. Keep
the existing airtime function (`firmware/common/src/proto.cpp:140`) rather than introducing a second formula.

### R3 — Relay authentication and return timing need an explicit protocol contract

**REPRODUCED authentication constraint; existing scope confirmed, not a newly discovered security bug.**
`firmware/common/src/proto.cpp:39–58` authenticates the full header. Setting `F_REPEATED` after sealing a
frame makes `frame_open()` return -1. A relay cannot simply flip that flag without authentication material.
This is already identified in `base/docs/repeater-scope.md`; this audit verifies it against current code.

The collar opens RX 1,000 ms after its own TX ends for 500 ms (`collar.cpp:350`). The base schedules its
response from the received uplink end (`base_radio.cpp:148`). Added forwarding time changes the relationship
between those clocks. Repeater paths cannot safely be added by replaying direct-link timing unchanged.

**Proposal:** compare byte-preserving forwarding with an authenticated outer relay envelope. Document who
holds which key, origin authentication, relay identity, hop bounds, duplicate suppression, expiry, scheduling
and return-path metadata. Keep collar payload authentication intact. Size any envelope against the existing
64-byte frame limit; do not assume it fits without changing chunking or airtime. No key distribution choice
is made here.

**How to check:** direct and repeated copies produce one application event; one/two-hop windows and fence
bursts complete; loops and stale packets terminate; unknown senders cannot exhaust relay queues. A relay
receipt must not impersonate the existing Pi-stored event ACK. Include restart/counter tests from the
already merged counter-loss audit rather than counting them as new findings.

### R4 — Firmware policies exist, but the simulated board cannot validate the full shipping device

**VERIFIED by source; hardware accuracy UNKNOWN.** GNSS power control and retry policy already exist in
`collar.cpp:148–209`; `wake():550–579` supplies scheduling deadlines. Python supplies sensor observations
once per world second (`sim/opsim/run.py:370–390`); the simulated HAL gates their delivery by receiver power
and fixed hot/cold acquisition delays (`firmware/sim/sim.cpp:194–202`). The native scheduler advances in
10 ms steps (`:486–539`), while power uses named estimated loads (`:26–29`, `:522–538`).

**Proposal:** trace requested wake time versus actual wake, sensor sample/acquisition times, GNSS on/off,
radio state and energy by component. Add bounded acquisition variability, clock drift, interrupt/wake
latency and brownout profiles. Let firmware make decisions; the environment supplies measurements and
resource limits. Preserve independent GNSS errors and physical truth: firmware must never receive true cow
positions or future weather to improve its decisions.

**How to check:** the same near-line, idle, GPS-blocked, low-battery and reconnect scenarios produce expected
policy transitions and action traces. Vary acquisition and clock assumptions before quoting battery life.
Existing core tests passing does not prove board pinout, drivers, interrupt timing or power consumption.
`sim/docs/ranch-engine.md` already proposes native → emulated → real adapters; complete that route instead
of building a second firmware behavior model. The board framework remains an owner decision.

### R5 — Simulated flash always succeeds atomically

**VERIFIED model limitation, not a demonstrated hardware failure.** `CollarHal::nv_save()` returns void
(`firmware/common/include/op/hal.hpp:52`); the simulated implementation replaces a map value immediately
(`firmware/sim/sim.cpp:128–134`). It cannot exercise a torn write, exhausted flash, write delay or failed
durability. Firmware persists counters, config, fences and pulse history through that interface.

**Proposal:** define the persistence contract before the real board HAL: versioned records, integrity checks,
atomic replacement/recovery, handling storage failure, and bounded write frequency. Inject interruption and
failure at the simulated storage boundary, with separate retained flash and volatile MCU state. Preserve
the physical battery across CPU resets as today.

**How to check:** reset during counter reservation, fence commit, pulse-history save and config update.
Assert no counter reuse, no lost pulse budget and safe handling of invalid fence/storage. Exact paused-world
replay and a physical power-loss restart are different modes; save in-flight state for the former or label
the restart boundary for the latter. Existing checkpoint limitations are already documented, not new bugs.

### R6 — Rolling firmware/protocol compatibility is promised but not implemented

**REPRODUCED parser behavior; future compatibility gap.** `firmware/docs/protocol-spec.md:80` promises
current and previous version support at the base. `proto.hpp:10` defines version 1, and
`proto.cpp:28` accepts exactly that version. Probe header versions 0/1/2 produce false/true/false.
There is no claim that a meaningful previous production protocol already exists; this is a missing
rollout contract before the next format, especially a relay envelope.

**Proposal:** a firmware build/protocol/capability manifest per device and a compatibility matrix for collar,
relay, base-radio and server versions. Separate protocol compatibility from application fence-version
numbers. Test old collar/new base, new collar/old base, mixed relay versions, rollback and old NV records.
Unsupported capability must remain visible rather than look like success. Do not weaken authentication by
merely accepting more header numbers.

**How to check:** before introducing a second format, keep fixtures from the first and run both real
decoders against documented compatible combinations. For board image updates, start with a recoverable
local wired procedure; over-radio update, signing, interruption recovery and bandwidth are separate scopes.
`firmware/docs/firmware-update-scope.md` is existing research, not a working updater.

### R7 — Network observability needs per-path delivery and energy evidence

**VERIFIED by source.** `OpSimStats` (`firmware/sim/opsim.h:44–50`) aggregates up/down counts without
per-node paths, queue age or relay energy. `sim/opsim/run.py:693` calls summed transmission airtime divided
by elapsed time "channel_busy_fraction"; overlapping transmissions mean that measures offered airtime,
not the union of occupied intervals. The naming issue is also recorded in the weather/workflow audit.

**Proposal:** extend the flight recorder with frame identity, origin/forwarder, RX/TX times, receiver-specific
drop reason, queue/retry/expiry state, storage confirmation and energy. Report offered airtime separately
from occupied airtime and useful delivered traffic. Keep simulated truth separate from what the rancher
can actually know: last heard, confirmed fence version, pending update and reported relay health.

**How to check:** a scenario report explains why each collar has or has not confirmed an update. Adding a
repeater has measurable delivery, latency, energy and equipment consequences, with uncertainty ranges.
An outage must show stale observation, not turn "last known inside" into current containment certainty.

## Options for the owner's plan

These are suggested scopes and acceptance conditions, not edits to the work queue.

| Candidate | Concrete result | Evidence required before relying on it |
|---|---|---|
| Shared medium + trace | Endpoints, receiver-specific losses and replayable radio events | Direct-link baseline plus controlled interference/window cases |
| One fixed repeater | Real forwarding core runs in the same medium, powered as a world part | Dead-spot recovery, duplicate handling, end-to-end confirmation, restart and energy results |
| Bounded two-hop | Explicit scheduling, queue and hop limits | Simultaneous update load, partition/rejoin, failed node, loop/expiry cases |
| Firmware fidelity | Board-shaped sensor, clock, storage and power behavior | Policy/fault traces with assumption sweeps; then matching emulated/bench scenarios |
| Rolling versions | Device manifests and compatibility fixtures | Supported mixed fleet and rollback behavior, no unsafe migration |
| Moving collar relay experiment | Optional comparison against fixed repeaters | Measured added collar RX/TX energy, changing-neighbor delivery, load and latency at equal assumptions |

Suggested dependency: correct the medium/trace first; resolve relay envelope/timing before building
forwarding; prove one hop before two. Firmware timing/storage scenarios can proceed independently.
General mesh needs a defined ranch problem and a comparison with fixed repeaters; no routing framework is
selected here. Radio failure never disables valid local fence enforcement, and no radio message commands
a pulse. Network-aware firmware must not assign cow destinations.

Existing reuse leads were reviewed in `docs/research/prior-art-github.md` and
`docs/research/engine-prior-art-2026-12-01.md`. Reuse the repo's airtime/crypto/codec/core first. External
medium, emulation or driver candidates still need pinned versions, license review and compatibility checks;
no third-party code was imported and this audit makes no fresh verified claim about those projects.

## Validation and limits

- Fresh isolated CMake/Ninja host build from `799f991`: **42 tests, 0 failed checks**.
- Standalone scratch probe linked against that build's `libop_core.a`, including the unchanged simulated
  medium source: authenticated flag, parser versions and four controlled medium cases reproduced below.
- No full Python/database suite rerun: report-only changes; the complete source snapshot was tested in
  the separate [state/weather/workflow audit (PR #65)](https://github.com/flyboy-byte/fencecraft/pull/65).
- No RF traffic, board execution, physical coverage/energy measurement, firmware updater, production
  mutations or deployment. Medium probes are constructed states, not full-stack ranch experiments.

## Reproduce the native probes

From the audited checkout, build the firmware out of tree, save the following as `/tmp/radio-probe.cpp`,
then run (the source-path macro includes the current medium to exercise its internal resolver):

```sh
cmake -S firmware -B /tmp/fencecraft-radio-build -G Ninja
cmake --build /tmp/fencecraft-radio-build
/tmp/fencecraft-radio-build/op_tests
```

The complete compile invocation, allowing spaces in the checkout path:

```sh
c++ -std=c++17 "-DFENCECRAFT_SIM_SOURCE=\"$PWD/firmware/sim/sim.cpp\"" \
  -I firmware/common/include /tmp/radio-probe.cpp \
  /tmp/fencecraft-radio-build/libop_core.a -o /tmp/radio-probe
/tmp/radio-probe
```

```cpp
#include <cstdio>
#include FENCECRAFT_SIM_SOURCE

int main() {
  uint8_t zero[16] = {}, frame[kMaxFrame] = {}, plain[kMaxPayload] = {};
  Aes128 key; key.set_key(zero);
  FrameHeader header; header.type = MT_STATUS; header.net = 1; header.src = 1000; header.dst = 1;
  uint8_t payload[1] = {42};
  size_t len = frame_seal(key, header, 16, DIR_UP, payload, 1, frame);
  int before = frame_open(key, frame, len, 16, DIR_UP, plain);
  frame[0] ^= F_REPEATED;
  int after = frame_open(key, frame, len, 16, DIR_UP, plain);
  std::printf("authenticated repeated flag: before=%d after=%d\n", before, after);
  if (before != 1 || after != -1) return 1;
  frame[0] ^= F_REPEATED;
  for (int version : {0, 1, 2}) {
    frame[0] = uint8_t((version << 4) | (frame[0] & 15));
    FrameHeader read;
    bool accepted = header_read(frame, len, read);
    std::printf("header version %d: accepted=%d\n", version, accepted);
    if (accepted != (version == 1)) return 3;
  }
  for (int mode = 0; mode < 4; ++mode) {
    World w;
    w.base = std::make_unique<BaseRadio>(); w.base->init(1, 1, zero);
    w.hal.push_back(std::make_unique<SimHal>());
    auto& receiver = *w.hal[0];
    receiver.w = &w; receiver.rx_from = 100; receiver.rx_until = mode == 3 ? 150 : 300;
    receiver.tx_end = mode == 2 ? 250 : 0;
    Tx down{}; down.from = -1; down.to = 0; down.start = 100; down.end = 200;
    down.rssi = -90; down.len = 1; down.buf[0] = 42; w.air.push_back(down);
    if (mode == 1 || mode == 2) {
      Tx interference{}; interference.from = mode == 1 ? 1 : 0; interference.to = -1;
      interference.start = 100; interference.end = 250; interference.rssi = -80;
      // Both packets end before resolve; base is unavailable to avoid parsing the synthetic interferer.
      w.air.push_back(interference); w.P.base_down = 1;
    }
    w.resolve(300);
    const char* name[] = {"control", "overlapping_other_uplink", "receiver_transmitting", "ends_after_window"};
    std::printf("%s: down_rx_ok=%u queued=%zu\n", name[mode], w.st.down_rx_ok, receiver.rxq.size());
    if (w.st.down_rx_ok != 1 || receiver.rxq.size() != 1) return 2;
  }
}
```

Observed output:

```text
authenticated repeated flag: before=1 after=-1
header version 0: accepted=0
header version 1: accepted=1
header version 2: accepted=0
control: down_rx_ok=1 queued=1
overlapping_other_uplink: down_rx_ok=1 queued=1
receiver_transmitting: down_rx_ok=1 queued=1
ends_after_window: down_rx_ok=1 queued=1
```

