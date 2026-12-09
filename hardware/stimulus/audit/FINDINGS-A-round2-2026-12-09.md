# Findings, round 2: Claude (independent reviewer), 2026-12-09

Reviewed: `review2.zip` (pack `A-r2-2026-12-09`, commit 4c35fe5) and `schematic_a.pdf` (byte-identical to the copy in the zip), against the round-1 merged FINDINGS and the release gate Logan set: provenance, a reviewed layout, a complete documentation set, swap and discharge pads.
Tools: shell and Python, `pdftotext`/`pdftoppm`. **No KiCad, no ngspice** (same as round 1): no `kicad-cli` DRC, no `jlc_rotation.py`, no `rules_fire.py`, no sim re-run. Nothing here authorises fabrication use on animals.

## Verdict

Would I order these files as they are? **Almost: yes after six small fixes, none of which touches the layout.** The round-1 blockers (provenance, no swap path, no drawings, no handling or bring-up plan) are closed or mostly closed. What is left is two documentation errors that would mislead the person at the bench (F2, F3), one drawing that doesn't yet read as a circuit (F1), and a short list of confirm-before-paying items. The three physical blockers (transformer, SCR/D4, insulation) are unchanged and are what the board exists to answer.

## Round-1 findings: what is closed, open, partly closed

| Round-1 item | Status | Evidence |
|---|---|---|
| **CL1 / GP-F1 provenance** | **CLOSED** | I re-hashed every file `last_run.json` records. All 18 files present in the pack **match** (including `fab_a.py`, the gerber zip, the CPL, `.kicad_pcb/.pro/.dru`, `gen_sch.py`, `netlist_XFMR.json`). The five sim/netlist inputs missing in round 1 are now shipped and match. One commit id (4c35fe5) in INDEX, PROMPT and `last_run.json`. The gerber zip is byte-stable (all 12 entries dated 2026-01-01). Leftover: the 10 schematic source files (`B1..B11.kicad_sch`, hashes recorded) are not in the pack, so the schematic can't be regenerated or opened in KiCad by a reviewer. |
| **GP-F2 missing inputs** | CLOSED | as above |
| **CL2 clearance / layout reviewed** | **MOSTLY CLOSED** | `stimulus_a-drc.json` is shipped: KiCad 10.0.8, 0 violations, 0 unconnected. `rules_fire.py` added after the round-1 lesson that the rules "fired" for the wrong reason. My own geometry check (Python on the `.kicad_pcb`, approximate) gives the same smallest gaps as round 1, all inside declared exemptions: Q4 0.53 mm, T1 1.20-1.23 mm, D4 1.50 mm, Q8 2.00 mm; J4/J5 and the new LED chain raise nothing; one near-miss at D6 TVS to GND 1.22 mm against a 1.25 mm rule is inside my model's error (pad corners) and KiCad passes it. See F5 for what still isn't shown. |
| **CL3 swap pads** | **CLOSED for SCRs, wrong for IGBTs** | J4 (GND) and J5 (SCR gate) exist on the board and in the netlist. Recipe in `handling-a.md` step 8 works for a replacement SCR. See F4. |
| **CL5 handling tutorial** | **CLOSED with two fixes** | `handling-a.md` is one page, no PPE advice, measure-then-discharge, a defined bleed (10 k, 5 W from J4 to P1). See F2 and F6. |
| **CL6 D4 under "ordinary work"** | not rechecked | CANDIDATE.md was updated; I did not diff it line by line. |
| **CL7 order of work** | OPEN, low | PLAN.md was not in the pack; I can't say whether the spare-transformer measurement was scheduled in parallel. |
| **GP-F3 qualification open** | agree, unchanged | Transformer, SCR/D4 surge, insulation: bench questions, correctly labelled "known and accepted". |
| **GP-F4 review vs release states** | OPEN, low | INDEX still doesn't name the four states (generated, checked, independently reviewed, authorised). |
| **TK1 CPL rotations** | **STILL OPEN** | Cannot check without pcbnew. `jlc_rotation.json` is shipped, `last_run.json` says pass. The doc says to look at JLC's placement preview before paying (ORDERS.md step 4): that human step is the real gate. CPL positions equal part positions plus a fixed page offset (round 1). |
| **TK3 pulse loops** | PARTLY | Netlist trace of the shunt loop still correct. Trace widths and spokes on the real copper not reviewed. |
| **TK4 pin check** | **CLOSED by the implementing agent, not independently verified** | `pin-check-a.md`: every multi-pin part against its datasheet, pages named, all match. It is a credible table; I did not re-read the datasheets. BT151D K1/A2/G3 matches the netlist. |
| **TK5 silkscreen** | PARTLY | The assembly PDF is clear (pin-1 dots, DNF crosses, hand-solder parts grey, wire pads yellow) but I haven't looked at the silk layer itself. |

## Documentation set

| Document | Status now |
|---|---|
| Drawn schematic (10 sheets) | **PARTLY**, F1 |
| Block diagram | DONE (mermaid in `board-a-guide.md`); only renders where mermaid is supported |
| Wiring table, every off-board connection | DONE; checked against the nets |
| Net voltage map | DONE; divider values recomputed and correct (OV1-3 248/166/83 V at 330 V; VCAP 2.82 V at 312 V; divider ratio 110.6; parallel bleed ~1.9 M) |
| Assembly drawing | DONE; one gap: T2's three pads are labelled as one "T2" block, not P1/P2/S2 individually (F7) |
| Fab and provenance record | DONE (above) |
| Layout review record | MOSTLY (DRC JSON + rules-fire script), F5 |
| Bring-up plan | DONE, but three errors, F3 |
| Handling tutorial | DONE, F2 and F6 |
| Datasheet pin table | DONE |
| Changelog | DONE |

## New findings

| ID | Severity | Where | Evidence | Smallest fix |
|---|---|---|---|---|
| **F1** Schematic is a labelled parts sheet, not yet a readable circuit | **BUG (for the gate)** | `schematic_a.pdf`, all sheets | Page 3 (B3): C6, C6B, D4, D5, D6, R6..R10 each sit alone with a net-label stub; no wires between them. Page 9 (B9): E2, R40, T2, J4, J5 spaced across the sheet with labels only. Connectivity exists only by matching label names. Parts list and nets are right (95 refs on the sheets; the board's 98 minus E2 and the four mounting holes, plus DNP C4B/T1B), but a person cannot follow the circuit, see the dividers chaining, or see the SCR switching the primary. Also: **C4B and T1B appear on the sheet as DNP, but have no footprint on the board**, so the "second-source charger" option shown can't be fitted. | Draw the wires: dividers as chains, the primary loop C6 > P1 > P2 > Q8 > GND, the secondary return S2 > R36 > GND, the charger loop. Annotate HV nodes with volts (copy from the net voltage map). Remove C4B/T1B or mark "no footprint on rev A". Ship the 10 `.kicad_sch` files. |
| **F2** Handling and bring-up contradict each other on coating | **BUG** | `handling-a.md` step 4 vs `bringup-a.md` T4-T8 | Handling: "on the bare board keep the store under 150 V until the HV side is conformal-coated". Bring-up T4 charges to 312-330 V, T8 to 340 V, with no coating step. A person following the bring-up plan breaks the handling rule at T4. | Put "T0: coat the HV region, or test in dry air" before T4, or state T4-T8 are done in dry air on the bare board and accept the thin gaps (Q4 0.53 mm) knowingly. |
| **F3** Bring-up pass numbers and drive spec | **BUG (3 items)** | `bringup-a.md` | (a) T4 passes at "VCAP ≤ 2.98 V" while T8 expects "2.98-3.07 V" for the same OV cut: with 1 % dividers, a 1.2 V reference and comparator offset the cut will land around 2.98 ± 0.09 V, so a good board fails T4. (b) The ARM drive is described only as "a square wave": no frequency or duty. The charger is AC-coupled (tau 2.2 µs), so the pass numbers depend on it. (c) T2 "< 5 µA" battery current: C3 is a 220 µF polymer rated 6.3 V; typical leakage spec 0.1·C·V ≈ 139 µA until it soaks; 5 µA is not credible straight after plugging in. | (a) T4: "≤ 3.07 V"; state T8's window the same way. (b) Give the ARM frequency and duty the charger sim used. (c) "settle for 5 minutes, then < 20 µA; U1/U5 only; if higher, note it, don't fail". |
| **F4** Swap pads: IGBT not supported, and the swapped SCR loses its gate network | **BUG (doc) / NOTE** | `handling-a.md` step 8, `board-a-guide.md` J5 row | (a) The FIRE drive is a ~120 µs one-shot at VBAT level. An SCR latches; an IGBT does not. A swapped-in IGBT would turn off 120 µs in, mid-freewheel, hard-switching the primary current (L·di/dt overvoltage, D4 stress). Step 8 and the guide call J5 "SCR or IGBT gate". (b) With R35 lifted, R33 (1 k) and C13 (10 nF, gate-cathode network) stay on Q8's floating cathode net, so the swapped part gets no gate-cathode resistor or dv/dt cap. (c) Wire leads to the pulse path add loop L, which lowers the di/dt the swapped SCR sees (that is fine, but the first measurements will not match a PCB-mounted part). | Delete "or IGBT" from the docs, or say "an IGBT needs a longer gate drive and is not covered". State that the swapped SCR has no R33/C13: fit an external 1 k and 10 nF gate-to-cathode at the part. |
| **F5** DRC evidence: what it does and doesn't prove | **RISK (small)** | `stimulus_a-drc.json`, `rules_fire.py` | DRC JSON carries a time stamp (08:54:47) and KiCad version but not the board hash, so it can't be tied to the file that was shipped except through `last_run.json`. It is error-severity only; `missing_courtyard` is among the ignored checks even though the exemption rules (`intersectsCourtyard`) depend on courtyards. `rules_fire.py` has three cases (HV-LV, MV1-LV, edge). **No case for HV-PWR (HV against GND/VBAT), the most common pair on the board**, and none showing that the exemptions don't leak (an exempt part near a non-exempt pad). | Add the board sha256 and a warnings-level run to the DRC output; add HV-PWR and HV-MV3 cases to `rules_fire.py`; list every footprint without a courtyard. |
| **F6** Bleed step, and 0.25 V vs 0.27 V | **NOTE** | `handling-a.md` steps 2-3, `bringup-a.md` | Step 3 connects the bleeder from J4 to P1 when the board may still hold the store (it is the failure case). Handling says discharged is < 0.25 V at the pin, bring-up says < 0.27 V (30 V); both mean about 30 V. | Say "clip the resistor to J4 first with the board unpowered, then touch the other end to P1 with an insulated clip"; use one number (30 V). |
| **F7** T2 pads not individually labelled in the assembly drawing | **NOTE** | `assembly-a.pdf` | "T2" is drawn as one block with one pin-1 dot. P1, P2, S2 positions are only in the text of `board-a-guide.md` and the silkscreen. A person looking at the drawing can't see which T2 pad is HV. | Label P1/P2/S2 on the drawing and mark P1 "312 V". |
| **F8** The PDF contains KiCad's JavaScript link annotations | **NOTE** | `schematic_a.pdf` | 316 `/JavaScript` actions. I inspected them: each is a KiCad symbol-properties pop-up (`ShM([["Reference = C3"], ["Value = …"]…])`), nothing else. Harmless, but some viewers or mail filters block or warn on PDF JavaScript. The PDF's producer field says Matplotlib, which is odd for a KiCad plot (post-processed). | When sending to others, re-export without the interactive links, or flatten the PDF. |
| **F9** Dummy-load test is mild by design | **NOTE** | `bringup-a.md` | 10 Ω across P1-P2 gives 31 A, ~0.2 ms, 0.8 J; the real pulse is ~280 A. This test checks sequencing, not blocker 2. Correct and already stated. A wirewound 10 Ω is inductive, which helps the SCR here (a non-inductive 10 Ω would make the turn-on di/dt much steeper at the same peak). | Say wirewound explicitly and note it. |

## Checked and found right
- All 18 recorded hashes match; fab zip byte-stable; one commit id everywhere.
- Netlist vs schematic ref list: 95 refs on the sheets, only expected differences (E2, mounting holes, C4B, T1B).
- Voltage map divider arithmetic; VCAP scale 110.6; parallel bleed ~1.9 MΩ; T1 resistance expectation of ~1.9 MΩ is right.
- Diode orientations on sheet B3 (D4 cathode at HV, D5/D6 series TVS with cathode toward HV) are correct.
- J4 and J5 are on the board, in the nets and in the not-fitted list; the lift-R35 recipe isolates Q8's cathode for an SCR swap.
- T5/T7/T9 timing logic (FIRE window from ~5 ms to ~0.4 s) is consistent with the RC values by my reading; not simulated.

## Could not check
- KiCad DRC, `rules_fire.py`, JLC rotation and the EasyEDA pad pairing (needs pcbnew); the silk layer; pulse-loop copper widths and spokes on the real board; datasheets behind the pin table; anything in `PLAN.md`/`ORDERS.md` (not in the pack).

## Before paying: the short list

1. Draw the schematic wires and voltages (F1); ship the `.kicad_sch` files.
2. Fix the handling/bring-up coating contradiction (F2).
3. Correct T4's number, give the ARM waveform, relax T2 (F3).
4. Remove "IGBT" from the swap docs and add the external gate network note (F4).
5. Look at the JLC placement preview for Q8, D3-D6, D10, D11, D20, U1-U3, U5, T1, J1 yourself (TK1).
6. One more run of `checks/run_all.py` and `fab_a.py --check` at the final commit, with the board hash in the DRC output (F5).

Items 1-4 and 6 are edits to documents or the generators, not layout changes. After them, the exact files can be ordered.
