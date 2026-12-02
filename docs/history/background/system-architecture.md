# System architecture: collars, base station, data flow, backend (draft 2026-11-26)

> **Note (2026-11-26):** Written before decision #22 (own firmware and protocol, not Meshtastic). Meshtastic content here is background only. Current specs: SPEC.md, firmware/docs/firmware-spec.md, firmware/docs/protocol-spec.md.


Owner direction: small LoRa + MCU boards (LilyGO style), GPS on board preferred, FCC-certified where possible. Base station on a Raspberry Pi 4/5 with home internet or Starlink. Focus on bandwidth, data flow through nodes, and backend automation. Delivery/shipping not considered until more is locked in.

## 1. Collar radio options (small MCU + LoRa + GPS)
| Board | MCU | GPS | FCC | Notes |
|---|---|---|---|---|
| Heltec Wireless Tracker V1.1 | ESP32-S3 | UC6580 (multi-band) | Not confirmed | ~$33, cheapest dev option, ESP32 power draw is higher |
| LILYGO T-Beam Supreme | ESP32-S3 | L76K or u-blox MAX-M10S | Listed on LILYGO certifications page (type not verified) | ~$60, IMU, 18650 holder, bigger |
| Seeed Wio Tracker L1 | nRF52840 | L76K | FCC, CE listed on product page | Solar input, Grove port for buzzer/sensors; strong dev-collar candidate |
| SenseCAP T1000-E | nRF52840 | AG3335 | FCC ID Z4T-T1000-E | $39.90, sealed IP65, 700 mAh; tracking-only animals (no stimulus) |
| RAK WisMesh Tag | nRF52840 | yes | FCC and CE | Sealed tracker, tracking-only |
| RAK4631 WisBlock + GNSS module | nRF52840 | add-on | RAK4631 module certified | Lowest sleep current, modular |

Direction: develop on cheap ESP32 boards (Heltec) if cost wins; move the real collar to nRF52840 (Wio Tracker L1 or RAK4631) for battery life and an existing FCC grant. Sealed trackers (T1000-E, WisMesh Tag) are an option for "tracking-only" animals in a herd where not every animal needs a stimulus collar.

## 2. Base station
- Raspberry Pi 4 or 5 running meshtasticd (Linux-native Meshtastic).
- Radio: RAK6421 WisMesh Pi HAT with RAK13300 (standard) or RAK13302 (high power) LoRa module. Avoid the Waveshare SX1262 HAT (Meshtastic docs: not recommended for deployment).
- Local services on the Pi: Mosquitto (MQTT), an ingest service, a local database buffer, and a watchdog.
- Backhaul: home internet, Starlink, or LTE. Store-and-forward: the Pi keeps everything locally and syncs when the link returns.
- Power: mains where available; otherwise solar plus battery sized for the Pi's draw (a Pi 5 needs real power; a Pi 4 or Zero 2 W is cheaper to run off-grid).
- Placement: high ground, antenna above obstructions. One base per ranch; add solar router nodes for coverage gaps.

## 3. Data flow
```
Collar (fence logic, logs) --LoRa--> [optional solar router] --LoRa--> Pi base (meshtasticd)
  -> local MQTT -> ingest -> local buffer DB
  -> internet (home / Starlink / LTE) -> server (hosted or self-hosted)
  -> database + API -> phone/web app, alerts

Downlink (rare, small): app -> server -> Pi -> mesh -> collar
  fence polygons (versioned), config, cue limits, OTA notices
```

Rule: the collar never waits for the network to make a fence decision.

## 4. What crosses the mesh (keep it small)
| Message | Direction | Size (payload) | Frequency |
|---|---|---|---|
| Position + status (lat/lon, battery, solar, fix quality, cue counters) | up | ~40-60 B | every 5-15 min; faster near boundary is optional |
| Activity summary (IMU: rest/graze/walk minutes) | up | ~20-40 B | every 15-60 min |
| Event / alert (escape, pulse fired, low battery, collar-off, GPS lost) | up | ~20-40 B | as they happen, priority |
| Fence update (polygon, compressed, versioned) | down | 100-500 B, may span packets | when moved; collar acks the version |
| Config / limits | down | small | rare |

Not sent over the mesh: raw IMU samples, full GPS logs. These stay on the collar and are pulled in bulk when the animal is near the base (or over BLE/Wi-Fi at the barn), or summarized.

## 5. Airtime budget (computed)
LoRa time on air for a 60-byte packet, US Meshtastic presets (BW 250 kHz, CR 4/5, 16-symbol preamble):
- LongFast (SF11): ~682 ms
- MediumFast (SF9): ~201 ms
- ShortFast (SF7): ~61 ms

Channel utilization from position packets alone (N collars, interval T, R extra relay hops):
| Herd | Interval | LongFast R=0 / R=1 | MediumFast R=0 / R=1 | ShortFast R=0 / R=1 |
|---|---|---|---|---|
| 25 | 5 min | 5.7% / 11.4% | 1.7% / 3.4% | 0.5% / 1.0% |
| 100 | 10 min | 11.4% / 22.7% | 3.4% / 6.7% | 1.0% / 2.0% |
| 100 | 5 min | 22.7% / 45.5% | 6.7% / 13.4% | 2.0% / 4.0% |
| 300 | 15 min | 22.7% / 45.5% | 6.7% / 13.4% | 2.0% / 4.0% |
| 300 | 5 min | 68.2% / 136% | 20.1% / 40.2% | 6.0% / 12.1% |

Multiply by ~1.5-2x for telemetry, events, node-info and retries. Keep total channel utilization roughly under 25%.

Takeaways:
1. LongFast does not scale past a few dozen collars at 5-minute reporting. Use MediumFast or ShortFast with routers placed for range.
2. Each relay hop adds a full copy of the airtime. Minimize hops: base station on high ground, few routers, hop limit 1-2.
3. 100 head at 10-minute reports on MediumFast with one relay is about 7% (about 10-15% with overhead): comfortable.
4. Disable stock chatter (frequent node-info broadcasts, default telemetry) on collars.
5. Consider multiple channels or frequency slots for very large herds (300+).

## 6. Backhaul budget
At ~400 bytes per message as JSON over MQTT:
- 25 head at 5 min: ~7,200 msgs/day, about 3 MB/day
- 100 head at 5 min: ~28,800 msgs/day, about 12 MB/day
- 300 head at 15 min: ~28,800 msgs/day, about 12 MB/day

Under 0.5 GB/month even for 300 head. Any home internet, Starlink or LTE plan covers it. Bandwidth is a LoRa problem, not an internet problem. Binary encoding (protobuf) would cut this by ~5x if LTE cost matters.

## 7. Backend and automation (proposal)
Stack (all open source, self-hostable):
- Ingest: Python service subscribing to MQTT (meshtastic Python library or raw protobuf decode)
- Database: PostgreSQL + PostGIS (geometry) + TimescaleDB (time series)
- API: FastAPI (REST + websockets for live map)
- App: web app first (map with Leaflet/MapLibre), installable on phones (PWA)
- Jobs: scheduler for grazing heat maps, days-since-grazed, daily summaries, battery trends
- Alerts: rules engine (escape, repeated pulses, collar-off, low battery, base offline) -> push / SMS / email
- Fence management: draw on map -> versioned polygon -> queued to base -> pushed to collars -> collar ack tracked
- Scheduled fence moves (remote shifting): fence schedules executed by the server, confirmed by collar acks
- Base station agent: health reporting, local buffer, remote config, update channel
- Deployment: Docker Compose for self-host; same stack for the hosted service

Automation goals:
- Zero-touch collar enrollment (scan/flash, auto-register to a ranch)
- Base station auto-provision from an SD image
- Fence changes propagate and confirm without manual steps
- Alerts and daily reports without anyone watching a screen

## 8. Open decisions
- Collar platform: ESP32 (cheap dev) vs nRF52840 (battery life, FCC grant)
- Preset: MediumFast vs ShortFast (depends on range tests)
- Report interval: 5 vs 10 vs 15 minutes (power vs map freshness)
- Bulk log retrieval method (mesh trickle vs BLE/Wi-Fi at barn)
- Hosted vs self-host first

## Sources
- Meshtastic docs: Linux-native hardware (meshtasticd), Linux hardware notes on Waveshare HAT
- RAKwireless WisMesh Pi HAT RAK6421 product page and quickstart
- Seeed Wio Tracker L1 product page (FCC, CE); SenseCAP T1000-E FCC grant Z4T-T1000-E
- CNX Software: WisMesh Tag (FCC and CE)
- LILYGO certifications page; Heltec Wireless Tracker listing (Rokland)
- Airtime: computed with the standard Semtech LoRa time-on-air formula
