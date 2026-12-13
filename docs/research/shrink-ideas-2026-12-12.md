# Shrinking the pulse board and the collar: ideas (2026-12-12)

> **RESEARCH, not a plan.** Nothing here is decided, ordered or built. It feeds the standing direction "get smaller"
> (PLAN, Now). An idea becomes work only through the owner and a row in `docs/decisions.md`.

PROPOSED (Claude), paper only: nothing measured, nothing decided. The owner asked for theory on making the pulse board and
the whole collar "drastically smaller" and chose to keep it here (question tool, 2026-12-12). Each idea that touches a
decision row (#113, #116, #136, #138) is the owner's call.

## What sets the size today
- Top unit 75 × 141 × 58 mm (#127/#128, `hardware/collar/README.md`).
- Pulse board v1 68 × 60 mm, stack ~37 mm, set by the two film caps (10 + 5 µF, 15 µF, #121) on the back.
- T2 (off-board output transformer, no part yet) ~45 mm cube; the second 18650 sets the cell end.
- Both follow from the 1 J stored ceiling (#113): 15 µF at 312 V stores 0.73 J nominal.

## Outside numbers (REPORTED, from the pages linked)
- Halter: max single pulse 0.45 J, lowest setting under 0.1 J, 80–98 % of cows at pasture get pulses under 0.2 J
  ([Halter system overview](https://www.halterhq.com/animal-welfare-charter/system-overview)).
- UTAS dairy-cow trial: 0.1, 0.2, 0.3 and 0.45 J; energy in that range did not significantly change reaction score,
  shocks received or time to resume grazing; the individual cow mattered more
  ([UTAS](https://www.utas.edu.au/tia/research/research-projects/project/livestock-production/behavioural-response-of-dairy-cows-to-virtual-fencing-training)).
  Dairy cows, not range beef with winter hair.
- Nofence: "up to 0.7 J" for cattle (`collar-electrodes-2026-12-10.md`, from search snippets).
- TDK CeraLink: 500 V 1 µF LP parts; the 900 V 0.25 µF LP is 7–11 × 7.85 × 4 mm
  ([Arrow](https://www.arrow.com/fr/resources/articles/2021/09/tdks-ceralink-ceramic-capacitors-with-higher-rated-voltage.html)).
  Price not checked.

Store needed at 312 V (E = ½CV², INFERRED): 0.45 J ≈ 9 µF, 0.2 J ≈ 4 µF, **if those are stored joules**.

**Audit 2026-12-12 (Claude): stored is not delivered.** #113's 1 J is stored in the cap. Halter's and Nofence's figures
don't say whether they are stored or delivered; a pulse into a cow is delivered. Our own output sim delivers 0.135 J of
0.33 J stored into 400 Ω (~41 %) and 0.285 J into 2 kΩ (`hardware/stimulus/archive/DESIGN-2026-12-08.md`, output stage; linear model,
guessed parts). At ~41 %, a 1 J store delivers ~0.4 J, about Halter's 0.45 J maximum, and a 0.45 J store delivers ~0.18 J.
So idea 1 may be smaller than it looks: matching Halter could need the store we have. T2's real transfer (#137) and
v1's output into a known load decide it; until then compare like with like.

**Follow-up 2026-12-12:** store + T2 study at 1 J, now its own research project (`hardware/hybrid/`, #143): `hardware/hybrid/docs/study-store-t2-2026-12-12.md` (the hybrid
output stage, ~2.6 × smaller than v1's pulse stage).

## Ranked: size gain against risk
| # | Idea | Size gain | Risk | What would confirm it |
|---|---|---|---|---|
| 1 | Ceiling ~0.45 J instead of 1 J | Big if 0.45 J is stored; small if Halter's figure is delivered (audit above) | Efficacy on range beef; reopens #113 | v1 already has 0.25 / 0.5 / 1.0 J levels: record each cow's response per level on the owner's cattle |
| 2 | Flat ceramic store (CeraLink) instead of film | Stack ~37 → ~12 mm (guess) | Cost per µF; cracking on a vibrating collar; capacitance vs temperature | C at 312 V across -40..85 °C; drop and vibration on a populated board |
| 3 | One board: pulse stage + RAK4630 module (nRF52840 + SX1262, same chips as the Wio, firmware ports) + a GNSS module | Removes the Wio and the stack | HV noise at the GNSS and radio; own RF layout | v1 bring-up: does a pulse disturb the Wio's fix or radio? |
| 4 | Smaller T2 | Follows from 1 | No part yet | The energiser measurement (#137) |
| 5 | One cell instead of two | About a third of the length | GPS energy is short already (PLAN "Open, smaller": L76K ~41 mA; a ~7.5 mA receiver closes the gap); GNSS mode 1 raised escapes 3 → 9 on one seed | Measure the first Wio's GNSS mA (#139) |
| 6 | Flyback straight to the electrodes (dog-collar style: no store, SCR or T2) | Smallest | mJ per spike; unproven on cattle; conflicts with #116 | Only if 1 shows very low energy works |

Guess, not computed: 1 + 2 + 3 + 5 together could take the top unit to about half its volume.

## Ruled out for size
- **Cellular in the collar:** no size gain. An nRF9151-class chip is small and carries GNSS, but adds an LTE antenna,
  a SIM and per-fix power; #136 chose LoRa. It removes the base, not collar volume.
- **600 V store:** a quarter of the capacitance, but the owner reversed 600 V (#116 c) and "600 V gives an easier output
  transformer" was found wrong (`hardware/stimulus/archive/DESIGN-2026-12-08.md` evidence ledger).
