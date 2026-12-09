## Hand-off (2026-12-09: rev A bench board, round 4, a delta check only)
- **Round 4 checks only what changed since round 3** (pack A-r3 at 52a1930). Round 3 (Claude + ChatGPT) found nothing
  wrong in the copper, gerbers, BOM or CPL; the copper is still unchanged (board sha256 5f5ad726e288, as before).
- **The diff** is `delta-52a1930.patch` (design and check files; docs included). In it:
  1. `gen/assembly_a.py` and `docs/assembly-a.pdf`: T1B and C4B now read "no footprint" in the parts table (R3-5).
     The release gate counts any generator change as a design change, so it needs this look.
  2. `docs/bringup-a.md` T8 and the new `docs/bench-drive-a.md`: the battery-pull test (R3-1) and an ESP32 bench
     drive sketch (R3-2). Is T8 now able to pass on a good board? Is the sketch's ARM 40 kHz / 1.71 µs right against
     `charger.py` `f_sched`, and does it drop ARM and FIRE when VBAT goes?
  3. `checks/rules_fire.py`: a new HV-HV case, and `--all-track-errors` on every DRC call (the flaky case's cause).
     `checks/run_all.py`: a last line starting FAIL now counts as a fail.
- **Known and accepted (don't re-report):** everything in the Round 1-3 tables marked fixed or accepted, including
  GP3-10 (accepted for ordering by the owner); the three physical blockers; CPL rotations and silk are the owner's look
  in JLC's preview before paying.
- **Verdict wanted:** does the diff introduce anything wrong? Yes or no, with the line.

