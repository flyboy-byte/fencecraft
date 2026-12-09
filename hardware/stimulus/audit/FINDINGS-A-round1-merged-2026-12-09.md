# Findings: two independent reviewers, merged (Claude "CL" and ChatGPT "GP"), 2026-12-09

Reviewed: pack `A-2026-12-09` (PROMPT/INDEX say commit 02416da; `last_run.json` says 76c1803, see CL1). Mode: A, the pack only (CL also read the repo's A-transformer/CANDIDATE/sim files in the earlier round).
Tools: CL had a shell and Python, **no KiCad, no ngspice** (so no `kicad-cli` DRC, no `jlc_rotation.py`, no sim re-runs). GP: archive and provenance checks only, no simulations run.
Nothing here authorises fabrication use on animals. Ordering a bench board is a separate, smaller question (see Verdict).

## Verdict

Would I order these files as they are? **Not yet. The gate is a documentation-and-layout gate (Logan's definition of "safety before ordering"): a clean provenance trail, a layout that has been looked at properly, and a complete drawing set (section "The documentation set"). Plus one small board change (CL3). Not a redesign.**
- GP says no, mainly on evidence provenance and open qualification. CL agrees on provenance (checked and confirmed, CL1) and disagrees on one point: open transformer/SCR/insulation questions are gates for *using the circuit on an animal or calling it a product*, not for ordering five bare bench boards, whose purpose is to answer those questions.
- Release gate before ordering: (1) fix the provenance trail (CL1); (2) give the output switch and freewheel diode a swap path (CL3); (3) finish and review the layout (CL2, TK1-TK5 items not yet done); (4) produce the documentation set at the end of this file. Then order. The bench procedure (CL5) is a short how-to-use tutorial that ships with the board, not a gate.
- Keep A provisional, D as live fallback, three physical blockers open. Neither reviewer asks to reopen the architecture search.

## Coverage

| Task | Status | IDs | What was done |
|---|---|---|---|
| TK1 Fab files | PARTLY | CL1, GP-F1, CL8 | Re-hashed every file `last_run.json` records against the pack (CL). Nested gerber zip: CRC ok, 12 files (GP). CPL vs parts.txt: positions agree with a fixed (+50, -50) page offset, board starts at (50, 50) (CL, CALCULATED on Q4: parts 40.5/61.5 -> CPL 90.5/-111.5). **Rotations and EasyEDA pad alignment NOT checked** (needs KiCad). |
| TK2 HV clearance | PARTLY | CL2 | Own Python clearance check on the `.kicad_pcb` (segments, vias, pad rectangles sampled at 0.1 mm), using the DRC rule table. Every pair under the rule falls inside a declared exemption. No zone-pour check, no KiCad DRC. |
| TK3 Pulse loops | PARTLY | CL4, CL3 | Netlist trace of shunt and return, copper heating estimate. No layout trace of widths/spokes. |
| TK4 Netlist vs datasheets | NOT CHECKED | | No datasheets pulled. BT151D DPAK pin order (K/A/G) is the one I would verify against the exact LCSC C967628 sheet before order. |
| TK5 Silk, hand parts | NOT CHECKED | CL5 | Renders not reviewed in detail. Hand-parts list read (C6, C6B, J2, J3). |
| TK6 Docs | DONE | CL8 | |
| TK99 Beyond | DONE | CL3, CL5, CL6, CL7 | |

## Findings

| ID | Severity | Where | Evidence | Smallest fix |
|---|---|---|---|---|
| **CL1 / GP-F1** Release provenance | **BLOCKER for ordering (cheap to fix)** | `last_run.json` vs pack | CL re-hash (sha256 prefix): `gen_sch.py`, `.kicad_pcb`, `.kicad_pro`, `.kicad_dru`, `jlc_rotation.py`, BOM, CPL, not-fitted, owner-parts **match**. **`gen/fab_a.py` does not** (recorded 07e9b2690ef6, supplied e29cd742656a) and **the gerber zip does not** (ce77c66e8801 vs 9319a7373e09). Also the checks record is at 76c1803 while the pack says 02416da. The gerber-zip mismatch is probably a re-zip (zip timestamps), the script mismatch means the script changed after the DRC/fab gate ran. Neither is proven harmless. 5 of 16 recorded inputs are absent from the pack (`sim/charger.py`, `sim/system.py`, `sim/marx_system.py`, `sim/t3_early.py`, `gen/out/netlist_XFMR.json`): GP-F2, confirmed by CL. | Re-run `checks/run_all.py` and `fab_a.py` at one commit, hash the **unzipped** gerber files (not the zip), record one commit id in INDEX/PROMPT/last_run, and ship the five missing inputs or say they are excluded. |
| **CL2** Clearance exemptions: honest but thin on an uncoated board | RISK | `.kicad_pcb` | CL check, smallest gaps under the 2.5 mm HV rule (all inside declared exemptions): Q4 pads DMPD-GND/DG 0.53 mm (BSS127S, 600 V rated); T1 pads SA-VBAT 1.22 mm, DRAIN-SB 1.22 mm; tracks leaving T1 1.20-1.23 mm (exempt as "near T1": the rule says 0.75); D4 HV-GND 1.50 mm (SMA body); Q8 SW-SCRK / SW-GO 2.00 mm; R35/Q8 2.47 mm. Everything else is at or above rule. IPC-2221B B2 values 0.6/1.25/2.5 mm are right for 100/300/500 V external uncoated. The class voltages are sound (dividers step in four, MV classes consistent). Exemptions rely on part makers' internal spacing, which says nothing about surface creepage on a humid bench at 312 V (Q4 0.53 mm is the tightest). | Conformal-coat the HV area on the first boards, or do not charge above ~150 V until coated/dry. Run `kicad-cli pcb drc` and a deliberate-break copy as TK2 says; also check the GND pour clearance setting (not in my check). |
| **CL3** The bench board can't swap the two parts the three blockers are about | **BUG (for the board's own purpose)** | Q8 DPAK, D4 SMA | Blocker 2 is "fire ~10 SCR types to failure, and D4 (US1M, 30 A surge) carries 100-200 A ring-back". Q8 and D4 are single-footprint SMD parts. The board cannot try a pulse-rated TO-220 SCR, a flash IGBT, or a bigger diode without desoldering/ruining pads. | Add 3 wire pads in parallel with Q8 (A, K, G) and 2 in parallel with D4, DNF by default, so an external device or diode can be clipped in. One layout change; avoids a respin. |
| **CL4** Shunt and returns: correct | OK (NOTE) | `gen_sch.py:242-243`, `stimulus_a-nets.txt` | S2 goes only to RET, RET only to R36 (and D10), R36 to GND; electrode pad E2 goes through R40 to GND. So every amp of secondary current must pass R36, as intended (the old bypass is fixed). Pulse copper: 1.5 mm x 35 um trunk at 280 A, ~10 us effective, adiabatic rise ~1-2 K, Onderdonk fusing ~3 kA at 20 us. Heating is not the issue; loop inductance and the SCR are. Note E2 (animal electrode) is board GND. Fine for the bench, but for the collar it ties the animal contact to RF/battery ground (EMC and leakage note). | none now |
| **CL5** Handling and discharge: a short tutorial, not a safety gate | NOTE | B5, D20 | 0.8 J at 312 V. Passive bleed alone is ~35 s tau (dividers 11 M || 11 M || the new 4 M LED chain), ~3 min to ~2 V if the dump FET fails off. The LED (R400-R430, ~78 uA) is faint by design, so don't rely on it. T2's secondary lead reaches 21-24 kV open-circuit. | Ship the one-page "How to handle this board" below with the board (it is a tutorial, no PPE advice). One real design item survives: add a discharge test pad pair (with a 10-100 kohm bleeder on a jumper) so discharging is a defined action. |
| **CL6** CANDIDATE.md: blocker 2 is split, but its D4 half is still filed under "ordinary design work" | NOTE | CANDIDATE.md | D4 sizing appears in both the "blockers" and "ordinary design work" lists. It cannot be settled by desk work (no vendor data for 100-200 A, 20 us), so it belongs only under blocker 2. | Remove from the ordinary list. |
| **CL7** The review's path got partly dropped | NOTE | CANDIDATE.md | The earlier path was: (1) FMEA and cap restatement [done], (2) measure a bought fence-energiser spare, (3) wind ETD49-class sample, (4) bench-fire SCR types, (5) decide A or D, then PCB. The CANDIDATE blocker 1 text keeps "measure a fence-energiser spare" but the dated plan went to a PCB first. That is acceptable only because the board is explicitly the bench rig, so CL3 matters. Buying the spare transformer ($29-class) is still the cheapest first measurement and needs no board. | State the order in PLAN.md: spare transformer measurement in parallel with the board order. |
| **GP-F3** Physical qualification open | agree, scope it | | Transformer build, SCR repetitive rating, insulation at 25 kV, all open. CL agrees they are open and agrees they block animal use and any product claim. Disagrees that they block ordering the bench board. | State "order gate" vs "use gate" in PLAN.md. |
| **GP-F4** Review status vs release status | agree | | Keep generate / record / independent review / authorise as four separate states. CL1 is the concrete example of why: the DRC/fab gate recorded "pass" but not for the exact files shipped. | Add the four states to the pack's INDEX. |

## Point by point: the implementing agent's response to CL's first review

1. **Withdrew "saturation caps energy"**: agree. 2. **Hand-wound is custom magnetics, withdrawn framing**: agree. 3. **Transformer spec first draft "not buildable as written"; revised 1:25-1:30, ETD49-class, gapped, leakage 30-100 uH**: agree; it is my own arithmetic (INF, windows to confirm), so treat the 250 g / 70 mm / 2x thresholds as starting values the owner may change. 4. **1 J cap restated as nominal, 1.07 J at tolerance accepted (owner #113)**: acceptable, an owner decision; keep noting it is a proxy (the IEC fence limit is 5 J). 5. **Single-fault table added**: good; the interwinding-breakdown row is correctly marked "not simulable". Add two rows: the LED/R400 chain leaking (benign at 78 uA) and D20 LED shorted (benign). 6. **T6 stress case noted**: fine. 7. **Cost footnoted as subtotal**: fine.

## Where GP and CL agree, differ, or add

- **Agree:** A stays provisional; release hold is not a reopened architecture search; separate review from release (GP-F4); provenance hashes are wrong in two places (confirmed by CL's own re-hash, which also confirmed 9 files match, narrowing the problem to two items).
- **Differ:** GP's overall "no" rests on the evidence trail and open qualification together. CL splits them: provenance is a real pre-order blocker; qualification is not. GP did not look at the board or netlist; CL did only partly (no KiCad).
- **CL adds beyond GP:** the clearance numbers (CL2), the unswappable switch and diode (CL3), the shunt/return trace (CL4), and the bench hazard procedure (CL5).

## Checked and found right
- Netlist: shunt carries all secondary current (CL4). HV class members and IPC-2221B 0.6/1.25/2.5 mm rule values. Nine of eleven recorded artifacts hash-match. TVS part change (Brightking C78411) is the same SMBJ170A electrically. Gerber zip has 12 files and passes CRC (GP). CPL positions equal part positions plus a fixed page offset.

## Could not check
- JLC rotation and EasyEDA pad alignment (needs pcbnew); KiCad DRC; zone-pour clearances; pin numbers against datasheets (BT151D DPAK C967628 first, then BSS127S, SS8050, TLV7031, LM4041, ATB3225); silkscreen readability; any simulation (inputs absent, no ngspice).

## TK6: what would have made this faster
- One commit id everywhere. A `run_checks.sh` that hashes unzipped outputs. Include the five absent sim inputs or say they are excluded. State in PROMPT.md which tools the reviewer is expected to have: both reviewers lacked KiCad, so TK1/TK2/TK3 cannot be done by a chat-only reviewer; either ship the DRC report and rotation report as files, or say they are for a shell reviewer only.


## How to handle this board (tutorial, ship with the board)

1. **Charged means a few hundred volts on a 16.8 uF store.** After ARM stops the dump discharges it in about a second. If the dump has failed, the dividers bleed it in minutes. So: never assume zero, measure it.
2. **To check: meter on VCAP_ADC** (J2 pin 5, 0-3.3 V; multiply by 111 for store volts, 312 V reads 2.81 V) or on the HV test pad. Under ~2.5 V at the pin (about 30 V on the store) is discharged.
3. **To discharge on purpose:** stop ARM and wait for the dump (about 1 s), then bridge the discharge pads with the 10-100 kohm bleeder jumper (once CL5's pads exist). Never short the store with a screwdriver: the film caps and D4 see that current.
4. **Power-up order:** battery in with ARM low; check VBAT and a cold VCAP of 0; load connected (resistor, never an open lead) before the first ARM; then ARM, watch VCAP rise, FIRE, check VCAP falls.
5. **Loads:** resistor bank only (500 ohm / 50 ohm / 3.2 kohm, pulse-rated, several kV rated for the high-voltage side; a rated series string is better than one part). Keep T2's secondary lead short, off the board, away from the logic header and the scope ground, and never leave it open-circuit while armed (it will arc at 21-24 kV).
6. **Scope:** use a proper high-voltage probe on the secondary, and keep scope ground on the board GND only. Do not clip the probe ground to the secondary's low end through the shunt.
7. **When a part is hot or something smells:** ARM off, wait for VCAP, then touch.

## The documentation set (what "ready to order" means here)

Logan's definition: a good layout plus schematics, wiring diagrams and assembly docs. What the set should contain, and what the pack has now:

| Document | Contents | In the pack now? |
|---|---|---|
| **Schematic, drawn** | A real multi-sheet schematic (PDF from KiCad or an equivalent drawing), one sheet per block B1-B11, designators, values, voltages marked at HV nodes, DNF parts shown, polarity options R200-R203 shown | **No.** Only `gen_sch.py` (generator code) and a flat `nets.txt`. A person can't read the design from those. This is the biggest gap. |
| **Block diagram** | One page: charger, store, OV cut, dump, ARM/FIRE, SCR, shunt, T2, electrodes, with the safety interlocks drawn | No (only text in CANDIDATE.md) |
| **Net voltage map** | Per net: nominal and fault voltage, class (HV/MV1-3/PWR/LV), which rule applies | Partial: classes are in code and the .dru, no table for a reader |
| **Wiring diagram** | Every off-board connection: J1 collar cable (pins, names, colours), J2 bench header, J3 battery JST, T2 pads P1/P2/S2, E2, electrode 1 lead | No. `pinmap.csv` has signals but no drawing, no wire colours, no polarity picture |
| **Assembly drawing** | Top and bottom with designators, orientation marks, the hand-solder list (C6, C6B, J2, J3), which parts JLC places, DNF list, the T1 secondary polarity option (R200/R201 fitted, R202/R203 not), the T1B second-source option | Partial: `owner-parts.csv`, `not-fitted.csv`, renders without a labelled drawing |
| **Fab/provenance record** | One commit id, hashes of the unzipped gerbers, the DRC/rotation reports as files, the five missing sim inputs or a statement they are excluded | No (CL1) |
| **Layout review record** | A reviewed layout: KiCad DRC report, a deliberate-break proof the rules fire, pour clearances, creepage with and without coating, the pulse loop and shunt loop drawn on the board, thermal spokes | No: DRC is claimed (`last_run.json`) but not shipped as a file; CL2 is my approximate check only |
| **Bring-up test plan** | T1-T10 written down and agreed (the draft is in SCOPE.md, REQUIREMENTS.md says "copy here once the owner agrees"), each with pass/fail, in order, with the expected numbers | No, still a draft |
| **Handling tutorial** | The section above, one page | No (this item) |
| **Datasheet pin check** | A table per multi-pin part: pin numbers, datasheet page, match yes/no (BT151D DPAK C967628 first) | No (TK4 not done) |
| **Changelog and open items** | What changed since the last revision, what is known and accepted | Partial (HANDOFF.md) |

**The order of work I'd suggest:** (1) the drawn schematic and block diagram, since a reader needs it before the rest means anything; (2) the wiring and assembly drawings; (3) real KiCad DRC and rotation reports as files, plus the datasheet pin table; (4) the CL3 pads and the CL5 discharge pads in one layout change, then regenerate everything once at a single commit; (5) the bring-up plan and the one-page tutorial. After that, one more independent review of the exact files, with KiCad available to the reviewer.
