# Requirements: Fencecraft pulse board v1

What v1 must do and be, as of 2026-12-12, gathered in one place from the owner's answers and the files named in each row.
Nothing here is new: each row points to where it was decided or measured. The rev A interview (95 × 83 mm bench board) is
in [archive/REQUIREMENTS-rev-a-2026-12-09.md](archive/REQUIREMENTS-rev-a-2026-12-09.md); the original scope and the
2026-12-08 stage design are in `archive/` beside it.

| Requirement | v1 answer | Source |
| --- | --- | --- |
| What v1 is | The collar's real pulse stage at collar size, ordered once; also the bench rig that answers the physical blockers once a real T2 exists | owner, 2026-12-10 (one order, LEANING); [CANDIDATE.md](CANDIDATE.md) blockers |
| Board | 68 × 60 mm (2.68 × 2.36 in), 2 layers, 4 × M3 holes, rounded corners | `fab/B/`; [docs/v1-layout-brief.md](docs/v1-layout-brief.md) |
| What it does | ARM (charge wave) and FIRE (one edge) in from the Wio; one pulse out through an off-board transformer; VCAP and HIT (delivery) back | [pinmap.csv](pinmap.csv); [BLOCKS.md](BLOCKS.md) |
| Output | Transformer only, ~300 V single-rail store. T2 is off the board on wire pads P1, P2, S2 (kV never on the PCB), needs ≥ 7 µH series inductance, and its secondary end in phase with P1 goes to S2 | owner, 2026-12-08/09; [docs/t2-spec.md](docs/t2-spec.md) |
| Energy | Store 10 + 5 µF film = 15 µF: 0.73 J at 312 V; 0.98 J worst case with the OV cut working (345 V, +10 % C); ~1.6 J if the cut fails (TVS 442 V), accepted. Ceiling 1 J stored with the cut working. Per pulse or per shock: OPEN | owner, 2026-12-08 to 2026-12-10; [STATE.md](STATE.md) "Decisions in force" |
| Faults | A dangerous board (over-voltage, an uncommanded or precharged store) stops pulses; other faults skip one pulse and alert. No hardware rate limit: firmware limits are enough, and a frozen MCU stops the ARM wave, so charging stops | owner, 2026-12-08 and 2026-12-11 |
| Delivery sense | Secondary shunt R36 (0.1 Ω) into a peak hold (HIT), plus the store's drop. 0.33 Ω spares for stage 3 | [audit/FINDINGS-B-math-claude-2026-12-12.md](audit/FINDINGS-B-math-claude-2026-12-12.md) M1, M2 |
| Power | Shares the collar's one Li-ion cell with the Wio Tracker L1, 3.0-4.2 V; how the feed splits waits for a Wio in hand | owner, 2026-12-09 (cell sharing); STATE LEANING |
| Drive | A Wio Tracker L1 running the collar firmware, not provisioned; J1 (GH 6-pin) to the Wio, J2 bench header, J3 battery | owner, 2026-12-11; [docs/bringup-v1.md](docs/bringup-v1.md) |
| Temperature | Every part rated -40 to +85 °C (-40 to 185 °F) | owner, 2026-12-09; [parts_research.md](parts_research.md) |
| HV spacing | HV to LV copper and to the edge ≥ 2.5 mm (IPC-2221B, 301-500 V, uncoated); the rules don't count on coating | [docs/v1-layout-brief.md](docs/v1-layout-brief.md); `board/stimulus_b.kicad_dru` |
| Sealing | Bench: stage 1 up to 150 V bare, full voltage only after conformal coating. Collar: coated, in a sealed box | [docs/bringup-v1.md](docs/bringup-v1.md); owner, 2026-12-09 |
| Assembly | JLC places SMD on top (Economic); the owner hand-solders C6 and C6B (through-hole, on the back), J2 and J3 | [ORDERS.md](ORDERS.md); `fab/B/owner-parts.csv` |
| Quantity | 5 PCBs; how many assembled is decided at the order (probably 5) | owner LEANING, 2026-12-11 |
| Test gear | Fluke 87 and an iron; no scope, no bench supply | owner |
| Ships to others? | No (personal and friends); regulations parked | owner |

## Risk probes and where each is handled
| Probe | Handled in |
| --- | --- |
| Draws from a lithium cell: brown-out, reversed lead | F1 fuse on the charger branch; cell-lost test T7 (sim pass); reversed-lead step in `docs/handling-v1.md` |
| Converts power (a flyback to ~312 V) | T1 and Q1 rows in `checks/stress.py`; T1's winding capacitance is open until a board (STATE "Open") |
| High voltage on the board | spacing rules above; DRC with the custom rules proven to fire (`checks/rules_fire.py`); self-biased dump and bleed (`BLOCKS.md` B5) |
| Switches a large pulse (SCR into a transformer) | Q8 and D4 rows in `checks/stress.py`; SCR surge margin is CANDIDATE blocker 2 (needs parts fired to failure) |
| Touches an animal | the energy ceiling and fault rule above; T2's insulation is CANDIDATE blocker 3 |
| Outdoors on an animal | the temperature rating above; coating and a sealed box for the collar |

## What working means
The bring-up tests in [docs/bringup-v1.md](docs/bringup-v1.md): T0-T7 at stage 1 (≤ 150 V, bare) and the ★ tests at full
voltage after coating; the T2 checks once a T2 exists. Changing a test needs a dated reason in `STATE.md`. Readiness to
order, with what is verified, can't be known and is unchecked: [docs/readiness-v1.md](docs/readiness-v1.md).
