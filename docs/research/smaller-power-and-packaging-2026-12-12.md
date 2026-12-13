# Smaller collar: power architecture and packaging (2026-12-12)

> **RESEARCH, not a plan.** Nothing here is decided, ordered or built; every number is a calculation or a datasheet
> figure, none is measured. It follows the standing direction "get smaller" (PLAN, Now) and the owner's priority list
> (2026-12-12: GNSS and power architecture, complete collar packaging, both "very high"). Builds on
> `collar-energy/` (#122) and `shrink-ideas-2026-12-12.md`. PROPOSED (Claude).

## 1. Power decides the cells, the cells and T2 decide the box
The second 18650 is there for reserve against a daily deficit (#138), and that deficit is GNSS: in a 200 × 200 m paddock
the receiver runs ~15 h/day (`collar-energy/geometry.py`). So the receiver's current is a packaging input, not only a
battery one.

**MAX-M10S, from u-blox's data sheet (REPORTED, 3.0 V, 1 Hz, 25 °C):** GPS only 7.5 mA tracking + 2.1 mA on V_IO;
default GPS+GAL+BDS 9.5 + 2.3 mA; cyclic power-save tracking 4.5–5 + 2 mA; acquisition 8–13 mA; inrush to 100 mA.
At the pack (3.7 V, 90 % conversion, INFERRED): **~8.7 mA GPS only, ~10.6 mA multi-GNSS, ~6 mA power-save.**
`collar-energy/` used 7.5 mA, a little optimistic. Against the L76K's ~41 mA (Seeed) it is still 4-5 × less.

Daily load, 200 × 200 m, scaled from `collar-energy/options.py` (CALCULATED; other loads taken as ~20 mAh/day, INFERRED,
the paper model says ~11 and Codex warns the Wio's receive windows and flash add more):

| Receiver | Today's schedule | + accelerometer still-gate (40 % still, assumed) | Days with no sun, 1 × 18650 (2,400 mAh usable) |
|---|---:|---:|---:|
| L76K 41 mA (Wio today) | ~645 | ~395 | 4–6 |
| MAX-M10 multi-GNSS ~10.6 mA | ~180 | ~115 | 13–21 |
| MAX-M10 GPS only ~8.7 mA | ~150 | ~100 | 16–24 |

P123 harvest at 2.5 sun-hours, 50 %: ~203 mAh/day. Readings:
- **On the L76K two cells don't make it autonomous either** (4,800 mAh lasts ~7-12 days at those loads). On an M10-class
  receiver with a still-gate, one cell gives about as much no-sun time as the Wio does on two, and the P123 has ~2 × margin
  on a clear winter day. **The receiver swap is what makes one cell possible.**
- The panel can stay: 66 × 66 is about the unit's width anyway. Halving it would only pay once the footprint is under 66 mm.
- Cold: Li-ion must not charge below about 0 °C (cell maker's limit, check the chosen cell); panhandle winter nights go
  well below. Fewer cells means less thermal mass to ride out a cold morning. Measure the lid temperature before trusting
  winter harvest.
- **Audit 2026-12-12 (Claude): one cell also carries the pulse charger's peak draw.** Daily mAh is not the only limit:
  the HV charger pulls from the cell while charging the store, and a Li-ion cell's resistance rises several-fold
  in the cold (cell maker's curves, check the chosen cell). One cell halves the margin against a sagging rail that
  slows recharge or resets the MCU mid-charge. Measure at v1 bring-up: pack current while charging to 1 J (Fluke 87
  on the A range), and the pack voltage dip, warm and after a night in a freezer.
- Out of bounds for size: snapshot / cloud GNSS (LR1110 class) can't solve on the collar, and fence logic runs there (#4).

**What would confirm it:** the first Wio's real GNSS current, tracking and asleep (#139, one afternoon with the Fluke);
then an M10 breakout on the same walk for the comparison `collar-energy/` describes; then the still fraction on real cows
(accelerometer log).

## 2. What fills the top unit today
Top unit 75 × 141 × 58 mm ≈ 613 cm³ outside (#128). Bounding boxes of what's in it (INFERRED, mostly unmeasured):

| Part | Box | cm³ | Set by |
|---|---|---:|---|
| Pulse board v1 with film caps | 68 × 60 × 37 | 151 | 15 µF store (#121) from the 1 J ceiling (#113) |
| T2 | ~45 cube (sized 2026-12-13: 45-58 × 38-49 × 26-31 mm, below) | ~91 | no part yet; the 25 kV hot end more than the energy |
| Two 18650 | 2 × 18 × 18 × 65 | 42 | GNSS deficit (§1) |
| Wio L1 | ~55 × 55 × 8 (guess, unmeasured) | ~24 | off-the-shelf board |
| P123 panel | 66 × 66 × ~3 | 13 | harvest |
| **Sum** | | **~321** | about half the shell; the rest is walls, gaps between stacked boxes, sounder, mounts |

**Update 2026-12-13 (Claude): T2 is likely 150-300 g, not ~100 g** (`hardware/stimulus/sim/t2_size.py`, a model;
`hardware/stimulus/docs/t2-core-2026-12-10.md`, "Size and mass"). Its size is set mostly by keeping the 24.5 kV open-air
peak off the core, so a smaller pulse barely shrinks it; holding the peak near 12 kV does. What that does to the collar
(CALCULATED from `hardware/collar/bom.py`, whose top unit has no pulse stage, and its rule counterweight ≥ 0.9 × top;
pulse board ~60 g, INFERRED, not weighed; before the larger v1 shell):

| T2 | Top unit | Counterweight needed | Collar with strap |
|---|---:|---:|---:|
| on top (owner LEANING 2026-12-10) | ~450-600 g | ~410-540 g | **~1.0-1.3 kg** |
| under the throat, as the counterweight | ~300 g | ~270-325 g (T2 + cover, little or no steel) | **~0.7-0.75 kg** |

Published for scale: Nofence cattle ~1.4 kg (press), Monil 0.71 kg (`bom.py`). T2 under the throat saves ~0.3-0.5 kg
because its steel does the counterweight's job; the cost is wires along the strap, which the v0 shape avoided on
purpose (snag, chew, swap), and a 312 V, ~300 A pulse loop or a kV lead running the length of the strap. Weigh the
owner's energiser transformer before redrawing anything (`hardware/stimulus/docs/t2-energiser-reference.md`).

## 3. A smaller layout, if the research items land
Assumptions, each from a separate open item: ceiling ~0.45 J and a ceramic store (shrink note #1, #2), one board with a
RAK4630 + MAX-M10 (shrink note #3), one 18650 (§1), T2 ~35 mm cube (guess: smaller energy per pulse).

**Everything fits under the panel's footprint.** Lid = panel (66 × 66). Under it, side by side: the 18650 (65 long fits the
66 mm panel) with the one board stacked on it (18 + ~12 mm), and T2 beside them (35 + 18 ≈ 53 mm, inside 66). Height is
then T2, not the board: ~35 mm + lid/panel ~5 + floor ~3.

| | Today | Under-the-panel concept |
|---|---|---|
| Outside | 75 × 141 × 58 mm, ~613 cm³ | ~75 × 75 × 45 mm, ~250 cm³ (≈ 40 %) |
| Contents | ~321 cm³ | ~115 cm³ |

A guess from boxes, not CAD. Risks it inherits: T2 next to the GNSS antenna under the same lid (pulse noise at the
receiver, measure at v1 bring-up), heat from the panel on the cell, and a near-square base on a narrow neck crest
(`hardware/collar/README.md`: the base must follow the neck).

**A further step, not proposed:** put the cell and T2 in the throat pod so they replace part of the 290 g steel
counterweight (mass that does work). The top unit would drop to about board + panel height. Cost: a harness along the strap,
which the v0 shape avoided on purpose (snag, chew, swap). The owner's LEANING (2026-12-10) has T2 in the top unit. Halter's
pods-and-bridge look has a design patent (USD1089882S): a throat pod must not look like it.

## 4. Order that keeps the "smaller" path cheap
1. Measure the Wio's GNSS mA (#139). It decides whether one cell is plausible at all.
2. Run v1's 0.25 / 0.5 / 1.0 J levels on real cows (#113). It decides the store and T2.
3. Check whether a pulse disturbs GNSS and radio on the v1 bench build. It decides whether one board under one lid works.
4. Only then a CAD pass of the under-the-panel layout.
