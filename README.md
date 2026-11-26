# Open Pasture (working name)

A fully free and open-source (FOSS) virtual-fencing collar and platform for **sheep and cattle**.

**Core concept:** a solar-assisted collar with GPS, a Meshtastic/LoRa radio, an audio cue module, a sensor package and a stimulus (pulse) module. The geofence is evaluated **on the collar**. The mesh carries telemetry, boundary updates and alerts.

**Status:** scoping (private). No hardware built yet.

## Docs

| File | Contents |
|---|---|
| [SCOPE.md](SCOPE.md) | Problem, users, product scope, phases, business model, risks |
| [docs/architecture.md](docs/architecture.md) | Collar, gateway, app, power, firmware state machine |
| [docs/research.md](docs/research.md) | Commercial systems, open-source prior art, regulatory and patent notes |
| [IDEAS.md](IDEAS.md) | Running idea log. Append new ideas at the bottom with a date |
| [docs/validation.md](docs/validation.md) | Customer discovery plan, including contacts who use commercial systems |

## Principles
- FOSS end goal. Choose licenses that permit commercial use (avoid CC BY-NC-SA parts).
- Animal welfare first: escalating cues, capped stimulus, fail-safe behavior.
- Works without cell service (mesh) and without towers.
- Repairable, documented hardware.

## Collaborators
Owner: flyboy-byte. Collaborator: sidewinderzz.
