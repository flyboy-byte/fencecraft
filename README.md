# Open Pasture (working name)

A fully free and open-source (FOSS) virtual-fencing collar and platform for **sheep and cattle**.

**Core concept:** a solar-assisted collar with GPS, a LoRa radio running our own firmware and protocol, an audio cue module, a sensor package and a stimulus (pulse) module. The geofence is evaluated **on the collar**. The mesh carries telemetry, boundary updates and alerts.

**Status:** scoping (private). Spec v0.1 locked 2026-11-26. No hardware built yet.

## Docs

**Start with [SPEC.md](SPEC.md)** — the one-page system spec. Coding sessions: read [CLAUDE.md](CLAUDE.md).

| File | Contents |
|---|---|
| [SCOPE.md](SCOPE.md) | Problem, users, product scope, phases, business model, risks |
| [docs/features.md](docs/features.md) | Full feature scope: fencing, movement, grazing, welfare, device health, platform |
| [docs/architecture.md](docs/architecture.md) | Collar, gateway, app, power, firmware state machine |
| [docs/firmware-spec.md](docs/firmware-spec.md) | Own collar firmware: HAL, geofence engine, cue state machine, hard limits, power |
| [docs/protocol-spec.md](docs/protocol-spec.md) | Own LoRa protocol: frames, messages, security, time slots, fence download |
| [docs/data-model.md](docs/data-model.md) | Backend tables, time series, derived jobs |
| [docs/system-architecture.md](docs/system-architecture.md) | Collar radio options, Pi base station, data flow, airtime and backhaul budget, backend automation |
| [docs/prior-art-github.md](docs/prior-art-github.md) | Overlapping open-source projects, datasets and libraries to reuse or integrate |
| [docs/research.md](docs/research.md) | Commercial systems, open-source prior art, regulatory and patent notes |
| [IDEAS.md](IDEAS.md) | Running idea log. Append new ideas at the bottom with a date |
| [CLAUDE.md](CLAUDE.md) / [AGENTS.md](AGENTS.md) | Handoff context and rules for coding sessions |
| [docs/validation.md](docs/validation.md) | Customer discovery plan, including contacts who use commercial systems |
| [docs/welfare-and-stimulus.md](docs/welfare-and-stimulus.md) | Sheep and cattle welfare evidence, stimulus design rules |
| [docs/mesh-limits.md](docs/mesh-limits.md) | Meshtastic/LoRa airtime limits and herd implications |
| [docs/regulations.md](docs/regulations.md) | Full regulatory scope: FCC, welfare, fence law, energizer standard, batteries, NRCS, data, international |
| [docs/regulatory-and-ip.md](docs/regulatory-and-ip.md) | FCC path, patent areas to review, FOSS licensing |
| [docs/market-and-funding.md](docs/market-and-funding.md) | Commercial pricing, NRCS/EQIP and grant funding |
| [docs/decisions.md](docs/decisions.md) | Decision log: locked and open decisions |
| [docs/phase1-bench-plan.md](docs/phase1-bench-plan.md) | Phase 1 parts list (under $500) and test plan |

## Principles
- FOSS end goal. Choose licenses that permit commercial use (avoid CC BY-NC-SA parts).
- Animal welfare first: escalating cues, capped stimulus, fail-safe behavior.
- Works without cell service (mesh) and without towers.
- Repairable, documented hardware.

## Collaborators
Owner: flyboy-byte. Collaborator: sidewinderzz.
