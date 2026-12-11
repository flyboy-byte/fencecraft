# Shared cellular backhaul for Fencecraft

PROPOSED (Codex), 2026-12-11. Source baseline `0206f4b`. Physical coverage, whole-box power and carrier billing await measurement.

Use Wio + Linux as the reference for a first ranch. At a powered site, use existing Ethernet or broadband where practical and compare it with a supported LTE modem/router when independent connectivity matters. At a solar site, test LTE-M alongside ordinary LTE. Consider an embedded SX1262 + modem base when measured power savings materially reduce the panel, battery or installation burden. Compare the whole installation, including cabling and the antenna location.

## Keep radio timing and WAN recovery local

The collar runs its active fence locally. The base has about a second from uplink to the scheduled start of its downlink. The local agent commits an acknowledged event to SQLite before it authorizes the radio ACK. The engine later acknowledges an outbox sequence, allowing the agent to delete those rows. A WAN outage leaves local reception and event ACKs available while base power remains up. A power outage at the base shifts retention to the collar's own finite queue. A cloud-only packet forwarder shifts local reception processing across the WAN and loses this outage property. [Agent](../agent/core.py) · [Upload loop](../agent/main.py) · [Radio](../../firmware/common/src/base_radio.cpp)

A new server command generally has to reach the local base before a collar contact. After an outage, record the time from server intent to base receipt and from base receipt to the last collar's confirmation. Also observe what happens to commands cached before the outage. An already downloaded fence can become active on its own schedule while the WAN is unavailable.

## Workload to test

At 100 collars reporting every ten minutes, expect 14,400 routine reports per day. A representative 28-byte STATUS produced roughly 201 bytes as a JSON item, including the outer sequence and separators. Serialization varies with IDs, counters and signal metrics. This gives about 87 decimal MB per 30 days for report items alone. One POST body per report at 374 bytes each would give about 162 MB. Add HTTP/TLS/network overhead, events, downlinks, reconnects and empty heartbeats. The current idle timer alone permits roughly 5,760 empty requests per day, and the downlink WebSocket remains open. These figures describe shapes to measure, with carrier billing as a separate observation.

Three days at that cadence produces 43,200 rows and about 8.7 MB of report items. With a steady effective upload throughput of 25 kbps that payload takes about 46 minutes, or about 12 minutes at 100 kbps, excluding overhead and server processing. Record when the first fresh report appears during catch-up as well as when the last old row drains. At 500 collars the same outage would generate 216,000 routine rows and exceed the local routine backlog target, even before accounting for events. [Store and retention](../agent/store.py)

The arbiter for guided moves is local airtime and confirmation, even when the WAN is fast. The repo calculator at SF9/BW500 gives 1.3% offered airtime for routine STATUS from 100 collars. Its modeled one-minute move with a 20-corner update every two reports offers about 43% at 100 collars and 130% at 300, before retries. These are stress scenarios. A concentrator using the current 500 kHz standard channel still needs a deployment plan for that PHY. [Airtime model](../../tools/airtime.py) · [Gateway](../../firmware/gateway/README.md)

## Compare with the same traffic

| Option | Best fit | Discriminating result |
|---|---|---|
| Existing wired or Wi-Fi uplink | A powered site with a good route to the best radio location | Stable latency and outage recovery using infrastructure the ranch can service |
| LTE-M | Low-power stationary backhaul with supported carrier, bands and SIM | Whole-box draw while the real upload loop and downlink socket are active, with measured reconnect delays |
| LTE Cat-1 bis | Stationary backhaul where recovery, updates or modem integration favor ordinary LTE | Same-mast comparison under weak signal, with the actual module and single receive chain |
| NB-IoT | Scheduled uploads where availability and command latency permit them | Proof of the operating network, delivery timing and socket behavior with the intended modem and SIM |

Keep HTTPS and WebSocket for the first comparison. The existing HTTP response confirms ingestion. A transport change must preserve that acknowledgement and the ability to retry batches after a disconnect. Evaluate MQTT if device integration or measured overhead justifies the migration. For the direct cellular collar alternative, repeat the coverage and power comparison at collar height on animal routes. The shared mast is a different RF and energy case.

For an illustrative solar site with 2.5 peak sun-hours, 65% net charging efficiency, three days of storage and 80% usable battery, a 5 W average needs roughly 74 W of panel and 450 Wh nominal battery. A 1 W design gives approximately 15 W and 90 Wh. Both figures precede site-specific margins. Log watts and watt-hours at the whole-box supply, plus attach peaks. Radio, modem, host, converters and storage all count.

### First comparison

1. Use a representative periodic workload and an event arriving during backfill. Record workload, modem, supported carrier/bands, antenna, location, signal, traffic counters, billing counters and application receipts.
2. Drop WAN while keeping the base powered. Restore it with queued traffic. Record first fresh report, upload completion and new downlink receipt separately.
3. Repeat after cutting base power. Record boot-to-radio-ready, event recovery and any dropped records. Repeat both cases under weak signal.
4. Choose from coverage, command delivery, recovery and installation cost. A cheaper SIM or a smaller modem spec cannot settle those questions in isolation.

Public sources checked 2026-12-11. AT&T describes U.S. LTE-M and lists NB-IoT availability outside the U.S. Zephyr lists the Walter reference board's LTE-M/NB-IoT modem. Quectel documents the EG916Q-GL M.2 Cat-1 bis module. Hologram lists self-service rates of $1 per active SIM and $0.03/MB, so 100–250 MB would be about $4–$8.50/month before other charges. Verify carrier, exact module and plan eligibility. [AT&T](https://www.business.att.com/products/lpwa.html) · [Zephyr](https://docs.zephyrproject.org/latest/boards/dptechnics/walter/doc/index.html) · [Quectel](https://www.quectel.com/product/lte-eg916q-gl/) · [Hologram](https://www.hologram.io/pricing)
