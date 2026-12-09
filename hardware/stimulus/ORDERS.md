# Orders — Open Pasture pulse board

One row per order, written the day it is placed and finished when it arrives. Costs in the order's currency.

| Date | Fab | Order # | Revision | Qty | Boards | Assembly setup | Loading fees | Parts | Shipping + customs | Total | Arrived (days) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## What went wrong, per order
- <order #>: <problem> — <what caught it> — <lesson in LESSONS.md?>

## Planned: rev A (not placed; release gate first)
How to order, once `checks/release.py A ...` has copied the files to `fab/A/` (it needs one audit round in AUDIT.md first):
1. jlcpcb.com → Order now → upload `fab/A/stimulus_a-gerbers.zip`. 2 layers, 1.6 mm, HASL lead-free is fine, qty 5.
2. Turn on **PCB Assembly**, top side, **Economic**, qty 2 (assemble two, keep three bare). Confirm Parts Placement: on.
3. Upload `stimulus_a-bom.csv` and `stimulus_a-cpl.csv`. Every line should match; nothing to substitute. Remark:
   "No substitutions".
4. In the placement preview check: Q8 (SCR, tab toward the bottom-edge pads), D2-D6 and D10 cathode bands, D20 LED,
   U1-U3 and U5 pin 1, T1, J1's opening toward the bottom edge, R18-R21 sitting on their pads (inferred footprint).
5. Add the hand-solder parts from `owner-parts.csv` to the same order as loose parts (or an LCSC cart): C6, C6B, J2, J3,
   2 each for 2 boards.
6. Pay (owner). Write the row in the table above the same day, and commit `fab/A/`.
The output transformer (T2) is not in this order: candidate is an energiser spare transformer or a hand-wound core
(CANDIDATE.md); the owner decides what to buy.
