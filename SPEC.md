# Open Pasture: system specification v0.1

_Status: scoping. Spec v0.1 reflects current choices as of 2026-11-26; nothing is locked (see decisions.md for status and why). The software parts (firmware core, simulator, base agent, engine, app) are built and run as a public demo; no hardware exists. Where things stand: PLAN.md._
_Decision history: docs/decisions.md. Old idea log: docs/history/ideas-to-2026-12-01.md. Evidence: docs/research/._

> **Direction, 2026-11-27 (owner, #58):** build this out as a full ranch sim with geofencing, run as a public demo on the
> VPS (PWA + TWA). No commitment to hardware: the hardware parts below describe the design if it is ever built.
>
> **2026-11-28 (owner):** the end goal is real collars to sell, with the demo and sim as the proving ground (#70).
> Cattle first, sheep later (#73). Hardware work stays paused for now.

> **2026-11-30 — chosen architecture (owner, #96):** build an independent open cattle simulator. It owns the
> animals, physical enclosure, pasture resources, weather, simulation clock, viewer, saved state and behavioural
> validation. Fencecraft uses this simulator through an optional collar integration.

### Independent simulator requirements (#96)

- A simulation-only install must run and display cattle in a physically enclosed pasture without a firmware build,
  collars, radio, database, base agent or Fencecraft service. The first enclosure may be rectangular.
- The core owns simulation time and supports pause, speed control and save/resume. Saved state must include the
  configuration, clock, random-generator state and scheduling state needed to continue reproducibly.
- Observations expose animal positions, activities and destinations, calves and relevant world/resource state.
  The core's outputs and viewer must be meaningful without collar telemetry.
- Animal behaviour is evaluated against repeatable, versioned checks and real-data comparisons. Known misses remain
  visible; improving one behaviour must be checked for regressions elsewhere. Cow-calf and yearling behaviour are
  evaluated alongside dry cows. Broader realism claims require independent evidence.
- Fencecraft connects through an explicit observation/cue interface and uses the same cow/world core. Collar
  firmware, sensor/radio emulation and fencing-specific metrics belong to the optional integration.

**Implementation status (PR #46, 2026-11-30; not deployed):** the NumPy-only world, independent runner/viewer,
world checkpoints, scoreboard and optional native-collar example are built. Full behavioural baseline and realism
validation remain open. The legacy engine/firmware runner remains a separate integration. The [assessment](docs/history/audits/standalone-cattle-sim-assessment-2026-11-30.md)
records the evidence; ROADMAP.md holds the order of phases (#102).

The browser-owned cattle sandbox (live since 2026-11-30) uses the ranch app for fence moves, herd and collar status, and alerts.
It supports pause and fast-forward, with the full simulation settings catalog in the Ranch tab (decision #82).
The map reports collar observations. The sandbox can also show modeled activity and destinations.

**Cow-model constraint (owner, 2026-11-30, #97):** changing a virtual fence changes the enclosure and resulting collar cues. It must not set cow destinations, steer them along a lane or add attraction to the requested paddock. Cow movement remains a result of animal state, resources, environment and herd behaviour.

## 1. What it is
A fully open-source virtual fencing and herd management system for **cattle** first and **sheep** later (#73): GPS collars with on-collar fence logic, audio and pulse cues, our own LoRa radio network (star with repeaters), a Raspberry Pi base station with internet backhaul, and a backend that records where the herd has been, what has been grazed, animal welfare and device health. A cheaper, repairable, subscription-optional alternative to Halter, Nofence, Vence, eShepherd and Monil.

## 2. Who it's for (now)
- Owner's own operation, family and friends in **Texas and New Mexico**, mainly the Texas panhandle south toward Midland (#16).
- Later, if it works: small and mid-size sheep and cattle operations.

## 3. Current requirements (owner choices unless marked; changeable with a dated why)
| Area | Requirement |
|---|---|
| Species | Cattle first, sheep later (#73; was both from the start). Two collar variants, shared electronics and firmware |
| Openness | FOSS end goal; commercial use allowed. License chosen later; the repo is public with none (#83) |
| Fence logic | Runs on the collar. The network is never in the cue loop |
| Cues | Rising audio warning, then pulse only if the animal keeps heading out. Escape state after 3 zones, re-enabled when back inside |
| Stimulus | Real pulse planned from Phase 1. Purpose-built for large animals (not a dog collar, no 433 MHz remote triggering). Hard energy cap in hardware; per-event and per-day pulse caps |
| Energy envelope | Far below IEC 60335-2-76 energizer limits (5 J, 1 Hz, 10 ms). Reference targets: ~0.34 J sheep, ~0.7 J cattle (Nofence). Must be measured. The IEC limit is for fence energizers and does not by itself show a wearable pulse is safe; the commercial figures' measurement basis (stored vs delivered) isn't recorded |
| Radio | LoRa, US 915 MHz, **own firmware and protocol** (not Meshtastic): star + 1-2 repeater hops, time-slotted uplinks, AES-128-CCM authenticated |
| Collar board | Small MCU + LoRa + GPS on one board, LilyGO style, FCC grant preferred (#19). Board: Seeed Wio Tracker L1 (#101, owner, 2026-12-01); options were in firmware/docs/hardware-options.md |
| Power | Solar panel + small cell, no routine battery swaps |
| Base station | Raspberry Pi 4/5 + base-radio LoRa board over USB, internet via home, Starlink or LTE, store-and-forward when offline |
| Backend | Self-hostable open-source stack; also offered as a paid hosted service |
| Business | Sell hardware kits + hosted service |
| Reuse first | Check existing open projects before building any part; build our own only where nothing fits |
| Regulations | Minimal effort while personal/friends only. Basic safety and welfare limits stay in the design |
| Phase 1 budget | Under $500; target kit ~$210 |

## 4. Feature set (parity target; what is built: app/docs/features.md)
1. **Fencing:** draw/move fences on a map, keep-out zones, scheduled fence moves to shift the herd, group separation, training mode.
2. **Location history:** live map, tracks, distance per day, rest/graze/walk time.
3. **Grazing:** heat maps of where and how intensely grazed, days since last grazed, rest periods, rotation planning, exportable grazing records.
4. **Welfare:** per-animal audio and pulse logs, alerts for repeated pulses or animals stuck at a boundary, separation from herd, unusual activity, heat detection.
5. **Device health:** battery, solar charge, GPS quality, last seen, mesh status, firmware version.
6. **Platform:** multi-species account, multi-user, data export, offline-capable phone app.

## 5. System overview (as built: server/docs/engine.md; proposal: docs/system-integration.md)
```
Collar: GPS + IMU + audio + pulse stage + solar/cell + LoRa
   | fence decision local; logs kept on collar
   v  LoRa, own protocol (star, time slots)
[solar repeater nodes as needed, 1-2 hops]
   v
Base: Raspberry Pi + USB base-radio board + local buffer
   v  home internet / Starlink / LTE
Server (Pi 4 or cloud): engine -> PostgreSQL/PostGIS -> API -> web/phone app, alerts, jobs
   ^  downlink: versioned fence polygons, config, limits (collar acks)
```

## 6. Data budget (computed)
- Own STATUS frame: 46 B (incl. fix timestamp). At SF8/BW250 about 82 ms on air.
- 100 head every 10 min: ~1.4% channel use, ~2.8% with one repeater hop. Keep total under ~25%.
- Raw IMU and full GPS logs stay on the collar; bulk pulls only when the link is strong.
- (Earlier Meshtastic preset numbers kept in docs/history/background/system-architecture.md for comparison.)
- Internet: 300 head is about 12 MB/day (under 0.5 GB/month). Bandwidth is a LoRa problem, not a backhaul problem.

## 7. Safety and welfare rules (always on)
- Audio before any pulse; pulse only while still heading outward.
- Hardware energy cap firmware cannot exceed; firmware caps per event and per day.
- Escape state stops cues for that animal until it returns.
- Fail safe: low battery, GPS loss, battery over 60 °C or fault disables the pulse first.
- Never pulse a standing animal. Max 2 pulses per event (zone 3 ends in escape). Hard limits are never OTA-settable.
- Moving a fence onto an animal never cues it; it re-arms once the animal is back inside.
- Stim hardware can't fire from a stuck pin or faster than its hardware rate limit (decision #36).
- Gap audit and the defaults behind these: docs/history/audits/gap-audit-2026-11-26.md (decisions #30-#42, all Claude proposals, not owner decisions).
- Train inside a physical fence; audio-only sessions before any pulse.
- Keep a physical perimeter, especially along roads; virtual fence for interior and rotation.
- Measure pulse output before animal use; daily skin and fit checks early on (wool on sheep).

## 8. Phases
What's next lives in [ROADMAP.md](ROADMAP.md) (then PLAN §3) (#79). The older hardware phase table is in [ROADMAP.md](ROADMAP.md).

## 8b. Base specs to build from
- firmware/docs/firmware-spec.md — HAL, loop, geofence engine, cue state machine, hard limits, power policy, logging
- firmware/docs/protocol-spec.md — frames, message types, security, time slots, fence download, base radio link
- server/docs/data-model.md — tables, time series, derived jobs, retention
- Repo layout: firmware/ (common, boards, collar), base/, server/, app/, hardware/ (collar, stimulus, base), tools/

## 9. Open items
| Item | Notes |
|---|---|
| Dev board | Seeed Wio Tracker L1 (#101, owner, 2026-12-01). The Heltec was a Claude pick, never the owner's |
| Base power | Pi 4 on hand (owner, 2026-11-26). Open: is there power where the antenna goes, or does it need solar |
| Report interval and LoRa params | 5/10/15 min; SF8/BW250 vs SF9/BW500 (same airtime, cleaner FCC path) after range tests |
| Pulse stage design | Topology OPEN; owner's proposal is an SCR capacitor-discharge fence charger, dialed back (#43, owner leaning). Also open: energy target per species, electrode design (chains for cattle, through-wool for sheep), measurement method |
| Time commitment | Owner unsure |
| Name | **Fencecraft** (#10). Code, paths, the demo and most docs still say Open Pasture, which is another project's name |
| Licenses | Parked |

## 10. Prior art
See docs/research/prior-art-github.md. Closest: AgOpenCollar (AGPL, same backend stack), OpenPasture (grazing recommendations that output fence geometry; integration partner), Traccar, farmOS, RadioLib, cattle IMU datasets. Public livestock stimulus prototypes (OpenFence) and patent disclosures exist; we have not verified a complete, openly licensed stimulus hardware package validated for our species and use.

## 11. Context
- People in the owner's wider network (not immediate family) use commercial systems, including Monil; good for customer interviews (docs/business/validation.md).
- Evidence and sources: docs/history/research.md, hardware/docs/welfare-and-stimulus.md, docs/history/background/mesh-limits.md, docs/research/market-and-funding.md, docs/research/regulations.md, docs/research/regulatory-and-ip.md.
