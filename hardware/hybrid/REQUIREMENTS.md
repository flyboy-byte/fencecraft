# Requirements: hybrid pulse board (research)

Owner's words 2026-12-12 (chat), the rest PROPOSED (Claude) from v1's answers (`../stimulus/REQUIREMENTS.md`). A row
marked PROPOSED becomes an answer only when the owner gives one.

| Requirement | Answer | Source |
| --- | --- | --- |
| What the board does | A pulse stage with 1 J capability, run at a half or a third; as small as the circuit allows. A research and development idea, scoped completely, maybe built | owner: "if I'm actually going to target one joule … if I run it at half or a third then it's fine"; "maybe build a board for it" |
| Separate from v1 | Its own project; nothing carries into v1 | owner: "Make sure it doesn't carry into the existing board" (#143) |
| Is a breakout board or perfboard enough? | No for the 312 V / kV parts (spacing, potting); a bench board is the build | PROPOSED |
| Size target | Smaller than v1's pulse stage (~240 cm³ with T2); main board 70 × 74 mm (2.8 × 2.9 in), 13.5 mm tall; head 42 × 52 mm (1.7 × 2.0 in), potted | PROPOSED, `gen/pack.py` |
| Interface | v1's J1 GH 6-pin (VBAT, GND, ARM, FIRE, VCAP, HIT) only; bench by a GH pigtail; same firmware console | PROPOSED, `pinmap.csv` |
| Stored-energy ceiling | 1 J stored, OV cut working, worst threshold and tolerance (#113): 0.871 J here | #113 |
| Temperature | -40 °C on every part (outdoor rule) | AGENTS / v1 |
| Power | one Li-ion cell, 3.0-4.2 V | v1 |
| Assembly | main board all SMD by JLC; the head's two diodes and the wires by hand | PROPOSED |
| Quantity, first batch | none planned; JLC's minimum (5) if the owner orders | PROPOSED |
| Ships to others? | No (research) | |

## What working means (bench tests, decided before layout; `docs/design.md` §Tests)
| # | Do | Measure / observe | Pass |
| --- | --- | --- | --- |
| T1 | Unpowered, meter VBAT, HV and TP to GND | resistance | > 1 kΩ, HV ≈ the dividers (~5 MΩ) |
| T2 | Charge with ARM, no FIRE | VCAP on the Fluke | 312 V ± 5 %, holds under 333 V (OV cut) |
| T3 | FIRE into air across a 2 mm gap | spark | jumps |
| T4 | FIRE into 400 Ω, 10 W | store voltage before and after | falls to < 30 V (≥ 0.55 J delivered) |
| T5 | FIRE into 400 Ω through hide with hair | store voltage after | falls to < 30 V (the hair broke and held) |
| T6 | Q8B shorted with a wire, ARM on 2 s | volts across 400 Ω | < 1 V |
