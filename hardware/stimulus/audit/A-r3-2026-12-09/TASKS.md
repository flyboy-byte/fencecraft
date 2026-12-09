# Review tasks: round 3 (rev A bench board, confirming the round-2 fixes)

Written 2026-12-09. Round 1 and 2 lists: `audit/A-2026-12-09/TASKS.md` and `audit/A-r2-2026-12-09/TASKS.md` (repo).
In order of value. Record every task in `FINDINGS.md`, even one you skipped.

| ID | Area | Question (answer it yes or no, with numbers) | Effort |
| --- | --- | --- | --- |
| TK1 | DRC rules | Is `stimulus_a.kicad_dru` right now: LV = none of the named classes; exemptions only for each part's own nets inside its courtyard; same-class rules; and with KiCad, DRC 0 errors and `rules_fire.py` all 6 cases firing? | M |
| TK2 | Schematic | Can you follow the circuit in `schematic_a.pdf` (charger loop, dividers, OV cut, dump, SCR gate)? Do the node voltages match `board-a-guide.md`? Does it match `stimulus_a-nets.txt`? | M |
| TK3 | Bring-up | Are the numbers in `bringup-a.md` right (OV window, ARM waveform from `sim/charger.py`, 150 V stage, T2 current, dummy load)? | M |
| TK4 | Handling | Do `handling-a.md` steps 2-4 and 8 now agree with the bring-up plan and the board? | S |
| TK5 | Provenance | One commit in `last_run.json`, INDEX and PROMPT; the files' hashes match; the board sha256 in `stimulus_a-drc-record.json` matches the `.kicad_pcb` | S |
| TK6 | Round 2 | Is each round-2 finding marked fixed (AUDIT.md Round 2 table) actually fixed? | S |
| TK7 | These docs | What was missing or unclear? | S |

Effort: S under 15 min, M 15-45 min (reading-only takes about twice as long).
