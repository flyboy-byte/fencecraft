# Open Pasture (working name)

> [!NOTE]
> Private and pre-hardware. Specs, research and a first software simulator exist: no hardware yet. The spec is v0.1. Many
> details are **proposals, not decisions**. [docs/decisions.md](docs/decisions.md) marks each one CHOSEN or LEANING (owner), PROPOSED
> (Claude's suggestion) or OPEN, with why. Nothing is locked. The name collides with an existing project and will change before going public.

Open-source virtual fencing and herd management for **sheep and cattle**: solar GPS collars that keep animals inside a
fence drawn on a map, using a rising audio cue and, only if the animal keeps going, a small capped pulse. A cheaper,
repairable, subscription-optional alternative to Nofence, Halter, Vence, eShepherd and Monil.

![phase](https://img.shields.io/badge/phase-0%20spec-lightgrey)
![species](https://img.shields.io/badge/species-sheep%20%2B%20cattle-6a994e)
![radio](https://img.shields.io/badge/radio-LoRa%20915%20MHz-blue)
![region](https://img.shields.io/badge/region-TX%20%2F%20NM-orange)

[Spec](SPEC.md) · [Roadmap](ROADMAP.md) · [Decisions](docs/decisions.md) · [Status](#status) · [How it works](#how-it-works) ·
[Docs](#docs) · [For coding agents](AGENTS.md)

---

**The fence lives on the collar.** Each collar carries its fence polygon and checks every GPS fix itself, so the radio
is never in the loop between "animal heading out" and "cue". LoRa only carries status, alerts and new fences. A
Raspberry Pi base station relays to a self-hostable backend that keeps location history, grazing heat maps, welfare logs
and device health.

**Welfare limits are hardware and compile-time, not settings.** Audio always comes first. A pulse only follows a full
audio cue while the animal is still heading out, and it stops after a few tries (escape state) until the animal comes
back. The energy ceiling is set by the pulse circuit's parts, far below electric-fence limits. Nothing over the air can
fire a pulse or raise a limit.

---

## Status

What exists, versus what is only written down.

| | Area | State |
|---|---|---|
| ✅ | **System spec, firmware, protocol and data-model specs** | Written (v0.1). Gap audit done: [docs/gap-audit-2026-11-26.md](docs/gap-audit-2026-11-26.md) |
| ✅ | **Research** | Commercial systems, welfare evidence, prior open projects, stimulus references |
| 🚧 | **Hardware choice** | Options and a recommendation in [docs/hardware-options.md](docs/hardware-options.md). Board not chosen |
| 🚧 | **Pulse stage** | Scoped with references in [docs/stimulus-scope.md](docs/stimulus-scope.md). Owner's proposal: SCR fence-charger style, dialed back (owner leaning) |
| 🚧 | **Collar firmware core** | Builds and passes host tests; runs in the simulator. Never run on a board |
| 🚧 | **Herd simulator** | Real firmware + modelled cows, GPS, radio, power and pulse board ([sim/](sim/README.md)). Model numbers are guesses |
| ❌ | **Base agent, backend, app** | Not started (the simulator uses a small stand-in) |
| ❌ | **Bench or animal tests** | None yet. Plan in [docs/phase1-bench-plan.md](docs/phase1-bench-plan.md) |

---

## How it works

```
Collar: GPS + accelerometer + buzzer + pulse stage + solar/cell + LoRa
   | fence decision made here, logs kept here
   v  LoRa 915 MHz, own protocol (star + 1-2 repeaters, time slots, AES-CCM)
[solar repeater, only where coverage needs it]
   v
Base: Raspberry Pi 4 + base-radio board on USB, store-and-forward
   v  home internet / Starlink / LTE
Server (Pi 4 or cloud): engine -> PostgreSQL/PostGIS -> API -> web/phone app, alerts
   ^  downlink: versioned fences and settings, acked by each collar
```

| Owner's current choices | Still open or proposed |
|---|---|
| Sheep and cattle, two collar variants, shared electronics | Exact collar board (proposal: nRF52840 board with LoRa + GPS on it) |
| Fence logic on the collar; own firmware and radio protocol, not Meshtastic | Pulse circuit and energy targets |
| LoRa, US 915 MHz | Radio parameters, report interval |
| Raspberry Pi base station (a Pi 4 is on hand) | Base power at the antenna site |
| Reuse existing open projects before building | License, name |
| Phase 1 under $500, cheapest viable kit | |

---

## Phases

| Phase | Goal |
|---|---|
| **0** | Scoping and spec — *current* |
| 1 | Bench and field prototype: GPS, power, radio, on-collar fence, pulse stage on the bench |
| 2 | Animal sessions inside a physical fence: audio first, then capped pulse; base station and backend v0 |
| 3 | Real collar: custom pulse board, sheep and cattle variants |
| 4 | Small run for family and friends; hosted service |
| 5 | Wider sales; licensing and certification |

---

## Docs

Start with **[SPEC.md](SPEC.md)**. For what it looks like at each scale (bench → own herd → friends → business): **[ROADMAP.md](ROADMAP.md)**. Coding agents: **[AGENTS.md](AGENTS.md)** (CLAUDE.md imports it).

| Build specs | |
|---|---|
| [docs/decisions.md](docs/decisions.md) | Every decision, with status and who made it |
| [docs/firmware-spec.md](docs/firmware-spec.md) | Collar firmware: HAL, geofence engine, cue state machine, hard limits, power |
| [docs/protocol-spec.md](docs/protocol-spec.md) | Radio protocol: frames, messages, security, time slots, fence download |
| [docs/data-model.md](docs/data-model.md) | Backend tables, time series, jobs, alerts |
| [docs/simulator.md](docs/simulator.md) | Firmware + herd/GPS/radio simulator with the backend in the loop; VPS runs |
| [docs/backend-engine.md](docs/backend-engine.md) | Backend engine built to run fast on a Pi 4; performance targets |
| [docs/electrical-architecture.md](docs/electrical-architecture.md) | Power tree, energy budget, buses, comms layers, link budget, per-ranch cost |
| [docs/hardware-architecture.md](docs/hardware-architecture.md) | Collar pod layout, wiring, pin budget, heat, variants, base and test rig |
| [docs/system-integration.md](docs/system-integration.md) | How collar, base and server work together: interfaces, timing, flows, failures |
| [docs/hardware-options.md](docs/hardware-options.md) | Board, GPS, battery, solar, base, repeater options; weight budget |
| [docs/stimulus-scope.md](docs/stimulus-scope.md) | Pulse stage requirements, topologies, references, control/trigger safety |
| [docs/phase1-bench-plan.md](docs/phase1-bench-plan.md) | Phase 1 kit and tests |
| [docs/gap-audit-2026-11-26.md](docs/gap-audit-2026-11-26.md) | Gaps found in v0.1 and proposed fixes |

<details>
<summary><b>Background and research</b></summary>

<br>

| | |
|---|---|
| [SCOPE.md](SCOPE.md) | Problem, users, product scope, business model, risks |
| [docs/features.md](docs/features.md) | Full feature target: fencing, history, grazing, welfare, device health |
| [docs/prior-art-github.md](docs/prior-art-github.md) | Open projects, datasets and libraries to reuse |
| [docs/welfare-and-stimulus.md](docs/welfare-and-stimulus.md) | Sheep and cattle welfare evidence |
| [docs/research.md](docs/research.md) | Commercial systems, regulatory and patent notes |
| [docs/market-and-funding.md](docs/market-and-funding.md) | Pricing, NRCS/EQIP and grants |
| [docs/validation.md](docs/validation.md) | Customer discovery plan |
| [docs/regulations.md](docs/regulations.md) · [docs/regulatory-and-ip.md](docs/regulatory-and-ip.md) | Regulations (parked while personal use) |
| [docs/architecture.md](docs/architecture.md) · [docs/system-architecture.md](docs/system-architecture.md) · [docs/mesh-limits.md](docs/mesh-limits.md) | Written before the own-firmware decision; Meshtastic parts are background only |
| [IDEAS.md](IDEAS.md) | Running idea log, dated |

</details>

---

## Repo layout

```
firmware/   common (host-testable logic), boards (HAL per board), collar (PlatformIO)
base/       Raspberry Pi software
server/     ingest, database, API, jobs, alerts
app/        web / PWA
hardware/   collar, stimulus, base
tools/      airtime calc, provisioning, log decoders
docs/       specs and research
```
Folders hold README stubs only for now.

## License

None yet. The repo is private, all rights reserved. FOSS is the end goal, with commercial use allowed. License choice
is parked.

Owner: [flyboy-byte](https://github.com/flyboy-byte). Collaborator: sidewinderzz.
