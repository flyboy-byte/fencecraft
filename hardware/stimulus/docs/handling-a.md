# How to handle the rev A pulse board (one page, ships with the board)

Adapted from the round 1 review (2026-12-09). Bench board only, not for animals.

1. **Charged means about 312 V on 16.8 µF (0.8 J).** When ARM stops, the dump empties the store in about a second. If
   the dump has failed, the dividers bleed it in a few minutes. Never assume it is empty: measure it.
2. **Measure:** VCAP on J2 pin 5 (0-3.3 V). Store volts ≈ 111 × the pin voltage (312 V reads 2.81 V). Under 0.25 V at
   the pin (about 30 V on the store) counts as discharged.
3. **Discharge on purpose:** stop ARM and wait 2 s. Then put a 10 kΩ, 5 W (or bigger) resistor between the **J4 (GND)**
   and **P1** pads, marked BLEED on the board, for 2 s. Never short the store with a screwdriver: the film caps and D4
   take that current.
4. **Coat or stay low:** some HV gaps inside parts are under 2.5 mm (Q4 0.5 mm, T1 1.2 mm; their makers rate them).
   On the bare board keep the store under 150 V until the HV side is conformal-coated, or work in dry air.
5. **Power-up order:** battery on J3 with ARM low. Check VBAT, and VCAP at 0. Connect the load before the first ARM
   (a resistor, never an open lead). Then ARM, watch VCAP rise, FIRE, check VCAP falls.
6. **Loads:** pulse-rated resistors only, 500 Ω / 50 Ω / 3.2 kΩ, rated for several kV on the secondary side (a string
   of rated parts is better than one). Keep T2's secondary lead short, off the board, away from J1/J2 and the scope
   ground. Never leave the secondary open while armed: it reaches 21-24 kV and will arc.
7. **Scope:** a proper high-voltage probe on the secondary; scope ground on board GND only, never clipped to the
   secondary's low end through the shunt.
8. **Swapping the switch or diode (bench tests of blocker 2):** to try another SCR, lift R35 (Q8's cathode then floats),
   wire the new part A to P2, K to J4, G to J5. To try another freewheel diode, lift D4 and wire the new one cathode to
   P1, anode to J4. Discharge first (step 3).
9. **Hot part or a smell:** ARM off, wait, measure VCAP, then touch.
