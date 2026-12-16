# Orders — Open Pasture pulse board

One row per order, written the day it is placed and finished when it arrives. Costs in the order's currency.

| Date | Fab | Order # | Revision | Qty | Boards | Assembly setup | Loading fees | Parts | Shipping + customs | Total | Arrived (days) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-15 | JLCPCB | W2026121510325606 | B (v1, `fab/B` at d5a124e) | 5 PCB, 5 assembled | $5.20 | $8.24 setup + $1.55 stencil | $74.16 Extended | $22.61 + $2.29 SMT + $0.45 placement check + $0.91 N2 | UPS DDP $52.40 (incl. $16.86 remote area) + duty $40.40 + $4.44 fee | $228.38 paid ($212.65 at checkout + $13.60 sales tax + $2.13 payment fee) | |
| 2026-12-15 | LCSC | WM2612150302 | B loose parts | see cart | - | - | - | $12.10 - $0.93 | $14.63 + $3.00 handling + $2.29 tax | $31.09 | |

## What went wrong, per order
- <order #>: <problem> — <what caught it> — <lesson in LESSONS.md?>

## Planned: v1 (revision B, released at `d5a124e` on 2026-12-11, not placed)
Stock check 2026-12-12 (Claude, pcbparts: daily snapshot of 2026-12-11 for the BOM, live JLCPCB for T1, C6B and J3): every
BOM line and every owner part in stock, all Economic. Lowest: C6B C55250715 816 (live), R10 C153308 1,705, T1 C249001
2,621 (live; NRND), C6 C55250713 1,390, TP2021 C126712 3,178. C1/C2 C45783 is Obsolete at DigiKey but JLC holds 4.2 M:
fine for this order, a replacement belongs to the next release. Repeat the check the day you pay.
Same steps as rev A below, with `fab/B/` files: upload `stimulus_b-gerbers.zip`, 2 layers, 1.6 mm; assembly top side, Economic;
`stimulus_b-bom.csv` + `stimulus_b-cpl.csv`, remark "No substitutions"; hand-solder parts from `fab/B/owner-parts.csv`
(C6, C6B go on the **back**). In the preview check Q8, the diode bands, U pin 1s, T1. Pay (owner), then a row above.
Before paying (Codex B-R2, taken 2026-12-11): a fresh stock check of the BOM and `owner-parts.csv` the same day (C1/C2's
C45783 is end-of-life; C6B's listing says "50uF" for a 5 µF part); the preview shows every expected part and orientation;
write the owner-parts numbers, quantities and cost next to the board quote.
For the T2 reference, use the owner's existing energiser alongside the v1 bench work (#137).
Budget (Codex #101, catalog model at 6c944b2, not a quote): ~$116 for 5 PCBs with 2 assembled, ~$130 with all 5 assembled
(+$14 for three more), plus $15-40 freight; the $86 Extended-feeder fee is the big line. Breakdown: `audit/rev-b-cost-2026-12-11/`. Five of those
lines are Preferred in the 2026-12-10 catalog (no fee if JLC agrees at checkout): fees nearer $70. (2026-12-11: Q1 is now AO3422 C37130, Extended; HL2310A was one of those five, so four remain: about +$6 on that estimate, ~$76; 46,463 in stock.) Cost pass: `docs/cost-v1-2026-12-11.md`.
At the order (2026-12-12, `audit/FINDINGS-B-math-claude-2026-12-12.md`): check the form says **1 oz** outer copper (the
pulse-path heat math assumes it), and add **5 × C2960712** (0.33 Ω 2512, R36 hand-swap spares for stage 3, ~$0.15) to the
loose parts with the owner parts.
How many assembled: probably all 5 (owner LEANING, 2026-12-11: "Prob 5. We'll decide when closer"; why: the +$14 is small). Decide at the order.

**Pre-order check 2026-12-14 (Claude):** every BOM line, owner part and spare in stock, all Economic (pcbparts daily
snapshot of that day; lowest C6B 816). A fresh export matches `fab/B` except the KiCad version line in the job file
(10.0.8 released, 10.0.9 installed now): upload the released files, don't regenerate. Assembled: **5, if JLC's quote for
5 is only a little more than for 2** (owner, 2026-12-14). Loose parts cart (LCSC), 5 boards: C55250713, C55250715,
C492405, C48580004, C2960712 × 5 each; C249001 (spare T1) × 3.

**Carts filled 2026-12-14 (Claude, owner's word; not paid):** JLCPCB: `fab/B` files as released, 2 layers, 1.6 mm,
1 oz, lead-free HASL, 5 PCBs, Economic PCBA top side × 5, Confirm Parts Placement on ("do not confirm automatically"),
remark "No substitutions", customs "DIY Hobby Circuit Board". 47/47 BOM lines matched the released LCSC numbers. Quote
**$115.41** before freight (PCB $5.20, PCBA $110.21 of which Extended fees $74.16, components $22.61, setup $8.24). Q8,
C3, T1 and the pin-1 marks looked right in JLC's preview; JLC's engineer placement check comes back for the owner's OK.
LCSC cart "Fencecraft v1 loose parts", 6 lines, ~$11.17 before freight (minimum order quantities raise C6B to 6,
J2 to 20, J3 to 50, the 0.33 Ω to 20).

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
