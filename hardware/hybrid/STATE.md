# STATE: hybrid pulse board (research, #143)

Status: schematic generated and simulated, parts sourced; no layout, nothing ordered (2026-12-12)
Revision in progress: none   Revisions used (ordered; never reused): none
Review pages: none yet

## Stages
| # | Stage | Exit condition | Done |
| --- | --- | --- | --- |
| 1 | Requirements | `REQUIREMENTS.md` answered by the owner; breakout/perfboard ruled out | partly: owner's words on scope; the rest PROPOSED |
| 2 | Parts | Every part with pinout, land pattern, temp rating, stock, source | partly: all LCSC parts in stock (`docs/sourcing.md`); trigger coil pinout/size/temperature unknown |
| 3 | Schematic | Generated from code; netlist self-check passes | netlist yes (`gen/netlist.py` PASS); KiCad schematic not generated |
| 4 | Fit check | To-scale picture and size table approved by the owner | size estimate only (`gen/pack.py`) |
| 5 | Placement | | |
| 6 | Routing | | |
| 7 | 3D and mechanical | | |
| 8 | Fab files | `checks/run_all.py` all PASS | |
| 9 | Audit | `AUDIT.md` round with no open BLOCKER or BUG | |
| 10 | Order | owner's word; `checks/release.py` | |
| 11 | Bring-up | `REQUIREMENTS.md` T1-T6 | |

## Decisions already made (do not re-ask)
- 2026-12-12 Separate research project; nothing carries into v1 (#143). "Make sure it doesn't carry into the existing board."
- 2026-12-12 Keep 1 J capability, run at a half or a third (owner, chat).

## PROPOSED (Claude), not decided
- Series SCR pair in the return (single-fault DC protection): `docs/design.md`.
- Trigger from a 170 V clamped tap, MODE 90-150-0 coil: `docs/sourcing.md`.
- kV diode strings in a potted head with the coil, so the board carries ≤ 312 V (62 × 65 mm vs 62 × 120 mm).

## Checks
<!-- checks:start -->
| Check | Result | Summary | Date | Files (sha256/12) |
| --- | --- | --- | --- | --- |
| Netlist self-check | PASS | PASS self-check | 2026-12-12 | `netlist.py` 3a4676ac673e, `base_v1_hybrid_variant.json` 78474d40bcea, `base_v1_bench_parts.json` 752e8f111ff1 |

Written by `checks/run_all.py` at commit 848b81e. Don't edit by hand.
<!-- checks:end -->

## Bring-up results
| Test | Board # | Reading | Pass? | Date |
| --- | --- | --- | --- | --- |

## Open
- Hair breakdown and arc holding at 312 V: physical (T5). Decides whether the hybrid lives. Owner.
- Delivered-energy limit beside #113 before any animal use. Owner.
- Trigger coil: read BO-02-3 / TC-B40 specs; one MODE 90-150-0 in hand for pinout and insulation. Owner's buy.
- Next for Claude (no spend): KiCad schematic and a placed board from `gen/netlist.py`, the potted-head drawing, a
  cold-ESR sweep in `sim/hybrid.py`, the upper-SCR turn-on delay with a real SCR model.
