# Fencecraft: system specification

_Updated 2026-12-11. What the system is and must do. The software half is built and live as a demo; no hardware is
built (board: Seeed Wio Tracker L1, #101; pulse board v1 released, not ordered; hardware active, #133). Order of work:
[ROADMAP.md](ROADMAP.md); where things stand: [PLAN.md](PLAN.md); decisions: [docs/decisions.md](docs/decisions.md).
The version before this cleanup: [docs/history/spec-to-2026-12-11.md](docs/history/spec-to-2026-12-11.md)._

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

**As built (2026-12-01):** `opsim.run.Runner` holds the same `opsim.simulation.Simulation` world used by the standalone
viewer and scoreboard, with real collar firmware, simulated radio and the base/engine around it. Worker checkpoints
keep animal/world state, collar flash, fault timelines and physical batteries; firmware/radio RAM and pulse-capacitor
charge still restart (not exact native replay). This is the foundation of one engine serving the harness, business
simulator and demo (#102, [sim/docs/ranch-engine.md](sim/docs/ranch-engine.md)).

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
| Openness | FOSS; commercial use allowed. The public repo is GPL-3.0-or-later (LICENSE, README) |
| Fence logic | Runs on the collar. The network is never in the cue loop |
| Cues | Rising audio warning, then a pulse if the animal keeps heading out; escaped cows guided home (#112); outer ring on moving fences (#111). Rules and their provenance: §7 |
| Stimulus | Real pulse, purpose-built for large animals; no dog collar, no 433 MHz triggering (#6, #14). Output transformer to kV from a ~300 V single-rail store (#116); pulse board v1 in `hardware/stimulus/` |
| Energy envelope | Cattle 1 J stored ceiling with the OV cut working; ~1.6 J if it fails (TVS), accepted (#113). Far below IEC 60335-2-76 energizer limits (5 J, 1 Hz, 10 ms), which do not by themselves show a wearable pulse is safe. Must be measured |
| Radio | LoRa, US 915 MHz, **own firmware and protocol** (not Meshtastic): star + 1-2 repeater hops, time-slotted uplinks, AES-128-CCM authenticated |
| Collar board | Small MCU + LoRa + GPS on one board, LilyGO style, FCC grant preferred (#19). Board: Seeed Wio Tracker L1 (#101, owner, 2026-12-01); options were in firmware/docs/hardware-options.md |
| Power | Solar panel + small cell, no routine battery swaps |
| Base station | Raspberry Pi 4/5 + base-radio LoRa board over USB, internet via home, Starlink or LTE, store-and-forward when offline |
| Backend | Self-hostable open-source stack; also offered as a paid hosted service |
| Business | Hardware kits; self-hosting free; optional paid service (#8) |
| Reuse first | Check existing open projects before building any part; build our own only where nothing fits |
| Regulations | Minimal effort while personal/friends only. Basic safety and welfare limits stay in the design |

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

## 7. Safety and welfare rules
Not yet one coherent set (owner, 2026-12-11: "it's all a mess"). **Cue behaviour stays open until hardware is in hand
(#135):** today's firmware is interim, and no hardware decision may depend on it. Evidence and the models to choose
between: [firmware/docs/cue-behaviour-open.md](firmware/docs/cue-behaviour-open.md). Three layers, kept apart (2026-12-11):

| Layer | Lives in | Status |
|---|---|---|
| 1 Cue behaviour: when to sound and pulse | firmware | OPEN until hardware (#135); today's rules interim |
| 2 Dose: how much | 1 J ceiling in hardware and firmware; counts in firmware | 1 J the owner's (#113); counts interim (#135) |
| 3 Equipment: a broken board can't hurt cow or person | pulse board + firmware fault rules | grounded in datasheets and sim; one principle, #131 |

Hardware holds only layer 3 and the energy ceiling; nothing in hardware may depend on layer 1. Below: what he said,
what is built, and the conflicts. Don't resolve a conflict on your own.

**What the owner said** (decisions rows; quotes there)
- A real pulse is part of the design (#6, #14); "Stop resisting pulsing animals" (#112).
- Containment over caution: a board fault stops pulses only when the board is dangerous (#131).
- Escaped cows are guided home with sound then a pulse, silent when they turn (#112); a cow outside a newly sent fence,
  or escaped and within 5 m, hears the way-home sound only (#123, #124); a moving fence has an outer ring (#111).
- Cattle 1 J stored ceiling, ~1.6 J on a failed OV cut accepted (#113). No hardware rate limit: firmware limits are
  enough (2026-12-08). Pulsing on firmware defaults before the ranch config arrives is fine (2026-12-08).
- Fence logic on the collar (#4); the pulse is never commanded over the air.

**What is built** (code is the truth; values in `firmware/common/include/op/limits.hpp`, which labels them PROPOSED
(Claude, gap audit #30-#42))
- Compile-time limits, not settable over the air: 2 pulses per event, 20 per rolling day, 5 s minimum interval,
  audio 5-20 s, zones 5-50 m, 3 levels (0.25 / 0.5 / 1.0 J), fix quality before a pulse (HDOP ≤ 2, ≥ 6 satellites).
- A pulse needs the audio scale first and outward heading (a standing cow is never pulsed); escape after 3 zones.
- Pulse off: battery under 15 %, cell over 60 °C, stale GPS, no valid fence. Board faults: #131 (latch only on over
  voltage, charged with no ARM, uncommanded drop); lockout at the species energy ceiling (#132, PROPOSED, applied).
- Pulse board v1: OV cut 322-345 V, TVS backup 400-442 V, FIRE interlock while charging, 1 A charger fuse, dump
  resistors, charged lamp (`hardware/stimulus/STATE.md`).

**Conflicts and unclear provenance** (for the owner)
- The firmware limits above were never chosen by the owner; AGENTS.md calls them core rules.
- "Pulse only after the full audio escalation" vs the way-home 3 s beep then pulse (#112).
- "Safe state on fault" (old core rule) vs #131.
- "Hardware energy cap firmware cannot exceed" vs a two-tier cap (OV cut 1 J, TVS ~1.6 J, #113).
- 1 J per pulse or per shock (#113 open; built per pulse).
- No recorded owner choice behind: keep a physical perimeter along roads; train inside a physical fence; audio-only
  sessions before any pulse (a note under #6, source not recorded); daily skin and fit checks; measure pulse output
  before animal use.

## 8. Phases
[ROADMAP.md](ROADMAP.md), then [PLAN.md](PLAN.md).

## 8b. Base specs to build from
- firmware/docs/firmware-spec.md — HAL, loop, geofence engine, cue state machine, hard limits, power policy, logging
- firmware/docs/protocol-spec.md — frames, message types, security, time slots, fence download, base radio link
- server/docs/data-model.md — tables, time series, derived jobs, retention
- Repo layout: firmware/ (common, boards, collar), base/, server/, app/, hardware/ (collar, stimulus, base), tools/

## 9. Open items
| Item | Notes |
|---|---|
| Base power | Pi 4 on hand (owner, 2026-11-26). Open: is there power where the antenna goes, or does it need solar |
| Report interval and LoRa params | 5/10/15 min; BW500 chosen (2026-12-08, FCC single-channel case); SF9 (default) vs SF8 at the range test |
| Pulse stage | v1 designed (SCR discharge into an output transformer, #116), not ordered. Open: T2 core (EI steel or nanocrystalline), electrodes (Monil-style bars, LEANING), measurement method |
| Time commitment | Owner unsure |
| Name | **Fencecraft** (#10). Code, paths, the demo and most docs still say Open Pasture, which is another project's name |
| Licenses | Repo GPL-3.0-or-later; third-party code checked per decision #29 |

## 10. Prior art
See docs/research/prior-art-github.md. Closest: AgOpenCollar (AGPL, same backend stack), OpenPasture (grazing recommendations that output fence geometry; integration partner), Traccar, farmOS, RadioLib, cattle IMU datasets. Public livestock stimulus prototypes (OpenFence) and patent disclosures exist; we have not verified a complete, openly licensed stimulus hardware package validated for our species and use.

## 11. Context
- People in the owner's wider network (not immediate family) use commercial systems, including Monil; good for customer interviews (docs/business/validation.md).
- Evidence and sources: docs/history/research.md, hardware/docs/welfare-and-stimulus.md, docs/history/background/mesh-limits.md, docs/research/market-and-funding.md, docs/research/regulations.md, docs/research/regulatory-and-ip.md.
