> **Archived 2026-12-11** (owner: cut the PROPOSED process layer). Never adopted. Kept whole as written; links inside are as they were.

# Parts selection, checking, second-sourcing and ordering

**PROPOSED (Claude, 2026-12-10).** The method behind audit stages A3 and A5 of the
[engineering review framework](engineering-review-framework.md), built from what went wrong on rev A (LESSONS.md and
STATE.md P1-P17). Arithmetic is in the [workbook](electrical-math-workbook.md). Tags: **DOC / sim / phys / INF / RECALLED**
as in the framework. Numbers named as examples are from this board's own files.

## 1. The rule underneath: the datasheet beats the listing
A shop page is a summary somebody typed. Every item below was found by reading the PDF, not the listing:

| Listing said | Datasheet said | Part (STATE.md) |
|---|---|---|
| 0 Ω jumper | 10 A maximum; pulse is 207 A | R35 (P14) |
| 2512 resistor | 200 V working: 85 % at the 340 V half-voltage | R16/R17 (P5) |
| 500 VDC film cap | no dv/dt or peak-current rating anywhere | C6B (P6) |
| 6.8 µF "in stock" | not rated anywhere in stock; the replacement had a 325 A rating | C6B → 5 µF (#121) |
| Cap in the BOM | listed obsolete | C1/C2 (P9) |
| Datasheet exists | image-only PDF; nothing to check | U1/U5 clone (P9) |
| Comparator "for 1.8-5.5 V" | needed more supply than the pump gives | U2 (P2) |
| In stock when picked | 3 in stock 12 days later | LT3750 (LESSONS 2026-12-08) |
| Connector, LED | rated above −40 °C on a −40 °C product | J1, J3, D20 (P8) |

## 2. Stages for one part
1. **Function and stress budget first, part second.** Write what the part must do and what the worst credible case puts on
   it: voltage (working, pulse, fault), current (RMS, peak, duration), power and energy (continuous and per pulse), dv/dt,
   di/dt, temperature (cold too), mechanical (height, user-handled, vibration), lifetime. Pull each number from the
   circuit review (A2) tables, not from a feeling. Rows in `checks/stress.py`.
2. **Find 3-5 candidates** by parametric search (the distributor's filters; JLC/LCSC for this project because the board
   is assembled there) and by *who makes it* (a real maker with a text datasheet beats a no-name listing).
3. **Read the datasheet for the stresses that matter.** For each stress: the rating table and its test conditions, the
   curve at the actual pulse length or temperature, the footnotes. Record page numbers. Mark **no rating given** as a
   finding (C6B), not as a pass.
4. **Mechanical truth:** pinout, land pattern, height and keep-outs from the maker's drawing; if the library footprint
   disagrees, the maker wins (parts_research.md rule). Pin 1 and polarity marks checked pad by pad in the assembly
   preview; rotations checked by script (`checks/jlc_rotation.py`) *and* by eye in JLC's preview.
5. **Availability now:** stock count, MOQ, lifecycle (NRND, obsolete, last-time-buy), basic/preferred/extended class and
   its fee, price breaks. Record the date; stock is a snapshot. Re-check at A5 and at every reorder.
6. **Hazard and handling:** user-handled or tall parts need an access check; HV parts need their own working and surge
   rating, not the next-size-down part's.
7. **Decision row:** chosen part, why this one, the stress margin, the alternate or the reason for none, who chose
   (owner/Claude). Provenance as in AGENTS.md.

## 3. Choosing by risk, not by line
Not every line is equal. Spend reading time where a wrong part is expensive:

| Class | Examples here | Depth |
|---|---|---|
| **Energy path and safety** | store caps, SCR, D4, dump resistors, OV-cut reference, TVS, shunt, F1, T2 | Full read, stress row, surge/pulse curve, fault table entry, second source with its own check |
| **Switching** | Q1, T1, D-clamp, charger passives | Read the stress that sees the spike (Vds with leakage, dI/dt, reverse recovery) and the sim |
| **Control/sense** | comparators, logic gates, dividers, ADC pins | Supply range at the real rail, thresholds at temperature, input absolute max under fault |
| **Housekeeping** | decoupling, LED, test points | Quick read: voltage, temperature, footprint; fine to take the basic part |

## 4. Second sources
A second source is real only if all four hold. Record each as yes/no/not checked:
1. **Electrically at least as good** against the same stress budget (not "similar"): the replacement gets its own stress row.
2. **Footprint-compatible** or has its own footprint, pad map and CPL rotation checked (the schematic once listed second
   sources with no footprints, which is not a second source).
3. **Functionally compatible**: same pinout or a stated mapping; the behaviours the circuit depends on (thresholds,
   timing, polarity, latching current) are equal or better. For firmware-visible parts, the driver does not change.
4. **Obtainable**: a different maker, or at least a different stock line, with its own live stock; "same part, other
   shop" is a distributor second source, not a maker second source.

Where none exists, write the plan: a last-time buy quantity, a redesign trigger, or accepted risk with the owner's yes.
Examples from here: C1/C2 successor CL21A226MAYNNNE (C602037); C6B swap candidate KNSCHA 5 µF 600 V (C55250715) now fitted.
Keep alternates in one table next to the BOM, not in comments in the generator.

## 5. Order check (A5)
**Before paying:**
- [ ] Release script has produced `fab/<rev>/`, hash recorded; commit is the one reviewed.
- [ ] BOM re-checked against live stock *today*; any line that dropped is replaced through the §4 test, not at the checkout.
- [ ] CPL vs board script and the shop's preview agree for every polarised or oriented part; owner has looked at the preview.
- [ ] "No substitutions" is on the order, and the shop's engineers' questions (they ask about unusual parts) are answered with the stress facts.
- [ ] Hand-soldered parts (large film caps, connectors, T2) are in a separate list with their quantities and who solders them.
- [ ] **Quantity:** spares for the parts you may destroy in bring-up: SCR, flyback FET, TVS, diode D4, the dump resistors, F1, plus cap spares if the plan calls for ~1000 pulses on them (INF: +2 each for semis and fuses; +20 % passives; more if single-sourced or stock < 10× the order).
- [ ] **Money:** boards + assembly setup + extended-part fees + parts + shipping + customs (ORDERS.md columns); total inside the owner's number, and the cost of a wrong order stated.
- [ ] **Lead times:** the order that is on the critical path (T2, the owner-soldered caps) placed first, even if the board is not ready.
- [ ] Counterfeit/old-stock risk for single-sourced semiconductors: buy from the maker's authorised channel or the shop's own stocked line; record lot/date codes on arrival (INF).

**On arrival:** inspect for the right part (marking, polarity, size), photograph, measure what a multimeter can (C of each film cap, resistance of dump and shunt, continuity of rails to ground, diode drop of each junction) *before* powering, and write the row in ORDERS.md, with what was wrong.

## 6. Parts-stage review (what the fresh reviewer gets)
A pack with the stress table, the datasheet PDFs (the reviewer opens them; round-1 reviewers had none), the BOM with LCSC
numbers and live-stock dates, the footprint check log and the second-source table. Their questions:
1. Pick five energy-path rows at random and recompute the stress from the datasheet; do the numbers match?
2. Is any "no rating given" resolved by assertion rather than by reading a curve or measuring?
3. Does any part rely on a rating given at conditions different from ours (temperature, pulse length, mounting)?
4. Does any listed alternate fail §4?

## 7. After bring-up
Parts that were ever "RISK, accepted" in STATE.md carry a measurement step in the bring-up plan with a derived pass limit
(C6B before/after is the model). A part whose measurement fails goes through §2 again; the swap candidate was named in advance.
