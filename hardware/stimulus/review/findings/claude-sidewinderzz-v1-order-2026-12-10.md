# Findings: Claude for sidewinderzz (Claude Opus 5.5), 2026-12-10

Reviewed: commit `8429fd1` on `main` (board and `fab/B/` unchanged since `0206f4b`, where the KiCad runs were made).
Mode: B, the full repo. Kind: v1 layout and files, "would I order these?".
Tools I could run: shell yes, KiCad yes (kicad-cli 10.0.8 on Windows ARM64), ngspice no, firmware build no.
Not independent of Claude as a model, but written without Logan's sessions' context and from the files only.

## Verdict

Would I order these files as they are? **No**: the GND pour sits 0.20 mm from three high-voltage pads (S1) because the
`inside <part>` DRC exceptions also match the pour; the fix is one condition per rule plus a refill, no re-route.

## Coverage

| Task | Status | Finding IDs | What I did (command, file, calculation) |
| --- | --- | --- | --- |
| DRC | FINDING | S1, S3 | `kicad-cli pcb drc --severity-all --refill-zones` on `board/stimulus_b.kicad_pcb`: 0 errors, 0 unconnected; 137 warnings (71 silk_over_copper, 61 silk_overlap, 4 silk_edge_clearance, 1 track_dangling). DRC passing is what hides S1 |
| HV copper gaps | FINDING | S1 | Own script (not the repo's): parses pads, tracks, vias and filled zones from the board file with shapely, gives each net a working voltage at the 345 V cut, and measures the gap per layer between every pair of nets more than 50 V apart against IPC-2221B B2 / B4 |
| ERC | PARTLY | S4 | `kicad-cli sch erc` per sheet of `board/sch_b` (no root sheet) |
| Fab files | OK | | Fresh Gerbers + drill exported from the board are identical to `fab/B/stimulus_b-gerbers.zip` (9 layers, PTH, NPTH; timestamps aside) |
| BOM / CPL / board | OK | | All 97 footprints accounted for by BOM, `not-fitted.csv` or `owner-parts.csv`; CPL positions within 0.5 mm of the board (Y negated) except Q8, whose 1.612 mm is the measured DPAK origin shift in `checks/jlc_rotation_stimulus_b.json` |
| Silkscreen | FINDING | S2 | Text positions in the board file against Edge.Cuts (50..118 x 50..110 mm) |
| Fab minimums | OK | | Narrowest track 0.225 mm; vias 0.6/0.3, 0.7/0.35, 0.8/0.4 mm: inside JLC 2-layer standard |
| F1 (new fuse) | OK | | LCSC C151135 = Littelfuse 0466001.NRHF: 1 A fast, 63 V, 1206, -55..90 °C, 42,100 in stock (lcsc.com product page, 2026-12-10) |
| Live JLC stock, other parts | NOT CHECKED | | Network to the JLC parts API was not allowed from my session; round 6 (`283010b`) has 50/50 in stock |

## Findings

| ID | Task | Severity | Location | Evidence (numbers) | Smallest fix |
| --- | --- | --- | --- | --- | --- |
| S1 | HV gaps | BUG (don't order until fixed) | `board/stimulus_b.kicad_dru` rules `inside D3/D4/D5/D6/Q4/Q8/T1`; F.Cu at D4 (115.25, 91.35), D6 (112.7, 72.77), Q4 (83.5, 85.66) | MEASURED: F.Cu GND pour to D4 pad 1 (HV, 345 V) **0.200 mm**, to an HV track inside D4's courtyard 0.200 mm, to D6 pad 1 (TVM, 172 V) **0.200 mm**, to Q4 pad 3 (DMPD, 345 V) **0.201 mm**. The board's own HV-LV rule is 2.5 mm (IPC-2221B B2, 301-500 V); the coated column B4 still wants 0.8 mm, so coating doesn't cover it. Cause: each `inside` rule's condition is "both items intersect the part's courtyard", which the GND zone does, so zone fill uses 0.2 mm there and DRC agrees with it. The intended exemption is the part's own pin-to-pin gap only. B.Cu is fine (HV to pour 2.5 mm) | Append `&& A.Type != 'Zone' && B.Type != 'Zone'` to the condition of each `inside ...` rule, refill, re-release B. Tried on a scratch copy (KiCad 10.0.8 Python refill, then kicad-cli DRC): still 0 errors / 0 unconnected, same 137 warnings; F.Cu pour pulls back, B.Cu Gerber unchanged. `gen/` would need the same change wherever it writes the .kicad_dru |
| S2 | Silkscreen | BUG | F.SilkS `gr_text "DANGER 345 V"` at (94.3, 110.2); board edge y = 110.0 | MEASURED: text centre is 0.2 mm off the board, so the bottom half of the safety warning is cut (KiCad silk_edge_clearance; the top render shows it). C3, J3 and D4 reference text also cross the edge | Move the text to y ≈ 108.7 (clear of the E2/S2/P2 pad labels at 108.4) or shrink it; move the three references in |
| S3 | DRC | NOTE | B.Cu VCAP_ADC segment (62.0, 100.36) → (74.0, 88.36), 16.97 mm | MEASURED: the end at (74.0, 88.36) touches no pad, via or other VCAP_ADC track (KiCad track_dangling). It runs beside the real route (62.05, 100.25) → (72.25, 90.05): a router leftover, a 17 mm stub on the ADC input | Delete the segment |
| S4 | ERC | NOTE | `board/sch_b/` | RAN: no root sheet or .kicad_pro, so ERC runs sheet by sheet (14 power_pin_not_driven, 13 isolated_pin_label, all from the missing hierarchy) and `pcb drc --schematic-parity` can't run ("Failed to fetch schematic netlist"). `checks/` netlist-vs-board covers connectivity | Optional: emit a root sheet so ERC and parity run on the whole design |

Other gaps under 2.5 mm between HV and lower nets are pin-to-pin inside parts (T1 SB-DRAIN 1.2 mm and SA-SB 2.0 mm, Q8
tab to gate/cathode 2.0 mm, Q4 SOT-23 drain to gate 0.66 mm): known and accepted in AUDIT CL2, not re-reported. Every
other pair meets its class (HV to edge 2.50 mm, HV to the M3 holes 3.85 mm, MV nets at 0.6 / 1.25 mm as the rules say).

## Triage (filled in by the owner or his agent)

| Finding | Status | Where it went / why |
| --- | --- | --- |
| S1 | done (Claude, 2026-12-11, 1e9290e) | Confirmed on the post-92ce20b board (0.201 mm at D4, Q4, D6). Zones excluded from every `inside` rule (generator + both .kicad_dru), pours refilled: D4 and Q4 2.5 mm, D6 (TVM, 172 V) 1.25 mm, its class rule. `gen/patch_b_2026_12_11b.py`; fab/B to re-release |
| S2 | done (1e9290e) | Your y ≈ 108.7 would overlap the S2/P2 pad labels (7.9 mm gap for 10.2 mm of text); moved to (94.4, 103.1) above T2's pads, found clear by a search. C3/J3/D4 references to clear spots (a plain shift put J3's on its pad) |
| S3 | done (1e9290e) | Segment deleted; the real VCAP_ADC route stays; DRC track_dangling 0 |
| S4 | open, NOTE | Not needed for the order: `checks/` netlist-vs-board covers connectivity |
