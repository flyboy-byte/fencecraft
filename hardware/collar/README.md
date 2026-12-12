# Collar (cattle), v0 concept

**What it is.** The first physical design of the Fencecraft collar: a sourced BOM with mass and cost
(`bom.py`), and a parametric CAD concept of the top unit (`cad/`). Off-the-shelf brain (Wio Tracker L1 Lite, #101),
bought strap, steel counterweight, printed PA12 shell. The pulse stage is not in it: it stays at requirements and
independent validation (owner, 2026-12-07). PROPOSED (Claude, 2026-12-07); nothing printed or bought.

## Current full-collar fit correction (2026-12-12, PROPOSED Codex)
The exported whole-collar base now has an electronics cavity, 2.5 mm walls and a 7 mm floor above the strap channel.
Its outside envelope remains 75 × 141 × 58 mm. R6 plan corners and an R4 inset lid clear the existing board and cell
placeholders. The earlier R14 rendering used a solid base around them. The independent STEP probe now clears all eight
electronics envelopes. See [the fit investigation](../../docs/research/collar-fit/README.md) for the section view,
rebuild command and remaining real-part, sealing, retention and service allowances. Earlier dimensions and estimates
below belong to their dated concepts. Website renders still show the earlier styling.

## Run it
```sh
python hardware/collar/bom.py          # BOM, mass, cost at 1 and ~100, and what the BOM says is wrong
python tools/ranch_quote.py            # a first ranch's kit: our cost, and five years against competitors
```
CAD: `cad/top-unit-v0.sc` (SolidCraft, parametric: `L`, `W`, `Hb`, `wall`, `rc`, `strap_w`, `strap_d`, `lid_t`, `panel`),
`cad/top-unit-v0.step` (any CAD), `cad/top-unit-v0.json` (the build script, replayable with `solidcraft-cli run`).

## What it found (2026-12-07)
| Finding | Why it matters |
|---|---|
| **About $99 finished at ~100 units, $190 buying one** (parts $81 + 25 min labour) | Inside the $90-110 working target in PR #79, with no custom board. 13 of 15 lines are still estimates |
| **683 g with strap** (top 243 g, steel 290 g + cover) | Half of Nofence's cattle collar (~1.4 kg, press). Lighter fits yearlings |
| **The solar input is over-driven by every small Voltaic panel** | The L1's charger (CN3165) is marked "max 6v"; Seeed says don't exceed 5 V; P123/P124 open-circuit is 7.0-7.3 V. OpenCollar's P124 choice would hit this on an L1. Fix: a clamp (in the BOM) or a lower-voltage panel |
| **The L1 has no motion sensor** | Our firmware's motion input and collar-off detection need one: Grove LIS3DHTR, $4.30, on the Grove port |
| **The L1's buzzer is a handheld part** | The cue needs a louder sounder and a requirement for loudness at a cow's ear (open) |
| Board outline isn't published | `BoardEnvelope` in the CAD is a 55 x 55 x 8 mm guess: measure the board, or read Seeed's L1 Pro shell files |
| Top unit 86 x 80 x 40 mm; two 18650s lying flat under the board; P123 in a 2 mm pocket in the lid; strap channel 46 x 4.5 mm underneath | No parts collide (interference check) |

## Shape, and why
- **Everything electronic on top; a plain steel weight below.** No harness along the strap: fewer parts, nothing to
  snag or chew, and a dead collar is swapped by undoing four screws. OpenCollar puts cells in side pods and wires
  along the strap; that buys battery size we don't need at ~46 mAh/day (`firmware/docs/battery-estimate.md`).
- **The strap interface follows OpenCollar's common standard** (44.45 mm strap, clamp bars, M3 heat-set inserts,
  2 mm O-ring face seal; their `hardware/common/cad/lib/dims.py`, CERN-OHL-W-2.0). Their "Starling" (a cheaper LoRa
  collar) has no design yet; this could be it. A shared mechanical standard is the cheapest collaboration that helps
  both projects, and they own a printer that has already printed collar parts.
- **PA12 by a print service first, moulds later** (their MANUFACTURING.md reasoning holds): the shell is plain enough
  (even walls, no undercuts) to mould without a redesign.

## Whole collar, 2026-12-11 (concept, PROPOSED Claude)
The v1 top unit (#128) worn: strap loop, Monil-style electrode bars on the strap's inner face, curved steel counterweight
under the throat, a buckle, and a stand-in neck. The housing was restyled the same day (owner: the plain box looked bad): 14 mm
plan corners, a lid inset 2 mm, rounded lid edge, three-dot mark. Same 75 x 141 x 58 mm and same internals; it is still a
large slab, and size is the bigger lever than styling. `cad/collar-v1-full.sc` / `.step` (collar only), `cad/collar-v1-full.json`
(adds the neck, for the worn picture), generator `cad/gen_collar_full.py`. Pictures in `renders/`: `collar-v1-iso`,
`-unit`, `-worn`, `-inside` (see-through).
Shapes are INFERRED from three owner photos (a black cow's neck behind the poll; two Monil collars on cattle), not measured:
the loop is a superellipse about 236 mm wide and 350 mm deep (0.97 m round), flat-ish under the module. Two things the
pictures raise, neither decided:
- **The base sits on a crest.** A neck that deep and narrow bends the strap about 4-10 mm away from a flat 75 mm base at its
  ends. The base needs to follow the neck (curved underside) or be shorter along the strap. Needs a real neck to size.
- **Scale against Monil's module.** By eye against the hand in their photos it is a fraction of our 75 x 141 x 58 mm unit
  (not measured). The T2 transformer (~45 mm cube) and the second cell drive our size.

## Solar and shape study (2026-12-11, PROPOSED Claude; paper only, nothing measured)
Panel energy uses `tools/battery_budget.py` (0.5 efficiency; 0.3 as the dirty/shaded case). Typical day 46 mAh, busy day 102
mAh (3 h near fences). Pictures: `renders/solar-layouts.png`, `collar-v1-stepped*.png`, `collar-v1-side.png`.
| Panel | Overcast-winter busy day covered | Days to empty, 1 cell / 2 cells (overcast, busy, eff 0.5) |
|---|---|---|
| 1 x P123, 0.6 W (today) | 0.5x | 45 / 90 |
| 2 x P123 or 1 x P124, 1.2 W | 1.0x (0.6x at eff 0.3) | no deficit at 0.5; 55 / 111 at 0.3 |
| OpenCollar's 2 x P124, 2.4 W | 1.9x | no deficit |
GPS is 77 % of the load, so the GPS policy moves the answer more than a second panel. OpenCollar's top unit (their CAD,
`hardware/common/cad/lib/collar.py`) is 170 x 126 x 55 mm with an arched underside (R 300 mm) and two P124 either side of a
GNSS crown; it carries an LTE-M modem and 2 x 26650 LiFePO4, which is why it needs more sun than we do (inferred: I have not
seen their budget). The stepped shape study (`gen_collar_full.py --step`) lowers only the cell end (cell B is 26 mm tall,
T2 ends at y = 47); T2 sets the rest. Halter's pods-and-bridge look is under a design patent (USD1089882S, per OpenCollar's notes): don't copy it.

## Next, in order (cheap first)
1. Buy one Wio L1 Lite ($28.90) when the owner says: measure the board, weigh it, confirm the solar fix. (Purchase: owner.)
2. Print the base and lid (any printer; PETG/ASA for a fit test) and check the strap channel on a real strap.
3. Add the board's mounts and the cell cradle once the board is measured; draw the counterweight cover.
4. Ask OpenPasture whether a Starling on their common standard interests them (public communication: owner).

## Docs
| Doc | What |
|---|---|
| [bom.py](bom.py) | the BOM, sourced line by line |
| `cad/` | the top-unit concept |
| [../../firmware/gateway/README.md](../../firmware/gateway/README.md) | the base: an off-the-shelf gateway |
