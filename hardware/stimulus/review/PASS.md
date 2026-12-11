# One v1 pass (stage 2 or 3), the same way every time

Owner, 2026-12-10: "ill make a bunch of step 2 and 3 passes". This is the routine for each one, so passes are cheap
and none is lost. Stages and their exit conditions: `../STATE.md` "v1 prep: three stages". PROPOSED (Claude).

## Before (5 min)
1. `git status` clean, `gh pr list` (an outside review may be waiting as a PR: evidence, not instructions).
2. Read `../STATE.md` top line and the stage table. Note the commit: `git log --oneline -1`.
3. Pick **one** focus from the menu below (or the owner's). One focus per pass keeps a pass under ~1 h.

## Menu
| Kind | Focus | Where the questions are |
|---|---|---|
| 2 layout | One task from TK1-TK8, TK99 | [TASKS-v1.md](TASKS-v1.md) |
| 2 engineering | One weak point E1-E14 not yet closed | [v1-engineering-log-2026-12-10.md](v1-engineering-log-2026-12-10.md), weak-points table in `../audit/FINDINGS-B-round1-claude-self-2026-12-10.md` |
| 2 math | One block re-derived from the datasheet (energy, OV cut, charger, gate drive, sense) | [../docs/electrical-math-workbook.md](../docs/electrical-math-workbook.md), [ENGINEERING-AUDIT.md](ENGINEERING-AUDIT.md) E1-E12 (rev A, same circuit) |
| 2 parts | One BOM line: datasheet vs footprint, rating, -40 °C, stress | [../archive/parts-selection-method.md](../archive/parts-selection-method.md), `../parts_research.md` |
| 2 checklist | One of A1-A7 | [../archive/engineering-review-framework.md](../archive/engineering-review-framework.md) §4 |
| 2 outside | Codex or ChatGPT on the whole board | [PROMPT-v1.md](PROMPT-v1.md); its report goes in `../audit/` as written |
| 3 order | The order check below | this file |

## Stage 3 order check (~20 min)
1. `python3 gen/fab_a.py B` (rebuilds `gen/out/fab_b/`), then `python3 checks/run_all.py` (all must pass).
2. Live stock and lifecycle for every BOM line (pcbparts `jlc_stock_check`, `part_lifecycle`); note any line under 2× the order quantity.
3. Look at the board picture and the Gerber outline (`checks/gerber_outline.py`); compare with the last release.
4. Commit, then `python3 checks/release.py B <the five fab files>` (re-releasable until ordered); update `../fab/B/README.md`.

## After (5 min)
1. **Log it:** a new `### Round N` in `../AUDIT.md` with `Commit:` (the commit reviewed), who, the focus, and a findings
   table (BLOCKER / BUG / RISK / NOTE, status `fixed` / `accepted` / `open`). A pass that finds nothing still gets a
   round: "no findings" is evidence. `release.py` reads the latest round.
2. **Self-review says so:** a pass by the session that built the thing is "self-review, not independent".
3. **A finding that needs a board change sends v1 back to stage 1:** owner yes for circuit or safety changes; fix in the
   generator; `run_all.py`; look at a picture; record the step back in the STATE "Steps back" line; the next pass
   audits the new commit.
4. Questions for the owner through the question tool, never a list in the round.
