# Hardware room (pulse board, paused)

The one custom part: the pulse (stimulus) board, the project's go/no-go (#50). Paused with the rest of the hardware (#58); the collar's brain is an off-the-shelf board (Wio Tracker L1, #101, see the collar room).

## Run it
Nothing to run yet. Start at `stimulus/STATE.md`, then `stimulus/SCOPE.md` and `stimulus/DESIGN.md`.

## Pieces
| Piece | What |
|---|---|
| `stimulus/` | the pulse board project (pcb-design scaffold): scope, requirements, design proposal |
| `collar/` | the cattle collar v0: sourced BOM, mass and cost (`bom.py`), top-unit CAD concept ([README](collar/README.md)) |
| (not needed) base box | the base is an off-the-shelf gateway (`firmware/gateway/`) |

## Talks to
- **Collar room:** the firmware drives it (`firmware/common/src/stim.cpp`).

## State (2026-12-01)
Design proposal only; nothing built or measured.

## Docs in this room
| Doc | What |
|---|---|
| [stimulus-scope.md](docs/stimulus-scope.md) | the pulse stage: trigger rules, references |
| [pulse-stage-evidence-scope.md](docs/pulse-stage-evidence-scope.md) | what must be measured |
| [welfare-and-stimulus.md](docs/welfare-and-stimulus.md) | welfare research and the animal protocol |
