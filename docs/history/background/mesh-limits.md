# Meshtastic and LoRa limits for a herd (research digest, 2026-11-26)

> **Note (2026-11-26):** Written before decision #22 (own firmware and protocol, not Meshtastic). Meshtastic content here is background only. Current specs: SPEC.md, firmware/docs/firmware-spec.md, firmware/docs/protocol-spec.md.


## Key constraints
- LoRa capacity comes from airtime, not node count. GPS beacons, telemetry and channel chatter can saturate airtime before any hard node limit (simeononsecurity comparison guide).
- Meshtastic has high latency and strict airtime limits. Each extra node, hop and broadcast raises congestion risk (dev.to "How to build reliable Meshtastic networks").
- By default Meshtastic sends few position updates to save battery and airtime; position packets share priority with node-info packets unless you change settings (Xebia Doomtenna update).
- US 915 MHz has no hard regional duty cycle, but you are still airtime-limited and Part 15 rules apply. EU 868 MHz has a 1-10% duty cycle (sub-band dependent).
- Faster modem presets (MediumFast, ShortFast etc.) shorten airtime per message but reduce range (Meshtastic blog). Choose by terrain.
- Tracking nodes can sleep between reports. A resilient network separates a few deliberate coverage nodes (routers) from low-duty-cycle edge trackers (Hackster/OpenELAB).
- A TTN forum estimate (not authoritative) puts trouble around a few hundred nodes sending at 1% duty cycle on a single gateway.

## Implications
1. Fence decision runs on the collar. Mesh carries: periodic position (every 5-15 min is plenty), alerts (escape state, low battery, strap-off), config and boundary updates.
2. Boundary updates are rare and small if you send polygons compactly (delta-encode, or send only a version and fetch via gateway).
3. Herd size: a 50-300 head herd at 10-minute fixes is likely fine. A burst of simultaneous alerts (storm, predator) is the stress case. Test it.
4. Prefer a purpose-built message layer over general chat features: priority queue for alerts, no node-info spam, no DMs.
5. Gateway placement and antenna height matter more than collar radio power. Plan for at least one solar-powered router on high ground.
6. Decide early: use stock Meshtastic with custom modules, fork the firmware, or build a Meshtastic-compatible layer. Forking means GPL-3 obligations and tracking upstream changes.

## Known real-world uses
- Community reports of herd tracking with Meshtastic, including about twenty solar GPS nodes worn by cows, with BLE beacons on the rest of the herd (Lemmy thread).
- Academic proposal on LoRa and Meshtastic herd monitoring (ama-science.org proceedings, German).
- LoRaWAN tracker demos (SenseCAP T1000) show 3.5 km links on pasture (TTN community).

## To measure on the bench
- Packets per hour at a given preset with N simulated nodes.
- Time to deliver an alert across 1-3 hops.
- Real GPS fix energy at 1, 5 and 15 minute intervals.
- Battery use of the radio in sleep mode with listen windows.
