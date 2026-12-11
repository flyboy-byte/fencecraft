# Hardware room (pulse board, collar top unit)

The one custom part: the pulse (stimulus) board, the project's go/no-go (#50). Active and the dominant priority (#117, #133): v1 released, not ordered (state: `stimulus/STATE.md`). The collar's brain is an off-the-shelf board (Wio Tracker L1, #101, see the collar room).

## Run it
Start at [stimulus/README.md](stimulus/README.md) (read order, folder map, how to run the checks and get the datasheets).

## Pieces
| Piece | What |
|---|---|
| `stimulus/` | the pulse board project (pcb-design scaffold): scope, requirements, design proposal |
| `collar/` | the cattle collar v0: sourced BOM, mass and cost (`bom.py`), top-unit CAD concept ([README](collar/README.md)) |
| (not needed) base box | the base is an off-the-shelf gateway (`firmware/gateway/`) |

## Talks to
- **Collar room:** the firmware drives it (`firmware/common/src/stim.cpp`).

## State (2026-12-09)
Pulse board rev A laid out, checked and engineering-audited (E1-E12, no blocker); not ordered, nothing built or measured.
Reviewers: start at [stimulus/README.md](stimulus/README.md).

## Docs in this room
| Doc | What |
|---|---|
| [stimulus-scope.md](docs/stimulus-scope.md) | the pulse stage: trigger rules, references |
| [pulse-stage-evidence-scope.md](docs/pulse-stage-evidence-scope.md) | what must be measured |
| [welfare-and-stimulus.md](docs/welfare-and-stimulus.md) | welfare research and the animal protocol |
| [stimulus/docs/engineering-review-framework.md](stimulus/docs/engineering-review-framework.md) | Self-audit framework for the pulse board (PROPOSED): audit stages, checklists, math workbook, parts method |
| [enclosure-handoff.md](docs/enclosure-handoff.md) | for an outside agent with image/CAD tools: what to house, the rules, what to make (enclosure and electrode concepts); evolving |
