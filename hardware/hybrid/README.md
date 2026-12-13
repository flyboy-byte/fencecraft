# Hybrid pulse board (research project)

> **Research and development idea, not the product path.** The owner made this its own project on 2026-12-12 (#143):
> "Make sure it doesn't carry into the existing board." v1 (`../stimulus/`) is unchanged and stays the go/no-go board
> (#50, #117). Nothing here is ordered. Ordering a hybrid board is the owner's word only.

**What it is:** a pulse stage with no output transformer. A small trigger coil fires a few kV to break through the hair,
and the 312 V store then delivers its energy straight through that spark. The store can be a small electrolytic
(the transformer needed bulky film), and almost all of the stored energy reaches the animal.

| | v1 (transformer, `../stimulus/`) | Hybrid, this project |
|---|---|---|
| Store | 15 µF film, 18 cm³, 24.5 mm tall | 12.2 µF SMD electrolytics, ~3 cm³, 12.5 mm tall |
| Stored at 312 V / worst ceiling | 0.73 J / 0.98 J | 0.594 J / 0.871 J (under #113's 1 J) |
| Into a 400 Ω cow load | ~0.30-0.35 J (41-48 %, sim, guessed T2) | **0.546 J (92 %)** (sim) |
| Into 50 Ω (wet) / 2 kΩ (dry) | 0.022 / 0.285 J | 0.470 / 0.554 J |
| Output magnetics | T2, ~45 mm cube, custom, unsourced | trigger coil MODE 90-150-0 (catalog), small |
| Boards | 68 × 60 mm + off-board T2 | main 70 × 74 mm (2.8 × 2.9 in) + potted trigger head 42 × 52 mm (1.7 × 2.0 in) |
| Parts | $4.55 + T2 | $6.97 a set + the coil ($2.90) (JLC 1-piece, 2026-12-12) |
| Switch shorted while charging | no DC (transformer) | **0.000 mA** with the series SCR pair (16.4 mA with one SCR) |

Sim numbers: `sim/hybrid.py` (ngspice, switches ideal, coil coupling guessed, the 12 kV diodes bracketed). Boards:
`gen/board_main.py` (placed and autorouted as v1) and `gen/board_head.py` (hand-routed). v1 numbers: the v1 room's
`BLOCKS.md` B9. Small-animal collar cost: `smallcollar/bom.py`.

## Where it could matter most: small animals (LEANING, owner 2026-12-12)
Owner: "Where this could become super interesting is for smaller animals … what's limiting putting it on a pig or a
sheep in mass is cost. You can put a $300–$400 collar on a cow and it makes sense, but if the collar costs as much as
the animal on the market, then it's a little harder to justify." A separate small-animal collar, not a cattle change.
Notes (Claude, 2026-12-12):
- **Costed (`smallcollar/bom.py`, 6 of 15 lines sourced 2026-12-12):** about $90 finished at ~100 with the pulse stage, vs the cattle
  collar's $99 without one; ~$80 with our own brain board instead of the Wio (not designed). 354 g vs Nofence sheep 510 g.
- The pulse stage isn't where a collar's money goes: `../collar/bom.py` puts the cattle collar at $81 of parts at 100,
  mostly the Wio L1 ($24), cells ($8), shell ($15), solar ($10), strap ($9). What the hybrid removes is T2 (custom,
  unsourced, ~45 mm cube) and the 18 cm³ film store, so the pulse stage fits inside a small top unit at all.
- A smaller animal likely needs less delivered energy (INF). At ~95 % transfer a 0.2 J target needs ~4 µF stored:
  the store shrinks again, and the kV trigger parts and their spacing become the size limit.
- Sheep: wool insulates, which is the case a kV break-through is for; but a spark jumps ~1 mm per ~3 kV in air (INF),
  so electrodes must reach skin where the wool is short. Pigs: a pig's neck is about as wide as its head, so collars
  slip off (INF); retention is a bigger problem than the pulse.

## What would kill it (needs a physical test)
1. **Hair breakdown.** The whole idea rests on a few kV breaking the hair and the spark holding at 312 V. The sim models
   a gap that breaks at 1, 2 or 4 kV and holds above 50 mA; real hair on a real hide is unmeasured. Bench test in
   `docs/design.md` §Tests.
2. **Feel.** The pulse is ms long (τ ≈ 5 ms into 400 Ω), not v1's µs. How a cow responds to it is unknown.
3. **The trigger coil.** The one sourced part (MODE 90-150-0) has a published inductance but no published pinout,
   temperature range or insulation rating. One in hand answers it.

## Read, in this order
1. `STATE.md`: stage, what's done, do-not-re-ask.
2. `docs/design.md`: the circuit, every change from v1's hybrid variant and why, sim results, open questions, tests.
3. `docs/sourcing.md`: the BOM with live stock and price, the trigger coil search, risks.
4. `docs/study-store-t2-2026-12-12.md`: how it started (why the transformer is the size problem).

## Run
```sh
python3 gen/netlist.py   # netlist + BOM + self-check
python3 gen/sch.py       # KiCad schematic, 11 sheets + board/sch/schematic_hybrid.pdf, checked against the netlist
python3 sim/hybrid.py    # delivery, faults (~2 min; --esr, --c, --v to vary)
python3 gen/board_main.py auto 70 74   # main board: place, Freerouting, finish (~1 h; needs pcbnew, java)
python3 gen/board_fixup.py             # then: 0.2 mm finisher for what is left, GND islands stitched
python3 gen/board_head.py              # trigger head: placed, routed, DRC, kV gap measured
python3 smallcollar/bom.py             # small-animal collar cost next to the cattle collar's
```

## Rules for this room
- **Separate from v1:** nothing here imports from `../stimulus/`, and no change here goes into v1 without the owner and a
  decision row. Frozen copies of v1's netlist (`gen/base_v1_*.json`) and footprints (`lib/hybrid.pretty`) are the start.
- `pcb-design` skill for parts, schematic, layout, checks, fab files. Facts about a built board come only from `fab/`.
- Cue behaviour is open until hardware (#135): nothing here depends on dose counts or cue rules.
- The 1 J stored ceiling (#113) holds here; because this stage delivers ~95 % of what it stores, a delivered-energy
  limit would also be needed before any animal use. Owner's call.
