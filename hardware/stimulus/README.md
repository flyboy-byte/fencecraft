# Pulse board (stimulus stage), rev A

A bench board that charges a 15 µF film store (10 + 5 µF) to ~312 V from one Li-ion cell (3.0-4.2 V) and fires it through an
SCR into an off-board step-up transformer (T2) driving two electrodes. ~0.8 J stored. It is the cattle collar's pulse
stage, built first as a hand-held bench board to test the circuit. **Nothing is built or ordered yet, and nothing has been
measured on a bench.** The collar firmware that drives it: `../../firmware/common/src/stim.cpp`.

> [!WARNING]
> The store holds ~0.73 J at 312 V (~1.6 J if the over-voltage cut fails). Read [docs/handling-v1.md](docs/handling-v1.md)
> (v1, the board to order) before touching a built board; rev A's is [archive/rev-a/handling-a.md](archive/rev-a/handling-a.md).

**State:** [STATE.md](STATE.md), top line (the one state file for this board). Engineering audit E1-E12 done
2026-12-09, no blocker: [review/ENGINEERING-AUDIT.md](review/ENGINEERING-AUDIT.md), summary at its end.

---

## Review it from the repo (no pack needed)

1. Clone the repo; work in `hardware/stimulus/`.
2. Get the datasheets (not in git, makers' copyright): `python3 checks/datasheets.py --fetch` puts all 54 into
   `datasheets/`. [docs/datasheets.md](docs/datasheets.md) says which part each one is for.
3. Read [review/README.md](review/README.md): what to review, what is already known (don't re-report it), the
   severity and evidence rules, and where your findings file goes.
4. Optional, with a shell: `python3 checks/run_all.py` re-runs every check (13; all PASS on the current commit).

## Read in this order

| # | File | What it gives you |
|---|---|---|
| 1 | [STATE.md](STATE.md) | Status, decisions already made (don't re-ask), the parts-stage findings P1-P17, the checks table |
| 1b | **v1 (board B), the one to order:** is it ready: [docs/readiness-v1.md](docs/readiness-v1.md); [docs/bringup-v1.md](docs/bringup-v1.md), [docs/handling-v1.md](docs/handling-v1.md), [board/sch_b/schematic_b.pdf](board/sch_b/schematic_b.pdf); fab files `python3 gen/fab_a.py B` → `gen/out/fab_b/`; stage in STATE.md "v1 prep: three stages" | Rev A's circuit at 68 × 60 mm for the collar's top unit; rev A below is the proof design, never ordered |
| 2 | [archive/rev-a/board-a-guide.md](archive/rev-a/board-a-guide.md) | Board A in one page: block diagram, wiring by silkscreen terminal, the voltage on every net |
| 3 | [board/sch_a/schematic_a.pdf](board/sch_a/schematic_a.pdf) | The drawn schematic, 10 sheets (B1-B11) and a block diagram |
| 4 | [gen/gen_sch.py](gen/gen_sch.py) | **The netlist is code:** every part, its nets, its LCSC number and *why* it has that value. The schematic and board are generated from it |
| 5 | [review/ENGINEERING-AUDIT.md](review/ENGINEERING-AUDIT.md) | E1-E12: the circuit audited block by block, with the arithmetic, sims and open items |
| 6 | [docs/](docs/) | Board A's own documents: guide, bring-up plan, bench drive sketch, handling, pin check, datasheet index |
| 7 | [docs/engineering-review-framework.md](docs/engineering-review-framework.md) | **How we self-audit a board before ordering (PROPOSED)**: audit stages, checklists, reasoning methods, who reviews what; with the [math workbook](docs/electrical-math-workbook.md) and [parts method](docs/parts-selection-method.md) |

## Map of this folder

| Path | Role | Current? |
|---|---|---|
| `gen/` | Generators: `gen_sch.py` (netlist), `gen_board_a.py` / `gen_board_b.py` (placement, routing; B = v1; v1 today = the dcd34dc board + `patch_b_2026_12_11.py`, checked by `checks/board_b_recipe.py`), `render_b.sh` (v1 renders), `gen_sch_kicad_a.py` (drawn schematic; `B` for v1), `fab_a.py` (fab files; `B` for v1) | current |
| `board/` | Generated KiCad files: `stimulus_a.kicad_pcb` (rev A) and `stimulus_b.kicad_pcb` (v1), each with its `.kicad_dru` (clearance rules by voltage class), `sch_a/`, `sch_b/` | current, generated |
| `checks/` | Every check (`checks.json` lists them, `run_all.py` runs them): DRC, rule fire tests, rotation/pin names, stress budget, schematic self-check, sims, datasheet index | current |
| `sim/` | ngspice sims: `charger.py` (flyback), `system.py` (whole stage through safety sequences T1-T8), `xfmr_sat.py` and others | current; the MARX/split files are for dropped options |
| `docs/` | Board A's documents (guide, bring-up, bench drive, handling, pin check, changelog, datasheet index); v1's `bringup-v1.md` and `handling-v1.md` (rev A's with v1's terminals); `t2-core-2026-12-10.md`: T2's core and what the board needs from it; `v1-layout-brief.md`: every constraint the v1 layout must meet; `cost-v1-2026-12-11.md`: cost pass (fee swaps, per-board ideas); `readiness-v1.md`: verified / board-only (with iron fixes) / not checked, the table behind any "ready" | current |
| `review/` | How to review, the engineering audit, prompts and templates; [fresh reassessment 2026-12-10](review/reassessment-2026-12-10.md) | current |
| `REQUIREMENTS.md`, `parts_research.md`, `LESSONS.md`, `ORDERS.md` | The owner's answers; per-part facts; mistakes caught; orders (none) | current |
| `CANDIDATE.md`, `BLOCKS.md`, `DESIGN.md` | Candidate A (the transformer module board A builds), the block-by-block spec, and the collar stage as of 2026-12-08 (DESIGN.md still shows the 6.8 µF v0 store; board A has 16.8 µF) | background: the why behind board A |
| `SCOPE.md` | The original scope (2026-11-26), partly superseded (its own banner says what) | history |
| `AUDIT.md`, `audit/` | Layout/file audit rounds 1-4 (2026-12-09): `audit/FINDINGS-*.md` are the findings; the `A-*` folders are the packs those reviewers got | history; all findings fixed or accepted (STATE.md) |
| `collar/` | Collar-size layouts of board A, 57 × 55 and 60 × 52 mm (sidewinderzz, PR #80, folded in 2026-12-10); pre-F1/D4, needs the fixes in its README | start of the collar layout |
| `options/`, `archive/` | The six output options compared on 2026-12-08 (transformer chosen, the rest out); older design history | history |
| `lib/`, `renders/`, `review.html` | Project footprints; board pictures; the review page source | support |
| `fab/`, `firmware/` | Empty until an order (`checks/release.py` is the only way in); no MCU on this board | empty on purpose |
| `datasheets/` | Local PDFs, git-ignored (step 2 above) | local only |

## Run it

| Do | Command (from `hardware/stimulus/`) | Needs |
|---|---|---|
| All checks | `python3 checks/run_all.py` | Python 3, KiCad 10 (`kicad-cli`, `pcbnew`), ngspice; `numpy` in `../../.venv` |
| Regenerate | `python3 gen/gen_sch.py && python3 gen/gen_board_a.py` (run `checks/drift.py check` first) | + Freerouting 2.5 (Java) |
| Datasheets | `python3 checks/datasheets.py --fetch` | curl |

## Talks to

- **Collar firmware:** ARM (charge PWM), FIRE (one edge), VCAP (store / 133.8), HIT (delivery peak); pins in
  [pinmap.csv](pinmap.csv), logic in `../../firmware/common/src/stim.cpp`, limits in `../../firmware/common/include/op/limits.hpp`.
- **Output transformer T2:** off board, on wire pads P1/P2/S2; not chosen yet (STATE.md).
