# Review tasks: round 4 (rev A, delta check since round 3 at 52a1930)

Written 2026-12-09. Earlier lists: `audit/A-*-2026-12-09/TASKS.md` (repo). Record every task in `FINDINGS.md`.

| ID | Area | Question (answer yes or no, with the line or numbers) | Effort |
| --- | --- | --- | --- |
| TK1 | Diff | Does anything in `delta-52a1930.patch` change the copper, gerbers, BOM or CPL? (It shouldn't: board sha256 5f5ad726e288) | S |
| TK2 | Assembly | Do T1B and C4B read "no footprint" in `assembly-a.pdf` page 2, and is nothing else in that table changed? | S |
| TK3 | T8 + bench drive | Can T8 pass on a good board now? Is ARM 40 kHz / 1.71 µs right against `charger.py` `f_sched`? Does the sketch drop ARM and FIRE when VBAT falls, and is anything in it unsafe? | M |
| TK4 | Checks | Is the HV-HV case a real test of the HV-HV rule? Is `--all-track-errors` the right fix for the flaky case? Does the FAIL-line rule in `run_all.py` misreport anything? | S |
| TK5 | These docs | What was missing or unclear? | S |

Effort: S under 15 min, M 15-45 min.
