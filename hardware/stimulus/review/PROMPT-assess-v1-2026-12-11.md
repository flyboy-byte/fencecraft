# Paste-ready prompt: assess v1 for ordering (2026-12-11)

For Codex, ChatGPT or another model with the repo. Paste everything below the line.

---

You are assessing whether the Fencecraft pulse board **v1** (KiCad revision letter B) should be ordered from JLCPCB now
(~$100-150 for a few assembled boards). Repo: `flyboy-byte/fencecraft`, folder `hardware/stimulus/`. Review **`main` at or
after the commit that added this file**; say the exact commit you read. The owner has a multimeter and a soldering iron
only (no scope, no bench supply), and will drive the board from an ESP32 first, the Wio Tracker L1 collar later.

**The question:** would you order v1 as released in `fab/B/` today? Answer yes / no / yes-after-X in the first line, then
the evidence. The owner's fear is specific: an order wasted on a simple, findable mistake (a wrong part, a swapped pin,
a math error, a test plan that can't tell a good board from a bad one). Find those. Not "is the design optimal".

**Read in this order:**
1. `docs/readiness-v1.md` (the claims: verified / only a board can show / not checked).
2. `STATE.md` top, `AUDIT.md` round 7, `fab/B/README.md` and `RELEASE.json`.
3. `docs/bringup-v1.md`, `docs/bench-drive-a.md` (the ESP32 sketch), `docs/handling-v1.md`.
4. As needed: `gen/gen_sch.py` (netlist, parts, LCSC numbers), `board/stimulus_b.kicad_pcb`, `checks/`, `sim/`,
   `datasheets/` (fetch with `checks/datasheets.py` if missing), the collar side in `../../firmware/collar/src/board_hal.cpp`
   and `../../firmware/common/src/stim.cpp`.

**Already found and closed (don't re-report unless the fix is wrong):** Codex PRs #111 (CP1-CP4, RD1-RD3), #112 (BP1-BP4),
#113 (F1-F2), #114 (D1), each with a triage section in its findings file. If you think a fix is wrong or incomplete, say
which and show it.

**Attack these hardest:**
- Anything in the "Verified" column that the cited evidence doesn't actually show.
- Parts: every fitted part's LCSC number against its datasheet (value, rating, package, pinout, temperature), especially
  ones no one has read by datasheet (`docs/readiness-v1.md` row 4 names those that were).
- The board as a circuit at the bench: can the ESP32 sketch and the bring-up steps reach each pass criterion on a good
  board, and would each step catch a bad one? A test that passes on a broken board is a finding.
- The collar firmware against this board: pins, ADC scaling, ARM waveform, FIRE edge, timing constants in `limits.hpp`.
- Anything that needs a second order to fix that an iron, a jumper wire or firmware couldn't.

**Rules:** don't edit design files, firmware, `STATE.md`, `PLAN.md` or decisions. Write one report,
`audit/FINDINGS-B-assess-<model>-2026-12-11.md`, from `review/FINDINGS-TEMPLATE.md`. Tag every claim RAN / READ /
CALCULATED / INFERRED; severity BLOCKER (don't order) / BUG / RISK / NOTE; a smallest fix for each. Say what you did
**not** check. A short report with real findings beats a long one. Open it as a PR; the owner and Claude triage it.
