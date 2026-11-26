# Decision log

Status values: LOCKED, OPEN, PARKED. Update as we decide. Include date and who decided.

| # | Decision | Status | Notes |
|---|---|---|---|
| 1 | FOSS end goal | LOCKED (2026-11-26, flyboy-byte) | Commercial use must be permitted |
| 2 | Radio base: LoRa, Meshtastic-based mesh | LOCKED (2026-11-26, flyboy-byte) | Fork vs compatible layer still OPEN |
| 3 | Collar includes GPS, audio, sensors, stimulus, solar plus small cell | LOCKED (2026-11-26, flyboy-byte) | Stimulus timing still OPEN |
| 4 | Fence logic runs on the collar | LOCKED (2026-11-26, design rule) | Mesh is not in the cue loop |
| 5 | First species | LOCKED (2026-11-26, flyboy-byte): both sheep and cattle | Owner can test on either. Two collar variants, shared electronics and firmware |
| 6 | v1 stimulus scope | LOCKED (2026-11-26, flyboy-byte): plan for audio and pulse | Design, hardware and firmware include both. Real pulse from Phase 1 (see #14); audio-only sessions on animals come before pulse sessions |
| 7 | Meshtastic fork vs compatible layer vs stock | OPEN (owner unsure, 2026-11-26) | Proposed: start Phase 1 on stock Meshtastic to learn real limits, then decide at Phase 1 exit using airtime, power and compliance results. See mesh-limits.md |
| 8 | Business model priority | LOCKED (2026-11-26, flyboy-byte): certified hardware kits and hosted service | Install/support and grants not prioritized now (parked, may still help fund pilots) |
| 9 | Licenses (hardware, firmware, server) | PARKED (2026-11-26, flyboy-byte): decide later | Repo stays private with no license (all rights reserved by default). Revisit before any public release or outside contributions. Candidates: CERN-OHL-S, GPL-3, AGPL |
| 10 | Product name | OPEN | "Open Pasture" is a working name |
| 11 | Budget, time commitment, test animals access | PARTLY LOCKED (2026-11-26, flyboy-byte) | Phase 1 prototype budget under $500. Can test on both sheep and cattle at any time. Time commitment OPEN (owner unsure) |
| 12 | Role of collaborator sidewinderzz | OPEN (owner unsure, 2026-11-26) | GitHub invite pending, to be sent by owner |
| 13 | Phase 1 kit | LOCKED (2026-11-26, flyboy-byte): cheapest viable kit | ~$407 T-Beam kit rejected as too expensive. Heltec Wireless Tracker based kit, ~$215 |
| 14 | Real pulse in Phase 1 | LOCKED (2026-11-26, flyboy-byte): yes | No 433 MHz triggering (owner, 2026-11-26). Main path (owner, 2026-11-26): purpose-built livestock stimulus/control system designed for sheep and cattle. Dog-collar hardwire hack is optional, only as a quick bench proof of concept |
| 15 | Firmware author | LOCKED (2026-11-26, flyboy-byte): Logan with Claude's help | |
| 16 | Target region | LOCKED (2026-11-26, flyboy-byte): Texas and New Mexico at most | |
| 17 | Regulatory effort | LOCKED (2026-11-26, flyboy-byte): minimal | Personal use and selling to friends only for now. Revisit regulations only if selling beyond that. Basic safety and welfare limits stay in the design regardless |
| 18 | Base station | LOCKED (2026-11-26, flyboy-byte): Raspberry Pi 4/5 + LoRa HAT + meshtasticd | Backhaul via home internet, Starlink or LTE. Pi model and power source OPEN |
| 19 | Collar board family | LOCKED (2026-11-26, flyboy-byte): small MCU + LoRa + GPS boards (LilyGO style) | Prefer on-board GPS and an FCC grant. Exact board OPEN |
| 20 | Repo purpose for now | LOCKED (2026-11-26, flyboy-byte): lock idea, context and spec | Building happens later on owner's machines; shipping/delivery not considered until more is locked |
| 21 | Spec document | LOCKED (2026-11-26): SPEC.md v0.1 is the single summary of the system | Update SPEC.md when decisions change |
