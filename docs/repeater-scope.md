# Repeater hop: scope of what is unknown (2026-11-27)

Status: **PROPOSED** (Claude). Scoping only: it marks the area, what is missing, and where to get it. It designs nothing and
changes no rule. Arithmetic marked *(est.)* uses assumed turnaround times and is for sizing, not a spec.

**Why this item:** the repeater is the one radio feature the plan relies on ("star + 1-2 repeater hops", SPEC.md, decision #24, PROPOSED)
that has no code, no spec text beyond three lines, and no test. A dead spot on a real ranch is likely, so it will be asked for.

## 1. What the repo has now
- Topology line in `protocol-spec.md` section 1; the `repeated` flag in the header; a "via repeater" byte in the USB uplink message that is always 0.
- Hardware idea: SenseCAP Solar Node P1 running our firmware in repeater mode, about $90, "only where the range test shows a dead spot" (hardware-architecture section 8).
- Power sizing: about 6 to 8 mA continuous, "always listening" (electrical-architecture section 7, marked inferred).
- Airtime: about 2.8% channel use for 100 head with one hop vs 1.4% without.
- Test T5 (range and delivery) is written but not run.

## 2. Findings from reading the code against the spec
1. **The `repeated` flag cannot be set by a repeater without the key.** The whole 14-byte header, including the flags byte, is the
   authenticated data in AES-CCM (`proto.cpp`, lines 43 to 57). Changing the flag breaks the tag. A keyless repeater can only
   forward bytes unchanged. So the spec says the header is authenticated *and* that repeaters mark frames; both cannot hold.
2. **A keyless repeater cannot tell good frames from junk.** Collar keys come from the ranch master key held by the server and base
   radio only. A repeater that forwards everything on the network ID lets a neighbour burn airtime; one that checks needs a key or a
   filter list. Which of these is wanted is open.
3. **The downlink would arrive before the collar's window.** The collar listens for 500 ms starting 1 s after its uplink.
   With 82 ms frames and 20 ms turnarounds *(est.)*, the round trip collar to repeater to base and back finishes about 390 ms after the uplink starts,
   long before the window opens at about 1.08 s. The repeater would have to hold and re-time the last hop. A fence burst (about 7 chunks, 0.6 s) crossing two hops is
   about 1.2 s *(est.)*, more than one window unless `more` extends it, which the collar already supports.
4. **The base cannot tell which path to answer on.** If a collar is in range of both base and repeater, the base hears it twice. The counter check drops the second copy,
   but the collar may get two acks, or none via the path it listens on. The "via repeater" byte exists but nothing fills it.
5. **Repeater transmissions land on collar slots.** Collars pick `slot = hash(id) mod N`, but a repeater's forward has no slot of its own, so it can collide with a collar uplink at the base. The simulator can measure this.

## 3. How the standard LoRaWAN Relay (TS011) handles the same problem
Facts from the TTN guide and Semtech white paper; numbers not given are marked *not stated*.
- Relay sleeps and scans with channel-activity detection; the end device sends a **wake-on-radio frame** with a preamble up to 1 s first. Reported scan cost: about 3 to 6 ms of wake per second.
- One relay serves **up to 16** end devices. Hop limit: *not stated*. Battery life: *not stated*. Added latency: *not stated*.
- The relay prepends **6 bytes of metadata** and sends the frame onward as its own; the server de-duplicates.
- The relay uses a **separate key** for its wake frames, so the device's session keys are not exposed to it. This is the standard's answer to finding 2.
- Requires an SX126x-class radio and a TCXO. US915 relay channels are fixed at 500 kHz and SF10.
- **What this suggests for us (not a decision):** our repeater is solar and can listen all the time, so the wake-on-radio part is not needed and collars need no long preambles.
  The re-wrapping and separate-key part is worth copying in some form.

## 4. Info still missing, and where to get it
| Unknown | Why it matters | Where to get it |
|---|---|---|
| How far SF8/BW250 reaches on the real pasture, and where dead spots are | Decides whether any repeater is needed (ROADMAP assumes 2 to 5 km, "only if a dead spot shows up") | T5 range test; until then, the simulator's path-loss model |
| Real turnaround time of the SX1262 + board (receive to transmit) | Finding 3 depends on it | Bench measurement on the chosen board |
| Whether one repeater serves enough collars in a dead spot (the count per repeater) | Sets repeater count and cost | Simulator, then T5. TS011 gives 16 per relay but for LoRaWAN devices, not ours |
| Repeater power in always-listen mode | Inferred 6 to 8 mA is not measured | Bench with the SenseCAP P1 or the chosen board |
| Whether the radio parameters change (BW500 / SF9) | Changes airtime per frame and so every number above | Decision on parameters; FCC question in `docs/lora-network-scope.md` |
| Whether a repeater may hold keys | Security tradeoff: more exposure on a lost repeater vs filtering junk | Owner and key-design review (decision #38 area) |

## 5. Suggested order for the next steps (PROPOSED, none started)
1. Resolve findings 1 and 2 on paper first (the header and key question), since the answer changes the frame format.
2. Add a repeater hop and a repeater-to-base path to `firmware/sim`; measure delivery, latency and collisions with and without it.
3. Only then write the forwarding rules into `protocol-spec.md` and run T5 with a real repeater.

## Out of scope here
Collar-to-collar relay, general mesh, and extra node types (see `docs/lora-network-scope.md`); any change to the pulse or fence rules.

## Sources
LoRa Alliance TS011-1.0.0: https://resources.lora-alliance.org/home/ts011-1-0-0-relay ·
The Things Network relay guide: https://www.thethingsnetwork.org/docs/lorawan/lorawan-relay/ ·
Semtech relay white paper: https://info.semtech.com/hubfs/LoRa-Basics%20Modem%20Relay%20A%20Low-Cost%20Battery%20Powered%20Network%20Extender-Whitepaper-F.pdf ·
In the repo: `firmware/common/src/proto.cpp`, `firmware/common/src/base_radio.cpp`, `docs/protocol-spec.md`, `docs/electrical-architecture.md`, `docs/hardware-architecture.md`.
