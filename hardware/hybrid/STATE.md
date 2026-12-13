# STATE: hybrid pulse board (research, #143)

Status: two boards laid out from code (main 70 × 74 mm, trigger head 42 × 52 mm), parts sourced, small-animal collar costed; nothing ordered (2026-12-12)
Revision in progress: none   Revisions used (ordered; never reused): none
Review pages: none yet

## Stages
| # | Stage | Exit condition | Done |
| --- | --- | --- | --- |
| 1 | Requirements | `REQUIREMENTS.md` answered by the owner; breakout/perfboard ruled out | partly: owner's words on scope; the rest PROPOSED |
| 2 | Parts | Every part with pinout, land pattern, temp rating, stock, source | partly: all LCSC parts in stock (`docs/sourcing.md`); trigger coil pinout/size/temperature unknown |
| 3 | Schematic | Generated from code; netlist self-check passes | netlist yes (`gen/netlist.py` PASS); KiCad schematic not generated |
| 4 | Fit check | To-scale picture and size table approved by the owner | pictures in `renders/`; not shown to the owner yet |
| 5 | Placement | | main: packed by group (`gen/board_main.py`); head: by hand (`gen/board_head.py`) |
| 6 | Routing | 0 DRC errors, 0 unconnected | both boards (2026-12-12): main by Freerouting + `gen/board_fixup.py`, trigger loop and SCR pair by hand; head by hand |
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
- kV parts on a separate potted trigger head joined by four HV wires (H1 HV, H2 T+, H3 T-, H4 GND); main board ≤ 442 V.
- One YFW CL04-12 (12 kV, 60 A surge) per path instead of 10 × US1M (sim: ~3 % less delivered at 400 Ω).
- C15B Nichicon ULH2W2R2MNL1GS (D8): the D6.3 part's pads were under the 2.5 mm HV rule.
- Small-animal collar (sheep, goats), owner's idea LEANING: `smallcollar/bom.py`, ~$93 at ~100 (mostly est).
- Shrink pass (2026-12-12): J2/J3 left out (bench by a GH pigtail on J1), C16 film -> 2 x 100 nF 630 V 1812 MLCC; main board
  74 × 72 -> 70 × 74 mm. 70 × 70 placed but routed with 130+ errors (trigger loop scattered); 70 × 66 had no room for the
  2512 return resistors. The extra 4 mm of height is what lets the trigger stage sit by the link pads.

## Checks
<!-- checks:start -->
| Check | Result | Summary | Date | Files (sha256/12) |
| --- | --- | --- | --- | --- |
| Netlist self-check | PASS | PASS self-check | 2026-12-12 | `netlist.py` 5b628ae8fe32, `base_v1_hybrid_variant.json` 78474d40bcea, `base_v1_bench_parts.json` 752e8f111ff1 |
| Head board: DRC and kV gap | PASS | PASS head 42 x 52 mm: 0 DRC errors, 0 unconnected, kV gap 26.5 mm | 2026-12-12 | `board_head.py` a1875165cc8c, `head.kicad_pcb` 81c5aa83c178 |
| Main board DRC (errors) | PASS | DRC 0 errors (report checks/out/main-drc.json) | 2026-12-12 | `main.kicad_pcb` 3bc6581b6b82, `main.kicad_pro` 9ca5926621c1, `main.kicad_dru` 9a92abea25ed |

Written by `checks/run_all.py` at commit 8bf0043. Don't edit by hand.
<!-- checks:end -->

## Bring-up results
| Test | Board # | Reading | Pass? | Date |
| --- | --- | --- | --- | --- |

## Open
- Hair breakdown and arc holding at 312 V: physical (T5). Decides whether the hybrid lives. Owner.
- Delivered-energy limit beside #113 before any animal use. Owner.
- Trigger coil: read BO-02-3 / TC-B40 specs; one MODE 90-150-0 in hand for pinout and insulation. Owner's buy.
- CL04-12 operating temperature minimum (datasheet gives storage -40 only); its forward drop above 450 mA.
- Main board silk: a few reference labels overlap (R205B/C16, R206/R207, R33U/C13U); cosmetic, fix before any release.
- FT (fire-filter node) takes a 50 mm, 4-via path from the 0.2 mm finisher; fine for a slow RC node, tidy it by hand later.
- Next for Claude (no spend): KiCad schematic file (the netlist is code, no .kicad_sch yet), the head's potting and
  coil mounting, a cold-ESR sweep with the CL04-12, the upper-SCR turn-on delay with a real SCR model, an audit round.
