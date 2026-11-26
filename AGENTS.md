# AGENTS.md — context for coding agents (same as CLAUDE.md)

Read this first. It is the handoff from the scoping sessions (2026-11-26) to build sessions.

## What this repo is
Open-source virtual fencing + herd management for **sheep and cattle**: GPS collars with on-collar fence logic, audio then pulse cues, our own LoRa firmware/protocol, a Raspberry Pi base station, and a self-hostable backend (also sold as a hosted service). Owner: Logan (flyboy-byte). Private repo, no license yet.

**Status:** Phase 0 (scoping/spec) done enough to build. No code yet. Next is Phase 1 (bench prototype).

## Read in this order
1. `SPEC.md` — one-page system spec (source of truth)
2. `docs/decisions.md` — every decision: LOCKED / DEFAULT (proposed baseline) / OPEN / PARKED
3. `docs/firmware-spec.md` — collar firmware: HAL, geofence engine, cue state machine, hard limits, power, logging
4. `docs/protocol-spec.md` — LoRa frames, message types, AES-128-CCM, time slots, fence download, base radio over USB
5. `docs/data-model.md` — backend tables and jobs
6. `docs/phase1-bench-plan.md` — cheap Phase 1 kit (~$210, Heltec Wireless Tracker) and tests
7. `docs/prior-art-github.md` — existing open projects to reuse BEFORE building anything
8. `docs/features.md` — full feature target (fencing, history, grazing, welfare, device health)
Background/evidence: `docs/welfare-and-stimulus.md`, `docs/system-architecture.md`, `docs/research.md`, `docs/market-and-funding.md`, `docs/validation.md`, `docs/regulations.md` (PARKED), `docs/regulatory-and-ip.md`, `IDEAS.md` (running idea log).

## Non-negotiable rules
- **Fence logic runs on the collar.** The radio is never in the cue loop.
- **The pulse is never commanded over the air.** Air can only change fences/settings within hard limits.
- **Hard limits are compile-time constants** (pulse per event/day, min interval, level ceiling per species). Never make them OTA-settable.
- **Pulse only after full audio escalation, only while heading outward.** Escape state after 3 zones. Safe state on fault, low battery, bad GPS or no valid fence.
- **Stimulus has a hardware energy cap** firmware cannot exceed. Stay far below IEC 60335-2-76 limits (5 J / 1 Hz / 10 ms); targets ~0.34 J sheep, ~0.7 J cattle; must be measured.
- **No dog-collar 433 MHz triggering.** Purpose-built large-animal stimulus stage.
- **Reuse first** (decision #29): check `docs/prior-art-github.md` and reuse/integrate where licenses allow. Watch license compatibility (AGPL/GPL/CC-NC code can't be pasted in casually).
- **Own firmware, not Meshtastic** (decision #22). Meshtastic docs in the repo are background only.

## Locked tech baseline (see decisions for DEFAULT vs LOCKED)
- Firmware: PlatformIO + Arduino + RadioLib, C++17, no heap after boot, host unit tests (`pio test -e native`). Targets ESP32-S3 (Heltec Wireless Tracker V1.1, LilyGO) for dev; nRF52840 (Seeed Wio Tracker L1 / RAK4631, FCC-granted) for the real collar.
- Radio: US 915 MHz SX1262, star + max 1-2 repeater hops, GPS-time-slotted uplinks, start SF8/BW250.
- Base: Raspberry Pi 4/5, base-radio board on USB serial (COBS + CRC16), store-and-forward, home internet / Starlink / LTE.
- Backend: Python ingest, PostgreSQL + PostGIS + TimescaleDB, FastAPI, PWA map app, Docker Compose.
- Region: Texas and New Mexico. Regulations PARKED while personal/friends only.

## Repo layout
```
firmware/common   shared host-testable logic (codecs, crypto, geofence, state machine, log records)
firmware/boards   HAL per board
firmware/collar   PlatformIO project (collar / repeater / base-radio modes)
base/             Pi software
server/           ingest, DB, API, jobs, alerts
app/              web/PWA
hardware/         collar, stimulus, base
tools/            airtime calc, provisioning, log decoders
docs/             specs and research
```

## Suggested first build steps (Phase 1)
1. `firmware/common`: geofence engine + cue state machine + STATUS/EVENT codecs, with native unit tests (no hardware needed).
2. Board bring-up on Heltec Wireless Tracker: GPS fix, SX1262 TX/RX with RadioLib, buzzer.
3. Collar <-> base-radio link with the frame format and AES-CCM.
4. Pi base: serial reader -> local SQLite/Postgres buffer -> simple map.
5. Bench stimulus stage design in `hardware/stimulus` (measure before any animal use).

## Working with the owner
- Keep answers short and direct; owner often works from a phone.
- Don't ask about the collaborator (handled). Don't push regulations work.
- Budget-sensitive: prefer the cheapest viable option.
- Owner writes firmware with Claude's help.
- When a decision changes: update `docs/decisions.md`, `SPEC.md`, and append to `IDEAS.md` with a date.
- Commit style: short imperative subject.

## Open items (from SPEC.md)
Dev board start (Heltec vs straight to Wio), Pi model and base power, report interval and LoRa params, pulse stage design, name (current "Open Pasture" collides with github.com/codybmenefee/openPasture), licenses (parked), owner time commitment.
