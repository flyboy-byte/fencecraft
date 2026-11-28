# AGENTS.md — context for coding agents

Authoritative for all agents. `CLAUDE.md` imports this file; edit here, not there.

Read this first. It is the handoff from the scoping sessions (2026-11-26) to build sessions.

## What this repo is
Open-source virtual fencing + herd management for **sheep and cattle**: GPS collars with on-collar fence logic, audio then pulse cues, our own LoRa firmware/protocol, a Raspberry Pi base station, and a self-hostable backend (also sold as a hosted service). End goal: real collars to sell (#70); cattle first, sheep later (#73). Owner: Logan (flyboy-byte). Private repo, no license yet.

**Status (2026-11-27):** Direction (owner, #58): a full ranch sim with geofencing as a public demo on the VPS (PWA + TWA); the demo and sim are the proving ground (#70); hardware paused, not cancelled. Built: firmware core (40 C++ tests), herd simulator with cow model 2 fitted to real USDA steer collars (`docs/sim/cow-fitting.md`: 6 of 9 on held-out steers), base agent, engine and ranch app running against the sim (`docs/design/engine.md`). Public demo live at https://ranch.flyboybyte.com (2026-11-27, #59). **Read `HANDOFF.md` first** when resuming; `PLAN.md` is the whole picture (status, parity, open items, next tracks).

## Where state lives (keep these current; a stale one is a bug)
| When this happens | Update |
|---|---|
| Anything ships, breaks or is found | `PLAN.md` (status table, open items, track rows: strike through when done, with the date) |
| A session pauses | `HANDOFF.md` (replace, don't append) and offer the paste-back |
| A decision is made or changes | `docs/decisions.md` row with status and Why; then `SPEC.md` if it changes the system; a dated line in `IDEAS.md` |
| A new doc | a row in `docs/README.md` in the same commit |
| Live demo changes (deploy, restart, settings) | `PLAN.md` §2 and the VPS's `~/security/hardening-log.md` for box-level changes |
| Owner feedback from ranchers | `docs/interviews/` (no names unless they agree); summary line in `PLAN.md` §8 |
Test counts, scores and dates quoted in these files must match the code; check before writing them.

## Read in this order
**Every doc, by folder, with status: `docs/README.md`** (also where a new doc goes). The list below is the core path.
1. `SPEC.md` — one-page system spec (source of truth). For the big picture at each scale, `ROADMAP.md` (a picture, not a plan; no dates)
2. `docs/decisions.md` — every decision with status (CHOSEN / LEANING / PROPOSED / OPEN / PARKED) and **why**. Nothing is locked
3. `docs/design/firmware-spec.md` — collar firmware: HAL, geofence engine, cue state machine, hard limits, power, logging
4. `docs/design/protocol-spec.md` — LoRa frames, message types, AES-128-CCM, time slots, fence download, base radio over USB
5. `docs/design/data-model.md` — backend tables and jobs
6. `docs/hardware/phase1-bench-plan.md` — cheap Phase 1 kit and tests (board OPEN; the Heltec kit there is a Claude option, not the owner's pick)
7. `docs/research/prior-art-github.md` — existing open projects to reuse BEFORE building anything
8. `docs/design/features.md` — full feature target (fencing, history, grazing, welfare, device health)
Simulator: `docs/sim/simulator.md` (plan), `sim/README.md` (how to run), `docs/sim/cow-model.md` (herd behaviour + evidence), `docs/sim/movement-strategies.md` (#54, open), `docs/audits/cow-audit-2026-11-27.md` (real cattle datasets to fit the cows to), `docs/audits/repo-audit-2026-11-27.md` (whole-repo audit). App/backend: `docs/design/engine.md` (as built), `docs/scope/app-backend-scope.md` (the scope), `deploy/README.md`. Codex audit and response: `docs/audits/codex-audit.md`, `docs/audits/codex-response.md`. Electrical architecture (power, signals, comms, cost): `docs/design/electrical-architecture.md`. System integration (proposal): `docs/design/system-integration.md`. Hardware architecture (proposal): `docs/design/hardware-architecture.md`. Hardware menu (proposal, not decided): `docs/hardware/hardware-options.md`. Pulse stage scope + references (proposal): `docs/scope/stimulus-scope.md`. Gap audit (Claude proposals #30-#42): `docs/audits/gap-audit-2026-11-26.md`. Competitor collar reference data (proposal): `docs/research/ref/` (`virtual-fence-collars`, `monil-cattle-collar`; the Monil photo is the owner's).
Background/evidence: `docs/research/original-scope.md`, `docs/research/welfare-and-stimulus.md`, `docs/background/system-architecture.md`, `docs/background/architecture.md`, `docs/background/mesh-limits.md`, `docs/research/research.md`, `docs/research/market-and-funding.md`, `docs/design/validation.md`, `docs/research/regulations.md` (PARKED), `docs/research/regulatory-and-ip.md`, `IDEAS.md` (running idea log).
`docs/background/architecture.md`, `docs/background/system-architecture.md` and `docs/background/mesh-limits.md` predate decision #22 (own firmware): their Meshtastic content is background, not spec.

## Core design rules (current; changing one needs the owner and a dated why in decisions.md)
- **Fence logic runs on the collar.** The radio is never in the cue loop.
- **The pulse is never commanded over the air.** Air can only change fences/settings within hard limits.
- **Hard limits are compile-time constants** (pulse per event/day, min interval, level ceiling per species). Never make them OTA-settable.
- **Pulse only after full audio escalation, only while heading outward.** Escape state after 3 zones. Safe state on fault, low battery, bad GPS or no valid fence.
- **Stimulus has a hardware energy cap** firmware cannot exceed. Stay far below IEC 60335-2-76 limits (5 J / 1 Hz / 10 ms); targets ~0.34 J sheep, ~0.7 J cattle; must be measured.
- **No dog-collar 433 MHz triggering.** Purpose-built large-animal stimulus stage.
- **Reuse first** (decision #29): check `docs/research/prior-art-github.md` and reuse/integrate where licenses allow. Watch license compatibility (AGPL/GPL/CC-NC code can't be pasted in casually).
- **Own firmware, not Meshtastic** (decision #22). Meshtastic docs in the repo are background only.

## Current tech baseline (status of each in decisions.md)
- Firmware: C++17, no heap after boot, framework-agnostic core over a HAL; host build and tests with CMake (`cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests`). Board framework OPEN: Zephyr proposed (#51) vs the earlier PlatformIO + Arduino + RadioLib baseline. Board OPEN: candidates in docs/hardware/hardware-options.md (nRF52840 boards such as the Seeed Wio Tracker L1 / RAK4631; ESP32-S3 Heltec/LilyGO as cheap bench options).
- Radio: US 915 MHz SX1262, star + max 1-2 repeater hops, GPS-time-slotted uplinks, start SF8/BW250.
- Base: Raspberry Pi 4/5, base-radio board on USB serial (COBS + CRC16), store-and-forward, home internet / Starlink / LTE.
- Backend (PROPOSED by Claude): one Python engine (serial ingest + FastAPI + jobs), PostgreSQL + PostGIS (no TimescaleDB), PWA map app, Docker Compose; must run fast on a Pi 4 (docs/design/backend-engine.md).
- Region: Texas and New Mexico. Regulations PARKED while personal/friends only.

## Repo layout
Built: `firmware/common` + `firmware/sim` (CMake), `sim/opsim`, `base/agent`, `server/engine`, `app/web`, `deploy/`, `tools/`, `tests/` (Python, `pip install -e '.[dev]'` in `.venv`, `pytest`; engine tests start a Postgres container). No board support yet. Shape:
```
firmware/common   shared host-testable logic (codecs, crypto, geofence, state machine, log records)
firmware/boards   HAL per board
firmware/sim      simulated HAL + libopsim (built)
firmware/collar   board project (collar / repeater / base-radio modes); framework open (#51)
sim/              herd simulator (Python) and its web page (built)
base/             base agent (built)
server/           engine: ingest, DB, API, fences, alerts (built)
app/              ranch PWA (built)
deploy/           Docker Compose
hardware/         collar, stimulus, base
tools/            airtime calc, provisioning, log decoders
docs/             design, sim, hardware, scope, research, background, audits (index: docs/README.md)
```

## Suggested first build steps (Phase 1)
**Current order (owner, #49): see ROADMAP.md Scale 0.** Order 1 is firmware core + simulator (docs/sim/simulator.md), no hardware; Order 2 is the pulse board through to a go/no-go (#50). The list below is the older outline, kept for history.
1. `firmware/common`: geofence engine + cue state machine + STATUS/EVENT codecs, with native unit tests (no hardware needed).
2. Board bring-up on the chosen dev board: GPS fix, SX1262 TX/RX with RadioLib, buzzer.
3. Collar <-> base-radio link with the frame format and AES-CCM.
4. Pi base: serial reader -> local SQLite/Postgres buffer -> simple map.
5. Bench stimulus stage design in `hardware/stimulus` (measure before any animal use).

## Working with the owner
- Keep answers short and direct; owner often works from a phone.
- Don't ask about the collaborator (handled). Don't push regulations work.
- Budget-sensitive: prefer the cheapest viable option.
- Owner writes firmware with Claude's help.
- **Provenance:** nothing is locked. Owner choices are CHOSEN (owner), his ideas LEANING (owner), Claude's suggestions PROPOSED (Claude). Never cite a proposal or a leaning as the owner's choice; if the owner says otherwise now, he wins and the row changes.
- **Every decision says why.** New or changed rows in `docs/decisions.md` carry a Why: the owner's words, or *(inferred)* / *not recorded*. Never invent the owner's reason.
- Don't ask questions with obvious answers (e.g. collars on lambs). Ask only when the answer changes what gets built.
- When a decision changes: update `docs/decisions.md`, `SPEC.md`, and append to `IDEAS.md` with a date.
- Commit style: short imperative subject.

## Open items (from SPEC.md)
Dev board (open; see docs/hardware/hardware-options.md), base power at the antenna site (Pi 4 on hand), report interval and LoRa params, pulse stage design, name (rename decided, not yet picked, #10; "Open Pasture" collides with github.com/codybmenefee/openPasture), licenses (parked), owner time commitment.
