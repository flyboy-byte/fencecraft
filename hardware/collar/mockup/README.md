# Printable boxes: the radio box first, then the dummy collar

**Print the radio box first** (owner's idea, 2026-12-23): it uses the collar's own seal, needs a third less cord, and gives the Wio or the Heltec T096 a weatherproof home for GPS and range tests.
The full-size dummy comes after the seal passes. PROPOSED (Claude); designed in SolidCraft; **nothing printed yet**.

| ![Radio box: board yellow, tray grey, battery holder blue](radio-inside.png) | ![Dummy collar: pulse board green, Wio yellow, transformer orange, cells blue](inside.png) |
|---|---|
| **Radio box**, 73 × 85 × 49 mm plus two ears for a post | **Dummy collar**, 75 × 141 × 58 mm (decision #128). No electronics, no animals |

## Printing on the Ender 3 S1 Pro, Polymaker HT-PLA Pro
The files are already the right way up: load, slice, print. Times and weights are from CuraEngine 5.13 with the S1 Pro definition, 0.2 mm layers, 4 walls, 35-80 mm/s.

| Order | File (`print/`) | Time | Plastic | Settings |
|---|---|---|---|---|
| 1 | `radio-tray` | 0.8 h | 12 g | 100 % infill. A quick one to check the filament first |
| 2 | `radio-base` | 4.9 h | 76 g | 100 % infill, so water can't creep through the walls |
| 3 | `radio-lid` | 3.2 h | 56 g | 100 % infill |
| later | `base` | 7.4 h | 109 g | 20 %; **supports, touching the bed only** (the strap channel) |
| later | `lid` | 3.8 h | 54 g | 20 % |
| later | `clamp-bars`, `stand-in-board`, `stand-in-t2` | 3.6 h | 54 g | 10-20 %; bars 100 % |

**Polymaker's settings for HT-PLA Pro:** nozzle 210-230 °C (230 recommended), bed 25-65 °C, fan as for PLA; keep it dry. Start at 230 / 60. Slow the outer wall to about 35 mm/s: the
cord groove is the part that matters. ([wiki](https://wiki.polymaker.com/polymaker-products/polymaker-filaments/prime-materials/functional-pla/ht-pla-pro), [datasheet](https://polymaker.com/wp-content/uploads/lana-downloads/TDS_Polymaker_HT-PLA-Pro_V1.4_2026-7-17_EN.pdf))
- **Don't bake (anneal) these.** Baking is what gives it its heat rating (56 °C as printed, 107.6 °C after 30 min at 100 °C, under light load), but parts shrink. Plain HT-PLA is listed at 0.88 % sideways, which is over 1 mm on the
  collar and more than the seal can take. No figure found for Pro.
- **So keep it out of a hot car.** As printed it can soften near 56 °C.
- **Fine for tests, not for a finished collar:** Polymaker rates its sun resistance like ordinary PLA and points to ASA for long outdoor use.

**To buy** (prices not checked): 3 mm silicone cord, 1 m (cut 265 mm for the radio box, 379 mm for the collar; join with silicone glue); M3 brass heat-set inserts for a 4.0 mm hole, 6 mm long at
most (4 + 10); M3 × 8 screws; an M6 breathable vent (collar only); for the radio box a short U.FL (IPEX) to RP-SMA bulkhead cable that matches the antenna, with a rubber washer; cable ties.

**Battery plugs differ.** The Wio takes a **1.0 mm** 2-pin JST (Seeed's datasheet; newer batches include an adapter cable to 2 mm). The T096 takes **1.25 mm** 2-pin. Check plus and minus on each.

## Radio box: put it together
Kept simple (owner, 2026-12-23): one 18650 in a holder, no solar, no charging port, no vent. To charge, open it, lift the tray out and plug in USB.
1. Press the four inserts into the lid's side pads with a soldering iron. Practise on a scrap: this plastic takes heat better than PLA.
2. Tape the battery holder to the floor, on the side away from the antenna hole. There is room for one up to 78 × 22 × 21 mm. The owner's are listed as
   75 × 20 × 20 mm, for **button-top** cells: tool-pack cells are usually flat-topped, so check with a meter that the plus end touches, and stays touching when wiggled.
3. Board on the tray with foam tape and ties. Leave the battery lead long enough to lift the tray out.
4. LoRa cable to the end hole, washer outside. GPS antenna flat under the lid, facing up. **Never power a radio without its antenna.**
5. Wet the cord with silicone grease or dish soap, press the lid straight down, four screws. To open: screws out, pry at the seam a little at a time.

For GPS and range tests, lay it lid up: the GPS looks through the lid. An elbow on the antenna keeps the whip upright.

### Cells from old power-tool packs
They have **no protection of their own** and can deliver enough current to start a fire if shorted. Use **one cell**, never two in parallel or series.
1. **Check the chemistry.** The Wio's charger is for 3.6 / 3.7 V lithium-ion (4.2 V full). Don't use 3.2 V LiFePO4 cells. Read the number on the wrapper and look it up.
2. **Throw out** any cell that is dented, rusty, leaking, has a torn wrapper, or reads **under 2.5 V** on the Fluke.
3. **Take the pack apart safely:** cut one tab at a time, tape each bare end at once, no metal tools bridging the cells.
4. **Fuse it:** a 1-2 A fuse in the holder's plus lead, next to the holder. A small one-cell protection board (about 2.5 V cut-off) is better still.
5. **Check plus and minus at the plug with the Fluke before it touches the board,** every time a lead is made.
6. **First charge:** box open, on concrete or a metal tray, stay with it. Stop if the cell gets hot. **Never charge it in the closed box:** it has no vent.
7. Full should read 4.15-4.20 V. If it falls more than about 0.05 V overnight with nothing connected, recycle it.

## Tests, in this order
| # | Box | Do | Good enough (PROPOSED) |
|---|---|---|---|
| 1 | radio, empty | tape the antenna hole shut, paper towel inside, 30 min under 30 cm of water. Open and close 10 times, repeat | towel dry both times |
| 2 | radio | the boards' first tests: `tools/bench-pair.md`, then GPS current and the range walk | it works closed as well as open |
| 3 | radio | play the Wio's tones, box open then closed, a phone sound app 20 cm away | how much quieter |
| 4 | collar | assemble with stand-ins and the real Wio; route six wires from J2 and two leads out of the sides | goes in and out without force; write down the first thing that catches |
| 5 | collar | open, swap the insides, close, three times, in gloves | time it; no torn cord, no stripped insert |
| 6 | collar | on a bucket or barrel with the strap; T2 block at 150 g, then 300 g | how far it rolls, and whether it comes back |
| 7 | collar | hose it, then overnight in the freezer with a humidity card; repeat with the vent taped | no water; note any fog |

If test 1 leaks: 5 more minutes with coloured water shows where. Too loose, print the lid at 100.3 %; too tight to close, 99.7 %.

## How it closes, and why
A **plug lid** with a 3 mm rubber cord round its edge, held by M3 screws through the side walls, above the cord. A flat gasket under the lid would need its screws outside the gasket. On the collar
that narrows the opening to 51 mm, and the pulse board is 60 mm wide.
- Cord squeezed 25 % on paper; a print error of ±0.3 mm makes that 15-35 %.
- The opening is 0.3 mm wider above the seal so the cord never drags over the screw holes.
- Watch for: long walls bowing between screws, and the lid's lower lip, a 2 mm ledge that prints over air. If it droops, trim it.
- A sealed box 30 °C hotter than when it was closed pushes on the collar's lid with about 10 kPa, roughly 97 N. That is what the vent is for.

## What drawing the collar found
1. **The restyled case can't hold its parts.** With the 14 mm rounded corners of `../cad/collar-v1-full`, the end cell sticks 2.5 mm into the wall and the pulse board 2.3 mm. This one uses
   8 mm outside corners. Rounder corners need a longer case or a shorter cell.
2. **J1 on pulse board v1 can't be plugged in.** Its opening faces the transformer, 0.5 mm away. On v1 use **J2**, the bench header: same six signals, faces up, with 10 mm above it. The next
   board needs J1 facing up or on another edge.
3. **The old model had parts at zero clearance on the floor.** They fit with 1 mm under each, inside the same height.

Not measured yet: the Wio's height (15 mm allowed in the radio box) and its connectors. T096: 52 × 25.4 × 10.3 mm (Heltec).

## Change it
Every size is a named number in `gen_mockup.py`. `python gen_mockup.py --build` redraws both boxes in SolidCraft, checks for collisions and rewrites the print files (needs `solidcraft-cli`).
Open `radio-box.sc` or `mockup-v1.sc` in SolidCraft to look around.
