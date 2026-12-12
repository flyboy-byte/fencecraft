# Pulse board (stimulus stage): v1

The collar's pulse stage (#116). It charges a 15 µF film store (10 + 5 µF, #121) to ~312 V from one Li-ion cell
(3.0-4.2 V) and fires it through an SCR into an off-board output transformer (T2) driving two electrodes: ~0.73 J
stored. **v1** (file letter B, 68 × 60 mm, for the collar's top unit) is released to `fab/B/`, **not ordered, never
built, nothing measured.** It is driven by the collar firmware on a Wio Tracker L1 (`../../firmware/common/src/stim.cpp`).
Rev A (95 × 83 mm bench layout of the same circuit) was never ordered; its letter is burned.

> [!WARNING]
> The store holds ~0.73 J at 312 V (~1.6 J if the over-voltage cut fails). Read [docs/handling-v1.md](docs/handling-v1.md)
> before touching a built board.

**State:** [STATE.md](STATE.md) (status, decisions in force, open items, checks table).

## Review it from the repo
1. Work in `hardware/stimulus/`. Datasheets (not in git, makers' copyright): `python3 checks/datasheets.py --fetch`;
   [docs/datasheets.md](docs/datasheets.md) maps each to its part.
2. [review/README.md](review/README.md): what to review, what is already known, severity and evidence rules.
3. With a shell: `python3 checks/run_all.py` re-runs every check and rewrites STATE.md's checks table.

## Read in this order
| # | File | What it gives you |
|---|---|---|
| 1 | [STATE.md](STATE.md) | where v1 stands; decisions in force (don't re-ask) |
| 2 | [docs/readiness-v1.md](docs/readiness-v1.md) | verified / board-only / not checked: the table behind any "ready" |
| 3 | [board/sch_b/schematic_b.pdf](board/sch_b/schematic_b.pdf) | the drawn schematic |
| 4 | [gen/gen_sch.py](gen/gen_sch.py) | **the netlist is code:** every part, its nets, LCSC number and why it has that value |
| 5 | [review/ENGINEERING-AUDIT.md](review/ENGINEERING-AUDIT.md) | E1-E12: the circuit audited block by block, with arithmetic and sims |
| 6 | [docs/bringup-v1.md](docs/bringup-v1.md), [docs/handling-v1.md](docs/handling-v1.md) | bring-up on a Wio (stage 1 to 130 V), handling |

## Map of this folder
| Path | Role |
|---|---|
| `gen/` | generators: netlist (`gen_sch.py`), boards (`gen_board_b.py` = v1; v1 today = the dcd34dc board + `patch_b_2026_12_11.py`, checked by `checks/board_b_recipe.py`), drawn schematic, renders, fab files (`fab_a.py B`) |
| `board/` | generated KiCad files with their voltage-class rules (`.kicad_dru`); `stimulus_b` = v1, `stimulus_a` = rev A |
| `checks/` | every check (`checks.json`, `run_all.py`): DRC, rule-fire tests, rotation, stress budget, schematic self-check, sims, datasheet index, rebuild recipe |
| `sim/` | ngspice: charger, whole stage through safety sequences T1-T8, transformer |
| `docs/` | v1 documents: readiness, bring-up, handling, layout brief, T2 core, cost, [flow chart](docs/flow/index.html) of how the board works; method docs (review framework, math workbook, parts method; PROPOSED) |
| `review/`, `audit/`, `AUDIT.md` | review method, engineering audit, prompts; findings files and audit rounds (dated records) |
| `fab/B/` | v1 as released; reaches `fab/` only through `checks/release.py` |
| `REQUIREMENTS.md`, `parts_research.md`, `LESSONS.md`, `ORDERS.md` | owner's answers; per-part facts; mistakes caught; orders (none) |
| `DESIGN.md`, `BLOCKS.md`, `CANDIDATE.md` | the stage spec and the block-by-block reasoning behind it (background) |
| `collar/` | smaller layouts from PR #80 (pre-F1/D4; see its README) |
| `SCOPE.md`, `options/`, `archive/` | original scope, the six output options (transformer chosen), rev A and older state: history |
| `datasheets/` | local PDFs, git-ignored |

## Run it
| Do | Command (from `hardware/stimulus/`) | Needs |
|---|---|---|
| All checks | `python3 checks/run_all.py` | Python 3, KiCad 10 (`kicad-cli`, `pcbnew`), ngspice; `numpy` in `../../.venv` |
| Regenerate | `python3 checks/drift.py check` first, then the generators | + Freerouting 2.5 (Java) |
| Datasheets | `python3 checks/datasheets.py --fetch` | curl |

## Talks to
- **Collar firmware:** ARM (charge PWM), FIRE (one edge), VCAP (store / 133.8), HIT (delivery peak); pins in
  [pinmap.csv](pinmap.csv) (HIT and the Wio pads still to add), logic in `../../firmware/common/src/stim.cpp`, limits in
  `../../firmware/common/include/op/limits.hpp`.
- **Output transformer T2:** off board, on wire pads P1/P2/S2; not chosen (core open; must give ≥ 7 µH series L).
