# v1 (rev B) layout brief: every constraint the layout must meet, and where it came from

Collected 2026-12-10 from the v1 engineering topics (`../STATE.md` decisions, `../review/v1-engineering-log-2026-12-10.md`).
Generator: `../gen/gen_board_b.py` (starts from PR #80's collar layout); rules: `../board/stimulus_b.kicad_dru`.
The current draft board (59 × 56 mm, 24 DRC errors, 6 unconnected) predates most of this and is not a candidate.

## What the board is
| | | Source |
|---|---|---|
| Board | v1 = rev B, the one board ordered; 2 layers, 4 × M3 holes, rounded corners | #120 (LEANING) |
| Lives in | The collar's top unit, with the Wio L1 (50.8 × 52.0 mm, Seeed DXF), T2 and an 18650 | architecture A (LEANING) |
| Size | **Middle, not the smallest that routes**: margin for HV and a clean first route | owner, 2026-12-10 |
| Circuit | `../gen/gen_sch.py`, XFMR variant: store 10 + 5 µF KNSCHA (#121), F1, D4 = S5MC; J2 (bench header) and the charged lamp kept; J4/J5 dropped | #121, owner 2026-12-10 |
| Assembly | SMD on top by JLC; film caps C6/C6B are through-hole on the **back**, hand-soldered (not reflow-safe) | PR #80 layout; owner profile |

## HV clearance and isolation
| Rule | Value | Source |
|---|---|---|
| HV to LV/PWR copper, same layer | ≥ 2.5 mm | IPC-2221B B2, 301-500 V (from memory, E6 in the log); `stimulus_b.kicad_dru` |
| HV to board edge | ≥ 2.5 mm | audit E8-4; rule "HV-edge" |
| HV to a mounting hole | ≥ 3.65 mm from the hole edge (M3 head radius 2.75 mm + 2.5 mm), or nylon screws | rule "HV-screw" (NPTH pads only); E11 in the log |
| HV on B.Cu | allowed (isolation through 1.6 mm FR4); the **GND pour stays ≥ 2.5 mm back** from it | topic 1 |
| Under the film-cap bodies | **no HV copper** (dirt and dew collect there, coating doesn't reach); or raise the caps on standoffs | topic 1 |
| Coating | planned on the collar; the rules above don't count on it | audit E8 |
| TVS fault voltage | ~400-442 V still in the 2.5 mm band | topic 1 (INFERRED) |

## Loops and sensing
| Rule | Why | Source |
|---|---|---|
| Store → P1 and P2 → Q8 → R35 → store: one tight loop, no other current in it | 188-262 A pulses (sim) | E9 |
| **D4 at Q8 and the T2 pads** | Shrinks the freewheel loop (262 A) from across the board to a few mm | E9-1 |
| **Kelvin HIT**: sense straight across shunt R36 | The primary's ground bounce must not add to HIT | E9-2 |
| Charger hot loop C1/C2 → T1 → Q1 → sense: tight | Switching noise (GNSS 1575 MHz is the sensitive victim) | topic 1 |
| The ~6.5 A secondary return E2 → R40 → GND → R36 → S2 short | Shares GND with the logic | topic 1 |

## Edges, wires and grounds
| Rule | Source |
|---|---|
| **HV edge**: P1, P2, S2, E2 wire pads together on the edge that faces T2 in the box; T2's high end and E2 leave for the two electrode bars without crossing the board | architecture A, topic 4 |
| **LV edge**: J1 (to the Wio), J3 (battery) and J2 (bench) away from the HV edge | topic 4 |
| **J1 and J3 ground pads side by side, far from the pulse and charger loops** (single ground point) | topic 1, power feed |
| Keep both J3 and J1's VBAT pin: the power feed (split at the cell, or via the Wio) is decided later | owner, deferred |
| Silkscreen: terminal labels by every wire pad; "DANGER 345 V" kept on the board | skill rule 4; PR #80 |

## Mechanical
| | | Source |
|---|---|---|
| Tallest part | C6 at 24.5 mm (C6B 20 mm), on the back | KNSCHA datasheets |
| Stack | board 1.6 mm + caps 24.5 mm + top parts | — |
| T2 | off the board, beside it on short twisted leads; ~45 mm cube, ~100 g (INFERRED); its series inductance ≥ 7 µH | `t2-core-2026-12-10.md` |

## Still open (don't lay out around a guess)
- How the top unit holds its parts (side by side or stacked): held until T2 is real (owner).
- Wio L1 pins: its 4 pads all go to the pulse board (VCAP→02, HIT→29, ARM/FIRE→09/10, INFERRED); confirm on a board in hand.
- Electrode bars: material, anchor spacing (a few cm with ribs, INFERRED), the lead path in the strap.
