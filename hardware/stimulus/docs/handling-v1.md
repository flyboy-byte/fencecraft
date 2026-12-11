# How to handle the v1 pulse board (one page, ships with the board)

v1 is board B (`board/stimulus_b.kicad_pcb`), the collar-size board, 68 × 60 mm. Same circuit and store as rev A, so
this is `../archive/rev-a/handling-a.md` (round 1 review, 2026-12-09) with v1's terminals. **Labels:** J2's pin names, J3's 1+ / 2- and
the BLEED note are printed on the **back** (the top is full there); P1, P2, S2, E2 and DANGER 345 V are on the top.
Bench-test it first (multimeter and the ESP32 sketch), then the collar (owner, 2026-12-10). Not for animals until the
bring-up passes.

1. **Charged means about 312 V on 15 µF (0.73 J).** When ARM stops, the dump empties the store in about a second. If
   the dump has failed, the dividers bleed it in a few minutes. Never assume it is empty: measure it.
2. **Measure:** VCAP on J2 pin 5 (0-3.3 V). Store volts ≈ 134 × the pin voltage (312 V reads 2.33 V). Under 0.22 V at
   the pin (30 V on the store) counts as discharged.
3. **Discharge on purpose:** stop ARM and wait 2 s (the dump). Then measure (step 2). If it is still above 0.22 V, the
   dump has failed: with the battery off, clip one end of a 10 kΩ, 5 W (or bigger) **wirewound** or pulse-rated resistor (a 345 V start is 12 W for the first instant and about 0.9 J in all; a plain 5 W thick-film part is not rated for that) to **J2 pin 2 (GND)** first, then
   touch the other end to **P1** (BLEED note on the back) with an insulated clip or probe, for 2 s (τ = 0.15 s), and measure again. Never short the store with a screwdriver: the film caps and D4
   take that current.
4. **Coat or stay low:** some HV gaps inside parts are under 2.5 mm (Q4 0.5 mm, T1 1.2 mm; their makers rate them).
   On the bare board keep the store at 150 V or less (the sketch stops at VCAP 1.05 V, 140 V nominal) until the HV side is conformal-coated: the
   bring-up plan's stage 1 does exactly that. Full voltage bare, in dry air, is the owner's call, made knowingly.
5. **Power-up order:** first meter the battery lead itself (DC volts, red probe on the plug contact that will meet J3 "1+": +3.0 to +4.2 V; a minus reading means the lead is wired the other way, so don't plug it in: nothing on v1 survives a reversed cell, PM-5). Then battery on J3 (1+ / 2-, printed on the back by the pins) with ARM low. Check VBAT, and VCAP at 0. Connect the load before the first ARM
   (a resistor, never an open lead). Then ARM, watch VCAP rise, FIRE, check VCAP falls.
6. **Loads:** pulse-rated resistors only, 500 Ω / 50 Ω / 3.2 kΩ, rated for several kV on the secondary side (a string
   of rated parts is better than one). Keep T2's secondary lead short, off the board, away from J1/J2 and the scope
   ground. Never leave the secondary open while armed: it reaches 21-24 kV and will arc.
7. **Scope:** a proper high-voltage probe on the secondary; scope ground on board GND only, never clipped to the
   secondary's low end through the shunt.
8. **Swapping the switch or diode:** v1 has no swap pads (J4/J5 were dropped; D4 is fitted). Trying another SCR or
   freewheel diode means desoldering Q8 or D4 on a discharged board (step 3); rev A's wire-in method does not apply.
9. **Hot part or a smell:** ARM off, wait, measure VCAP, then touch.
