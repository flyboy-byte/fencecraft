# Collar (cattle), v0 concept

**What it is.** The first physical design of the Fencecraft collar: a sourced BOM with mass and cost
(`bom.py`), and a parametric CAD concept of the top unit (`cad/`). Off-the-shelf brain (Wio Tracker L1 Lite, #101),
bought strap, steel counterweight, printed PA12 shell. The pulse stage is not in it: it stays at requirements and
independent validation (owner, 2026-12-07). PROPOSED (Claude, 2026-12-07); nothing printed or bought.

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
