# Fab files — v1 (revision B)

**Released 2026-12-10; re-released 2026-12-11 at commit d5a124e by `checks/release.py B` (Q1 AO3422, R35's land, after Codex PR #111; then GND pour back to 2.5 mm from HV pads, DANGER label on the board, a stray track removed, after sidewinderzz PR #117; then the Fencecraft logo and project text on the back silkscreen, silk only; owner). Ordered 2026-12-15 from JLCPCB (order number: owner to add), 5 boards, all 5 assembled; these files are the exact upload.** Re-releasing B replaces these files until then (`release.py`, owner 2026-12-10). When the order is placed, add the date,
fab and order number here and a row in `../../ORDERS.md`; these files are then the exact upload.

| File | What |
| --- | --- |
| `stimulus_b-gerbers.zip` | Gerbers and drill, 68 × 60 mm (2.68 × 2.36 in, measured from Edge_Cuts), 2 layers |
| `stimulus_b-bom.csv` | BOM for JLC assembly (top side, 85 placed parts, 47 lines) |
| `stimulus_b-cpl.csv` | CPL (rotations from `checks/jlc_rotation_stimulus_b.json`) |
| `not-fitted.csv` | 8 parts not fitted, and why |
| `owner-parts.csv` | 4 hand-soldered parts: C6, C6B (back), J2, J3 (LCSC numbers there) |
| `RELEASE.json` | Commit, file hashes and the checks that passed |

## Check table (2026-12-11, `checks/last_run.json`, 20/20)
| Check | Result |
| --- | --- |
| DRC | 0 errors, 0 unconnected, 132 warnings (silk only; refilled; board sha 92a5cab44468, `checks/drc_record.py`). No `drc-report.json` here since 2026-12-11: the gate only takes files a check hashed (AUDIT B-R1, open) |
| CPL rotation / pin names | pass (`jlc_rotation.py`, board B table) |
| High-voltage clearances | rules proven to fire (`rules_fire.py`); HV-screw 3.85 mm, HV-edge 2.55 mm (measured) |
| Netlist vs board | match; schematic `board/sch_b` 56 nets, 0 problems |
| Audit | AUDIT.md round 9 (silk branding delta, Claude only, **not independent**); round 8 sidewinderzz PR #117; round 7 Codex PR #111/#112 independent, all BUGs fixed |

Notes for the order: C6B's LCSC listing text says "50uF", but MPD505K is 5 µF (the right part). C1/C2 use C45783, end of
life but in stock (owner kept it, 2026-12-10). T2 (output transformer) is not on this board's order.
