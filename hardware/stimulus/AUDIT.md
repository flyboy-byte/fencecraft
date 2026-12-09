# Audit — Open Pasture pulse board
Per-option files: `options/` (README, A-F, interface.md), 2026-12-08.

## Review this first (2026-12-08): the first-generation candidate
**[CANDIDATE.md](CANDIDATE.md)**: architecture A at its candidate values, with why A, the module numbers, the open
problems sorted (blocking / provisional / physical / qualification) and five questions for the reviewer. The six-way
hand-off below is the background it came from.

## Hand-off (2026-12-08: design data round, nothing built, nothing chosen)
- **What this is:** the Fencecraft collar pulse stage, designed six ways (output architectures A-F) on one shared front
  end, to collect data for decisions. Owner: carry all six (#116 k); lock nothing. No KiCad schematic or layout yet.
- **Read, in order:** `DESIGN.md` (requirements and provenance), `BLOCKS.md` (every block; B9: the six architectures,
  the data round, module numbers), `../../docs/decisions.md` row #116 (a-k).
- **Code:** `gen/gen_sch.py` (parts, pins, nets, reasons; six variants; self-check), `gen/module_metrics.py`,
  `gen/gen_fp.py`; sims `sim/charger.py` and `sim/system.py` (the two checks), `sim/output_compare.py`,
  `sim/capability.py`, `sim/marx_trigger.py`. Run: `python3 gen/gen_sch.py`, `python3 checks/run_all.py` (ngspice).
- **Check first, highest value:**
  1. Models that set conclusions: linear output transformer (no saturation), ideal switches, the hair-gap arc model
     (strikes above V_bd, holds above 50 mA), electrolytic ESR left out except in the ESR sweep.
  2. The safety blocks B3-B7 (OV cut, ARM detect, dump, FIRE interlock) from first principles: can any single fault
     fire, hold charge, or exceed the energy cap? `sim/system.py` runs 7 sequences; what does it miss?
  3. The FIRE drive rework (gen_sch.py B7: U5, Q7, Q11, R32) and the single-fault table (BLOCKS.md B9 depth round 2).
  4. Part stress list in BLOCKS.md B9 (BT151 di/dt and µs surge, US1M ring-back, dump resistor pulse energy).
  5. Pin numbers in gen_sch.py against datasheets (checked against EasyEDA symbols; ATB pins from the TDK drawing).
  6. Anything stated as fact that is inference: claims are tagged DOC / INF / sim; flag any that aren't.
- **Known and open (don't re-report as new):** hair breakdown voltage unmeasured; ATB charger transformer NRND, 641 in
  stock; ATB secondary polarity unknown (both options on 2512 links); SPLIT negative rail's dump and OV cut are designed and logic-checked only (not in sim/system.py); CW leaks ~0.14 mA DC through its
  switch-string sharing resistors; B's film cap listing stocks ~79 boards; every placed part has an LCSC number (generic picks in gen_sch.py GENERIC, not
  cross-checked against datasheets beyond the listing's ratings); J1 connector rated -25 °C only; Marx opto
  continuous isolation unchecked; A and F reach ~21-24 kV in open air (sim/xfmr_sat.py: real resonant step-up, not an artefact as first written; breakdown not modelled).
- **Outside models:** write one report, `docs/audits/<model>-pulse-stage-<YYYY-MM-DD>.md`, findings as proposals
  (file:line, what's wrong, how to check). Don't edit decisions, ROADMAP or PLAN (AGENTS.md).

Build the pack for an outside reviewer with `checks/audit_pack.py <rev> <fab files>`.

## Report format
Verdict first: "Would I order these files as they are?"

| ID | Severity | Location | Evidence (numbers) | Smallest fix | Status |
| --- | --- | --- | --- | --- | --- |

Status: open / fixed (commit) / accepted (why). `checks/release.py` refuses while a BLOCKER or BUG is open.

Severity: BLOCKER = don't order; BUG = wrong but workable; RISK = could bite (state the condition);
NOTE. Then: what was checked and found correct, and what couldn't be checked.

## Rounds
### Round 1 — <YYYY-MM-DD>, <auditor>
Commit: <short hash audited>
Verdict: <would I order these files as they are?>

| ID | Severity | Location | Evidence (numbers) | Smallest fix | Status |
| --- | --- | --- | --- | --- | --- |
