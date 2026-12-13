# Hardware room (pulse board, collar top unit)

The collar's one custom board is the pulse board, and it is the project's go/no-go. **v1 is released, not ordered**
(state: [stimulus/STATE.md](stimulus/STATE.md)). The collar's brain is an off-the-shelf Seeed Wio Tracker L1 (the
collar room, `firmware/`). Nothing here is built or measured yet.

## Run it
Each project has its own README with its read order and commands: start at [stimulus/README.md](stimulus/README.md).
The pulse projects follow the `pcb-design` skill: KiCad files come from code, checks run from `checks/run_all.py`, and
fab files reach `fab/` only through `checks/release.py`.

## Pieces
| Piece | What | State |
|---|---|---|
| [stimulus/](stimulus/README.md) | **Pulse board v1**: store → SCR → off-board output transformer, 68 × 60 mm. What it must do: [REQUIREMENTS.md](stimulus/REQUIREMENTS.md); ready to order? [docs/readiness-v1.md](stimulus/docs/readiness-v1.md) | released to `fab/B/`, not ordered |
| [hybrid/](hybrid/README.md) | **Hybrid pulse stage, research prototype**: a kV trigger coil breaks the hair, the 312 V store delivers; no output transformer. Main board 70 × 74 mm plus a potted trigger head 42 × 52 mm. Separate from v1; nothing carries into it | routed clean, not ordered; kept as a prototype |
| [collar/](collar/README.md) | **Cattle collar top unit**: sourced BOM with mass and cost (`bom.py`), parametric CAD of the top unit (`cad/`) | concept, nothing printed or bought |
| `docs/` | cross-hardware background, below | reference |

The base needs no custom hardware: a Raspberry Pi with either a Wio L1 on USB as its radio (`firmware/base_l1/`, the
cheapest) or an off-the-shelf LoRa gateway (`firmware/gateway/`).

## Talks to
- **Collar room:** the firmware drives the pulse board (`firmware/common/src/stim.cpp`; pins in `stimulus/pinmap.csv`).

## Background docs (`docs/`)
| Doc | What |
|---|---|
| [stimulus-scope.md](docs/stimulus-scope.md) | the pulse stage's references and trigger rules (2026-11-26; partly superseded, see its banner) |
| [pulse-stage-evidence-scope.md](docs/pulse-stage-evidence-scope.md) | what outside evidence says and what must be measured for the go/no-go |
| [welfare-and-stimulus.md](docs/welfare-and-stimulus.md) | welfare research and the animal protocol |
| [enclosure-handoff.md](docs/enclosure-handoff.md) | for an outside agent with image or CAD tools: what to house, the rules, what to make |
