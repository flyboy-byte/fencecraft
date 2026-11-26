# Research notes (as of 2026-11-26)

## Commercial systems
| Vendor | Species | Connectivity | Notes |
|---|---|---|---|
| Halter | Cattle | LoRaWAN towers | Directional audio, then low-level pulse, vibration for feed prompts. Tower purchase plus per-head subscription. Marketing claims unverified. |
| Nofence | Cattle, sheep, goats | Cellular | Only vendor with collars for all three. Rising-pitch audio scale, pulse if the animal keeps going. Solar. |
| Vence (Merck) | Cattle | Base stations | Designed for larger pastures. |
| eShepherd (Gallagher) | Cattle | Cellular or base station | Segment limits. |
| Monil | Cattle, sheep | 4G cellular | Top-mounted solar collar, 3-7 day learning period, 6-collar minimum, satellite and Bluetooth relay planned for 2027. Pricing by quote. |

Observed in the field: some people we know (not immediate family) use commercial systems, including Monil. See validation.md.

## Open-source and DIY prior art
- AgOpenCollar (open hardware and firmware, dashboard)
- OpenFence (GPL v3, GPS livestock fencing, collar boards built)
- MUUU! livestock collar (LoRa, GPS, vitals; CC BY-NC-SA, reference only)
- LoRa GPS virtual fence demos (Hackster)
- SenseCAP T1000 cattle and sheep tracking demos
- Meshtastic herd tracking reports (community)

## Dog-collar control projects (stimulus-side reference)
- remoshock, sd400 (Go/Raspberry Pi remote), CrashOverride85/collar, Shockies (ESP32), protocol write-ups. These replace remotes. They do not provide GPS-triggered autonomous operation.

## Regulatory
- US Meshtastic operates 902-928 MHz under Part 15. Common limit cited: up to 1 W with antenna gain at or below 6 dBi.
- Reports say default Meshtastic and MeshCore configurations may not comply with the actual FCC rules. Selling a product requires certification.
- Action: engage a test lab early. Consider a certified radio module.

## Patents and litigation
- Pet virtual-fence collars have active patent litigation (Halo vs SpotOn).
- An older case concerned a collar receiver battery pack patent.
- Action: freedom-to-operate review before commercial release.

## Animal welfare
- Australian government welfare review: safeguards are far more developed for cattle than sheep.
- Nofence guidance emphasizes predictable audio cues and stopping the cue when the animal turns.
- University extension guidance: avoid placing fences or boundary zones near gates, water and critical infrastructure because of GPS error and learned avoidance.

## Sources
- Halter: halterhq.com/en-us/articles/virtual-fencing-for-cattle
- Monil: monil.com/us
- Nofence user guide (audio cue): manula.com Nofence master user guide
- Arizona Extension "Foundations of Virtual Fencing" series
- NRCS virtual fence fact sheet (2025)
- Australian Dept of Agriculture welfare literature review
- Hackaday: FCC ISM rules and LoRa mesh (2026-09-17)
- Repos: codeberg.org/agopencollar/agopencollar-core, hackaday.io/project/10725, hackster.io/JuanVi/muuu-livestock-smart-collar-70614e
