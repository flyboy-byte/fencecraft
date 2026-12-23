# Dummy collar box: does it fit, seal and open?

**No electronics, no animals.** A printable copy of the top unit (75 × 141 × 58 mm, decision #128) with everything the concept lacked: a seal, screws, a vent, wire exits and
strap clamps, plus stand-in blocks for the parts. PROPOSED (Claude, 2026-12-23); **nothing printed yet**. The three enclosure audits of 2026-12-11 asked for this.

![Inside: pulse board and capacitors green, Wio yellow, transformer orange, cells blue](inside.png)

## What drawing it already found
1. **The restyled case can't hold its parts.** With the 14 mm rounded corners of `../cad/collar-v1-full`, the end cell sticks 2.5 mm into the wall and the pulse board 2.3 mm. This one uses
   8 mm outside corners. Rounder corners need a longer case or a shorter cell.
2. **J1 on pulse board v1 can't be plugged in.** Its opening faces the transformer, 0.5 mm away. On v1 use **J2**, the bench header: same six signals, faces up, with 10 mm above it. The next
   board needs J1 facing up or on another edge.
3. **The old model had parts at zero clearance on the floor.** They fit with 1 mm under each, inside the same height.

Collision check: none among nine bodies (`gen_mockup.py --build`). The Wio is still a 55 × 55 × 8 mm guess; the real one is in hand, so measure it.

## How it closes, and why
A **plug lid** with a 3 mm rubber cord round its edge, held by six M3 screws through the side walls, above the cord. A flat gasket under the lid would need its screws outside the gasket.
That narrows the opening to 51 mm, and the pulse board is 60 mm wide.
- Cord squeezed 25 % on paper. A print error of ±0.3 mm makes that 15-35 %, which is why the small test piece comes first.
- The opening is 0.3 mm wider above the seal so the cord never drags over the screw holes.
- Weak points to watch: long walls bowing outward between screws, and prying the lid without marking the seal.

## Print
| File (`print/`) | Plastic | What |
|---|---|---|
| `coupon-base`, `coupon-lid` | 38 cm³ | **first:** a 54 mm test box with the same seal |
| `base`, `lid` | 156 cm³ | the full box. The floor is solid 7 mm; a real one would be hollowed |
| `clamp-bars` | 4 cm³ | hold the strap; they stand 3 mm proud underneath |
| `stand-in-board`, `stand-in-t2` | 65 cm³ | the T2 block is hollow: fill it to 150 g, then 300 g, the estimated range |

PETG or ASA is fine for fit. A home print can leak through its own walls, so test the seal on a nylon powder print, or paint the inside first. Lid top face down, base floor down.

**To buy** (prices not checked): 3 mm silicone cord, about 1 m (cut 379 mm for the box, 167 mm for the coupon, joined with silicone glue); 12 M3 brass heat-set inserts for a 4.0 mm hole, 6 mm
long at most; M3 × 8 screws; one M6 breathable vent; 1¾ in strap; two dead or dummy 18650s.

## Test, in this order
| # | Do | Good enough (PROPOSED) |
|---|---|---|
| 1 | Coupon: paper towel inside, plug the port, 30 min under 30 cm of water. Open and close it 10 times, repeat | towel dry both times |
| 2 | Box: assemble with stand-ins and the real Wio | goes in and out without force; write down the first thing that catches |
| 3 | Route six wires from J2 to the Wio and two leads out of the side holes | lid closes without pinching any |
| 4 | Open, swap the insides, close, three times, in gloves | time it; no torn cord, no stripped insert |
| 5 | Hang it on a bucket or barrel with the strap; T2 block at 150 g, then 300 g | how far it rolls, and whether it comes back |
| 6 | Hose it, then a hot car and a freezer with a humidity card inside; repeat with the vent taped over | no water; note any fog |
| 7 | Play the Wio's tones inside the closed box, a phone app 20 cm away | louder or quieter than open, and by how much |

A sealed box 30 °C hotter than when it was closed pushes on the lid with about 10 kPa, roughly 97 N. That is what the vent is for.

## Change it
Every size is a named number at the top of `gen_mockup.py`. `python gen_mockup.py --build` redraws both models, checks for collisions and rewrites the print files (needs `solidcraft-cli`).
