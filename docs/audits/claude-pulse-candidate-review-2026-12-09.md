# Independent electrical review: pulse module A (relayed by the owner, 2026-12-08)

Reviewer: a separate Claude session (dated its review 2026-12-09), relayed by the owner. Its numbers are hand
arithmetic (INF; it could not run ngspice), core window areas from memory. Findings are proposals; what the
implementing agent did with each is at the end. Review text as received follows.

---

Reviewer: Claude (independent of the implementing agent), 2026-12-09. Review only: nothing here authorises fabrication or animal use.
Basis: CANDIDATE.md, options/A-transformer.md, gen/gen_sch.py (netlist), sim/xfmr_sat.py, sim/output_stage.py. Could not re-run the ngspice sims, so every number below is hand arithmetic, tagged INF. Core window areas and AL values are from memory of maker tables and must be confirmed.

## Verdict
1. A is a defensible provisional candidate, but "no blocking electrical problem" is wrong. The 1:40 / N·Ae 100 transformer does not fit a catalog core the way the spec says, and its leakage, insulation and size are coupled, so the build spec's targets are mutually inconsistent.
2. Fallback D is the right hedge. More simulation has hit diminishing returns; the next useful object is a wound transformer on a bench.
3. The second reviewer (ChatGPT) is right on 7 of 10 points, partly right on 2, overstates 1 (the OV/TVS "single fault").
4. The BT151D is the weakest link after the transformer; "26 A/µs = 52 % of rating" depends on a leakage the real transformer will not have.
5. Shortest path: wind one transformer, fire a 16.8 µF store through it into resistors with a sacrificial SCR, breadboard grade. No PCB first.

## Q1 A over D, F, Marx
Yes, provisionally. Reason 1 (no sustained DC on a shorted switch) is the strongest and physically sound. Reason 2 (reach through hair) is unproven; don't let it carry the decision. Reason 3 (part count) excludes the transformer, the dominant cost and risk. Reason 4 (saturation caps energy): drop as a safety argument. Keep D as the live fallback; don't advance F or the Marx.

## Q2 Single faults at 16.8 µF
No single fault found fires the pulse uncommanded or holds charge indefinitely, but (a) the 1 J stored cap is exceeded by tolerances alone, (b) an OV-cut failure leaves the store held by the TVS at 1.2-1.6 J (needs ARM to keep running too), (c) the real single-fault hole is the transformer's own insulation.

## Q3 Transformer build spec: not realistic for ETD39
| Core | Turns pri/sec | Copper footprint incl. enamel | Window (to confirm) |
|---|---|---|---|
| ETD39 | 80 / 3,200 | ~400 mm² | ~180 mm² |
| ETD44 | 58 / 2,300 | ~265 mm² | ~215 mm² |
| ETD49 | 47 / 1,900 | ~210 mm² | ~270 mm² |
Realistic fill with 25 kV insulation is 40-50 %: ETD49-class or larger (core ~100+ g, finished part probably 250 g+), unless ratio, flux swing or energy change.
- Usable ΔB in ungapped ferrite is ~0.15-0.2 T (remanence), not 0.3 T: N·Ae rises ~50 %. A small gap fixes remanence at a cost in magnetising inductance.
- Leakage with ~2-2.5 mm insulation for 25 kV and a multilayer secondary: ~50-90 µH primary-referred, not 12 µH. Lowers di/dt (good), lengthens the pulse to ~100 µs, raises volt-seconds, changes the load match. Secondary capacitance 40-100 pF, not 15 pF.
- ~35 secondary layers, ~700 V per layer: fine with film layers, worsens the window problem.
Changes: volt-second budget per load instead of one N·Ae number; ratio 1:25-1:30 (2-6 kV at 400-3,200 Ω); ETD49/E55 or two smaller cores; leakage as a range 30-100 µH; small gap; sectioned bobbin; a fence-energiser spare as the first physical sample.

## Q4 BT151D
Adequate as a bench starting point, not as design margin: 280 A for ~20 µs is ~3× the 10 ms ITSM; no repetitive 20 µs rating. I²t not the issue. Concerns: turn-on crowding, DPAK bond wires, cumulative degradation. D4 (US1M, 30 A surge) carries the leakage freewheel current, at 100-200 A far outside its datasheet. Alternatives: a pulse-rated SCR in a bigger package (strobe/CD-ignition types), two SCRs with ballast, or a flash-type pulse IGBT. Fire ten of whichever to failure before choosing.

## The second reviewer's ten findings
1. Tolerances not in the energy ceiling: agree. 0.5 × 18.5 µF × 340² = 1.07 J with no fault. Either cut at ~315 V / target ~295 V, or restate the cap as nominal; reviewer's view: restate it (1 J is a proxy; IEC limit 5 J).
2. OV failure + TVS as single fault: partly agree. Holding over 1 J also needs ARM to keep toggling (firmware/MCU fault): two faults. TVS dissipation at charger power means it fails, probably short: safe, ends the unit.
3. Shorted-switch result is not comprehensive single-fault safety: agree (fault table below).
4. Hand-wound is still custom magnetics: agree. Acceptable for a prototype, not as a product-readiness claim.
5. Don't credit saturation as protection: agree strongly (exponent-8 behavioural core, assumed 0.3 T; real saturation raises SCR current).
6. SCR suitability not established: agree.
7. Eight passing sims are not fault coverage: agree; write an FMEA table once, no simulation needed.
8. 3-pulse sim vs 2-pulse limit: agree, low severity; with a 5 s minimum interval a faster train tests nothing the firmware allows.
9. Competitor energy figures are assumptions: agree; treat 0.45 J as an upper bound. A raises energy on dry skin (~27× wet to dry): a welfare-relevant property of the topology.
10. Cost excludes the transformer: agree; don't compare cost until a transformer quote or build time exists. D's advantage is probably larger.

## Fault table (reviewer's reading of the netlist, not simulated)
| Fault | Result | Covered by sim? |
|---|---|---|
| SCR shorted | One pulse, then transformer blocks DC; NO_RISE trips at 300 ms | yes (T8), unit tests |
| SCR open | No delivery; dump bleeds on ARM stop | partly |
| FIRE stuck high | One pulse | yes |
| OV comparator/reference fails | Firmware target holds; TVS third layer | not as a fault |
| ARM stuck toggling (MCU hang) | OV cut holds 330-340 V; 0.9-1.07 J | partly |
| Dump FET fails off | 37 s passive bleed | stated |
| Film cap shorts | Charger into short; NO_RISE trips | T8 analogue |
| Film cap opens (one of two) | Store halves; no safety issue | no |
| D4 fails open | Ring-back has nowhere to go; possible SCR/primary overvoltage | no |
| D4 fails short | Store shorted; charger fault trips | no |
| Transformer interwinding breakdown | Store (312 V, up to 0.9 J, charger behind it) reaches the animal through winding R: the one fault the transformer does not isolate | no, not simulable |
| Secondary lead tracking in wet | Same class, partial | no |

## Blockers
1. The transformer cannot be built within size, mass, R, leakage and insulation together (resolved only by winding one). If > 250 g, > 70 mm, leakage > 100 µH: D or F wins.
2. The SCR cannot survive the real pulse repeatedly (10-part bench test).
3. The insulation system fails hipot or ageing at 25 kV potted and cycled.
Ordinary open questions: tolerance-restated cap, FMEA, D4 sizing, TVS dissipation, XR6014D Isat, film pulse rating, shunt ranges, 2-vs-3 pulse sim.
Cannot be settled by simulation: hair/skin on cattle, real transformer parasitics, SCR life, insulation, thermal.

## Not accepted without measurement
Every transformer-dependent number (delivered J, 12 µH, 0.1 Ω, 150 Ω, 15 pF, Lm 2 mH, 0.3 T, saturation clipping, 21-24 kV open air); 26 A/µs; 0.24 mA on a shorted SCR; hair breakdown and "D/E may not break through a coat"; charge time and charger Isat at -40 °C; film pulse ratings and KNSCHA size; dump at -40 °C; the 1 J cap as met; stock numbers as a plan.

## What would change the preference
A wound sample > 250 g or leakage/R off 2×: D. A fence-energiser spare that is close: A on a bought part (removes the custom-magnetics objection). SCRs failing < 1,000 shots: rethink the switch. Field evidence that low-kV direct works on coated cattle: D.

## Shortest path
1. Desk: FMEA into CANDIDATE.md; restate the cap with tolerances; fix the 3-vs-2 line; list the three blockers in PLAN. At most one more sim (xfmr_sat with leakage 50-100 µH, C_sec 50-100 pF, ΔB 0.2 T).
2. Measure a commercial fence-energiser output transformer (~$29).
3. Wind one ETD49-class sample (1:25-1:30, gapped).
4. Breadboard: store from a bench supply to 312 V, several SCR types, 500/50/3,200 Ω resistors, HV probe; 1,000 shots, then cold.
5. Then decide A or D, then a PCB.

---

## What the implementing agent did (2026-12-08)
Checked against the repo: D4 is a US1M reverse clamp (`gen_sch.py:136`), 30 A surge (DOC listing): finding stands.
1.07 J arithmetic: correct. T6 fires 3 pulses (`sim/system.py` T6) vs PULSE_MAX_PER_EVENT 2: correct. Finding 4: the
implementing agent's "catalog core, so not custom" framing was weak; withdrawn. Applied to `hardware/stimulus/CANDIDATE.md`:
the three blockers, the fault table, reason 4 dropped, reason 1 qualified by insulation, transformer spec as ranges,
cost caveat, 3-vs-2 note. The extra sim was not run (owner stopped it). Purchases (steps 2-4) are the owner's call.
The energy-cap restatement is the owner's rule (#113): asked, not changed.
