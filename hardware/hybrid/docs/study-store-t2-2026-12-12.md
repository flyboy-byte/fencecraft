# Shrinking the pulse stage at 1 J: the store and T2 (2026-12-12)

> Moved here from `hardware/stimulus/docs/` the same day, when the owner made the hybrid its own research project (#143).
> The design that followed is in `../README.md` and `design.md`; the scratch numbers below are superseded by `../sim/hybrid.py`.

> **RESEARCH, PROPOSED (Claude).** Nothing decided or ordered; v1 stays as released. The owner asked for the store + T2
> study (question tool, 2026-12-12): keep 1 J capability, run it at a half or a third, make the circuit smaller, no
> spend. Numbers are datasheet (DOC), simulated (SIM, ngspice in this repo) or inferred (INF).

## The short answer
**The transformer is what makes the stage big, and it is also what wastes the energy.** Most of the volume is T2
(~91 cm³, INF) and the tall film store that T2 forces (18 cm³, 24.5 mm high). The transformer needs film because a
store's internal resistance (ESR) cuts its output 58-90 % (`BLOCKS.md` B9, part stress). An output stage that
delivers the store's energy at 312 V, with only a small kV coil to break through the hair, needs neither. That is
option **E, hybrid**, already designed and simulated on 2026-12-08 (`BLOCKS.md` B9, stint 2). This study sizes it at
the 1 J class.

| Pulse stage (bounding boxes, INF) | Store | Into 400 Ω | Output part | Volume |
|---|---|---|---|---|
| **A, v1 today:** 15 µF film, 1:40 T2 | 18.4 cm³, 24.5 mm tall | ~0.30-0.35 J (41-48 % of 0.73 J, SIM, guessed T2) | T2 ~45 mm cube, ~91 cm³ | board 68 × 60 × 37 = 151 + T2 91 ≈ **240 cm³** |
| **A, flat films:** 3 × 5 µF 600 V (C55250715, 32 × 20 × 11 mm) | 21 cm³, 11 mm tall | same | same T2 | 68 × 60 × 22 ≈ 90 + 91 ≈ **180 cm³** |
| **E, hybrid, 1 J class:** 12 µF 500 V electrolytic (Ymin VKML1702H120MV, C487597, D12.5 × 17 mm, -40..105 °C) | **2.1 cm³** | **0.55-0.58 J** (SIM, below) | 47 nF + a 1:20 trigger coil, ~2 cm³ (INF) | 62 × 76 × ~19 ≈ **90 cm³** |

So E is about **2.6 × smaller than v1 and delivers about 1.7 × the energy into a cow** from a smaller stored figure.
At a half or a third of full charge it is gentler than v1 at full.

## The 1 J-class hybrid, simulated
`sim/output_compare.py`'s HYBRID model with the store raised to 12 µF and a series ESR added (scratch run, 2026-12-12;
trigger coil, diodes and wiring as the 2026-12-08 stint, all guessed). 12 µF at 312 V stores 0.584 J.

| ESR (guess) | 400 Ω | 50 Ω (wet) | 2 kΩ (dry) | through a 4 kV hair gap |
|---|---|---|---|---|
| 0 Ω | 0.582 J | 0.581 J | 0.473 J* | 0.578 J, 4.15 kV peak |
| 5 Ω | 0.575 J | 0.528 J | 0.472 J* | 0.571 J |
| 20 Ω | 0.554 J | 0.415 J | 0.467 J* | 0.551 J |
\* the 20 ms window ends before a 2 kΩ discharge finishes (τ = 24 ms; 137 V left). Re-run longer before quoting it.

Reading: ESR only matters into a wet, low-resistance animal; even at 20 Ω the hybrid delivers more into 50 Ω than v1
does into 400 Ω. The electrolytic's real ESR at ~30 Hz is not on its datasheet (INF: ohms to tens of ohms, rising
several-fold at -40 °C): **measure one with the Fluke-only method** before trusting the 50 Ω column.

**The 1 J ceiling (#113) stays a stored-energy limit and still holds:** 12 µF +20 % tolerance at the 345 V worst OV
cut = 0.86 J stored. Because E delivers ~99 % of what it stores and A ~41 %, the same stored figure means a hotter
collar on E. #113 should then also be written as delivered energy (`options/energy-decision.md` says the same). **Owner's
call**, not done here.

## What E costs (all already found on 2026-12-08, `BLOCKS.md` B9)
1. **Hair breakdown is unmeasured.** E relies on a 4-5 kV starter breaking the hair and the arc holding at 312 V
   (INF, the model assumes it). Only a hide, or a bench gap with hair on it, settles it. Cheapest physical test in
   the whole project: a trigger coil, a cap, a 9 V battery charger and a piece of cowhide.
2. **Single-fault DC.** With the main SCR shorted, ~21.5 mA DC flows through the animal until firmware stops ARM
   (~0.3 s, SIM `system.py` T8). The transformer blocks DC by nature. A series film cap in the output (DC block) or a
   second switch fixes it in hardware; not designed. **A safety point for the owner.**
3. **The trigger coil is not sourced.** No catalog 1:20 coil was found on 2026-12-08. Camera-flash trigger coils do
   the same job (a few tens of nF at ~300 V into a 4-6 kV coil, INF from xenon flash circuits); none checked at JLC
   or DigiKey this session.
4. **The pulse is ms, not µs.** τ = RC ≈ 5 ms into 400 Ω. IEC 60335-2-76 allows up to 10 ms per impulse (INF, from
   memory of the standard, check). A different stimulus from the transformer's µs pulse: how a cow feels it is
   unknown either way.
5. **Electrolytics age.** 10,000 h at 105 °C on the chosen part (DOC); at collar temperatures that is decades (INF,
   ×2 per 10 °C), but capacitance falls with age, which lowers the dose and never raises it.
6. **Reopens #116.** The owner carried A and the Marx to the schematic (#116 i). E was simulated but not chosen.

## T2, if the transformer stays
- **Its core is set by energy and series inductance, not by voltage.** The flux swing is V₀√(LC) = √(2·E·L) (INF,
  from E = ½CV²). At 0.98 J worst case and 7 µH: 3.7 mV·s. A lower L shrinks it, but the SCR's di/dt rating sets
  L ≥ 345 V / 50 A/µs = 6.9 µH (`t2-core-2026-12-10.md`). So the core can't shrink at 1 J without a faster switch, and
  a faster switch means ~900 A peaks at 2 µH (INF). No easy win there.
- **Saturating operation already shrinks it.** `sim/xfmr_sat.py`: N·Ae 40-60 turn·cm² delivers most of the pulse,
  against 190 for a core that never saturates (`t2-core-2026-12-10.md`). On nanocrystalline or EI steel that is ~25
  primary turns on 1.5-2 cm²: the core fits a ~30 mm cube (INF). **The rest of the ~45 mm guess is kV insulation and
  potting**, which nothing in a sim answers; a wound sample does.
- **Flat films are the one shrink that needs no new decision:** three 5 µF / 600 V films (the C6B part, 11 mm tall,
  1,512 in stock on 2026-12-10) instead of 10 + 5 µF take the stack from ~37 to ~22 mm. Same 15 µF, same 1 J ceiling.
  A v2 layout item.

## Ranked
1. **E, hybrid at 1 J class:** ~90 cm³ for the whole pulse stage, ~0.58 J into a cow, no custom magnetics beyond a
   small trigger coil. Blocked by hair breakdown (physical), the DC fault (design), the coil (sourcing), #116 (owner).
2. **A with flat films and a saturating core:** ~150-180 cm³, keeps every v1 decision, still waits on T2's real winding.
3. **D, direct (no kV at all):** smallest (62 × 41 mm board, no output parts), but 312 V likely can't cross hair (SIM
   gap model; unmeasured). Only if the hair test shows breakdown under ~300 V.

## Next, no spend
1. Model E's DC fault fix (a series DC-block film or a second switch) in `sim/system.py --variant HYBRID` and see
   what it costs in volume and delivered energy.
2. Search for a stocked photoflash trigger coil (JLC, DigiKey, Mouser) and put its real ratio and inductance into the
   HYBRID model.
3. Re-run the 2 kΩ column with a longer window, and the whole table at 0.98 J (worst-case store) for stress numbers.
4. Then one picture: E's board packed by `gen/gen_pcb.py` at the 12 µF store, to replace the boxes above with a layout.
