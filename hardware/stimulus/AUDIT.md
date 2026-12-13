# Audit — Open Pasture pulse board
Per-option files: `options/` (README, A-F, interface.md), 2026-12-08.

## Hand-off (2026-12-09: rev A bench board, round 4, a delta check only)
- **Round 4 checks only what changed since round 3** (pack A-r3 at 52a1930). Round 3 (Claude + ChatGPT) found nothing
  wrong in the copper, gerbers, BOM or CPL; the copper is still unchanged (board sha256 5f5ad726e288, as before).
- **The diff** is `delta-52a1930.patch` (design and check files; docs included). In it:
  1. `gen/assembly_a.py` and `docs/assembly-a.pdf`: T1B and C4B now read "no footprint" in the parts table (R3-5).
     The release gate counts any generator change as a design change, so it needs this look.
  2. `archive/rev-a/bringup-a.md` T8 and the new `docs/bench-drive-a.md`: the battery-pull test (R3-1) and an ESP32 bench
     drive sketch (R3-2). Is T8 now able to pass on a good board? Is the sketch's ARM 40 kHz / 1.71 µs right against
     `charger.py` `f_sched`, and does it drop ARM and FIRE when VBAT goes?
  3. `checks/rules_fire.py`: a new HV-HV case, and `--all-track-errors` on every DRC call (the flaky case's cause).
     `checks/run_all.py`: a last line starting FAIL now counts as a fail.
- **Known and accepted (don't re-report):** everything in the Round 1-3 tables marked fixed or accepted, including
  GP3-10 (accepted for ordering by the owner); the three physical blockers; CPL rotations and silk are the owner's look
  in JLC's preview before paying.
- **Verdict wanted:** does the diff introduce anything wrong? Yes or no, with the line.

## Round 3 hand-off (2026-12-09: rev A bench board, round 3, confirming the round-2 fixes)
- **Round 3 is a confirmation round.** Round 2 (an independent Claude) said "almost: yes after six small fixes, none of
  which touches the layout". The copper is unchanged since round 2 (`stimulus_a.kicad_pcb` sha256 starts 5f5ad726e288,
  as in round 2's pack). What changed is listed in `archive/rev-a/changelog-a.md` and the Round 2 table in `AUDIT.md`.
- **Check first:** (1) the DRC rules file `stimulus_a.kicad_dru`, rewritten after round 2 found two real rule bugs:
  is "LV" now truly "none of the named classes", are the part exemptions limited to the part's own nets, are the
  same-class rules (HV-HV 2.5 mm, MVn-MVn 0.6 mm) justified by the voltage map? With KiCad: run DRC and
  `rules_fire.py` (6 cases). (2) the wired schematic `schematic_a.pdf` (block diagram on page 1): can you follow the
  charger loop, the dividers, the OV cut, the dump and the SCR gate, and are the node voltages right? (3) the
  bring-up plan's numbers: OV cut 327 V nominal (317-337 V), ARM 40 kHz / 1.7 µs, the 150 V first stage. (4) the
  handling and swap recipes after the F2, F4 and F6 fixes.
- **Known and accepted (don't re-report):** everything in the Round 1 and Round 2 tables marked fixed or accepted; the
  three physical blockers; the CPL rotations are checked by `jlc_rotation.py` and must also be looked at in JLC's
  preview by the owner before paying (ORDERS.md step 4).
- **Everything else from round 2's brief still holds** (below).

## Round 2 hand-off (2026-12-09: rev A bench board, round 2 after the round-1 fixes)
- **Round 2 is a re-check, not a fresh audit.** Round 1 (Claude + ChatGPT) said "not yet": provenance, no swap path for
  the SCR/D4, no drawn schematic or wiring/assembly docs. What changed since then is in `archive/rev-a/changelog-a.md`; how each finding
  was handled is in `AUDIT.md` (Round 1 table). The board is now 95 × 83 mm (was 75 mm tall).
- **Check first in round 2:** (1) open the board in KiCad (if you can) and run DRC yourself: neither round-1 reviewer could;
  (2) the new pads J4 (GND, 10 mm left of P1) and J5 (SCR gate): clearance, and whether the swap recipes in
  `archive/rev-a/handling-a.md` step 8 really isolate Q8 and D4; (3) the drawn schematic `schematic_a.pdf` against `gen_sch.py` and the
  board; (4) the bring-up plan `archive/rev-a/bringup-a.md` (multimeter only, owner's choice): are the pass numbers right, is the
  dummy 10 Ω primary load safe for the SCR, D4 and the film caps; (5) the fab zip hash: rerun `fab_a.py --check` or
  hash the zip against `last_run.json`.
- **Round 1's brief, still valid:**
  - **What this is:** the first PCB of the Fencecraft collar pulse stage, architecture A only (CANDIDATE.md): one Li-ion
  cell, flyback charger (TDK ATB3225 flash transformer, `T1`) to ~312 V on a 16.8 µF film store (C6 + C6B), OV cut at
  330 V, TVS backup, ARM detect, bleed/dump, FIRE interlock, BT151D SCR (`Q8`) switching the store into an **off-board**
  output transformer on wire pads (T2: P1 = HV, P2 = SW, S2 = secondary return through the 0.1 Ω shunt R36). A bench
  board: driven from a 6-pin header (J2) or the collar cable (J1). Not for animals. Nothing has been built.
  - **Files:** fab set (`stimulus_a-gerbers.zip`, `-bom.csv`, `-cpl.csv`, `not-fitted.csv`, `owner-parts.csv`), plain-text
  `stimulus_a-parts.txt` and `stimulus_a-nets.txt`, the KiCad board, project and DRC rules, the generators
  (`gen_board_a.py` layout, `fab_a.py` fab files, `gen_sch.py` parts/nets with a reason per part), `jlc_rotation.py`
  and its output, CANDIDATE.md, the renders.
  - **How it was made:** placement table and HV copper by hand in `gen_board_a.py`; Freerouting for the low-voltage nets;
  a grid finisher for what it left; GND pours both sides with stitching vias. Voltage classes: HV (~330 V) / MV1-MV3
  (divider chain steps) / PWR / LV, pairwise clearances in `stimulus_a.kicad_dru` (IPC-2221B B2 external uncoated, as
  transcribed: 0.6 / 1.25 / 2.5 mm for ≤100 / ≤300 / ≤500 V), exemptions only inside T1, Q4, Q8, D3-D6.
  - **Check first, highest value:** (1) the CPL rotations and positions (polarised and tab parts), (2) HV clearance and
  creepage on the actual copper, including the exemptions, (3) the pulse current loop (C6 → trunk → T2 P1 … P2 → Q8 →
  R35 → GND pour → C6) and the shunt loop (S2 → R36 → GND, E2 → R40 → GND): widths, thermal spokes, whether the 0.1 Ω
  shunt really sees the delivered current, (4) the netlist against the parts' datasheets (pin numbers), (5) silkscreen
  and the hand-solder parts.
  - **Known and accepted (don't re-report):** everything marked fixed or accepted in round 1 (AUDIT.md "Round 1", in
  this pack as `AUDIT.md`), including CL2: HV gaps inside rated parts are thin on a bare board, so the handling sheet
  says coat the HV side or stay at or below 150 V. Also: the three physical blockers in CANDIDATE.md (transformer, SCR/D4 surge,
  insulation) are bench questions this board exists to answer; J1/J3 JST rated −25 °C (bench board); ATB3225 NRND; the
  film caps' 3D model is a placeholder (KNSCHA lists no datasheet); C2999533's footprint is inferred (no EasyEDA data);
  the IPC table is transcribed, not checked against the standard; Freerouting output differs run to run.
  - **Outside models:** write your report as FINDINGS.md (from FINDINGS-TEMPLATE.md), findings as proposals. Don't
  edit design files.


## Round 1 hand-off (2026-12-09: rev A bench board, before round 1)
- **What this is:** the first PCB of the Fencecraft collar pulse stage, architecture A only (CANDIDATE.md): one Li-ion
  cell, flyback charger (TDK ATB3225 flash transformer, `T1`) to ~312 V on a 16.8 µF film store (C6 + C6B), OV cut at
  330 V, TVS backup, ARM detect, bleed/dump, FIRE interlock, BT151D SCR (`Q8`) switching the store into an **off-board**
  output transformer on wire pads (T2: P1 = HV, P2 = SW, S2 = secondary return through the 0.1 Ω shunt R36). A bench
  board: driven from a 6-pin header (J2) or the collar cable (J1). Not for animals. Nothing has been built.
- **Files:** fab set (`stimulus_a-gerbers.zip`, `-bom.csv`, `-cpl.csv`, `not-fitted.csv`, `owner-parts.csv`), plain-text
  `stimulus_a-parts.txt` and `stimulus_a-nets.txt`, the KiCad board, project and DRC rules, the generators
  (`gen_board_a.py` layout, `fab_a.py` fab files, `gen_sch.py` parts/nets with a reason per part), `jlc_rotation.py`
  and its output, CANDIDATE.md, the renders.
- **How it was made:** placement table and HV copper by hand in `gen_board_a.py`; Freerouting for the low-voltage nets;
  a grid finisher for what it left; GND pours both sides with stitching vias. Voltage classes: HV (~330 V) / MV1-MV3
  (divider chain steps) / PWR / LV, pairwise clearances in `stimulus_a.kicad_dru` (IPC-2221B B2 external uncoated, as
  transcribed: 0.6 / 1.25 / 2.5 mm for ≤100 / ≤300 / ≤500 V), exemptions only inside T1, Q4, Q8, D3-D6.
- **Check first, highest value:** (1) the CPL rotations and positions (polarised and tab parts), (2) HV clearance and
  creepage on the actual copper, including the exemptions, (3) the pulse current loop (C6 → trunk → T2 P1 … P2 → Q8 →
  R35 → GND pour → C6) and the shunt loop (S2 → R36 → GND, E2 → R40 → GND): widths, thermal spokes, whether the 0.1 Ω
  shunt really sees the delivered current, (4) the netlist against the parts' datasheets (pin numbers), (5) silkscreen
  and the hand-solder parts.
- **Known and accepted (don't re-report):** the three physical blockers in CANDIDATE.md (transformer, SCR/D4 surge,
  insulation) are bench questions this board exists to answer; J1/J3 JST rated −25 °C (bench board); ATB3225 NRND; the
  film caps' 3D model is a placeholder (KNSCHA lists no datasheet); C2999533's footprint is inferred (no EasyEDA data);
  the IPC table is transcribed, not checked against the standard; Freerouting output differs run to run.
- **Outside models:** write your report as FINDINGS.md (from FINDINGS-TEMPLATE.md), findings as proposals. Don't
  edit design files.

## Review this first (2026-12-08): the first-generation candidate
**[CANDIDATE.md](CANDIDATE.md)**: architecture A at its candidate values, with why A, the module numbers, the open
problems sorted (blocking / provisional / physical / qualification) and five questions for the reviewer. The six-way
hand-off below is the background it came from.

## Earlier hand-off (2026-12-08: design data round, nothing built, nothing chosen)
- **What this is:** the Fencecraft collar pulse stage, designed six ways (output architectures A-F) on one shared front
  end, to collect data for decisions. Owner: carry all six (#116 k); lock nothing. No KiCad schematic or layout yet.
- **Read, in order:** `archive/DESIGN-2026-12-08.md` (requirements and provenance then), `BLOCKS.md` (every block; B9: the six architectures,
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
### Round 1 — 2026-12-09, Claude ("CL") and ChatGPT ("GP"), merged by the owner's reviewer
Commit: 02416da (pack `audit/A-2026-12-09`). Raw report: `audit/FINDINGS-A-round1-merged-2026-12-09.md` (kept as written).
Verdict: not yet: provenance trail, a swap path for the switch and diode, a reviewed layout and a documentation set.
"Logan's definition" of ready-to-order (layout plus schematics, wiring and assembly docs) is quoted by the reviewer;
taken as the owner's word as relayed, not heard here directly.

| ID | Severity | Location | Evidence (numbers) | Smallest fix | Status |
| --- | --- | --- | --- | --- | --- |
| CL1/GP-F1 | BLOCKER | last_run.json vs pack | `fab_a.py` and the gerber zip hashes differ from the recorded run; 5 recorded inputs not in the pack. Confirmed here: fab_a.py changed after the run (parts/nets lists added), and the zip wasn't byte-stable | One commit for checks, pack and release; byte-stable zip; ship the inputs | fixed (this round): zip now byte-stable (same hash on rerun); pack rebuilt from one commit after `run_all.py`, with the sim inputs and the netlist |
| CL2 | RISK | Q4, T1, D4, Q8 | Smallest gaps under the HV rule are all inside declared part exemptions (Q4 0.53 mm, T1 1.2 mm); fine by maker ratings, thin for surface creepage on an uncoated bench board | Coat the HV area, or stay ≤ 150 V until coated | accepted: bench step in the handling sheet (coat before charging above 150 V); `rules_fire.py` now proves the rules fire |
| CL3 | BUG | Q8, D4 | The board can't try another SCR or a bigger diode without ruining pads | Wire pads in parallel, not fitted | fixed: J4 (GND) beside P1 and J5 (SCR gate); lift R35 to isolate Q8, lift D4 to swap the diode; board 75 → 83 mm tall |
| CL4 | NOTE | shunt, returns | Every secondary amp passes R36; copper heating ~1-2 K per pulse | none | agreed |
| CL5 | NOTE | B5, D20 | 0.8 J; bleed ~35 s tau; LED faint; secondary 21-24 kV open | Handling sheet; a defined discharge point | fixed: J4 + P1 is the bleed pair (silk "BLEED"); handling sheet in `docs/` |
| CL6 | NOTE | CANDIDATE.md | D4 sizing listed as ordinary design work and as blocker 2 | Keep under blocker 2 only | fixed |
| CL7 | NOTE | PLAN.md | Spare-transformer measurement dropped from the dated order | Measure it in parallel with the board | fixed (PLAN.md) |
| GP-F3 | NOTE | — | Physical qualification open | Separate an order gate from a use gate | fixed (PLAN.md) |
| GP-F4 | NOTE | pack INDEX | Generate / record / review / authorise are different states | Say which state the pack is in | ~~fixed (PROMPT.md)~~ **wrongly marked fixed**: round 2 found nothing in the pack. Fixed for real 2026-12-09 after round 2 (PROMPT.md "State of this pack") |
| Docs: schematic | GAP | — | No drawn schematic ("the biggest gap") | Generate one | done: `board/sch_a/schematic_a.pdf`, 10 block sheets from `gen/gen_sch_kicad_a.py`; its self-check matches the netlist on all 54 nets |
| Docs: wiring, assembly, block diagram, voltage map | GAP | — | Asked for in the findings' documentation set | Write them | done: `archive/rev-a/board-a-guide.md` (block diagram, wiring by silkscreen terminal, net voltage map), `docs/assembly-a.pdf` from `gen/assembly_a.py` |
| Docs: bring-up, handling | GAP | — | Bring-up draft needed the owner's agreement | Agree and write | done: `archive/rev-a/bringup-a.md` (owner 2026-12-09: multimeter only, T10 dropped; dummy 10 Ω primary load PROPOSED), `archive/rev-a/handling-a.md` |
| TK4 | done here | gen_sch.py | Not checked by the reviewers | Datasheet pin table | done: `archive/rev-a/pin-check-a.md`, every multi-pin part matches |

### Round 2 — 2026-12-09, Claude (independent reviewer, fresh context), on pack A-r2 at 4c35fe5
Commit: 4c35fe5
Raw report: `audit/FINDINGS-A-round2-2026-12-09.md` (kept as written). Verdict: "almost: yes after six small fixes, none
of which touches the layout". No KiCad on the reviewer's side (DRC, rotation and rules-fire taken from our records).

| ID | Severity | Location | Evidence | Smallest fix | Status |
| --- | --- | --- | --- | --- | --- |
| F1 | BUG (gate) | schematic_a.pdf | Parts with net labels, no wires: can't follow the circuit; C4B/T1B drawn but have no footprint | Draw wires, volts on HV nodes, drop C4B/T1B, ship the .kicad_sch | fixed: wires routed between same-net pins (dividers as chains, charger loop, gate network), flags only where a net leaves the sheet, volts noted at every HV/MV node, block diagram as page 1, T1B/C4B not drawn (noted); self-check now compares pin groups, 54 nets, 0 problems; `.kicad_sch` files in the pack |
| F2 | BUG | handling vs bring-up | Handling: ≤ 150 V until coated; bring-up charged to 330 V with no coating step | T0 coat, or say dry air | fixed: bring-up in two stages, stage 1 at ≤ 150 V on the bare board, full-voltage tests (★) after coating; bare full voltage is the owner's call, written down |
| F3 | BUG ×3 | archive/rev-a/bringup-a.md | (a) T4 ≤ 2.98 V fails a good board; (b) no ARM frequency/duty; (c) 5 µA not credible with C3 | Fix numbers | fixed: OV cut recomputed 327 V nominal, 317-337 V (VCAP 2.81-3.11 V) with 1 % parts; ARM 40 kHz, 1.7 µs high, from `sim/charger.py` f_sched at 0 V; T2 after 5 min soak, < 20 µA, note-don't-fail |
| F4 | BUG (doc) | handling step 8, guide | IGBT unsupported (120 µs drive); swapped SCR has no R33/C13 | Drop IGBT; add external gate network | fixed in archive/rev-a/handling-a.md, archive/rev-a/board-a-guide.md, gen_sch.py (J5 note), fab_a.py |
| F5 | RISK | DRC evidence | No board hash; no HV-PWR case; exemption leak untested | Hash, more cases | fixed, and it found two real rule bugs: (1) `NetClass == 'Default'` matched HV/MV copper in KiCad 10, so MV3-LV (0.6 mm) overrode HV-MV3 and MV1-MV3 (1.25 mm); (2) courtyard exemptions covered any track crossing the courtyard. Both fixed in `gen_board_a.py` rules(); board unchanged and still 0 errors; `rules_fire.py` now 6 cases incl. HV-PWR, HV-MV3, a foreign track inside Q4; `checks/drc_record.py` records every severity with the board sha256 and lists footprints without a courtyard (none) |
| F6 | NOTE | handling 2-3 | Bleed order; 0.25 vs 0.27 V | One number, safe order | fixed: 0.27 V (30 V) everywhere; clip to J4 first, battery off, insulated touch to P1 |
| F7 | NOTE | assembly-a.pdf | T2 pads not labelled | Label P1/P2/S2 | fixed: P1 marked "HV 312 V" |
| F8 | NOTE | schematic_a.pdf | 316 JavaScript pop-ups | Export without | fixed: `--exclude-pdf-property-popups`; no JavaScript actions left |
| F9 | NOTE | archive/rev-a/bringup-a.md | Say wirewound and why | Note it | fixed |
| GP-F4 | (round 1) | pack | Was marked fixed but wasn't | — | fixed for real (PROMPT.md "State of this pack") |
| CL7 | (round 1) | PLAN.md | Not in the pack | Ship it | PLAN.md in the next pack |
| TK1 | open | CPL | Rotation check needs pcbnew; reviewer could not run it | Owner looks at JLC's placement preview before paying | stays: ORDERS.md step 4 |

### Round 3 — 2026-12-09, Claude (R3) and ChatGPT (GP3), merged and adjudicated by Claude, on pack A-r3 at 52a1930
Commit: 52a1930
Raw: `audit/FINDINGS-A-round3-merged-2026-12-09.md`. Calls: Claude **order**; ChatGPT **don't order yet**. Both found
nothing wrong in the copper, gerbers, BOM or CPL; provenance closed (27 of 29 hashes match, the 2 absent are Marx-option
sims). The adjudication is a reviewer's view, not an owner decision.

| ID | Severity | Location | Evidence | Smallest fix | Status |
| --- | --- | --- | --- | --- | --- |
| R3-1 | BUG (doc) | archive/rev-a/bringup-a.md T8 | Battery pulled while the bench ARM drive runs: the ARM pump keeps the dump held off, a good board fails | Stop the drive with the battery | fixed: the bench drive watches VBAT on J2 "1" and drops ARM/FIRE under 2.5 V, as the collar MCU dies with its cell; T8 rewritten |
| R3-2 | BUG (doc) | bring-up | No bench drive for ARM 40 kHz / 1.7 µs, FIRE edge, stop at 1.36 V | A sketch or generator setting | fixed: `docs/bench-drive-a.md`, ESP32 sketch, compiled (core 3.3.11), not run; 40 kHz / 1.71 µs checked against `f_sched` over 3.0-4.2 V cells |
| R3-3 / GP3-03 | NOTE | pack | Two Marx sim files absent; handling/bring-up docs not hash-tied | Ship or say A-only | next pack ships `marx_system.py` and `t3_early.py` |
| GP3-04 | BUG (reporting) | run_all.py | Film-Marx entry "pass" with a FAIL summary (script exits 0) | Report the outcome | fixed: a last line starting FAIL is a fail (advisory, so it doesn't block) |
| R3-4 | NOTE | schematic | One page drawing the pulse loop and secondary return as closed paths | Optional | not done (optional; would change design files) |
| R3-5 / GP3-09 | NOTE | PLAN.md, assembly-a.pdf | 95 × 75 mm stale; T1B/C4B in the parts table with no footprint | Fix | fixed: 95 × 83 mm; T1B, C4B read "no footprint" |
| GP3-05 | RISK | rules_fire.py | Same-class rules have no mutation case | One HV-HV case | fixed: HV-HV case fires (1.5 mm vs 2.5 mm); MVn-MVn not added. Also found: the foreign-track case was flaky because DRC reports one error per track by default; `--all-track-errors` now in every DRC call in checks/ |
| GP3-06 | NOTE | silk | 58 silk warnings (29 pairs) | Look in JLC's preview | owner, with the rotation look (ORDERS.md step 4) |
| GP3-02 | NOTE | pack | Checks commit 66a3ada vs pack 52a1930 | Explain | fixed: INDEX now names the checks commit and the files changed since |
| GP3-07 | NOTE | schematic | Schematic and CSV share a generator: consistency is not electrical proof | — | accepted (reading, not sign-off) |
| GP3-10 | BLOCKER (bench readiness, GP) | — | No competent, equipped reviewer has established a controlled purpose for energising this board | (GP) qualified sign-off before order | accepted for ordering: the owner chose to order (CHOSEN, owner, 2026-12-09). Stays as the bench-operation gate in PLAN |
| GP3-11 / 12 | NOTE | PLAN.md | Qualification open; bench vs product governance | Name a bench gate | fixed: PLAN names a bench-operation gate (handling sheet + stage 1); who signs it is the owner's |

### Round 4 — 2026-12-09, delta check: Claude (engineering) and ChatGPT (intent), merged by Claude, on pack A-r4 at baee1f4
Commit: baee1f4
Raw: `audit/FINDINGS-A-round4-merged-2026-12-09.md`. Verdict on the diff since round 3: **nothing wrong** (copper,
gerbers, BOM, CPL byte-identical; T1B/C4B label confirmed; T8 works; HV-HV case and `--all-track-errors` sound).
ChatGPT withdrew GP3-10 as a purchase blocker. Both: stop auditing this copper unless something changes.

| ID | Severity | Location | Evidence | Smallest fix | Status |
| --- | --- | --- | --- | --- | --- |
| R4-1 | NOTE | bench drive, T8 | VBAT watch sees the pull only once the charger loads the rail (C1-C3 hold it); still passes | Type `x` at the pull | fixed: T8 and bench-drive-a.md |
| R4-2 | NOTE | stage 1 | Sketch never run; no scope | Meter Hz/duty on ARM before first charge | fixed: archive/rev-a/bringup-a.md "Before the first charge" |
| R4-3 | NOTE | sketch | ADC saturates near 3.1 V; 3-5 % not 2-3 % | Meter for stage 2 | fixed: bench-drive-a.md |
| R4-4 | NOTE | drc_record.py | Record lacked flags and script hash | Add both | fixed: `drc_flags`, `script_sha256` |
| R4-5 | NOTE | run_all.py | FAIL prefix also matched "Failures: 0" | `^FAIL\b` | fixed |
| R4-6 | NOTE | last_run.json | Runner, config and DRC wrapper not hashed | Hash them | fixed: `runner` in last_run.json |
| R4-7 | NOTE | AUDIT.md GP3-10 | Informal owner quote in a public table | "owner chose to order" | fixed (also PLAN.md) |
| GP4 | NOTE | process | Pre-layout circuit and test-plan review for future boards; give reviewers KiCad/ngspice | Skill proposal | owner's choice (not done) |


### Round 5 — 2026-12-10, v1 (board B): Claude self-review (NOT independent) plus a fresh Claude session's partial pass (#93)
Commit: 5c6c10a
Who: Claude, the session that laid v1 out, so a **self-review** (owner, 2026-12-10: outside review deferred until Codex
credits, "Do it for now, your capable"); plus a fresh Claude session's partial pass, PR #93. Raw reports:
`audit/FINDINGS-B-round1-claude-self-2026-12-10.md`, `audit/FINDINGS-B-round1-claude-2026-12-10.md`. Tasks: `review/TASKS-v1.md`.
Copper reviewed at 156d724; after it only silkscreen, the drawn schematic, docs and checks changed: copper, mask, paste,
outline and drill Gerbers of 156d724 and 5c6c10a compared byte for byte (dates stripped), identical.

| ID | Severity | Location | Finding | Fix | Status |
|---|---|---|---|---|---|
| F-B1 | RISK | SCRK, Q8.1 → R35.1 | The whole pulse ran ~5 mm on 0.8 mm copper (~40 K per pulse, INFERRED) | 2.0 mm, board and generator | fixed (owner, "Widen to 2 mm") |
| F-B2 | NOTE | D4 vs R35 GND | Freewheel loop ~4.5 cm² (rev A ~12) | — | accepted |
| F-B3 | NOTE | DRC check | No zone refill before DRC | `--refill-zones` | fixed |
| F-B4 | NOTE | C6/C6B GND leads | Six top parts within 1 mm of the leads | C6/C6B hand-soldered (fab owner-parts.csv) | fixed (hand-soldered) |
| F-B5 | NOTE | checks.json | Charger check named for 6.8 µF | renamed | fixed |
| F-B6 | NOTE | HV-edge | 2.55 mm against 2.5 mm | DRC enforces it; rule proven to fire | accepted |
| F-B7 | RISK | pin map | ARM (40 kHz) planned on a Wio NFC pin, "low frequency I/O only" (Nordic) | settle with a Wio in hand; not a board change | accepted (owner, stage 2 exit: to bring-up) |
| F-B8 | NOTE | silkscreen | v1 had no J2/J3 pin labels or bleed marker; the board said "not ordered" | back-side labels, board name (`gen_board_b.py` SILK_BACK) | fixed |
| B1-3 | NOTE | #93 | "No GND pour": wrong, pours exist and are filled | — | accepted (not a finding) |

No BLOCKER, no BUG. Not independent: an outside round (Codex or ChatGPT, `review/PROMPT-v1.md`) is still wanted when the
owner has credits.

### Round 6 — 2026-12-11, v1 (board B): Codex order-readiness (independent, PR #97) plus a stage 3 stock pass (Claude self-review)
Commit: 994c487
Who: Codex (`audit/FINDINGS-B-codex-order-readiness-2026-12-11.md`, at 0206f4b, **independent**) and Codex's firmware
contract review (`audit/FINDINGS-B-codex-firmware-contract-2026-12-11.md`); the stock pass is Claude, **self-review, not
independent**. No design file changed since the release at dcd34dc (only docs and collar firmware).
Stock pass: all 50 BOM and owner-parts lines in JLC's 2026-12-10 snapshot (pcbparts `jlc_get_parts`), all in stock,
all Economic assembly. Lowest: C55250715 (C6B) 816, C55250713 (C6) 1,390, C153308 (R10) 1,865, C249001 (T1) 2,626,
TP2021 3,178: each far over 2× a 2-board order.

| ID | Severity | Location | Finding | Fix | Status |
|---|---|---|---|---|---|
| B-R1 | NOTE | fab/B | Published `drc-report.json` is error-only and outside RELEASE.json's hashes | all-severity record with hashes at the next release (PLAN.md "Codex audits") | open |
| B-R2 | RISK | ORDERS.md | No preview, same-day stock or T2 sourcing in the evidence | steps added to ORDERS.md v1 | fixed |
| B-R3 | RISK | docs/bringup-v1.md | Bench-driver results could be read as collar behaviour | "what a pass shows" paragraph | fixed |
| B-I1 | BUG (integration) | collar firmware | Wio, sim and phone carried 10 µF / 250 V, not v1 | 15 µF / 312 V everywhere (owner) | fixed |
| B-I2 | RISK | firmware pulse record | STIM_FIRED from the store drop alone | HIT read, EV_PULSE delivery field | fixed |
| S6-1 | NOTE | C1/C2 C45783 | Obsolete (DigiKey), 4.4 M in stock (known, P9) | successor CL21A226MAYNNNE (C602037) at the next layout pass | accepted |
| S6-2 | NOTE | T1 C249001 | NRND (Mouser), 2,626 in stock (known) | fine for a first order; second source before a lot | accepted |
| S6-3 | RISK | Wio driver, pad 09 | ARM at 40 kHz now coded on an NFC pin (F-B7: Nordic "low frequency I/O") | settle with a Wio in hand; Grove D0/D1 is the fallback (not a board change) | accepted (as F-B7) |

No BLOCKER, no open BUG. Still wanted: an independent electrical review of the whole board (`review/PROMPT-v1.md`).

### Round 10 — 2026-12-11/12, v1 (board B): the outside assessment and the proportionality review, recorded (no design change)
Commit: d5a124e
Written 2026-12-12 by Claude so every review of v1 has a row here (STATE "Later"). The copper, BOM and CPL are those of round 9.
Sources: Codex PR #115 `audit/FINDINGS-B-assess-codex-2026-12-11.md` (C1-C3) and PR #116
`audit/FINDINGS-B-assess-codex-pass2-2026-12-11.md` (S1), both **independent**, verdict yes-after; Claude
`audit/FINDINGS-B-assess-claude-2026-12-11.md` (A1-A5, self-review); the proportionality review behind #131/#132
(`../../docs/decisions.md`). Triage text is in each file.

| ID | Severity | Location | Finding | Fix | Status |
|---|---|---|---|---|---|
| C1 | BUG (verification) | bringup-v1.md T4★ | a T4★ plateau doesn't prove the OV cut acted | T4★ now claims only that the charger stopped in the window; `run` stops above 365 V | fixed (claim narrowed; no causal OV test, owner: no more bench steps) |
| C2 | RISK | bringup-v1.md stage 1 | 1.05 V stop could pass 150 V | stage 1 stops at 130 V (≤ 141 V worst corner) | fixed |
| C3 | NOTE | bringup-v1.md | full-voltage FIRE recipe | Wio drive, `pulse 312` | fixed |
| S1 | RISK | pump interlock | interlock acquires after ARM starts | firmware sends FIRE only in SETTLE, ≥ 80 ms after ARM stops | accepted |
| A1 | RISK (integration) | collar firmware | 312 V target vs ADC at a low OV cut | per-collar `vmax` from T4★ (`cal`), #132 | fixed (firmware) |
| A2 | RISK (integration) | collar firmware | 3 s timeout from the sim | per-collar timeout from T4★; a timeout skips one pulse (#131) | fixed (firmware) |
| A3 | NOTE | collar firmware | overshoot wait outlasts the FIRE window | none (owner: no more safety logic now) | accepted |
| A4 | BUG (docs) | pinmap.csv | pre-Wio placeholder | rewritten | fixed |
| A5 | NOTE | bringup-v1.md | wording | fixed | fixed |

### Round 9 — 2026-12-11, v1 (board B): silkscreen branding delta (Claude self-review, NOT independent)
Commit: b1c1bd0
Owner asked for a logo on the board (2026-12-11, question tool: "Apply as shown"). `gen/patch_b_logo.py` (in
`checks/board_b_recipe.py`) adds B.SilkS only: the app logo (`app/web/icon.svg`, 11 mm) and four text lines in the clear
band above C6 (x 79-114, y 53.5-69 mm). The board file diff is additions only; every footprint, track and via identical
(recipe check PASS, 97 footprints, 1,049 tracks/vias); no copper, mask, paste, drill, BOM or CPL change. DRC 0 errors,
0 unconnected, 132 warnings, the same count and types as round 8 (the new silk adds no silk-over-copper or overlap).
Rendered from the back and read right way round.

| ID | Severity | Location | Finding | Fix | Status |
|---|---|---|---|---|---|
| L1 | NOTE | B.SilkS | some new text crosses tented vias; JLC may clip a few strokes | none needed: cosmetic | accepted |

### Round 8 — 2026-12-11, v1 (board B): sidewinderzz's order audit (PR #117, Claude Opus 5.5 run from the files only, independent of Logan's sessions; not of Claude as a model) plus Claude's delta check of the fix (self-review, NOT independent)
Commit: 1e63315
Who: `review/findings/claude-sidewinderzz-v1-order-2026-12-10.md` (S1-S4), reviewed at 8429fd1; all three board findings
re-confirmed on the post-92ce20b board before fixing; triage at the end of that file.
Delta check: board patched in place (`gen/patch_b_2026_12_11b.py`, in `checks/board_b_recipe.py`): every part at the same
place, every track and via identical except the one stray VCAP_ADC segment removed (1,050 → 1,049); the F.Cu GND pour
refilled under the fixed rules; silkscreen moved. Measured after: GND pour to D4 pad 1 (HV) 2.5 mm, Q4 pad 3 (DMPD) 2.5 mm,
D6 pad 1 (TVM, 172 V) 1.25 mm (its class rule). DRC 0 errors, 0 unconnected, 132 warnings (silk only; the 4 edge and 1
dangling gone). `checks/run_all.py` 20/20. Collar firmware commits since round 7 (#131, #132, bring-up console) change no
board or fab file and are not reviewed here.

| ID | Severity | Location | Finding | Fix | Status |
|---|---|---|---|---|---|
| S1 | BUG | stimulus_b.kicad_dru `inside` rules | GND pour 0.20 mm from D4/Q4 345 V and D6 172 V pads | zones excluded from the exemptions; refilled | fixed |
| S2 | BUG | F.SilkS | "DANGER 345 V" half off the bottom edge; C3/J3/D4 refs over the edge | moved to clear spots | fixed |
| S3 | NOTE | B.Cu VCAP_ADC | 17 mm dangling router leftover | deleted | fixed |
| S4 | NOTE | board/sch_b | no root sheet, so whole-design ERC/parity can't run | netlist-vs-board check covers connectivity | open (NOTE) |

### Round 7 — 2026-12-11, v1 (board B): Codex PR #111 (two passes) and #112 (independent), plus Claude's delta check of the re-release (self-review, NOT independent)
Commit: d7a1fab
Who: Codex `audit/FINDINGS-B-premortem-codex-2026-12-11.md` (CP1-CP4), `audit/FINDINGS-B-readiness-codex-2026-12-11.md`
(RD1-RD3), `audit/FINDINGS-B-bench-observability-codex-2026-12-11.md` (BP1-BP4), all **independent**; triage at the end of
each. The design delta (Q1, R35) was checked by Claude, then **independently by Codex (PR #114, `audit/FINDINGS-B-delta-codex-2026-12-11.md`): no BLOCKER or BUG; D1 RISK, R35's land covers the nominal terminal, not the full tolerance envelope (accepted: most of each terminal is on copper; inspect the joints after assembly).**
Delta check: board patched in place from dcd34dc (`gen/patch_b_2026_12_11.py`); every one of 1,050 tracks and vias identical,
every footprint at the same place; changed only R35's footprint (`R_2512_FOJAN_L`) and Q1's value. DRC 0 errors, 0
unconnected, 137 warnings (the same set as dcd34dc). `checks/run_all.py` 19/19. Q1 rotation correction 180° (as HL2310A).
AO3422 C37130 46,463 in stock live 2026-12-11, Economic.

| ID | Severity | Location | Finding | Fix | Status |
|---|---|---|---|---|---|
| CP1 | BUG (integration) | collar firmware | Wio drove ARM at a fixed 40 kHz | `op::arm_schedule` (00095aa) | fixed |
| CP2 | NOTE | sim/system.py | HIT sim uses 0.5 Ω, no R37/D11 | firmware threshold has margin; sim fix later | open (NOTE) |
| CP3 | RISK | Q1 | HL2310A unspecified at Vgs 2.4 V | AO3422, 200 mΩ max at 2.5 V (owner) | fixed |
| CP4 | NOTE | R35/R40 | 2512-L terminals 2.1 mm, KiCad land covered ~0.85 mm | R35 re-landed; R40 kept (6.5 A, copper between its pads) | fixed (R35) / accepted (R40) |
| RD1 | BUG (claim) | readiness-v1.md | "every unknown has an iron fix" unshown | withdrawn; "recovery not demonstrated" | fixed |
| RD2 | BUG (claim) | readiness-v1.md | lamp swap cuts ~30 % not 47 %; no recovery at 40 pF | corrected | fixed |
| RD3 | RISK | bringup-v1.md | dummy load di/dt unbounded | ≥ 7 µH air coil from stage 1 | fixed |
| BP1 | BUG | bench sketch | `p` after `F` sent no edge | refused while FIRE high | fixed |
| BP2 | BUG (verification) | bringup T5/T6 | final voltage met with an open SCR | 30 ms reading after FIRE; 80 ms control | fixed |
| BP3 | BUG | bench sketch | flat-zero VCAP charged forever | 2 s rise / 20 s watchdog | fixed |
| BP4 | RISK | bench sketch | 1.12 V stop could pass 150 V | 1.05 V stop | fixed |
