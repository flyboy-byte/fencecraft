# Electrical math workbook for the pulse board

**PROPOSED (Claude, 2026-12-10).** The arithmetic the [engineering review framework](../archive/engineering-review-framework.md) (archived 2026-12-11, never adopted)
asks for, worked once on this board with the repo's numbers (15 µF store, 312 V target, OV cut 322-345 V, SCR BT151D,
dump 2 × 10 kΩ, T2 ≥ 7 µH). It is a method sheet, not an audit: it recomputes figures the audits already state, to show
how, and flags where a stated figure has drifted. Every number carries a tag: **DOC** (board docs or a datasheet the
repo holds), **INF** (arithmetic or reasoning here), **RECALLED** (from memory of a standard or datasheet; verify).
Recompute from the generator values (`gen/gen_sch.py`) before quoting; this sheet is not a source for them.

## 1. Energy stored and the energy ceilings
E = ½ C V². Worked at C = 15 µF (10 + 5 µF films, DOC STATE.md #121):

| Case | V | E at 15 µF | E at 15 µF +10 % | Tag |
|---|---|---|---|---|
| Stage-1 bench limit | 150 | 0.169 J | 0.186 J | INF |
| Target | 312 | 0.730 J | 0.803 J | INF |
| OV cut, nominal | 333 | 0.832 J | 0.915 J | INF |
| OV cut, worst high | 345 | 0.893 J | **0.982 J** | INF |
| Cut failed, TVS pair at its worst (2 × 442 V max, DOC STATE P12/P17 gives 442) | 442 | 1.47 J | 1.61 J | INF |
| Cut failed, TVS nominal ceiling | 418 | 1.31 J | 1.44 J | INF |

Method: (1) take the *largest* credible C (rated tolerance, +10 % INF for film; check the datasheet's tolerance code),
(2) take the *largest* credible V (the cut's worst high, then the clamp's worst high for a double fault), (3) report both
single-fault and double-fault energy. **Drift found and checked (2026-12-10):** the E3 double-fault figure 1.81 J is ½ × 18.48 µF (16.8 µF + 10 %) × 442² = 1.805 J,
so it is the old store. At 15 µF it is **1.61 J with +10 %, 1.47 J nominal** (row 5, INF, recomputed in Python). The README's
"~1.6 J" is right; E3 in `review/ENGINEERING-AUDIT.md` keeps its dated text with a correction line, and STATE P12's "1.10 J" is
0.98 J at 15 µF (row 4).

Why the energy matters: it sets heat, handling hazard, and the delivered-energy ceiling. IEC 60335-2-76's 5 J per impulse
(DOC pulse-stage-evidence-scope) is stored-energy-into-500 Ω in a different regime; none of these rows is a comparison
to it (INF).

## 2. Dump (bleeder) time and power
Two 10 kΩ in series, τ = R C = 20 kΩ × 15 µF = **0.30 s** (INF; the handling sheet's single 10 kΩ bleeder gives 0.15 s).
Time to fall from V₀ to V₁: t = τ ln(V₀/V₁).

| From 345 V to | t | Note |
|---|---|---|
| 50 V | 0.58 s | |
| 30 V (the handling sheet's "discharged" line, VCAP 0.22 V) | 0.73 s | |
| 1 V | 1.75 s | |

So "wait 2 s, then measure" holds with 2.7× margin (INF). Dump power at the instant ARM stops: V²/R = 345²/20 kΩ = 5.9 W
total, 3.0 W per resistor, against a 2 W continuous rating. That is acceptable only because the power decays with a
time constant of τ/2 = 0.15 s: each resistor absorbs half the stored energy, ≈ 0.45 J at 15 µF and 345 V (0.446 J, INF; STATE P5's 0.49 J is the 16.8 µF store).
Whether a 2512 survives 0.49 J in ~0.3 s depends on its pulse curve, which listings often omit: read the datasheet
before relying on it (it is the part's own stress row, not this sheet's).
Hold-mode duty: the dump runs only while ARM is off and the store is above its target; the firmware tops up after a ~15 V
drop (DOC), so its time-averaged dissipation is a few % of the continuous rating (DOC P5).

## 3. Tolerance stack: worst case vs RSS (OV cut)
Cut = V_ref × divider ratio. Nominal 333 V (R10 = 41.2 kΩ 0.1 %, DOC). Error terms from DOC P12: reference ±2.2 % (±1.4 %
initial plus drift), divider ±1 %, offset ±2 mV on 1.248 V = ±0.16 %, R10 ±0.1 %.

- **Worst case (add):** 2.2 + 1.0 + 0.16 + 0.1 = 3.46 % → 333 × (1 ± 0.0346) = **321.5 to 344.5 V** (DOC says 322-345: ✓).
- **RSS:** √(2.2² + 1.0² + 0.16² + 0.1²) = 2.42 % → 324.9 to 341.1 V (DOC says ~326-341: ✓).
- Energy at the worst-high cut with +10 % C: ½ × 16.5 µF × 344.5² = **0.979 J** (§1).
- **Consequences for the test limits.** A good board's cut can legitimately be anywhere in 322-345 V, so a bring-up pass
  limit narrower than that fails good boards (the failure that the review found in the T4 limits). The firmware's 312 V
  target must be under the *lowest* cut (322 V): 10 V of margin (3 %) (INF; DOC P12).
- **Rule:** safety numbers use worst case; expected-value numbers use RSS; **pass limits use the good board's worst case
  and fail limits the bad board's**; if they overlap, change the test, not the limits.

## 4. SCR: di/dt, peak current, I²t, and why not scale ratings
Stand-in and board sim give peak 207 A (DOC `sim/out/capability.json` through STATE P14) with T2 in circuit. An upper
bound without T2's load: the store into the primary-loop inductance L.

| Quantity | Formula | L = 7 µH, 345 V | L = 12 µH, 345 V |
|---|---|---|---|
| Initial di/dt | V / L | **49 A/µs** (rating 50, DOC BT151D) | 29 A/µs |
| Short-circuit peak (no load reflected) | V √(C/L) | 505 A | 386 A |
| Half-period of the ring | π √(L C) | 32 µs | 42 µs |
| Half-sine I²t | Ipk² · T / 2 | 4.1 A²s | 3.1 A²s |
| Volt-seconds at the primary | V₀ √(L C) | 3.5 mV·s | 4.6 mV·s |

- **7 µH comes from V/(di/dt max):** 345 V / 50 A/µs = 6.9 µH; that is why T2's leakage plus wiring must be ≥ 7 µH (DOC E2-2). The margin to the rating is 1.5 % at 7 µH: choose a design target above it (e.g. 10 µH, INF) and verify at bench.
- **Peak vs rating:** compare Ipk to the SCR's ITSM *and* to its repetitive or short-pulse rating, not only its continuous
  one. ITSM is specified for a full 50 Hz cycle, 20 ms (DOC, BT151 series datasheet, WAYON copy read 2026-12-10: ITSM 120 A; the repo's
  FUXINSEMI BT151D PDF is git-ignored and was not re-read); a 32 µs pulse of the same
  peak carries ~300× less energy, so it is a conservative bound only if the datasheet's rating curve supports it
  (a curve of ITSM vs pulse length exists in most SCR datasheets: read it, don't extrapolate).
- **I²t is for fusing, not for µs surges.** The datasheet's I²t (DOC: 72 A²s at 10 ms in the WAYON BT151 copy; 45 A²s in the repo's stress budget for the BT151D, which is the one to use) is defined
  for pulses ≥ ~1 ms; the 4 A²s above is 11× below 45 A²s, but that comparison alone is not valid below 1 ms. The valid test
  is the datasheet's surge curve or a bench measurement. This is why the SCR surge margin is still an open question.
- **Latching and gate numbers (DOC, WAYON BT151 copy):** IGT ≤ 15 mA (VD = 12 V), IL ≤ 40 mA (IG = 1.2 IGT), IH ≤ 30 mA, dI/dt 50 A/µs at IG = 2 IGT. At −40 °C the board's note scales IGT by 2.4 (INF from the BT151D's Fig. 6), so 2 × IGT_max ≈ 72 mA there, against the "~60 mA" in `gen_sch.py` R32 and the "71 mA" in CANDIDATE.md: those two figures disagree with each other, and the cold worst case is marginal at the *maximum* IGT. A typical part (IGT ~4 mA) has about 3× margin. NOTE, not a defect; settle by one cold or low-battery fire test.
- **dv/dt, di/dt and latching in the drive:** gate current must exceed I_GT at the cold, low-battery corner with the real
  driver (LESSONS 2026-12-08), and the anode current must pass I_L before the gate pulse ends. A FIRE edge while charging
  can latch the SCR (STATE P3): the check is I_anode(t) vs I_L over the gate window, with the 312 V anode.
- **Load changes the numbers.** With a real T2 the reflected load limits the peak (207 A in the sim); with an open
  secondary the primary rings with only leakage. Both cases are in the fault table; the bound above is the open-secondary-like one.

## 5. Transformer sizing: volt-seconds, turns, core
For a primary driven by a cap discharge, flux swing ΔΦ = ∫V dt ≈ V₀√(LC) over the first half-cycle (INF, at 345 V, 12 µH and 15 µF; the first version of this table used 312 V under a 345 V header, 10 % low; treating the
primary as the loop's L and the store as C; see [t2-core-2026-12-10.md](t2-core-2026-12-10.md) for the real model).
Core requirement: **N · A_e ≥ V·s / ΔB**, with ΔB the usable swing before saturation.

| Core | ΔB | N · A_e for 4.6 mV·s | Note |
|---|---|---|---|
| Ferrite (unipolar) | ~0.22 T (INF) | 4.6e-3 / 0.22 = 0.021 m²·turn = **210 cm²·turn** | Fits no small core with 3,200 turns; the failed ETD39 case |
| EI silicon steel | ~1.0 T (INF) | **46 cm²·turn** | Hundreds of secondary turns at 1:40 |
| Nanocrystalline | ~1.2 T typical (RECALLED) | ~38 cm²·turn | Cost and availability are the issue, owner kept it open |

- Primary turns N_p = (N·A_e) / A_e; secondary N_s = N_p × ratio. For the target output k V on the secondary, ratio = V_out/V_in.
  At 1:40 and 312 V the open-circuit output would be 12.5 kV before ringing; the repo quotes 21-24 kV open (DOC handling sheet), so its ratio or ringing is higher than my 1:40 example: use the real winding data.
- **Saturation test:** the primary must reach its peak current *before* the core saturates; once saturated the primary
  inductance collapses, di/dt jumps and the SCR sees it (STATE `sim/xfmr_sat.py`). That coupling is why core choice
  belongs to the SCR surge question, not just the output question.
- **Leakage vs insulation:** leakage inductance is helpful for the SCR (≥ 7 µH) and harmful to the output pulse shape;
  insulation spacing between windings raises leakage. The two pull against each other, which is why both stay open questions (INF).
- Wire fill: winding area ≥ N × (copper area) / fill factor; at 3,200 turns even 0.1 mm wire (RECALLED: 0.008 mm² copper) × 3,200 = 25 mm² + insulation
  and interlayer tape; check the winding window before the core size (INF). This is the check the round-1 ETD39 finding failed.

## 6. Creepage and clearance (method, with this board's values)
Inputs: peak working voltage (345 V; 442 V at the clamp ceiling), pollution degree (PD2 for a coated or enclosed
collar module is typical, INF), material group / CTI of the board (FR-4 is group IIIa, RECALLED), altitude (Texas
panhandle < 2000 m), whether coated, and whether the gap is *clearance* (air) or *creepage* (along a surface).

- **Board rules in use (DOC, `board/stimulus_a.kicad_dru`):** HV to LV/PWR 2.5 mm, HV to HV (different nets) 2.5 mm, HV to MV2/MV3
  1.25 mm, HV to MV1 0.6 mm, MV to MV 0.6 mm, board edge 0.5 mm, small exceptions inside parts (Q4 0.5 mm, T1 1.2 mm) rated by
  their makers. These match the "external, uncoated, to 3050 m" column of IPC-2221 Table 1 for 301-500 V (2.5 mm) and 151-300 V (1.25 mm)
  (checked 2026-12-10 against a published copy of the table, ProtoExpress; the standard itself was not read; IPC-2221 is a board-spacing guide, not a safety standard).
- **Do not substitute for a safety standard on the kV side.** Creepage by IEC 60664-1 depends on pollution degree and CTI
  and for 345 V peak is a table lookup (the table is not in the repo; don't quote from memory). Whoever audits the kV side should use the real table.
- **Air breakdown on the secondary, order of magnitude (INF):** ~3 kV/mm in a uniform field, much lower at points; 24 kV needs
  ≥ 8 mm of clean air at the absolute minimum, and several times that around electrodes with sharp edges; surface
  tracking under humidity or dirt is lower again. Hence potting, ribs and distance, and the instruction "never leave the
  secondary open while armed" (handling sheet 6).
- **Coating moves the numbers, not the physics:** a coated gap may use a smaller table value, but only if the coating is
  verified to cover the gap and to be pinhole-free, which an agent cannot check. Treat the coating as margin, not as the basis.
- **What review checks:** the voltage class of every net; the smallest gap per class *including* pad-to-pad inside a
  part and to the board edge; that the rule fires on a deliberate violation (framework method 9); that conductive
  contamination paths (flux, solder bridges, a wire-lead loop) are covered in the handling sheet.

## 7. Derating (rules of thumb, tagged INF)
These are practice thresholds, not standards. State the rule used in every stress row. The repo's `checks/stress.py`
should hold the same table so that docs and code cannot disagree.

| Quantity | Normal-operation limit | Worst-fault limit | Why |
|---|---|---|---|
| Voltage (working, DC-ish) | ≤ 80 % of rated working voltage | ≤ 100 % of rated, never above abs. max | Margin for tolerance and aging |
| Ceramic MLCC voltage | ≤ 50 % of rated DC | ≤ 80 % | DC bias cuts capacitance (X5R/X7R loses a large fraction near rated; check the part's DC-bias curve) |
| Power (resistor, continuous) | ≤ 50 % of rated at the operating ambient | ≤ 100 % | Rated at 70 °C ambient, derates to 0 at max temperature (check) |
| Pulse | ≤ 50 % of the datasheet pulse-curve value at the pulse length | ≤ 100 % | Curves are for single pulses; repetition lowers them |
| Semiconductor junction temperature | ≤ 100 °C (INF) | ≤ max | Reliability |
| Current in a connector or trace | per the datasheet or IPC-2152 rise tables (RECALLED) | | Temperature rise sets it |
| Capacitor ripple/pulse current | ≤ 50 % of rated Irms; peak by dv/dt rating | ≤ 100 % | Film caps: peak current = C × (dv/dt rated) (C6: 15 µF share × 65 V/µs, DOC P7) |
| Battery | within the cell's pulse-discharge rating | | Pulled voltage sags by I × R_internal; check at cold, where R is highest |

Use: **stress % = actual ÷ rated**, with the actual taken from a sim or arithmetic of the *worst credible* case, and the
rating read from the datasheet table that matches the conditions (temperature, pulse width, mounting).

## 8. Dividers, sense chains and ADCs
- Divider ratio = (R_top + R_bot) / R_bot. VCAP (DOC): ratio 133.8 so that 312 V → 2.33 V, 418 V → 3.12 V.
- Worst case at the fault ceiling must be under the ADC pin's absolute max (VDD + 0.3 V): the pin ran at 3.78 V before R27 changed (STATE P13).
- Source impedance vs ADC: with ~99 kΩ source, the sampling cap needs time to settle; add a C to ground (INF) or slow the sample.
- **Meter loading:** a 10 MΩ meter across the VCAP node (R27 82.5 kΩ in parallel with the 11 MΩ top, about 82 kΩ) reads about 0.8 % low (INF: 82 k / 10 M). For nodes with source impedance in the MΩ range (the OV-cut divider is 11 MΩ end to end, DOC), the error is tens of percent: don't meter them directly; infer from the cut voltage or use a buffer.
- ESP32 ADC (bench drive): saturates near 3.1 V at 11 dB and carries 3-5 % error with a 100 kΩ source (round-4 R4-3): read values near the top of range with the meter.

## 9. Battery, charger and thermal
- Input energy for one charge = E_store / η. At η = 0.6 (INF; measure) a 0.73 J charge draws 1.2 J, i.e. 0.4 coulomb at 3.0 V.
- Average input current over the charge = E_in / (V_bat × t_charge). Charge times of 1.5-3 s (DOC E1-2) mean 130-270 mA average at 3.0 V (INF), with higher peaks in the flyback; compare to the cell's rating and its cold-weather internal resistance (voltage sag = I × R).
- Primary-side energy loop: the flyback's leakage spike adds above V_bat + V_store/n; sim 36-44 V against Q1's 60 V (DOC P10). Real loop inductance (10 mm of trace) adds more: leave the scope for stage 2.
- Heat: P = I²R for sense and jumper parts (DOC P14: 2 mΩ at 207 A for ~50 µs is ~0.6 mJ); for the dump see §2.
- Temperature: electrolytic and polymer caps lose capacity at −40 °C; the collar's cold ESR matters for the charger rail.

## 10. A short template for adding a row
| Item | Fill in |
|---|---|
| Quantity and symbol | e.g. `E_store_max` |
| Equation | e.g. ½ C_max V_cut_max² |
| Inputs with tag and source | C 15 µF +10 % (INF); V 344.5 V (§3, DOC P12) |
| Result with units | 0.979 J |
| Rating or limit it is compared to | 1 J (DOC #113) |
| Margin | 2 % (thin: see "owner accepted 1.07 J" in E3) |
| Who settles it if open | owner / bench / scope |

## 11. Verification log (2026-12-10, fresh pass)
| Item | Result | Source |
|---|---|---|
| E3 1.81 J | = 18.48 µF × 442² / 2; 1.61 J at 15 µF + 10 % | recomputed here |
| IPC-2221 external uncoated spacing, 151-300 V and 301-500 V | 1.25 mm and 2.5 mm: correct | ProtoExpress copy of Table 1 |
| IEC 60335-2-76 limits (5 J per impulse in the 500 Ω part, ≤ 1 Hz, ≤ 10 ms) | correct for the 1997 + A1:1999 text, clause 5.101; the 2018 edition was not readable (preview only; it says EU allows energy-limited energisers only) | iTeh sample of the 1997 amendment |
| BT151 ITSM, I²t, IL, IH, IGT, dI/dt | corrected above (20 ms, 72 A²s, 40 / 30 / 15 mA, 50 A/µs) | WAYON BT151 datasheet via TME |
| Copper area of 0.1 mm wire | π × 0.05² = 0.0079 mm²; 3,200 turns = 25 mm²: correct | arithmetic |
| Still RECALLED (not checked) | FR-4 CTI group IIIa; IPC-2152 rise tables; nanocrystalline ~1.2 T; film-cap C range accuracy; MLCC DC-bias fractions | |
