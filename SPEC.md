# Open Pasture: system specification v0.1

_Status: scoping. Spec locked as far as decided on 2026-11-26. Building happens later on the owner's own machines; this repo holds the idea, context and spec._
_Decision history: docs/decisions.md. Ideas: IDEAS.md. Evidence: docs/._

## 1. What it is
A fully open-source virtual fencing and herd management system for **sheep and cattle**: GPS collars with on-collar fence logic, audio and pulse cues, a LoRa mesh, a Raspberry Pi base station with internet backhaul, and a backend that records where the herd has been, what has been grazed, animal welfare and device health. A cheaper, repairable, subscription-optional alternative to Halter, Nofence, Vence, eShepherd and Monil.

## 2. Who it's for (now)
- Owner's own operation, family and friends in **Texas and New Mexico**.
- Later, if it works: small and mid-size sheep and cattle operations.

## 3. Locked requirements
| Area | Requirement |
|---|---|
| Species | Sheep and cattle from the start. Two collar variants, shared electronics and firmware |
| Openness | FOSS end goal; commercial use allowed. License chosen later; repo private until then |
| Fence logic | Runs on the collar. The network is never in the cue loop |
| Cues | Rising audio warning, then pulse only if the animal keeps heading out. Escape state after 3 zones, re-enabled when back inside |
| Stimulus | Real pulse planned from Phase 1. Purpose-built for large animals (not a dog collar, no 433 MHz remote triggering). Hard energy cap in hardware; per-event and per-day pulse caps |
| Energy envelope | Far below IEC 60335-2-76 energizer limits (5 J, 1 Hz, 10 ms). Reference targets: ~0.34 J sheep, ~0.7 J cattle (Nofence). Must be measured |
| Radio | LoRa, Meshtastic-based mesh, US 915 MHz |
| Collar board | Small MCU + LoRa + GPS. Cheap ESP32 boards for development (Heltec Wireless Tracker); nRF52840 board with an FCC grant for the real collar (e.g. Seeed Wio Tracker L1) |
| Power | Solar panel + small cell, no routine battery swaps |
| Base station | Raspberry Pi 4/5 + meshtasticd + LoRa HAT (e.g. RAK6421), internet via home, Starlink or LTE, store-and-forward when offline |
| Backend | Self-hostable open-source stack; also offered as a paid hosted service |
| Business | Sell hardware kits + hosted service |
| Regulations | Minimal effort while personal/friends only. Basic safety and welfare limits stay in the design |
| Phase 1 budget | Under $500; target kit ~$210 |

## 4. Feature set (parity target; detail in docs/features.md)
1. **Fencing:** draw/move fences on a map, keep-out zones, scheduled fence moves to shift the herd, group separation, training mode.
2. **Location history:** live map, tracks, distance per day, rest/graze/walk time.
3. **Grazing:** heat maps of where and how intensely grazed, days since last grazed, rest periods, rotation planning, exportable grazing records.
4. **Welfare:** per-animal audio and pulse logs, alerts for repeated pulses or animals stuck at a boundary, separation from herd, unusual activity, heat detection.
5. **Device health:** battery, solar charge, GPS quality, last seen, mesh status, firmware version.
6. **Platform:** multi-species account, multi-user, data export, offline-capable phone app.

## 5. System overview (detail in docs/system-architecture.md)
```
Collar: GPS + IMU + audio + pulse stage + solar/cell + LoRa
   | fence decision local; logs kept on collar
   v  LoRa mesh (MediumFast/ShortFast, hop limit 1-2)
[solar router nodes as needed]
   v
Base: Raspberry Pi + LoRa HAT + meshtasticd + MQTT + local buffer
   v  home internet / Starlink / LTE
Server: ingest -> PostgreSQL/PostGIS/TimescaleDB -> API -> web/phone app, alerts, jobs
   ^  downlink: versioned fence polygons, config, limits (collar acks)
```

## 6. Data budget (computed)
- Position packet ~60 B. Airtime: ~680 ms LongFast, ~200 ms MediumFast, ~60 ms ShortFast.
- 100 head every 10 min, 1 relay: ~23% channel use on LongFast, ~7% MediumFast, ~2% ShortFast (add 1.5-2x for other traffic; keep under ~25%).
- LongFast is ruled out for herds. Raw IMU and full GPS logs stay on the collar.
- Internet: 300 head is about 12 MB/day (under 0.5 GB/month). Bandwidth is a LoRa problem, not a backhaul problem.

## 7. Safety and welfare rules (always on)
- Audio before any pulse; pulse only while still heading outward.
- Hardware energy cap firmware cannot exceed; firmware caps per event and per day.
- Escape state stops cues for that animal until it returns.
- Fail safe: low battery, GPS loss or fault disables the pulse first.
- Train inside a physical fence; audio-only sessions before any pulse.
- Keep a physical perimeter, especially along roads; virtual fence for interior and rotation.
- Measure pulse output before animal use; daily skin and fit checks early on (wool on sheep).

## 8. Phases
| Phase | Goal |
|---|---|
| 0 | Scoping and spec (this repo) — in progress |
| 1 | Bench + field prototype on cheap boards: GPS, power, mesh, on-collar fence, pulse stage on the bench |
| 2 | Animal sessions inside a physical fence: audio first, then capped pulse; Pi base station and backend v0 |
| 3 | Real collar on nRF52840 board, purpose-built pulse stage, custom PCB, sheep and cattle variants |
| 4 | Small run for family and friends; hosted service |
| 5 | Wider sales; revisit regulations, licensing, certification |

## 9. Open items
| Item | Notes |
|---|---|
| Firmware base | Stock Meshtastic vs fork vs compatible custom layer; decide after Phase 1 tests |
| Dev board | Heltec first, or straight to Wio Tracker L1 |
| Pi model and base power | Pi 4 vs Pi 5; grid vs solar at the test site |
| Report interval and preset | 5/10/15 min; MediumFast vs ShortFast after range tests |
| Pulse stage design | Topology, energy target per species, electrode design (chains for cattle, through-wool for sheep), measurement method |
| Time commitment | Owner unsure |
| Collaborator role | sidewinderzz; invite to be sent by owner |
| Name | "Open Pasture" is a working name |
| Licenses | Parked |

## 10. Context
- People in the owner's wider network (not immediate family) use commercial systems, including Monil; good for customer interviews (docs/validation.md).
- Evidence and sources: docs/research.md, docs/welfare-and-stimulus.md, docs/mesh-limits.md, docs/market-and-funding.md, docs/regulations.md, docs/regulatory-and-ip.md.
