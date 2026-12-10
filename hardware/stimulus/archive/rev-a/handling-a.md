# How to handle the rev A pulse board (one page, ships with the board)

Adapted from the round 1 review (2026-12-09). Bench board only, not for animals.

1. **Charged means about 312 V on 15 µF (0.73 J).** When ARM stops, the dump empties the store in about a second. If
   the dump has failed, the dividers bleed it in a few minutes. Never assume it is empty: measure it.
2. **Measure:** VCAP on J2 pin 5 (0-3.3 V). Store volts ≈ 134 × the pin voltage (312 V reads 2.33 V). Under 0.22 V at
   the pin (30 V on the store) counts as discharged.
3. **Discharge on purpose:** stop ARM and wait 2 s (the dump). Then measure (step 2). If it is still above 0.22 V, the
   dump has failed: with the battery off, clip one end of a 10 kΩ, 5 W (or bigger) **wirewound** or pulse-rated resistor (a 345 V start is 12 W for the first instant and about 0.9 J in all; a plain 5 W thick-film part is not rated for that) to **J4 (GND)** first, then
   touch the other end to **P1** (both marked BLEED) with an insulated clip or probe, for 2 s (τ = 0.15 s), and measure again. Never short the store with a screwdriver: the film caps and D4
   take that current.
4. **Coat or stay low:** some HV gaps inside parts are under 2.5 mm (Q4 0.5 mm, T1 1.2 mm; their makers rate them).
   On the bare board keep the store at 150 V or less (VCAP 1.12 V) until the HV side is conformal-coated: the
   bring-up plan's stage 1 does exactly that. Full voltage bare, in dry air, is the owner's call, made knowingly.
5. **Power-up order:** battery on J3 with ARM low. Check VBAT, and VCAP at 0. Connect the load before the first ARM
   (a resistor, never an open lead). Then ARM, watch VCAP rise, FIRE, check VCAP falls.
6. **Loads:** pulse-rated resistors only, 500 Ω / 50 Ω / 3.2 kΩ, rated for several kV on the secondary side (a string
   of rated parts is better than one). Keep T2's secondary lead short, off the board, away from J1/J2 and the scope
   ground. Never leave the secondary open while armed: it reaches 21-24 kV and will arc.
7. **Scope:** a proper high-voltage probe on the secondary; scope ground on board GND only, never clipped to the
   secondary's low end through the shunt.
8. **Swapping the switch or diode (bench tests of blocker 2):** to try another SCR, lift R35 (Q8's cathode then floats),
   wire the new part A to P2, K to J4, G to J5, and fit its own gate network at the part: 1 kΩ and 10 nF from G to K
   (R33 and C13 stay on Q8's floating cathode, so the new part gets neither). SCRs only: the FIRE drive is a ~120 µs
   pulse, so an IGBT would turn off mid-pulse and hard-switch the primary current; it is not covered. The wire leads add
   loop inductance, so expect slower edges than a part on the board. To try another freewheel diode, lift D4 and wire
   the new one cathode to P1, anode to J4. Discharge first (step 3).
9. **Hot part or a smell:** ARM off, wait, measure VCAP, then touch.
