# Repeater hop: scope of what is unknown (2026-11-27)

Status: **PROPOSED** (Claude). Scoping only: it marks the area, what is missing, and where to get it. It designs nothing and
changes no rule. Arithmetic marked *(est.)* uses assumed turnaround times and is for sizing, not a spec.

**Why this item:** the repeater is the one radio feature the plan relies on ("star + 1-2 repeater hops", SPEC.md, decision #24, PROPOSED)
that has no code, no spec text beyond three lines, and no test. A dead spot on a real ranch is likely, so it will be asked for.

## Fixed-route timing experiment (2026-12-15)

Codex, PRs #150, #154, #155. A timing model, not a radio test. Overview: [base-options.md](base-options.md)

Use `python tools/relay_timing.py` for a 64-corner fence or add `--downlink ack` for a stored event confirmation.
Use `--sf 8`, `--ready-ms 1200` or `--outage-link 2 --outage-direction down` to vary those assumptions.
The model serializes each frame through the chain before the base starts the next, so a half-duplex relay can receive
each frame. The base's first transmission can follow its current wait from base receipt or be scheduled so the last hop
starts just after the collar opens RX. In both cases the model requires the full frame to arrive before the collar closes RX.
It uses the existing LoRa airtime calculator, fence frame sizing and receive windows. The channel is otherwise idle.

| SF9/BW500, 20 ms turnaround | First fence frame starts at collar, current base wait | Full exchange TX time with aligned timing |
|---|---:|---:|
| Direct | 1,020 ms | 781 ms |
| One relay | 1,266 ms | 1,902 ms |
| Two relays | 1,512 ms, misses | 2,853 ms |

Times start at the collar uplink's end. A short event ACK through two relays starts at 1,400 ms under the current base wait
and fits the 1,500 ms close. A full fence would still fail, so an ACK-only bench check would miss this problem.
With aligned timing the modeled first frame starts at 1,020 ms for each path and each fence frame fits. This budget
covers the triggering uplink and the downlink burst. A later collar fence ACK requires another uplink. The proposed
16-byte outer overhead makes the largest frame in this fence exchange 78 bytes versus the current 64-byte buffer.
Test alternate envelope sizes before choosing a radio frame format. That overhead is a sizing input.

Before firmware integration, pick how the base learns the collar-relative timing and selects the return route. A first
implementation can provision one route per collar. Keep the inner authenticated frame intact, and evaluate a separate hop
credential so a relay can reject unauthenticated traffic without holding a collar key. Each authorized hop can verify its
expected sender, receiver and direction, and enforce a bounded replay window and transmit budget. Verify what happens
after a relay or base restarts, and ensure an alternate received copy of the same uplink cannot open a second downlink burst.
The existing rule for an event ACK stays tied to durable storage at the base. An ACK that misses its deadline waits for
the next uplink.

Next verification should add overlapping collar traffic and relay turnaround measurements to the existing radio sim. On
hardware, compare an elevated direct link first. A complete two-relay bench chain needs four radios and should verify a
full fence transfer, the return ACK, a broken link in each direction, and recovery. Check the model with
`python -m unittest discover -s tests -p test_relay_timing.py`.

### Replay a known occupied slot

`python tools/relay_timing.py --busy 850:900` introduces one same-channel transmission, audible on every hop in
the model. The aligned two-relay route starts its first hop early and collides, even though a direct route is idle until
1,020 ms. `--reserve-downlink` holds the first complete hop train for the known interval. The first collar frame starts
at 1,166 ms and the fence fits. With `--busy 850:1290 --reserve-downlink`, the delay crosses the collar deadline.
This experiment reports airtime through the first failure. It models known reservations and worst-case overlap.
It does not estimate capture, hidden nodes, traffic load across the herd, or antenna range.

For a first four-radio test, configure one fixed path and log transmit start/end, receive start/end and per-hop sequence.
Use existing collars' frames as controlled competing traffic. Reproduce direct, one relay and two relays with the VPN or
cellular service disabled. Verify the first and last fence frames and the later return ACK from the collar.
Then add a second collar overlapping the relay route. Drop the late attempt and retry from a later collar uplink.
Reserve airtime by the complete hop train, including guard time, and cap repeat traffic per route before considering
automatic alternate paths.

An independently powered node such as the SenseCAP P1 family can serve as a hardware survey candidate. Its stock
Meshtastic firmware does not forward Fencecraft frames. Compare measured idle receive power, battery restart and
antenna placement before treating an integrated panel as adequate. At 915 MHz and two miles, 60% of the midpoint first
Fresnel zone is about 9.7 m. A collar at animal height makes pasture tests necessary even with an elevated fixed node.
[SenseCAP Solar Node overview](https://wiki.seeedstudio.com/meshtastic_solar_node/)

### Direct and relay copies of the same transmission

The base core regression `base_duplicate_path_does_not_reopen_the_event_ack_window` sends one authenticated
event twice with the same counter to represent direct-first delivery plus a later relay copy. The second copy
leaves the original receive window intact. Durable storage is still required before sending one ACK. A retry
with a new radio counter opens a new window. Keep this invariant when a relay envelope is added. It also explains
why a late alternate copy alone cannot recover a downlink over a failed direct return path. Route selection needs
its own authenticated metadata. The base replay guard should continue to act on the unchanged inner frame.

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
| Whether the radio parameters change (BW500 / SF9) | Changes airtime per frame and so every number above | Decision on parameters; FCC question in `firmware/docs/lora-network-scope.md` |
| Whether a repeater may hold keys | Security tradeoff: more exposure on a lost repeater vs filtering junk | Owner and key-design review (decision #38 area) |

## 5. Suggested order for the next steps (PROPOSED, none started)
1. Resolve findings 1 and 2 on paper first (the header and key question), since the answer changes the frame format.
2. Add a repeater hop and a repeater-to-base path to `firmware/sim`; measure delivery, latency and collisions with and without it.
3. Only then write the forwarding rules into `protocol-spec.md` and run T5 with a real repeater.

## Out of scope here
Collar-to-collar relay, general mesh, and extra node types (see `firmware/docs/lora-network-scope.md`); any change to the pulse or fence rules.

## Sources
LoRa Alliance TS011-1.0.0: https://resources.lora-alliance.org/home/ts011-1-0-0-relay ·
The Things Network relay guide: https://www.thethingsnetwork.org/docs/lorawan/lorawan-relay/ ·
Semtech relay white paper: https://info.semtech.com/hubfs/LoRa-Basics%20Modem%20Relay%20A%20Low-Cost%20Battery%20Powered%20Network%20Extender-Whitepaper-F.pdf ·
In the repo: `firmware/common/src/proto.cpp`, `firmware/common/src/base_radio.cpp`, `firmware/docs/protocol-spec.md`, `firmware/docs/electrical-architecture.md`, `firmware/docs/hardware-architecture.md`.

## Research pass 2 (2026-11-27): numbers from outside sources
Tags: **DOC** = datasheet/paper, **REP** = second-hand, **INF** = Claude's arithmetic. Several papers were read as excerpts only.

- **Radio listening cost (DOC).** Semtech lists the SX1262 at about 4.2 mA active receive (DC-DC), and an older brochure says 4.6 mA; a third-party SX1262 module lists 90 mA transmitting at +14 dBm. So the radio alone is 4.2 to 4.6 mA of the 6 to 8 mA "always listening" estimate in `electrical-architecture.md` (INF: that leaves 2 to 4 mA for the MCU and everything else; plausible, still unmeasured). Semtech also has an RX duty-cycle mode (AN1200.36); a repeater that knew when collars transmit could use it, which ties it to the slot question (see the slot-timing scope).
- **A repeater that transmits cannot receive (DOC, simulation).** Papers on LoRa relays with one radio note the relay is deaf while it sends, and with several nodes this adds collisions and losses. Our repeater with one SX1262 has the same limit. Not measured for our parameters.
- **Hop delay (REP, small indoor test).** One Indonesian study found about 100 ms of delay per hop gave the best delivery and round-trip time. Our guard time is a separate unknown; this is a rough anchor only.
- **Multi-hop gain is mostly simulated (DOC).** A 2025 paper reports packet delivery for nodes beyond 5.8 km rising from 40.2% to 73.78% with a mesh layer in an ns-3 simulation. The same paper says there is no standardised, commercial multi-hop LoRa network. Another model paper says duty-cycle limits make buffering at relays hurt delivery in dense networks; that limit is a European rule and does not apply to US915, where the FCC dwell rules matter only if we hop channels (see `lora-network-scope.md`).
- **Field range varies wildly (DOC).**
  - Line-of-sight links of 18 to 24 km were reported in an Italian rural test, but that was **2.4 GHz** LoRa, not 915 MHz.
  - A review cites about 10 km line of sight at the highest spreading factor with over 80% delivery, and 1.7 to 2.5 km as a "longest reliable range" in other tests.
  - In an orchard with 3 to 4 m trees, SF8 delivery fell from 100% at 20 m to 52% at 40 m, and SF10 reached 45% at 80 m (a small test; power and antenna not given in the excerpt).
  - Mozambique farmland, 1 to 5 km with terrain and vegetation: the paper reports RSSI, SNR and delivery against distance and altitude (numbers not read).
  - **None of these has a collar-height antenna on an animal.** That is the case that decides whether repeaters are needed (INF).
- **A New Mexico ranch test exists (REP).** A 2020 trial in southwest New Mexico ran a LoRaWAN system for three months with 43 GPS trackers on beef cows plus a rain gauge and a trough sensor; one 915 MHz gateway used a high-gain antenna on a 30 m cable at a feed-mill tower (NMSU/USDA paper). The page that has coverage and delivery numbers would not load for me, so those are **not read**; worth reading in full before T5.

Additional unknowns: coverage and delivery numbers from the NM trial (get the paper); whether a collar at ground level on a sheep meets a link budget at SF8/BW250 beyond 2 km (T5).

Pass 2 sources: https://www.semtech.com/products/wireless-rf/lora-connect/sx1262 · https://www.semtech.com/uploads/common/LoRa_products_sx126x.pdf · https://www.mouser.com/datasheet/2/743/LPRS_11172023_eRIC_SX1262_HCI_DS_v1-3367738.pdf · https://arxiv.org/pdf/1811.06345 · https://arxiv.org/pdf/1811.05386 · https://journal.unnes.ac.id/nju/sji/article/download/21855/pdf · https://mdpi.com/1424-8220/25/5/1602 · https://repositorio.usp.br/directbitstream/478be5aa-3727-40bb-94b9-82de902ca333/make_or_break.pdf · https://iris.polito.it/retrieve/handle/11583/3002351/929312 · https://www.mdpi.com/2624-831X/6/1/2 · https://www.mdpi.com/1424-8220/25/19/6027 · https://pmc.ncbi.nlm.nih.gov/articles/PMC10451644 · https://pure.sruc.ac.uk/en/publications/deployment-of-a-lora-wan-near-real-time-precision-ranching-system/
