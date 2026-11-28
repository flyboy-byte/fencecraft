# Open Pasture (working name)

> [!NOTE]
> Private and pre-hardware. A firmware core, a herd simulator, a base agent, a backend and a ranch app run together in
> software, and run as a public demo at https://ranch.flyboybyte.com: no hardware yet. The spec is v0.1. Many
> details are **proposals, not decisions**. [docs/decisions.md](docs/decisions.md) marks each one CHOSEN or LEANING (owner), PROPOSED
> (Claude's suggestion) or OPEN, with why. Nothing is locked. The name collides with an existing project and is being changed (decision #10, new name not picked); the demo currently uses it.

Open-source virtual fencing and herd management for **cattle** first, **sheep** later: solar GPS collars that keep animals inside a
fence drawn on a map, using a rising audio cue and, only if the animal keeps going, a small capped pulse. A cheaper,
repairable, subscription-optional alternative to Nofence, Halter, Vence, eShepherd and Monil.

![stage](https://img.shields.io/badge/stage-0%20simulator-lightgrey)
![species](https://img.shields.io/badge/species-cattle%20first-6a994e)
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
| ✅ | **System spec, firmware, protocol and data-model specs** | Written (v0.1). Gap audit done: [docs/audits/gap-audit-2026-11-26.md](docs/audits/gap-audit-2026-11-26.md) |
| ✅ | **Codex audit** | Merged and answered: [docs/audits/codex-response.md](docs/audits/codex-response.md) |
| ✅ | **Research** | Commercial systems, welfare evidence, prior open projects, stimulus references |
| 🚧 | **Hardware choice** | Options and a recommendation in [docs/hardware/hardware-options.md](docs/hardware/hardware-options.md). Board not chosen |
| 🚧 | **Pulse stage** | Scoped with references in [docs/scope/stimulus-scope.md](docs/scope/stimulus-scope.md). Owner's proposal: SCR fence-charger style, dialed back (owner leaning) |
| 🚧 | **Collar firmware core + base radio** | 40 host tests pass; runs unchanged in the simulator. Never run on a board |
| 🚧 | **Herd simulator** | Real firmware + modelled cattle (daily rhythm, herd, trained responses), GPS, radio, power, pulse board; fence experiments and a web page ([sim/README.md](sim/README.md)). Cows fitted to 17,553 days of real USDA steer collars: 6 of 9 checks pass on steers held out of the fit ([docs/sim/cow-fitting.md](docs/sim/cow-fitting.md)). Fence-response numbers come from published studies, not raw data |
| 🚧 | **Base agent + backend** | Built and tested against the simulator, including an agent kill and a radio restart ([docs/design/engine.md](docs/design/engine.md)). Never met a real radio |
| 🚧 | **Ranch app** | Phone web app: map, fence drawing and delivery, alerts, herd, history, settings. Live on the public demo, with an explainer and a feedback form |
| 🚧 | **Deployment** | Public demo live on a VPS since 2026-11-27 ([deploy/vps/README.md](deploy/vps/README.md)). Docker Compose tried on a laptop only ([deploy/README.md](deploy/README.md)). Not on a Pi |
| ❌ | **Bench or animal tests** | None yet. Plan in [docs/hardware/phase1-bench-plan.md](docs/hardware/phase1-bench-plan.md) |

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
| Cattle first, sheep later; two collar variants, shared electronics | Exact collar board (proposal: nRF52840 board with LoRa + GPS on it) |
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
`tools/local-ranch.sh up` ([docs/design/engine.md](docs/design/engine.md)), or all in containers: [deploy/README.md](deploy/README.md).

---

## Where it's going

The end goal (owner, #70) is real collars to sell, with the demo and sim as the proving ground. Current direction (#58, #66): a full ranch sim with geofencing as a public demo. The shared real-time demo is
**live**; the next chapter is a **sandbox** where each visitor gets a ranch of their own to tune
([scope](docs/scope/sandbox-scope.md), not built). The hardware path (pulse board, then a go/no-go, then real collars)
is **paused**, not cancelled; [ROADMAP.md](ROADMAP.md) pictures it, [PLAN.md](PLAN.md) says where things stand.

---

## Docs

Start with **[SPEC.md](SPEC.md)**, then **[docs/decisions.md](docs/decisions.md)** (every decision, who made it, why).
Big picture at each scale: **[ROADMAP.md](ROADMAP.md)**. Coding agents: **[AGENTS.md](AGENTS.md)**.
**Every doc, sorted by folder with its status: [docs/README.md](docs/README.md).**

| Most used | |
|---|---|
| [docs/design/firmware-spec.md](docs/design/firmware-spec.md) | Collar firmware: geofence, cue state machine, hard limits |
| [docs/design/protocol-spec.md](docs/design/protocol-spec.md) | Radio protocol |
| [docs/design/engine.md](docs/design/engine.md) | Base agent, engine and ranch app as built |
| [docs/sim/cow-model.md](docs/sim/cow-model.md) | How the sim cows behave, and their targets |
| [docs/sim/cow-fitting.md](docs/sim/cow-fitting.md) | Cows fitted to real collars: scores, how to redo |
| [docs/hardware/hardware-options.md](docs/hardware/hardware-options.md) | Hardware menu (board not chosen) |

---

## Repo layout

```
firmware/   common/ (firmware core + host tests), sim/ (simulated HAL, libopsim)   [built]
sim/        opsim: runner, web page; cattle/ cow model, fitting to real data       [built]
tools/      opcodec (radio, fence and USB codecs), load generator                  [built]
tests/      Python tests: herd vs studies, agent, engine, whole chain              [built]
base/       Raspberry Pi base agent                                                [built]
server/     engine: ingest, database, API, fence pipeline, alerts                  [built]
app/        ranch app (PWA)                                                        [built]
deploy/     VPS install (live) and Docker Compose (laptop only)                    [built]
hardware/   stimulus/ pulse board project (pcb-design scaffold); collar, base     [scoping]
docs/       design, sim, hardware, scope, research, background, audits
            (index: docs/README.md)
runs/       run output and downloaded data, git-ignored
```
Board support (`firmware/boards`, `firmware/collar`) doesn't exist yet: the framework is open (#51).

## License

None yet. The repo is private, all rights reserved. FOSS is the end goal, with commercial use allowed. License choice
is parked.

Owner: [flyboy-byte](https://github.com/flyboy-byte). Collaborator: sidewinderzz.
