# Open Pasture (working name)

> [!NOTE]
> Private and pre-hardware. A firmware core, a herd simulator, a base agent, a backend and a ranch app run together in
> software: no hardware yet. The spec is v0.1. Many
> details are **proposals, not decisions**. [docs/decisions.md](docs/decisions.md) marks each one CHOSEN or LEANING (owner), PROPOSED
> (Claude's suggestion) or OPEN, with why. Nothing is locked. The name collides with an existing project and will change before going public.

Open-source virtual fencing and herd management for **sheep and cattle**: solar GPS collars that keep animals inside a
fence drawn on a map, using a rising audio cue and, only if the animal keeps going, a small capped pulse. A cheaper,
repairable, subscription-optional alternative to Nofence, Halter, Vence, eShepherd and Monil.

![stage](https://img.shields.io/badge/stage-0%20simulator-lightgrey)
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
| ✅ | **Codex audit** | Merged and answered: [docs/codex-response.md](docs/codex-response.md) |
| ✅ | **Research** | Commercial systems, welfare evidence, prior open projects, stimulus references |
| 🚧 | **Hardware choice** | Options and a recommendation in [docs/hardware-options.md](docs/hardware-options.md). Board not chosen |
| 🚧 | **Pulse stage** | Scoped with references in [docs/stimulus-scope.md](docs/stimulus-scope.md). Owner's proposal: SCR fence-charger style, dialed back (owner leaning) |
| 🚧 | **Collar firmware core + base radio** | 39 host tests pass; runs unchanged in the simulator. Never run on a board |
| 🚧 | **Herd simulator** | Real firmware + modelled cattle (daily rhythm, herd, trained responses), GPS, radio, power, pulse board; fence experiments and a web page ([sim/README.md](sim/README.md)). Herd figures checked against GPS-collar studies; most cue-response numbers are guesses |
| 🚧 | **Base agent + backend** | Built and tested against the simulator, including an agent kill and a radio restart ([docs/engine.md](docs/engine.md)). Never met a real radio |
| 🚧 | **Ranch app** | Phone web app: map, fence drawing and delivery, alerts, herd, history, settings. Checked in desktop Chrome, not on a phone |
| 🚧 | **Deployment** | Docker Compose written and tried on a laptop ([deploy/README.md](deploy/README.md)). Not on the VPS or a Pi |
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

## Try the simulator

```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m opsim.ui        # http://127.0.0.1:8787 → New run
```
Details, modes (fast / live real time) and experiments: [sim/README.md](sim/README.md). With the real app on top of it:
`tools/local-ranch.sh up` ([docs/engine.md](docs/engine.md)), or all in containers: [deploy/README.md](deploy/README.md).

---

## Where it's going

The order (owner, [ROADMAP.md](ROADMAP.md) Scale 0): **simulator** (done) → **ranch app and backend driven by the sim**
(built) → **complete the simulator** (next) → **left running on the VPS** → **pulse board**: design, order 1-2, bench test, then a go/no-go on "works and profitable".
Real collars on real animals only after that (Scales 1-3).

---

## Docs

Start with **[SPEC.md](SPEC.md)**. For what it looks like at each scale (bench → own herd → friends → business): **[ROADMAP.md](ROADMAP.md)**. Coding agents: **[AGENTS.md](AGENTS.md)** (CLAUDE.md imports it).

| Build specs | |
|---|---|
| [docs/decisions.md](docs/decisions.md) | Every decision, with status and who made it |
| [docs/firmware-spec.md](docs/firmware-spec.md) | Collar firmware: HAL, geofence engine, cue state machine, hard limits, power |
| [docs/protocol-spec.md](docs/protocol-spec.md) | Radio protocol: frames, messages, security, time slots, fence download |
| [docs/data-model.md](docs/data-model.md) | Backend tables, time series, jobs, alerts |
| [docs/simulator.md](docs/simulator.md) | Firmware + herd/GPS/radio simulator plan; [sim/README.md](sim/README.md) to run it |
| [docs/cow-model.md](docs/cow-model.md) | How the simulated cattle behave, with study evidence and the owner's answers |
| [docs/movement-strategies.md](docs/movement-strategies.md) | How the collar judges movement: strategies tried (open, #54) |
| [docs/engine.md](docs/engine.md) | Base agent, engine and ranch app as built: running, behaviour, alerts, API, speed |
| [docs/app-backend-scope.md](docs/app-backend-scope.md) | The scope they were built from |
| [docs/codex-audit.md](docs/codex-audit.md) · [docs/codex-response.md](docs/codex-response.md) | Codex's audit and what was done about each finding |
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
firmware/   common/ (firmware core + host tests), sim/ (simulated HAL, libopsim)   [built]
sim/        opsim: herd world, runner, comparisons, web page                       [built]
tools/      opcodec (radio, fence and USB codecs), load generator                  [built]
tests/      Python tests: herd vs studies, agent, engine, whole chain              [built]
base/       Raspberry Pi base agent                                                [built]
server/     engine: ingest, database, API, fence pipeline, alerts                  [built]
app/        ranch app (PWA)                                                        [built]
deploy/     Docker Compose and helpers                                             [untried on a server]
hardware/   stimulus/ pulse board project (pcb-design scaffold); collar, base     [scoping]
docs/       specs, research, decisions
```
Board support (`firmware/boards`, `firmware/collar`) doesn't exist yet: the framework is open (#51).

## License

None yet. The repo is private, all rights reserved. FOSS is the end goal, with commercial use allowed. License choice
is parked.

Owner: [flyboy-byte](https://github.com/flyboy-byte). Collaborator: sidewinderzz.
