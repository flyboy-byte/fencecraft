# Prior art for the ranch engine (2026-12-01)

Status: **research digest, mostly unverified.** Asked by the owner after #102 ("look for other projects… almost a game
engine"). Gathered by a Sonnet research agent whose web search came back thin: **most entries are from the model's
background knowledge (INFERRED / REPORTED), not pages read.** Check every link and licence before relying on it.
Licence key for reuse in this GPL-3.0-or-later repo: MIT/BSD/Apache-2.0/GPL-3 OK; GPL-2.0-only no; CC-NC/BY-SA data or
ideas only.

**Headline:** nothing found combines per-cow needs, the real collar firmware per cow, a simulated radio and a real
backend. The pieces exist separately and some are worth borrowing.

## Worth borrowing (clearly better than building our own)
| What | Why | Where it lands |
|---|---|---|
| **Renode** (renode.io, Antmicro; MIT-style, REPORTED) | runs the real nRF52840 firmware binary on an emulated chip; SX126x support to be checked | Phase 2, ranch-engine E6 |
| **moveHMM / momentuHMM** (github.com/TheoMichelot/moveHMM; GPL, version unchecked) and step-selection recipes (Major et al. 2026, Ecological Solutions and Evidence, R code) | standard ways to fit cow movement states and habitat preference instead of hand-set numbers | cows, only if a test needs it (#102) |
| **Published intake and pasture-growth equations** (GRAZPLAN/GrassGro, NRC ruminant requirements; code not reusable, equations citable) | grass eaten and regrown from a source, not invented constants | business sim (Phase 3): forage per paddock |
| **LoRaSim** (Lancaster, Python, CC BY 4.0, 2018) and **FLoRa** (github.com/florasim/flora, OMNeT++, licence unread) | cross-checks for our radio's collisions and airtime; ideas, not code. **ns-3 lorawan is GPLv2: don't paste** | engine radio part |

## Validation data
- Scriban et al. 2024, *Sensors* 24(21) 6964 (CC BY): a 3-state cattle HMM on Senegalese GPS data.
- Cunningham et al. 2024, USDA ARS: cattle activity budgets from GPS + accelerometers.
- Movebank, Dryad, Zenodo: more cattle collar tracks, many CC0/CC-BY (INFERRED).
- Nofence and Norwegian field trials (e.g. the Alberta technical-performance paper): cue-to-pulse ratios and learning
  rates as targets.

## Other collar projects to look at
- **agopencollar-core** (codeberg.org/agopencollar/agopencollar-core): open GPS livestock collar with virtual fencing and
  a Docker backend (from a search snippet; licence and activity unchecked). The closest open peer after openpasture.
- **OpenFence** (hackaday.io project 10725, GPL-3): old GPS fencing project; protocol and base notes.
- **Smart Parks OpenCollar** (wiki.smartparks.org): open wildlife tracking collar; power-budget ideas.
- openpasture: see [competitor-openpasture-2026-12-01.md](competitor-openpasture-2026-12-01.md) (#103).

## Not useful beyond ideas
SAVANNA, LIVSIM/LUCIA/MPMAS, APSIM (source-available, not OSI), NetLogo/CoMSES grazing models (too shallow), Mesa
(Apache-2.0; our engine is deeper), farm digital-twin platforms (crop-focused, closed), Farming Simulator and Ranch
Simulator (closed; UX ideas only), Godot/Bevy (only if a 3D front end is ever wanted).

## Open follow-ups
Read the licences of FLoRa, agopencollar-core and moveHMM; check Renode's nRF52840 + SX1262 support; search CoMSES Net
for a reusable grazing model.
