# STATE — Open Pasture pulse board

Status (2026-12-11): **v1 (the collar-size board, letter B) is in stage 3, re-released to `fab/B/` at 92ce20b (Q1 AO3422, R35 land; owner). Not ordered.** Three Codex audit passes (PRs #111-#114) merged and triaged: every BUG/BLOCKER fixed, none needed new copper; the Q1/R35 delta independently checked (no BLOCKER or BUG). Readiness: `docs/readiness-v1.md` (manufacturing data checked; an experimental bench build; full voltage unproven until T1's winding capacitance is measured). Rebuild: dcd34dc board + `gen/patch_b_2026_12_11.py` (`checks/board_b_recipe.py`), 20/20 checks. Bring-up drive: a Wio running the collar firmware (owner 2026-12-11; `docs/bringup-v1.md`), ESP32 sketch retired. Next: an outside whole-v1 assessment (`review/PROMPT-assess-v1-2026-12-11.md`), then the owner's order call.
~~Status (2026-12-10): **v1 (the collar-size board, letter B) is in stage 3 and released to `fab/B/` (dcd34dc). Not ordered: the owner is doing more stage 2 and 3 passes first** (one pass = [review/PASS.md](review/PASS.md); re-releasing B replaces `fab/B/` until it is ordered). Rev A (95 × 83 bench) was never ordered; its letter is burned. Old status lines and the 2026-12-09 skill check: [archive/STATE-history.md](archive/STATE-history.md).~~
Pass log: round 6 (2026-12-11, AUDIT.md): Codex order readiness merged and triaged, stock pass 50/50 in stock, no BLOCKER or open BUG; still not ordered.
Pre-mortem (2026-12-11, Claude self-review, `audit/FINDINGS-B-premortem-claude-2026-12-11.md`): no dead-on-arrival fault in the board; two bench-plan BUGs (40 kHz sketch stalls ~265 V so stage 2 can't reach the OV cut; the battery-off ARM check is refused by the sketch), T1 secondary capacitance UNKNOWN (40 pF in sim: never reaches 312 V), polarity-swap and reversed-battery steps missing. Copper unchanged. Same day: PM-1/2/4/5 fixed in the bench docs and sketch; readiness table `docs/readiness-v1.md` (verified / board-only with iron fixes / not checked); PM-3 (T1 capacitance) open.
Re-release (2026-12-11, owner, after Codex PR #111 CP3/CP4): Q1 → AO3422 (C37130); R35 → `R_2512_FOJAN_L` land covering its whole terminal (R40 keeps the old land: tracks run between its pads). Patched in place on the reviewed board (`gen/patch_b_2026_12_11.py`): tracks identical, DRC 0 errors / 137 warnings, 19/19 checks. A full regen (`gen_board_b.py auto`) re-packed Q7/R271/D11 by 8-10 mm and re-routed most nets, so it was not used; the generator carries the new R35 geometry for a future regen. Round 7 in AUDIT.md. Rebuild recipe: dcd34dc board + the patch (`checks/board_b_recipe.py`, in the check suite); drawn schematic `board/sch_b` and renders `renders/B` (`gen/render_b.sh`) rebuilt the same day.
Talking to the owner: call this board **v1** (owner, 2026-12-10: "We haven't ordered one so we're still on the first version"). "B" is only the file/revision letter (gen_board_b, stimulus_b); never say "rev B" to the owner.
Revision in progress: B (collar-size, #120)   Revisions used (never reused): A (bench 95 × 83, designed 2026-12-09, never ordered)
Released, not ordered (re-releasable until ordered, owner 2026-12-10): B = v1 (collar 68 × 60, fab/B/ at 92ce20b, 2026-12-11; was dcd34dc)
Review pages: rev A fit check and renders, https://claude.ai/artifact/XVqUm4gVV8GTcwfhKS9gLJ (2026-12-09, page source `renders/A/index.html`); rev B (v1) fit check, https://claude.ai/artifact/7A2Fz4iuQvjQhPrMqwPymR (2026-12-10, page source `renders/B/index.html`)

## Parts stage findings (started 2026-12-09, owner: requirements and parts in parallel)
From the datasheets (`datasheets/`, git-ignored) and first principles. Severity as in the audits. P1-P3 fixed in the design 2026-12-09 (below); the rest open.
| ID | Sev | Part | Finding | Evidence |
| --- | --- | --- | --- | --- |
| P1 | ~~BUG~~ fixed 2026-12-09 | U3, R11 (OV cut reference) | U3 can't get its minimum current. R11's reason assumes CHGF = 4.5 V; the pump (D7, two Schottkys off the 3.3 V ARM wave through C7) can't exceed ~3.3 V − 2 Vf ≈ 2.7 V. U3 needs ≥ 60 µA (HGSEMI LM4041 datasheet, IRMIN 60 µA max) → CHGF ≥ 1.225 V + 60 µA × 47 kΩ = 4.05 V | first principles + datasheet |
| P2 | ~~BUG~~ fixed 2026-12-09 | U2, the pump (B4) | CHGF sits at ~1.05 V (ARM 40 kHz, 1.7 µs), 1.11 V (45 kHz, the firmware's rate at 0 V) and 1.49 V (500 kHz, its top rate), all below the TLV7031's 1.6 V minimum supply (TI datasheet 7.3): the OV cut may not work at any rate. `sim/system.py` modelled the pump as an ideal 4.5 V source behind 1 kΩ, so its OV-cut pass assumed this away | `sim/pump_chgf.cir` (real pump, R14/R11/D8/Q5/Q6 loads; BAT54S as a generic Schottky, INF) |
| P3 | ~~BUG~~ fixed 2026-12-09 | Q6 interlock (B7) | A FIRE edge while charging is not blocked: FT reaches 3.1 V and stays above 1 V for 2.8 µs (40 kHz) / 1.5 µs (500 kHz), enough for U5 to give a gate pulse; with 312 V on the anode the primary current passes the SCR's 50 mA latching current within a fraction of a µs (INF) | `sim/interlock_fix.cir` before/after; TI VT+ table |
| P4 | ~~NOTE~~ fixed 2026-12-09 (archive/rev-a/bringup-a.md T2 now says 500 µA) | C3 (polymer, 220 µF 10 V) | Leakage spec: ≤ 0.2CV or 500 µA, whichever is greater = 500 µA max (jieerrui datasheet), not ~140 µA as `archive/rev-a/bringup-a.md` T2 says | datasheet |
| P5 | ~~RISK~~ fixed 2026-12-09 (part swap) | R16, R17 (dump, 10 kΩ 2 W 2512) | Were FOJAN FRP2512, 200 V working: 170 V each at 340 V was 85 %. Now UNI-ROYAL HP122WF1002T4E (C2765765): 300 V working, 500 V overload, 2 W, -55..155 °C (UNI-ROYAL catalogue, HP series): 57 % normal, 42 % of overload at the 418 V fault. Per dump ~0.49 J each (τ 0.34 s); in HOLD the firmware tops up after a ~15 V drop, so the dump runs a few % of the time (~0.1 W each, arithmetic). Same footprint, rotation check fit 0.10 mm. R40 (E2 to GND) also moved to the 2 mΩ alloy part (38 A rated) | UNI-ROYAL catalogue; `checks/stress.py` |
| P6 | RISK (owner 2026-12-09: keep, measure at bring-up; swap candidate C55250715) | C6B (JURCC JWMPP85-685K500VDCP27.5F4, 6.8 µF 500 VDC PP) | Datasheet (scanned; pages read as images 2026-12-09): 500 VDC, 1.6 UR (800 V) 60 s proof, -40..110 °C, IEC 60384-17, a PFC/filter box cap. **No dv/dt or peak-current rating anywhere.** Need: 12.3 V/µs, ~84 A peak share of the 207 A pulse (6.8/16.8). C6 (KNSCHA MPD, 10 µF) is rated 65 V/µs. JLC has no other 6.8 µF film part ≥ 450 V; JURCC stock is 131. Ways out: (a) bring-up stage 2: capacitance and ESR of C6B before and after ~1000 pulses at 312 V (the meter's C range, PROPOSED); (b) owner call: C6B → KNSCHA MPD 5 µF 600 V (C55250715, same series and pitch as C6, no datasheet on JLC), store 15 µF = 0.73 J at 312 V, 0.87 J at 340 V | datasheet pages 1-6 |
| P7 | ~~UNKNOWN~~ resolved 2026-12-09 | C6 (KNSCHA MPD106K2HFSKN5V8P0, 10 µF) | Datasheet found on LCSC (`datasheets/C55250713_*.pdf`, git-ignored): DC-link PP, 500 VDC, 1.5 Un 10 s between leads, -40..105 °C, ESR ≤ 11.5 mΩ, Irms 6.5 A, dv/dt 65 V/µs → Î 650 A (5× the ~123 A C6 carries at the sim's 207 A peak; 12.3 V/µs against 65). W 31 × H 24.5 × T 15 mm, P 27.5, d 0.8 mm: fits FILM27 | datasheet p.2 |
| P8 | ~~BUG (req.)~~ fixed 2026-12-09 | J1, J3, D20 | Swapped to -40 °C parts, same footprints: J1 CJT A1257WR-S-6P (C225129, GH-compatible, -40..105 °C; EasyEDA numbers it from the other end over the same lands, so `checks/jlc_rotation.py` PAD_MAP pairs by position: CPL 0°, 0.25 mm shift), J3 CJT A2001WV-2P (C48580004, PH-compatible, -40..105 °C), D20 Lite-On LTST-C170KRKT (C94868, -55..85 °C). The D20 swap exposed a rotation-check bug: '+'/'-' pin names paired by number and would have placed the LED reversed; fixed | JLC specs; EasyEDA footprints |
| P9 | NOTE (U1/U5 fixed 2026-12-09) | C1/C2, U1/U5 | C1/C2 (CL21A226MAQNNNE) listed obsolete; the TECH PUBLIC 74LVC1G17 datasheet is image-only (no text to check) | catalogue, file Kept for rev A (2026-12-09): JLC holds 4.4 M, basic part. Successor for the collar: CL21A226MAYNNNE (C602037) U1/U5 swapped to Diodes Inc 74LVC1G17W5-7 (C151394, text datasheet, same pinout; CPL 270°, checked pad by pad) |
| P10 | ~~RISK~~ closed 2026-12-09 (sim) | Q1 (HL2310A, 60 V) | `sim/charger.py` `run(vb, v0, "nominal")` with T1's documented max leakage (0.4 µH) and the RCD clamp (D2, C5 22 nF, R5 22 kΩ): drain peak 36.5 / 39.3 V at a 340 V store (3.0 / 4.2 V cell), 41.9 / 44.1 V at the 418 V fault ceiling, so the spike adds ~2 V over VBAT + store/10.2. 66 % / 74 % of 60 V. Not modelled: the board's loop inductance (Q1-T1-C5, ~10 mm). Bring-up: scope the drain at stage 2 | sim |
| P12 | ~~RISK~~ fixed 2026-12-09 (owner chose "Raise the cut instead" over a 300 V firmware cap) | OV cut vs the firmware target | The cut's low end (311 V) was under the 312 V target; the firmware stops at `v >= target` or latches STIM_FAULT_TIMEOUT after 3 s (`firmware/common/src/stim.cpp:102-110`). Now R10 41.2 kΩ 0.1 % (Ever Ohms C153308): cut 333 V nominal, **322-345 V** arithmetic worst case (TP2021 ref ±1.4 % + drift = ±2.2 %, offset ±2 mV, chain 1 %, R10 0.1 %), ~326-341 V RSS; VCAP 2.36-2.63 V at the cut. Costs: worst case 1.10 J (345 V, 16.8 µF + 10 %; was 1.07 J, decisions #113; at the fitted 15 µF it is 0.98 J, 2026-12-10); TVS backup raised to 2 × SMBJ180A (Ruilon C28657, 400-442 V) so it stays above the cut; SCR di/dt 41 A/µs at 345 V (82 % of 50). `sim/system.py` T4 (firmware never stops) peaks at 335.0 V; silkscreen now "DANGER 345 V" | TP2021 datasheet, arithmetic, sim |
| P13 | ~~FAIL (stress)~~ fixed 2026-12-09 (owner: "Change R27"): R27 82.5 kΩ (C3013228), store = 133.8 × VCAP; docs, bench sketch (recompiled), sim and the collar HAL note updated | VCAP divider into the MCU ADC (R23-R27) | At the fault ceiling (OV cut failed, TVS at 418 V) VCAP_ADC = 3.78 V, over the nRF52840's VDD + 0.3 V (3.6 V; INF, product spec not read here). Source ~99 kΩ, so the current is µA. Also, with the MCU unpowered and the store charged, ~30 µA flows into the pin's protection diode. Fix option: R27 100 k → 82.5 k (418 V → 3.12 V; 312 V → 2.33 V), which moves the firmware's VCAP constants | `checks/stress.py` |
| P14 | ~~RISK~~ fixed 2026-12-09 | R35 (SCR cathode to GND) | Was a 0 Ω thick-film jumper: FOJAN datasheet gives 2512 jumpers < 50 mΩ, 2 A rated, **10 A max**; the SCR pulse is 207 A (245 A wet, `sim/out/capability.json`). Now FOJAN FPM253WFR002TML 2 mΩ metal alloy (C7420017, -55..170 °C; the "L" large-electrode variant, 2.1 mm terminals; the 0.95 mm said here until 2026-12-11 is the standard variant, Codex CP4: the board's pads cover ~0.85 mm of each terminal, smaller than FOJAN's 3.1 × 4.0 mm recommended land; contact exists, joint under the pulse unshown, readiness row 5): ~0.6 mJ per pulse against a 75 J 5 s overload. Part swap, no circuit change (0.4 V at the cathode). R40 (E2 to GND) stays a jumper: 6.2-6.5 A delivery peak against 10 A max | `checks/stress.py`, FOJAN datasheets |
| P15 | RISK (accepted for rev A, PROPOSED) | R36 (0.1 Ω 2512 shunt) | 3.9 W peak against 1 W continuous, ~50 µs pulses (~0.2 mJ each, ≤ 1 per second): a thick-film 2512 takes far more than that; no pulse curve in the listing. R36's old "48 A wet" note was the Marx: the transformer limits a wet load to ~6.5 A (`sim/out/capability.json`), so HIT stays under 0.7 V and D11 never conducts | `checks/stress.py` |
| P17 | OK (reasoned, PROPOSED) | D5, D6 (2 × SMBJ180A in series since 2026-12-09, no balancing) | Each holds ≤ 172.5 V at 345 V, 96 % of its 180 V stand-off. If their leakage differs, one takes more voltage, but only until it starts to conduct (VBR ≥ 200 V); the current it can then carry is the other's leakage (µA), so nothing heats and the ceiling stays 2 × VBR max = 442 V. No change | arithmetic |
| P16 | NOTE | C3 | gen_sch.py's value text says 6.3 V; the fitted part (C46550458) is 10 V | JLC listing |
| P11 | OK | U2 inputs unpowered | Was about the TLV7031. With the TP2021 (2026-12-09): with the cell out and the store charged, OVD (≤ 1.6 V at 418 V) can drive U2's input clamp into an unpowered VBAT, limited by the 11 MΩ divider to ≤ 38 µA (INF: input clamp to V+ assumed, the datasheet's absolute maximum table still to read) | arithmetic |

**Fixes for P1-P3 (PROPOSED, Claude; owner "Apply all" 2026-12-09). In the generator, schematic and board since 2026-12-09.**
As built in `gen/gen_sch.py`: U2 = TP2021 (U3, R11 removed), new C20 100 nF on U2's VBAT pin, R10 42.2 k, C8 10 nF, R14 100 k,
new R290 10 k (FIRE → FX), C12 1 nF (FX → FT), R29 100 k, R30 33 k. `sim/system.py` now models the real pump (its Thevenin
fit, `sim/pump_thevenin.cir`: 3.15 V behind 17 kΩ) and the new values: candidate A (XFMRC) T1-T8 pass, T4 peak 327 V.
Board re-routed (0 DRC errors, 0 unconnected); all 18 checks pass. The design notes as first written follow.
- **OV cut on VBAT, one part:** U2 + U3 + R11 become one **3PEAK TP2021-TR** (LCSC C126712, SOT-23-6: 1 Out, 2 V-, 3 +In,
  4 -In, 5 Ref, 6 V+; Ref tied to -In): nanopower comparator with a 1.248 V reference (1.230-1.265 V, +150 µV/°C typ),
  390 nA, 1.8-5.5 V, -40..85 °C, $0.35, 3,213 in stock (datasheet). Powered from VBAT, so the cut no longer depends on
  the ARM wave; ~0.4 µA idle. R10 41.2 k → **42.2 k**: cut 325 V nominal, 311-340 V arithmetic worst case (ref ±2.2 %
  incl. drift, divider ±2 %, offset), RSS ~316-335 V; 1.068 J at 340 V with 16.8 µF +10 %, inside the accepted 1.07 J
  (#113). Keeping 41.2 k would allow 348 V / 1.12 J. Chosen over Microchip MCP65R41-1202 (±2 % ref, 2.5 µA, $0.91).
- **Pump and interlock:** R14 10 k → 100 k and C8 100 nF → 10 nF (same 1 ms, a tenth of the load); R30 100 k → 33 k;
  FIRE edge gets a series **Rs 10 k**, C12 10 nF → 1 nF and R29 10 k → 100 k (same 100 µs one-shot). Sim
  (`sim/interlock_fix.cir`, real pump, MMBT3904 at hFE 40 and -40 °C for the worst case): CHGF 1.57-1.71 V while
  charging; a FIRE edge while charging leaves FT ≤ 0.074 V (U5's VT+ min 1.48 V, TI SN74LVC1G17 Table 5-1); a FIRE
  edge 25 ms after ARM stops gives FT 2.96 V (VT+ max ~2.6 V at a 4.2 V cell, interpolated from the same table). Before
  the fix, FT reached 3.1 V for 1.5-2.8 µs while charging: the interlock did not block (P3 now **BUG**).
- ~~U5's thresholds are TI's (the TECH PUBLIC clone's datasheet is image-only)~~: U1/U5 are now Diodes Inc 74LVC1G17W5-7
  (C151394, 2026-12-09), VT+ 1.50-2.00 V at 3 V and 2.16-2.74 V at 4.5 V in its own datasheet (DS35124 p.3): margins hold.

## v1 prep: three stages (owner, 2026-12-10, CHOSEN)
Owner: "I think there's 3 stages to this prep. Where we're at is 1. 2 is the next one, which is kina audits and engineering and math. 3rd is, is it ready to order. Any of these 3 can revert the state to the previous." Why: not recorded. The 0-11 table below is the detailed checklist inside these three.

| # | Stage | Covers (table below) | Exit condition (PROPOSED, Claude) | Now |
| --- | --- | --- | --- | --- |
| 1 | Design | 1-7: requirements, parts, schematic, fit, placement, routing, 3D | v1 routed with 0 DRC errors and 0 open, `run_all.py` all pass, fit page and renders shown to the owner, owner says stage 1 is done ~~here~~ **done 2026-12-10** (owner: "Yes move to 2"): routed, 18/18 checks, fit page shown |
| 2 | Audits, engineering, math | 9 and the E-series: outside layout review (`review/TASKS-v1.md`), engineering re-derivation, sims | an audit round on the current commit with no open BLOCKER or BUG; engineering weak points closed or accepted by the owner ~~here~~ **done 2026-12-10** (owner: "Accept, move to stage 3"; the 6 hardware-only weak points E1/E4/E7/E8/E9/E14 and F-B7 go to bring-up). Outside review: `review/TASKS-v1.md`, `review/PROMPT-v1.md`. Claude also works stage 2 (owner: "u also can perform 2 too"); outside review deferred until the owner has Codex credits (owner, 2026-12-10: "Skipping for now ... Do it for now, your capable"); a Claude pass is a self-review, not independent, and is labelled so |
| 3 | Ready to order? | 8 and 10: fab files, `release.py`, the order | fab files built and checked, `release.py` passes, owner says order | **here** (2026-12-10): v1 fab files built and checked (`python3 gen/fab_a.py B` → `gen/out/fab_b/`: Gerbers 68.00 × 60.00 mm measured, 85 JLC-placed parts in 47 BOM lines, 4 hand-soldered (C6, C6B, J2, J3), 8 not fitted); check 19/19 pass. All 51 LCSC parts in stock and Economic (2026-12-10 snapshot); C1/C2 C45783 end of life (4.4 M stock; successor C602037, extended), T1 C249001 NRND (2,626), C6B listing says "50uF" but MPD505K = 5 µF. Not released (`release.py` is the owner's), nothing ordered. Since then (same day): AUDIT.md round 5 (v1 self-review, not independent; no BLOCKER/BUG), `docs/bringup-v1.md`, `docs/handling-v1.md`, `board/sch_b/schematic_b.pdf` (56 nets, 0 problems), back-side silk labels (F-B8; copper unchanged). **Ready for the owner's release:** `python3 checks/release.py B` from `hardware/stimulus/`, then the JLC upload and order (ORDERS.md). C1/C2 keep C45783 (owner, 2026-12-10, "Keep the old part") |

**Cost pass (2026-12-11, Claude, `docs/cost-v1-2026-12-11.md`):** no-fee swaps save ~$3 (D20 only), not worth a re-check; 5 lines Codex priced as Extended are Preferred now (fees ~$70, not $86); per-board ideas for after v1 (one film cap, drop R200/R201, shorter HV dividers, T1 replacement, price T2). Assembled count: probably 5 (owner LEANING, 2026-12-11, decide at the order).

**Steps back so far:** 2026-12-10, stage 2 → 1 → 2 for F-B1 (Claude self-review: the pulse ran on a 0.8 mm SCRK track; owner: "Widen to 2 mm"). Widened in place (board sha256 242b34fed0b0) and in the generator; 18/18 checks.

**Going back:** any stage can send v1 back to the one before (a stage-2 BLOCKER that needs a layout change → stage 1; a stage-3 file problem that needs a fresh review → stage 2). Record each step back here with the date and why.

## Stages
Mark a stage done only when its exit condition is true. Strike through, don't delete.

| # | Stage | Exit condition | Done |
| --- | --- | --- | --- |
| 0 | Perfboard proof (PROPOSED, `SCOPE.md` §5) | Bench circuit hits V_MAX, fires into 500 Ω, abuse tests T3-T9 pass on the multimeter | |
| 1 | Requirements | `REQUIREMENTS.md` answered by the owner; breakout/perfboard ruled out | |
| 2 | Parts | Every part in `parts_research.md` with pinout, land pattern, temp rating, stock, source URL; real 3D model seen for user-handled and tall parts | |
| 3 | Schematic | Generated from code; netlist self-check passes | |
| 4 | Fit check | Artifact page with the to-scale picture and size table (mm + in) approved by the owner | |
| 5 | Placement | Fixed parts and critical loops locked; back side checked | |
| 6 | Routing | Best run chosen by DRC count, not router score; vias out of SMD pads | |
| 7 | 3D and mechanical | Access check done for every user-handled part; renders looked at, then published and approved by the owner | |
| 8 | Fab files | `checks/run_all.py` all PASS (DRC included, nothing skipped) on the current design | |
| 9 | Audit | `AUDIT.md` round with no open BLOCKER or BUG; earlier fixes re-confirmed | |
| 10 | Order | `checks/release.py` released `fab/<rev>/`; committed the same day; row in `ORDERS.md` | |
| 11 | Bring-up | Bring-up tests from `REQUIREMENTS.md` run and recorded below; RISK items checked; lessons in `LESSONS.md` | |

## Decisions already made (do not re-ask)
- **T2 doesn't gate board A (owner LEANING, 2026-12-09):** T2 is off-board on wire pads, so the first bench runs can use any transformer on P1/P2/S2; T2 gates the delivered pulse spec, not the board. Owner: "the transformer is both a gate and isn't, for the very first design, we could use any". Claude's note (INF, general knowledge): board A is the CDI ignition topology (~300 V cap, SCR, coil primary), so an ignition coil can stand in for a first firing test; it shows the board fires, not the energy into 500 Ω. ~~D = board A with a jumper in place of T2.~~ **Wrong (Claude, corrected 2026-12-09, E2-1): a jumper across P1-P2 shorts the store through Q8: √(16.8 µF/0.5 µH) × 312 V ≈ 1.8 kA at ~600 A/µs against the BT151D's 50 A/µs; it destroys Q8 and R35. D on this board = electrode 1 on P1 through a series inductor ≥ 7 µH (345 V / 50 A/µs), electrode 2 on P2; never a jumper.** Any stand-in transformer must likewise give ≥ 7 µH of primary leakage plus wiring, or have that inductor in series.
- **OV cut raised (owner, 2026-12-09, "Raise the cut instead", over capping the firmware at 300 V):** R10 41.2 kΩ 0.1 %, cut 322-345 V worst case, TVS 2 × SMBJ180A. Why: the 312 V target must always fit under the cut; worst case 1.10 J accepted with it (the option said it goes over 1 J).
- **C6B kept for rev A (owner, 2026-12-09, "Keep it, eligible to swap"):** measure its capacitance before and after ~1000 full pulses at bring-up stage 2; KNSCHA MPD 5 µF 600 V (C55250715) is the swap candidate. Why: not stated.
- **VCAP scale (owner, 2026-12-09, "Change R27"):** R27 82.5 kΩ: store = 133.8 × VCAP; 312 V reads 2.33 V, 418 V (fault ceiling) 3.12 V. Why: keeps the MCU pin under its limit at the TVS fault ceiling (P13).
- **P1-P3 fixes applied (owner, 2026-12-09, "Apply all"):** TP2021 OV cut on VBAT, lighter pump, R290 on FIRE. Why: the cut and interlock didn't work on the real pump.
- **2026-12-08 (owner, #116):** the collar pulse stage, not a bench board; **output transformer to kV**; ~~600 V~~ **~300 V single-rail storage** (reversed same day after Claude's correction);
  patents not a design input for now. 1 J per shock as 3-4 pulses (owner, after the output sweep); voltage multipliers
  (charger to 600 V, or transformerless output) ~~set aside on Claude's reasoning only, not ruled out~~ **ruled out (owner, 2026-12-09): transformer only; D, E, F and the Marx options too, D included as a fallback.** Their advisory sims left `checks/checks.json` the same day (files kept in `sim/` and `options/` as history).
- **1 J stored for cattle** (owner, 2026-12-08, decisions #113): 33 µF at 250 V is the 1 J fit; caps swapped bigger or smaller
  from there. Firmware ceiling 1000 mJ. Cattle only: the sheep variant in `DESIGN.md` is dropped.
- **Mechanical waits for hardware** (owner, 2026-12-08): enclosure, strap, electrodes and the board's place on the collar are
  not decided until there is working hardware. So rev A is a bench board and depends on none of them.
- **No welfare trial, no "independent validation" gate** (owner, 2026-12-08: that wording was ChatGPT's). Bench evidence is a
  spark, a fence tester and stored energy from the cap voltage; no scope purchase.
- **No hardware rate limit** (owner, 2026-12-08): firmware limits are enough; a frozen MCU stops the ARM wave, which stops charging.
- **Levels 0.25 / 0.5 / 1.0 J** (owner, 2026-12-08), firmware `LEVEL_ENERGY_MJ`.
- **Names (owner, 2026-12-10): "v1" is the one board we order. The 95 × 83 bench design is the proof design (rev A on paper, never ordered); v1 merges its engineering (audit E1-E12, F1, S5MC D4) with the collar-size layout (PR #80), at a middle size, not the smallest: "he shrank it too much, there must be a resolution and middle ground ... too much and we have errors also, especially with hv".** v1's revision letter is B, because A is burned.
- **v1 topic 4 notes, wires and the top unit (Claude, 2026-12-10, nothing decided):** Wio L1 outline 50.8 × 52.0 mm (2.00 × 2.05 in) overall incl. the switch lever, measured from Seeed's DXF (units taken as inches, the file's stack-up table says mil). Its drawing labels pads 02, 29, 09, 10, GND, 3V3, Grove (GND 5V D1 D0) and SWD; **no VBAT pad**. INFERRED: 02 = P0.02/AIN0, 29 = P0.29/AIN5 (analog), 09/10 = P0.09/P0.10 (NFC pins, GPIO once NFC is off). The pulse board needs 4 (ARM, FIRE, VCAP, HIT): VCAP→02, HIT→29, ARM/FIRE→09/10 uses every pad; `firmware/docs/hardware-architecture.md` budgets 8 brain pins and omits HIT, so buzzer, NTC and accel INT have none left (accel on Grove I²C). Verify on a Wio in hand (#101's 'buy one and map it'). T2 target ~40 × 40 × 30 mm, ≤ 60 g (`options/transformer-inquiry.md`, a wish); for 15 µF its N·Ae grows ~1.5× over the 6.8 µF figure (inferred, pulse length ∝ √C). First-principles T2 (INFERRED, 2026-12-10; ~~312 V × 20-30 µs~~ corrected the same day to the LC discharge, `docs/t2-core-2026-12-10.md`): volt-seconds V₀√(LC) = 4.2 mV·s; ferrite (ΔB ~0.22 T unipolar) needs N·Ae ~190 turn·cm² (~6,100 secondary turns at 1:40); EI silicon steel (ΔB ~1.0 T) ~42 (~840 secondary turns). **T2 must give the board ≥ 7 µH series inductance** (SCR 50 A/µs at 345 V, E2-2), else an air-core coil in the primary lead, off the board. **T2 core: EI steel and nanocrystalline both kept open** (owner, 2026-12-10, "Keep both open"; ferrite argued against); decide at the first sample. Either lands near a ~45 mm cube, ~100 g potted: the 40 × 40 × 30 mm size target looks reachable, the ≤ 60 g target does not. No published energiser transformer sizes found. Box arrangement (side by side vs stacked): owner "Reason more", held until T2 is real.
- **Collar architecture A: pulse stage, store and T2 in the top unit; the two electrodes run down the strap from it** (owner LEANING, 2026-12-10, "A: top unit, electrodes down"; why: owner's field photo of collars with metal electrodes dropping from the module, and eShepherd/Nofence/Vence/Corral do the same, `docs/research/collar-electrodes-2026-12-10.md`; he first picked "Bottom pod", then chose A after the theory: T2 goes where the electrodes start). For the board: T2's secondary leaves a few cm to two electrode anchors, the anchors a few cm apart with ribs (inferred: surface flashover and tracking at 24 kV); nothing HV in the strap. Open: T2 part and size, anchor design.
- **Electrodes: Monil-style, a short metal bar on the inner face of each strap side, a little below the module (owner's circled photo; a few cm long, scaled roughly); no chains, nothing at the bottom** (owner LEANING, 2026-12-10: "No chains and not the bottom ... I'm leaning monil"; the earlier "Bottom pod" answer was a mis-tap, his words). Why Monil: not recorded beyond his field photo.
- **Store is KNSCHA 10 + 5 µF = 15 µF** (owner CHOSEN 2026-12-10, #121; why: no rated 6.8 µF in stock anywhere, the 5 µF is rated 325 A and in stock, and the worst single fault drops to 0.98 J). 0.73 J at 312 V. Done in gen_sch.py, sim (T1-T8 pass, 0.394 J into 400 Ω), stress (4 RISK, 0 FAIL), board A fab files; all 13 checks pass.
- **v1 engineering topic 2 notes, store caps (Claude, 2026-12-10, nothing decided):** film stays (electrolytic ESR kills the transformer output, BLOCKS.md:198). 16.8 µF is already the most that keeps 1 J at the 345 V worst cut (2 J / 345² = 16.8 µF), so a smaller store means less energy (#113, owner's number) or denser caps. C6 KNSCHA 10 µF: 31 × 15 × 24.5 mm, peak current C·dv/dt = 650 A (65 V/µs, datasheet). C6B JURCC 6.8 µF: 31 × 16.5 × 28 mm, sets the 28 mm stack, and its datasheet gives **no dv/dt or peak-current rating** while it carries ~106 A of the 262 A worst pulse (6.8/16.8, sim): a gap. JURCC 4.7 µF 500 V (C47279128): 30.5 × 13 × 22 mm. On the back the caps set **height**, not area; on top they would set area.
- **v1 power feed: split at the cell** (owner LEANING, 2026-12-10, "Yes, split at the cell"; why: the Wio's battery connector is rated 1 A and the charger draws up to ~1 A; **correction 2026-12-10: that is Q1's switch peak; the sim's average battery current is 0.12-0.40 A, so the reason is overstated.** Owner asked "Is it a big thing to decide now": no, the board keeps both J3 and J1's VBAT pin either way; deferred to a Wio in hand, `review/v1-engineering-log-2026-12-10.md` E1). Short thick pair from the cell to J3; J1 carries ARM, FIRE, VCAP, HIT and ground (its VBAT pin for the bench only); J1 and J3 grounds side by side, far from the pulse loop; protected 18650.
- **v1 engineering topic 1 notes (Claude, 2026-12-10, reasoning, nothing decided):** 312 V on-board gaps are handled (2.5 mm, IPC-2221B B2; TVS fault ~400-442 V stays in that band). Biggest isolation risk is the off-board T2 high-end wire (21-24 kV open, sim): route it away from the top unit. HV on B.Cu is fine with the GND pour 2.5 mm back and no HV copper under the cap bodies. Brownout fails safe (reset -> ARM stops -> dump); -40 °C cell sag at 1 A unverified (TK6). J1 lines are already guarded (C4, R290/R28, C11, R37/D11). Power feed open (owner: reason more first). Wio L1 facts (Seeed wiki, wio_tracker_l1_node): battery connector 2-pin 1.25 mm, "3.7V — 1A"; physical power switch; battery protection, charger IC and VBAT/GND pads not stated. So the charger's ~1 A can't share the Wio's battery connector: the cell must feed the pulse board on its own pair (inferred).
- **Time is fine, board orders are not** (owner, 2026-12-10, not a direction for what to do): reasoning for a week or two is OK ("my Claude subscription, which I'm paying anyway"); "I don't really want to be ordering three different board versions when we could have just spent more time figuring out the final first buy." Form factor is not fixed; Shelby's small-board view (from his own audit of the repo) is to be weighed and valued, not dismissed.
- **Reason through the engineering before settling on one layout** (owner, 2026-12-10: "don't stick to one design until we reason through everything engineering wise"). First v1 route (59 × 56, `gen/gen_board_b.py`, draft): 24 DRC errors, 6 unconnected (D4 in SMC crowds the top-right hole; the HV trunk is inside the screw keep-out; the HV-screw rule caught SMD pads, fixed). Not chased: the layout waits for the engineering topics.
- **Rev B lives in the collar's top unit; smallest board that routes** (owner, 2026-12-10, "Top unit, smallest board"): not the counterweight pod. Target ~57 × 55 mm (2.24 × 2.17 in) before F1, the SMC D4, J2 and the lamp are added back.
- **Rev B keeps the 6-pad bench header J2 and the charged lamp (D20 + R400-R430)** (owner, 2026-12-10, both "Recommended"): rev B is bench-tested first with a multimeter and the ESP32 sketch, then goes on the collar; the lamp is the only no-meter warning that the store is live, plus a ~32 s passive bleed.
- **D4 = S5MC (5 A, 150 A surge), not US1M** (owner, 2026-12-09, "Swap to S5MC"; audit E7-1): D4 carries the freewheel current after every pulse, up to 262 A, and 28 A for ~24 ms with open electrodes.
- **F1, a 1 A fast fuse on the charger branch** (owner, 2026-12-09, "Add a ~1 A fuse"; audit E4-1): a shorted Q1 would otherwise put ~6 W in R3 with nothing to stop it. Littelfuse 0466001.NRHF, net VBAT_T1.
- **Skip perfboard; rev A is a JLC-assembled bench PCB** (owner, 2026-12-08), replacing stage 0 (#48 LEANING).
- Topology idea (SCR capacitor discharge, fence-charger style, dialed back) is the owner's leaning (#43 LEANING). Topology idea (SCR capacitor discharge, fence-charger style, dialed back) is the owner's leaning, **not a final choice** (`docs/decisions.md` #43 LEANING). Don't treat it as decided.

- 2026-11-26 Owner leans hard toward SCR + storage cap with the §8 trigger, and delegated the detailed design to Claude ("keep deciding best design"). Claude's choices: `DESIGN.md` (PROPOSED, not owner choices).

## ~~Sprint: rev A bench board (planned 2026-12-08, PROPOSED (Claude))~~ dropped 2026-12-08 (owner, #116): design the collar's real pulse stage, not a bench prototype. Kept below as history; the rules that still hold (HV clearances, fault-injection pads, current-limited charge, freezer run) carry into the collar design.
**Goal:** fab files for a board that charges a swappable cap to 250 V from one Li-ion cell, driven by an L1's ARM and FIRE,
and fires through an off-board transformer into a 500 Ω load or spark gap. A bench board, not the collar board.

**Rev A rules** (why in brackets):
- Bench size, ~60 × 80 mm (2.4 × 3.1 in) est, 2 layers, 4 corner holes (mechanical isn't decided; room to probe).
- Storage cap **through-hole**, 5 and 7.5 mm pitch pads, 18 mm keep-out: swapped by iron, 10-47 µF (owner: "swap bigger or
  smaller caps"). Default fit: AISHI EWH2WM330L20C36T, 33 µF 450 V, 16 × 20 mm, -40..105 °C, LCSC C2923779, $0.38, 2,263 in
  stock (JLC live, 2026-12-08).
- **Transformer off-board** on screw terminals: kV never on the PCB, and any transformer can be tried.
- HV net class with KiCad clearance and creepage rules (≥ 2.5 mm at 265 V, est from IPC-2221B uncoated, to confirm), a slot
  between the HV and logic sides.
- Logic header to the L1: VBAT, GND, ARM, FIRE, VCAP_SENSE. Multimeter pads: VCAP through a safe divider, CHG, DONE.
- A "charged" LED on the cap side (bench safety).
- **Charge current limited so the collar never browns out** (owner, 2026-12-08: "reliable, slower charge" over a fast one):
  ~2-3 s to 1 J est, plus a bulk cap on the collar supply. Firmware timing must follow the measured charge time:
  `ARM_LEAD_MS` 2000 + `FIRE_GRACE_MS` 1500 and `CHARGE_TIMEOUT_MS` 3000 (`limits.hpp`) would fault a 3 s charge.
- Solder jumpers and pads to inject faults without cutting traces (ARM held high, feedback open, cap out, SCR shorted):
  every fault must end in no pulse and a firmware fault, never a bigger pulse (T3-T9).
- Bench procedure includes a freezer run (~-18 °C): charge time and spark, cold vs warm.
- JLC places the SMD parts; the owner fits the cap, terminals and header (owner profile).

**Days:**
| Day | Who | Work | Exit |
| --- | --- | --- | --- |
| 1 | Claude | Refresh `DESIGN.md` (cattle, 1 J, the charger below); ngspice: charge time from 3.0-4.2 V, OV cut, dump, discharge into 500 Ω through a transformer model (delivered vs stored, INF); every part with live JLC stock | Sims run as `checks/`; no part under 100 in stock |
| 2 | Claude | Schematic generated from code (wideband-work's generator as the start), ERC 0; pin map to the L1; placement, routing with Freerouting 2.5.0 (and pcbcraft if the owner OKs running it) as attempt rows; DRC 0 with the HV rules; 3D render; fit page | `run_all.py` all PASS |
| 3 | Claude, then a 2nd model | `audit_pack.py` → Codex audit → fixes; `release.py` → `fab/A/`; bench procedure (discharge first, spark gap, fence tester, T1-T9) | Audit with no open BLOCKER/BUG |
| order | **owner** | JLC order (money) | Row in `ORDERS.md` |
| bring-up | owner + Claude | T1-T9 on the multimeter, spark, fence tester, an L1 driving ARM/FIRE, GPS watched while it fires | Results below |

## Waiting for the owner (logged 2026-12-10 while he sleeps; Claude kept going on the defaults named)
| # | Decision | Default Claude is using | Why it needs him |
|---|---|---|---|
| W1 | v1 board size: 68 × 60 mm (2.68 × 2.36 in), **PROPOSED (Claude)**. Owner's principle (2026-12-10): do good engineering work; smaller is worth chasing only where it doesn't raise the chance of failure. Caveats: 68 is what the automatic placer routes, not a physical minimum (a hand-tuned LV cluster might fit 62-65); not yet checked against the top unit (W4) | 68 × 60 | Size follows from the engineering, so it is settled by the fit check, not by a pick |
| W2 | Under the film caps: ban only HV/MV copper (brief's wording) rather than all copper | HV/MV only, PROPOSED (L2) | The blanket ban cost ~22 % of B.Cu; LV tracks under a cap body still collect dirt, at low voltage |
| W3 | T2 core: EI steel or nanocrystalline | both open (owner, "Keep both open") | Decided at the first wound sample; not a board change |
| W4 | Top-unit arrangement (side by side vs stacked) | held (owner, "Reason more") | Waits for T2's real size |
| W5 | Power feed (split at the cell vs via the Wio) | both kept on the board (J3 and J1 VBAT) | Deferred by him; no layout change either way |
| W6 | Fit check of the routed v1: 68 × 60 mm, store ~26 mm below, T2 (~45 mm cube) beside (page in the header) | fab files wait | Owner, 2026-12-10: "Not sure yet"; then, after Codex #89 F1 (rev B + T2 do not fit the v0 top unit's 29 mm), **chose: grow the top unit (#127)**, board unchanged. Next: top-unit CAD resized, balance re-checked, then fab files |

## v1 layout attempts (2026-12-10, from `docs/v1-layout-brief.md`; drafts, nothing ordered)
| Run | Size | Change | Result |
|---|---|---|---|
| L1 | 62 × 60 | brief applied: D4 beside Q8/P1, J3 beside J1, cap footprints W15/W11, keepout under caps | 20 errors (17 stitch vias in the keepout), 5 unconnected |
| L2 | 62 × 60 | keepout narrowed to HV/MV by a DRU rule (the brief's wording); stitch vias kept out | 2 errors (FIRE slivers), 7 unconnected, all in the LV cluster (left) |
| L3 | 65 × 60 | +3 mm width (goes to the middle) | 4 errors (slivers), 4 unconnected; DG (R21→Q4) failed at both sizes |
| L4 | 65 × 60 | DG hand-routed on B.Cu, leaving Q4 away from DMPD (HV); slivers widened to 0.2 mm | 2 errors (widened CHGF now too close to D7), 5 unconnected (VBAT_T1, TRIG, DG at D9/Q5, ARM) |

| L5 | 68 × 60 | +3 mm more (owner: "Widen to ~68-70 mm") | **0 errors**, 4 unconnected; but C1 (charger input cap) ~13 mm from T1 pin 1: brief's tight hot loop broken |
| L6 | 68 × 60 | bulk caps placed first at T1 (C2 5.5 mm, C1 7.9 mm from pin 1); F1 its own later group; GND via stubs now avoid other pads (latent: the packer never saw them) | **0 errors**, 4 unconnected (U2 GND pin, VCAP_ADC, HIT to J1/J2) |
| L7 | 70 × 60 | +2 mm more | 0 errors, **7** unconnected (charger cluster). Worse: width past 68 doesn't help; 68 × 60 kept |
| L8 | 68 × 60 | HIT and VCAP_ADC pre-routed with `finish_routes.negotiate()` (locked) | 1 error, **10** unconnected: the locked nets took others' paths. Reverted (`PRE_NEG = []`), L6 board kept |
| L9 | 68 × 60 (scratch, not committed) | rip-up and re-route of the LV cluster with `finish_routes.negotiate()` (two processes: KiCad's Python breaks after `Remove()` or a second `LoadBoard()` in one process) | first pass 22 of 23 nets, HIT and VCAP_ADC closed, ACIN left; a wider pass timed out at 50 min; a two-stage rerun ended at **7** open. Not converging: L6 board kept |
| H1 | 68 × 60 | J2 (bench header) moved beside J1, same pin order: it shares ARM/FIRE/VCAP_ADC/HIT with J1 and sat 20 mm away (my rev B placement) | 0 errors, 4 open, vias 69 → 54 |
| H2 | 68 × 60 | HIT and VCAP_ADC as fixed B.Cu lanes from J2's pads (a grid probe showed both walled in) | 0 errors, 4 open: **HIT and VCAP_ADC closed**; the rest in the charger corner |
| H3 | 68 × 60 | C2 fixed 1.6 mm from T1 pin 1 with 0.8 mm copper; U2's GND pin gets a dogleg stub (boxed in by its neighbours); stub check matched to the 0.25 mm rule | 0 errors, 3 open (SRC, VBAT_T1, a GND island) |
| H4 | 68 × 60 | charger power stage by hand: R3 under Q1's source (0.8 mm SRC link), VBAT_T1 as a fixed B.Cu trunk C2/T1 → F1, F1 fixed at its foot | 0 errors, 4 open (ACIN, VBAT to U2 and U1, an F.Cu GND island). Committed as the current board |
| H5 | 68 × 60 | Freerouting neck-down on (trial) | 19 errors (copper to the edge), 6 open: reverted |
| H6 | 68 × 60 | supply nets (VBAT, VBAT_T1, GND) in their own class at **0.5 mm** (avg 0.12-0.40 A, ~1 A peak, sim/out/charger.json; 0.5 mm 1 oz outer ~1.5 A at 10 °C rise, IPC-2221, inferred), PROPOSED (Claude); pulse/switch paths stay 0.8 mm; HV/MV gaps unchanged (the "-LV" DRU rules cover the new class) | **0 errors, 1 open** (an F.Cu GND island under the VCAP divider) |
| H7 | 68 × 60 | GND via stubs for R27/C11/C10/D9 (their GND pins sat on a cut-off F.Cu island) | 0 errors, 1 open: a bare F.Cu GND island; R29 and U5 GND still reach it by router tracks only, no via |
| H8 | 68 × 60 | a via stub on **every** SMD GND pin (skip R36/R40 shunt ends and D4); first try put stubs 0.25 mm from DMPD/SB, so the stub check now uses each net's class gap and sees tracks | 0 errors, **4 open**: the extra vias crowded the router; reverted |
| H9 | 68 × 60 | H7 + a via for R29 only, class-aware stub check kept | 0 errors, 3 open: Q4 lost its stub (no clear spot under the stricter check), R29's via blocked FIRE/FT/CHGF in the FIRE filter; reverted |
| H10 | 68 × 60 | H7 + a via for U5 (end of the R29-U5 GND track, room toward the bottom edge); old stub check | 0 errors, 2 open: R29's GND on a bare island again (the router did not run it to U5 this time), and OVOUT (U2 to R12, routed in H7). No 0.6 mm via fits on that island (0.45 mm would, below the board's 0.6 mm floor); no post-route via spot within 2.5 mm of R29 |
| H11 | 68 × 60 | H10 + a fixed F.Cu GND track from R29's pad down the gap between U5's pad rows to U5's GND pad (`r29_to_u5`) | 0 errors, 3 open, **no GND islands left**; CHGF, VBAT_T1 (to R5) and OVOUT open: the charger cluster is packed tight with free board beside it |
| H12 | 68 × 60 | wider packing gap in the primary (0.7 mm) and OV (0.6 mm) groups; FIRE widened too at first, but that moved U5 away from R29 and was dropped. GND stub check now also sees fixed routes and vias at 0.25 mm (a moved OV group put stubs on DG/VCAP_ADC); a class gap there cost Q4 its stub, and DRC holds the HV/MV rules anyway | 0 errors, 2 open (CHGF, TRIG; both in the FIRE corner); every GND stub placed, Q4 included |
| H13 | 68 × 60 | H12 + CHGF and TRIG pre-routed by `negotiate` and locked before Freerouting (`PRE_NEG`) | **0 errors, 0 open** (Freerouting attempt 2, 60 passes; 60 signal vias). `checks/run_all.py`: 15 checks, 0 failed, with board B's DRC and via-in-pad now in `checks.json` |

**Result after H1-H13 (2026-12-10): v1 routes fully at 68 × 60 mm (2.68 × 2.36 in): 0 DRC errors, 0 open** (H13; board B DRC and via-in-pad in `checks.json`, 15 checks pass). What got it there: J2 beside J1, HIT/VCAP_ADC as fixed lanes, the charger hot loop placed by hand, supply nets at 0.5 mm, a GND via on every GND pin the pour could not reach (R29 by a fixed track to U5's), wider packing in the primary and OV groups, and CHGF/TRIG routed first. Freerouting varies run to run: a regeneration gives other LV traces, so re-run the checks after any. Rules-fire test on board B: all 7 cases fire (16 checks pass; the HV-PWR case now expects 'HV-LV' there, since C1's supply nets are class SUP, still 2.5 mm). Board B also has the DRC record (0 errors, 0 open; only silkscreen warnings left, as on board A) and the JLC rotation check (85 parts, 12 need a turn, 0 problems): 18 checks pass. A tidy step (`tidy_one`/`tidy`, one removal per process) took out 3 same-net drill pairs too close together (two GND vias 0.2 mm apart, a VCAP_ADC pair, a GND via by C6's pin), a one-layer VCAP_ADC via and the dead tail of the VCAP_ADC lane; one short VCAP_ADC end past a router junction stays (it carries the net). The DRC record's courtyard check now looks at both sides (C6/C6B are on the back and were flagged wrongly). Not yet done for board B: fab files (`gen/fab_a.py` is board A's); renders and the fit check with the owner; a 65 mm try (W1). Nothing ordered.

**Conclusion after L1-L9 (2026-12-10):** router tweaks have plateaued at 4 open connections. The limit is the automatic placement of the low-voltage cluster (charger corner and the pump/fire groups on the left), not board size. Next, PROPOSED: place that cluster by hand in the generator (fixed positions, short nets, the J1/J2 signals given a clear corridor), then route once. This is also what could bring the board back toward 62-65 mm (W1 caveat).

Reading: the HV side meets the brief (trunk on F.Cu, D4 at P1, only cap pads and GND on B.Cu under the caps; DRC clean there).
The leftovers are all in the low-voltage cluster on the left, and they move from run to run: the cluster is full at this width.
~~Next options: give the cluster room (68-70 mm wide) or hand-route at 65 mm.~~ Owner chose widen (2026-12-10); 68 × 60 is best (L6), 70 is worse (L7). **Next:** finish L6's 4 open connections (U2's GND pin, VCAP_ADC, HIT to J1 and J2) by hand routes in the generator, one at a time, checking each doesn't push another net out; then the renders and the fit check with the owner.
Freerouting's 0.15-0.18 mm pad-entry slivers are fabricable at JLC (min ~0.1 mm, inferred from their published capability) but under this board's own 0.2 mm floor.

## Open questions (with Claude's proposed default)
- ~~**Charger chip**~~ DECIDED day 1 (2026-12-08, PROPOSED (Claude)): **discrete flyback** on a TDK ATB322524 xenon-flash
  transformer, peak-current cut in hardware, frequency from firmware; LT3751 not needed. Sim passes (`sim/charger.py`).
  Pass marks changed once after the first runs, with why in the script: peak current 1.0 → 1.2 A (TDK DC-bias curve),
  charge-time gate at 3.0 → 3.5 V (the collar never pulses below 15 % battery). At 3.0 V the charge is 3.3 s and the
  firmware's 3 s timeout skips the pulse.
- (history) **Charger chip (found 2026-12-08):** the v0 pick LT3750 has **3 in stock** at JLC ($10.74, live 2026-12-08). LT3751 is in
  stock (C671369, 2,438, $11.68, HTSSOP-20) but needs VCC ≥ 4.75 V, so a 5 V boost beside it. Third way: a discrete flyback
  whose MOSFET is driven by the AC-coupled ARM wave itself (no wave, no charging; cheapest; charge control in firmware,
  ceiling still in the cap + OV cut). Default: decide on day 1 by simulation, lean discrete if the sim is clean.
- Pulse transformer: the long-pole part; owner unsure (2026-12-08, "idk"), so Claude picks on day 1 and says why. Default for the bench: a small battery fence energiser's output transformer, the
  energiser also a reference to measure with the same fence tester. A scooter CDI coil (v0 pick) likely steps up too far.
- Board size and place on the collar: waits for hardware (owner).

- 2026-12-08: first board file `gen/gen_pcb.py` -> `gen/out/stimulus_all.kicad_pcb` (all six variants' 325 footprints, 248 nets,
  zoned by voltage, unrouted; sizes in BLOCKS.md B9). Not a layout: no DRC check until routed.

## Checks
<!-- checks:start -->
| Check | Result | Summary | Date | Files (sha256/12) |
| --- | --- | --- | --- | --- |
| charger sim, rev A store: 0.33 J to ~312 V on 6.8 uF (ngspice); v1's 10 + 5 uF store is the system-sim check below | PASS | PASS charger sim | 2026-12-11 | `charger.py` ecd197371331 |
| system sim: whole stage through 7 safety sequences (ngspice, averaged charger) | PASS | PASS system sim | 2026-12-11 | `system.py` 34d8d55874b4, `charger.py` ecd197371331 |
| system sim, store 10 + 5 uF (15 uF, 12 uH): T1-T8 (ngspice) | PASS | PASS system sim | 2026-12-11 | `system.py` 34d8d55874b4, `charger.py` ecd197371331 |
| schematic self-check: every variant's netlist (connectivity, required nets, LCSC) | PASS | PASS schematic self-check | 2026-12-11 | `gen_sch.py` 7b34df7bcf48 |
| board A: DRC, error level (HV/MV/LV clearances from board/stimulus_a.kicad_dru) | PASS | DRC 0 errors (report checks/out/stimulus_a-drc.json) | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67, `stimulus_a.kicad_pro` c947f157af90, `stimulus_a.kicad_dru` a03ab222efc6 |
| board A: the custom DRC rules fire (deliberate breaks in a copy: HV-LV, HV-PWR, HV-MV3, a foreign track inside Q4, MV1-LV, HV-HV, edge) | PASS | rules fire: all cases PASS | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67, `stimulus_a.kicad_dru` a03ab222efc6, `rules_fire.py` a40935f2b6bd |
| board A: DRC record, every severity, tied to the board's sha256; no exempt part without a courtyard | PASS | drc record: 0 errors, 0 unconnected, 55 warnings; no courtyard: none; board 4812ee137c67 | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67, `stimulus_a.kicad_pro` c947f157af90, `stimulus_a.kicad_dru` a03ab222efc6, `drc_record.py` cd35559845b0 |
| board A: no via drill in an SMD pad | PASS | via in pad: 0 new, 0 baseline | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67 |
| board A: JLC rotation, origin and pin names from each part's EasyEDA footprint | PASS | jlc rotation: 85 parts measured, 12 need a correction, 0 problem(s) | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67, `jlc_rotation.py` 4de4085607c6, `netlist_XFMR.json` 07580693a8d5 |
| board A: fab files (refuses unless DRC clean and rotation check passes) | PASS | fab files: match the board | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67, `fab_a.py` 5ace331f5ef8, `stimulus_a-gerbers.zip` 92d8507ae02b, `stimulus_a-bom.csv` 81cda1eb029e, `stimulus_a-cpl.csv` 518eda6afe90, `not-fitted.csv` 94394cc9be6c, `owner-parts.csv` 588b91b1c376 |
| board A: drawn schematic matches the netlist, pin for pin (gen/gen_sch_kicad_a.py --check) | PASS | schematic self-check: 56 nets, 0 problems | 2026-12-11 | `netlist_XFMR.json` 07580693a8d5, `gen_sch_kicad_a.py` 762c39e882df, `B1.kicad_sch` 8cd36d81ccd0, `B2.kicad_sch` ba59e345172f, `B3.kicad_sch` d9e7a7d9fd94, `B4.kicad_sch` c1a5015f1960, `B5.kicad_sch` f9577d651137, `B6.kicad_sch` 671601d71b8d, `B7.kicad_sch` 27f47de5b767, `B8.kicad_sch` 2e87f823c76a, `B9.kicad_sch` 66bc02f5775e, `B11.kicad_sch` d17ecad6702b |
| board B (v1): DRC, error level (HV/MV/LV clearances from board/stimulus_b.kicad_dru) | PASS | DRC 0 errors (report checks/out/stimulus_b-drc.json) | 2026-12-11 | `stimulus_b.kicad_pcb` ce8f9ffdc967, `stimulus_b.kicad_pro` 745ede3c8c66, `stimulus_b.kicad_dru` b7739e04e856 |
| board B (v1): no via drill in an SMD pad | PASS | via in pad: 0 new, 0 baseline | 2026-12-11 | `stimulus_b.kicad_pcb` ce8f9ffdc967 |
| board B (v1): the custom DRC rules fire (same deliberate breaks as board A, in a copy) | PASS | rules fire: all cases PASS | 2026-12-11 | `stimulus_b.kicad_pcb` ce8f9ffdc967, `stimulus_b.kicad_dru` b7739e04e856, `rules_fire.py` a40935f2b6bd |
| board B (v1): DRC record, every severity, tied to the board's sha256; no part without a courtyard (front or back) | PASS | drc record: 0 errors, 0 unconnected, 137 warnings; no courtyard: none; board ce8f9ffdc967 | 2026-12-11 | `stimulus_b.kicad_pcb` ce8f9ffdc967, `stimulus_b.kicad_pro` 745ede3c8c66, `stimulus_b.kicad_dru` b7739e04e856, `drc_record.py` cd35559845b0 |
| board B (v1): JLC rotation, origin and pin names from each part's EasyEDA footprint | PASS | jlc rotation: 85 parts measured, 12 need a correction, 0 problem(s) | 2026-12-11 | `stimulus_b.kicad_pcb` ce8f9ffdc967, `jlc_rotation.py` 4de4085607c6, `netlist_XFMR.json` 07580693a8d5 |
| board B (v1): fab files (refuses unless DRC clean and rotation check passes) | PASS | fab files: match the board | 2026-12-11 | `stimulus_b.kicad_pcb` ce8f9ffdc967, `fab_a.py` 5ace331f5ef8, `stimulus_b-gerbers.zip` d919c6159359, `stimulus_b-bom.csv` 81cda1eb029e, `stimulus_b-cpl.csv` 789fd6ea7ed9, `not-fitted.csv` 110375689c26, `owner-parts.csv` 8ce7ed713eea |
| parts: stress budget, every fitted part against its ratings at 345 V (normal) and 442 V (fault), -40..85 C | PASS | PASS stress budget | 2026-12-11 | `stress.py` 61a25c3335ac, `netlist_XFMR.json` 07580693a8d5 |
| datasheet index: docs/datasheets.md lists every fitted part's datasheet (for reviewers working from the repo) | PASS | PASS datasheet index: 54 parts | 2026-12-11 | `datasheets.py` 03c32b6e2d13, `gen_sch.py` 7b34df7bcf48, `datasheets.md` c5f25c20143b |
| board B (v1): rebuildable from code: the board released at dcd34dc + gen/patch_b_2026_12_11.py = the committed board | PASS | PASS board recipe: dcd34dc + gen/patch_b_2026_12_11.py = the committed board (97 footprints, 1050 tracks/vias) | 2026-12-11 | `board_b_recipe.py` 990c5e562647, `patch_b_2026_12_11.py` e37c56211316, `stimulus_b.kicad_pcb` ce8f9ffdc967, `R_2512_FOJAN_L.kicad_mod` a0d549f669f0 |

Written by `checks/run_all.py` at commit e1a43a4. Don't edit by hand.
<!-- checks:end -->

## Bring-up results
| Test | Board # | Reading | Pass? | Date |
| --- | --- | --- | --- | --- |

## Firmware tested on
| Board revision | Firmware commit | Result |
| --- | --- | --- |

## Open
- **For the collar version, not v1 (proportionality review P1, 2026-12-11, `../../docs/audits/proportionality-claude-2026-12-11.md`):**
  no charged lamp (D20 + R400-R430): it is 47 % of the HV bleed at 312 V (24 mW of 52 mW) and nobody sees it in a sealed
  collar; the passive bleed then falls back to the three dividers (τ ≈ 52 s) with the dump as the primary discharge. Choose
  divider values from T4's measured charge curve. v1 keeps the lamp (bench board; owner's delegation 2026-12-11).
- **Collar-size layout: `collar/`** (folded in from PR #80, sidewinderzz, 2026-12-10, owner: "We can fold"). 57 × 55 and 60 × 52 mm,
  0 DRC errors with our rules; pre-F1/D4. What it needs before use: `collar/README.md` table (re-generate with F1 and S5MC D4, re-route
  with 2.5, HV pads 1.05-1.30 mm from the edge, P1 near H4's screw, HV under the caps, D4 to the T2/Q8 corner).
- **Rev A board (2026-12-09, Claude; owner asked for the board and how to order it):**
  - 95 × 83 mm (3.74 × 3.27 in) since round 1 (was 75 mm; J4/J5 pads), 2 layers, 4 × M3 corner holes. 84 SMD parts placed by JLC (44 BOM lines, all in stock,
    Economic assembly allowed, `jlc_get_parts` 2026-12-09); the owner hand-solders C6, C6B, J2 and J3 (`owner-parts.csv`).
    T2 (output transformer) and E2 are wire pads: kV never touches this board.
  - Clearances by voltage class (`board/stimulus_a.kicad_dru`, IPC-2221B B2 as transcribed, still to confirm against the
    standard): HV ≥ 2.5 mm to LV, MV chain steps 0.6-1.25 mm. Exemptions only inside parts whose maker rates the pin
    spacing (T1 0.78 mm primary-secondary, Q4, Q8, D3-D6). HV copper (trunk, caps, chains, SCR, transformer pads) is
    hand-routed and locked in the generator; Freerouting does the LV rest; a finisher routes leftovers with class gaps.
  - Checks: DRC 0 errors / 0 unconnected / 0 fab warnings; via-in-pad 0; JLC rotation 84 parts, 0 problems (14 need a
    turn; Q8 also a 1.61 mm position shift); fab files match the board. Router is not deterministic: a regeneration
    gives different LV traces, re-run the checks after any.
  - Footprint data: easyeda.com's CDN returned 403 after 32 parts (2026-12-09); the other 12 came from the pcbparts
    server (`checks/easyeda/*.json`, marked with their source). C2999533 (2.49 M, non-polar) has no published
    footprint: same maker's 1206 used, **INFERRED**, check it in JLC's preview.
  - D5/D6 changed to Brightking SMBJ170A C78411 (was C41376104, no EasyEDA footprint to check polarity against).
  - Cost estimate **[unchecked]**: ~20 extended parts × ~$3 loading fee dominate (≈ $60), plus setup, 2 assembled boards,
    parts, PCB, shipping: roughly $90-120. JLC's quote is the number.
  - Round 1 (2026-12-09, Claude + ChatGPT): findings and status in AUDIT.md; all fixed or accepted (CL2: coat, or ≤ 150 V until coated).
  - Bring-up: `archive/rev-a/bringup-a.md`, multimeter only (owner 2026-12-09; the scope test dropped).
  - Bench drive: `docs/bench-drive-a.md`, an ESP32 sketch (compiled, never run; PROPOSED, Claude, 2026-12-09).
  - Not done: audit round 2, release, the KNSCHA box size (its 3D is a placeholder; the 27.5 mm pitch and 32 × 18 mm
    courtyard are from the JURCC part), JST GH/PH -25 °C rating (bench only, accepted for rev A).
- **First-generation candidate: A** (PROPOSED, Claude, 2026-12-08, owner asked for convergence): [CANDIDATE.md](CANDIDATE.md), ready for
  independent electrical review. Not authorised for fabrication or animal use. Store now 10 + 6.8 µF on the board (XFMR variant).
- **Sourcing check, all 62 LCSC parts (jlc_get_parts, 2026-12-08; lifecycle from DigiKey/Mouser via pcbparts):** none gone.
  - Fixed: 1 nF C0G Samsung C1791 is End of Life (Mouser) → Yageo CC0805JRNPO9BN102 C62774, 619k stock.
  - TDK ATB322524 (C249001) NRND, 641 stock: the XR6014D second source (C52766632, 998 stock, not fitted) stays the fallback.
  - 22 µF 25 V X5R Samsung C45783 marked Obsolete (DigiKey) but a JLC basic part with 4.1 M stock; kept. Fallback
    Samsung CL21A226MAYNNNE C602037 (250k) or HRE C6119899 (626k, no datasheet).
  - Thin stock (< 1500): film caps C47279117 (90, SPLIT), C47279143 (131, XFMR store), C47279112 (793, Marx),
    C47279082 (900); 2 W 2512 C2075262 (904, MARXE); LM4041 HGSEMI C42421636 (1367). The JURCC film line is the
    supply risk: every architecture's store is one maker's thin stock. A second film maker is the next sourcing job,
    sized once the store capacitance follows the energy research assumption (`options/energy-decision.md`).
  - **Second film maker found** (jlc_search, ≥ 4.7 µF ≥ 400 V film, 2026-12-08): KNSCHA polypropylene, same 27.5 mm
    pitch as JURCC: 10 µF 500 V C55250713 (1390, $0.85), 10 µF 800 V C55250710 (1157), 5 µF 600 V C55250715 (1722,
    $0.38); CRC 10 µF 500 V C47089334 (50); JURCC 10 µF 600 V C47279075 (383). KNSCHA and CRC list no datasheet on JLC:
    box size, dv/dt and pulse current unconfirmed. For A at the 0.45 J research assumption (~16-17.5 µF): two 27.5 mm
    positions, fitted 10 + 10 µF (20 µF; firmware charges to ~283 V) or 10 + 5 µF (15 µF, ~0.41 J at 312 V). Catch:
    20 µF at the 330 V OV cut stores 1.09 J and 1.76 J at the TVS's 420 V, over the 1 J stored hard cap: the cap rule
    and the OV cut must be re-set together if the store grows. Schematic unchanged (still 6.8 µF) until then.
  - UMW MOC3052SM (C3014301) states only VISO 5 kV, no VIORM: rating question already in `options/B-marx.md`.
