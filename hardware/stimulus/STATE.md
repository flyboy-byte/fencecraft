# STATE — Open Pasture pulse board

Status: Stage 0 / 1, scoping (2026-11-26). Scaffolded; requirements drafted, not answered. Scope: `SCOPE.md`.
Revision in progress: none yet   Revisions used (never reused): none
Review pages: none yet

## Stages
Mark a stage done only when its exit condition is true. Strike through, don't delete.

| # | Stage | Exit condition | Done |
| --- | --- | --- | --- |
| 0 | Perfboard proof (PROPOSED, `SCOPE.md` §5) | Bench circuit hits V_MAX, fires into 500 Ω, abuse tests T3-T9 pass on the multimeter | |
| 1 | Requirements | `REQUIREMENTS.md` answered by the owner; breakout/perfboard ruled out | |
| 2 | Parts | Every part in `parts_research.md` with pinout, land pattern, temp rating, stock, source URL; real 3D model seen for user-handled and tall parts | |
| 3 | Schematic | Generated from code; netlist self-check passes | |
| 4 | Fit check | Artifact page with the to-scale picture and size table (mm + in) approved by the owner | |
| 5 | Placement | Fixed parts and critical loops locked; back side checked | |
| 6 | Routing | Best run chosen by DRC count, not router score; vias out of SMD pads | |
| 7 | 3D and mechanical | Access check done for every user-handled part; renders looked at, then published and approved by the owner | |
| 8 | Fab files | `checks/run_all.py` all PASS (DRC included, nothing skipped) on the current design | |
| 9 | Audit | `AUDIT.md` round with no open BLOCKER or BUG; earlier fixes re-confirmed | |
| 10 | Order | `checks/release.py` released `fab/<rev>/`; committed the same day; row in `ORDERS.md` | |
| 11 | Bring-up | Bring-up tests from `REQUIREMENTS.md` run and recorded below; RISK items checked; lessons in `LESSONS.md` | |

## Decisions already made (do not re-ask)
- None yet. Topology idea (SCR capacitor discharge, fence-charger style, dialed back) is the owner's leaning, **not a final choice** (`docs/decisions.md` #43 LEANING). Don't treat it as decided.

- 2026-11-26 Owner leans hard toward SCR + storage cap with the §8 trigger, and delegated the detailed design to Claude ("keep deciding best design"). Claude's choices: `DESIGN.md` (PROPOSED, not owner choices).

## Open questions (with Claude's proposed default)
- Stage 0 perfboard first? Owner leaning yes ("perf first is not a bad idea", 2026-11-26; decisions #48 LEANING). Default: yes.
- Pulse transformer source? Default: try a small stock pulse/ignition transformer on the perfboard first (`SCOPE.md` §4.1).
- Scope + HV probe for T10: buy, borrow or lab? No default; owner's call before animal use.
- Board size and location in the collar? Default: ~30 × 40 mm (1.2 × 1.6 in, inferred) in the top box.

## Checks
<!-- checks:start -->
Not run yet. `checks/run_all.py` writes this table from `checks/checks.json`; don't edit it by hand.
<!-- checks:end -->

## Bring-up results
| Test | Board # | Reading | Pass? | Date |
| --- | --- | --- | --- | --- |

## Firmware tested on
| Board revision | Firmware commit | Result |
| --- | --- | --- |

## Open
- <question or task, with who decides>
