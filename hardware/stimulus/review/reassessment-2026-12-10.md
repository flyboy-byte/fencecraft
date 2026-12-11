# Fresh reassessment of pulse module A (Claude, new session, 2026-12-10)

Written as a fresh-context pass (no memory of the design threads), using the
[framework](../archive/engineering-review-framework.md), [workbook](../docs/electrical-math-workbook.md) and
[parts method](../archive/parts-selection-method.md). **PROPOSED**; findings are for the owner to pick from, not gates.
Commit reviewed: `git rev-parse --short HEAD` at the time of the PR. Tags as in the framework.

> **Scope note (added 2026-12-10, later).** Rev A is the proof design and is never ordered; **v1 (board B) is the one to order** (#120, #129). R5-1/R5-2 are kept
> as the lesson (a review verdict must name the hash it covers, and a copper change sends the review back); the stage-2 pass on v1 is
> [audit/FINDINGS-B-round1-claude-2026-12-10.md](../audit/FINDINGS-B-round1-claude-2026-12-10.md).

## What I could and could not run
| Done | Result |
|---|---|
| `apt-get update && apt-get install ngspice` (works here) then `checks/run_all.py` | 3 sims PASS (charger, system, system 15 µF/12 µH), schematic self-check PASS, stress budget PASS, datasheet index PASS |
| KiCad DRC, rules-fire, rotation, fab files | **Not run.** Ubuntu's KiCad is 7.0; the board files are KiCad 9 (`generator_version`). Someone with KiCad 9 must re-run them |
| Datasheet PDFs (`checks/datasheets.py --fetch`) | **Not fetched**: `pcbparts.dev` is blocked in this environment. So the FUXINSEMI BT151D, TP2021 and other PDFs were not re-read; I used the WAYON BT151 copy for the SCR |
| Arithmetic | All workbook tables recomputed in Python |

## Findings
| ID | Sev | Finding | Evidence | Smallest fix | Status |
|---|---|---|---|---|---|
| R5-1 | **RISK (decision-relevant)** | **The ORDER verdicts of rounds 3 and 4 were about copper that no longer exists.** Rounds 2-4 are tied to board sha256 `5f5ad726e288`. The board now is `4812ee137c67`. Between them, on 2026-12-09 after round 4's pack (11:34), six commits changed the copper: P1-P3 fixes (OV cut moved to VBAT, lighter pump, R290), R27 82.5 kΩ, R35/R40 to 2 mΩ alloy, OV cut raised (R10 41.2 kΩ), F1 fuse, D4 to S5MC. #121 (C6B to 5 µF) then changed the schematic. | `git log -- board/stimulus_a.kicad_pcb` gives `ac709b7` 5f5ad726 → `fb8127d`, `bb7a3ef`, `de25934`, `5ba6879`, `39bbbfe`, `37edfa4` → 4812ee13 (hashes from `git show <c>:...`). `audit/A-r4-2026-12-09/AUDIT.md:6,22` still says 5f5ad726 is "unchanged". Round 3's own text checks an OV cut of 327 V and VCAP 2.81-3.11 V; the board is now 333 V and 2.36-2.63 V | One delta review of what changed since 5f5ad726 (this pass covers the numbers, not the copper). The repo's own E1-E12 audit saw these changes, but it is the author's own review | open |
| R5-2 | RISK | **No fab files exist for the current board.** `fab/` holds only a template README; `ORDERS.md` step 1 needs `fab/A/stimulus_a-gerbers.zip` from `checks/release.py`, which needs KiCad 9 (`pcbnew`). STATE says the fab-files check PASSED on 4812ee13, but the zip is not in the repo | `ls fab`; `ORDERS.md:7-19` | Run `checks/release.py` on a KiCad 9 machine and commit `fab/A/` (the owner's JLC-preview step is also still ahead) | open |
| R5-3 | BUG (doc) | E3 double-fault figure stale: 1.81 J = 18.48 µF × 442² / 2. At 15 µF it is 1.61 J (+10 %), 1.47 J nominal. Worst single fault 0.98 J, not 1.10 J | workbook §1 | Correction lines in E3, STATE P12, PLAN; workbook §1 | **fixed in this PR** |
| R5-4 | BUG (doc) | Workbook §5 volt-seconds used 312 V under a 345 V header (10 % low): 3.5 / 4.6 mV·s, cores 210 / 46 / 38 cm²·turn | arithmetic | Table rows corrected | **fixed** |
| R5-5 | BUG (doc) | Bring-up dummy-load energies used 16.8 µF: 0.73 J at 312 V and 0.17 J at 150 V, not 0.8 / 0.19 J. Workbook: dump resistor 0.45 J each, not 0.49 J; meter loading on VCAP 0.8 %, not 1 % | arithmetic | Edited | **fixed** |
| R5-6 | NOTE | Workbook said BT151 ITSM is for 10 ms and I²t "of order 10²". Datasheet: ITSM 120 A for a full 50 Hz cycle (20 ms); I²t 72 A²s (WAYON copy), 45 A²s in the repo's own stress row for the BT151D. The I²t comparison at 4 A²s is still ≥ 11× inside but is not valid below 1 ms; the open SCR surge question stands | WAYON BT151 PDF | Edited | **fixed** |
| R5-7 | NOTE | Gate drive at −40 °C: `gen_sch.py` R32 says ~60 mA, CANDIDATE says 71 mA, and 2 × IGT_max × 2.4 ≈ 72 mA. At the maximum IGT the cold corner is marginal; at a typical part it has ~3× | WAYON IGT ≤ 15 mA; repo scaling factor 2.4 | Make the two docs agree; one cold fire test settles it | open |
| R5-8 | NOTE | Handling step 3's backup bleed "10 kΩ, 5 W" sees 12 W at first and 0.9 J in all; a thick-film 5 W part is not rated for that | arithmetic | Now says wirewound or pulse-rated | **fixed** |
| R5-9 | NOTE | C6B is now a 32 × 20 × 11 mm body in a 31.5 × 17 mm footprint. Checked on the copper: body spans y 77-97, nearest SMD parts at y ≈ 99 (about 1 mm), C6 body ends at y ≈ 74 (3 mm). It fits | `.kicad_pcb` positions, STATE P6 dimensions | none; confirm with the real part | checked |

## Verified, no change
- OV cut: 1.248 × (4 × 2.74 M + 41.2 k) / 41.2 k = 333.2 V; with the datasheet's 1.230-1.265 V reference alone 328-338 V; worst case 321.5-344.5 V (workbook §3). VCAP ratio 133.85; 322-345 V reads 2.41-2.58 V, so T4★'s 2.36-2.63 V window covers a good board with the divider's 1 %.
- Dump: τ = 0.30 s; 345 V to 30 V in 0.73 s, to 1 V in 1.75 s: "wait 2 s" holds. Dividers alone: ~1.9 MΩ × 15 µF = 28 s, so "a few minutes" holds.
- Charge energy: 0.73 J / 0.6 efficiency at 40 kHz and 1.9 µJ per cycle is ~16 s; T4★'s 60 s has 3× margin.
- SCR di/dt: 345 V / 7 µH = 49 A/µs (1.4 % under 50). The design relies on T2 leakage plus wiring ≥ 7 µH; the sims use 12 µH (29 A/µs). A real T2 below ~7 µH breaks the rating; this needs a measurement of whatever T2 is used.
- IPC-2221 spacing (1.25 / 2.5 mm) and IEC 60335-2-76 5 J / 1 Hz / 10 ms (1997+A1 text) confirmed.

## Does this change whether the board is ready to order?
The circuit arithmetic holds up and the corrections above are documentation, not design. The one thing that changes the answer is R5-1:
the "yes, order" came from reviewers who saw an earlier board, and no one but the author has reviewed the board as it now stands. That is
not a block (the owner's call, and the author's own E1-E12 audit did cover those changes), but a delta review is cheap compared with a
wrong order, and R5-2 means the order files must be regenerated on a KiCad 9 machine regardless.
Bring-up passes still do not settle the transformer, SCR surge or insulation questions.
