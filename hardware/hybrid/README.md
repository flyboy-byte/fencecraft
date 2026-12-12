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
| Into a 400 Ω cow load | ~0.30-0.35 J (41-48 %, sim, guessed T2) | **0.565 J (95 %)** (sim) |
| Into 50 Ω (wet) / 2 kΩ (dry) | 0.022 / 0.285 J | 0.516 / 0.569 J |
| Output magnetics | T2, ~45 mm cube, custom, unsourced | trigger coil MODE 90-150-0 (catalog), small |
| Board, unrouted, 60 mm strip | 62 × 53 mm + off-board T2 | **62 × 65 mm**, kV strings in the trigger head; 62 × 120 mm with them on the board |
| Pulse stage volume (INF) | ~240 cm³ | ~60-75 cm³ |
| Parts on the board | $4.55 | $5.33 (JLC 1-piece, 2026-12-12) |
| Switch shorted while charging | no DC (transformer) | **0.000 mA** with the series SCR pair (19.3 mA with one SCR) |

Sim numbers: `sim/hybrid.py` (ngspice, switches ideal, coil coupling and diode strings guessed). Board size:
`gen/pack.py` (real footprints, unrouted). v1 numbers: the v1 room's `BLOCKS.md` B9.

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
python3 sim/hybrid.py    # delivery, faults (~2 min; --esr, --c, --v to vary)
python3 gen/pack.py      # board size from footprints (needs KiCad's pcbnew)
```

## Rules for this room
- **Separate from v1:** nothing here imports from `../stimulus/`, and no change here goes into v1 without the owner and a
  decision row. Frozen copies of v1's netlist (`gen/base_v1_*.json`) and footprints (`lib/hybrid.pretty`) are the start.
- `pcb-design` skill for parts, schematic, layout, checks, fab files. Facts about a built board come only from `fab/`.
- Cue behaviour is open until hardware (#135): nothing here depends on dose counts or cue rules.
- The 1 J stored ceiling (#113) holds here; because this stage delivers ~95 % of what it stores, a delivered-energy
  limit would also be needed before any animal use. Owner's call.
