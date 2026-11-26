# Decision log

Status values: LOCKED, OPEN, PARKED. Update as we decide. Include date and who decided.

| # | Decision | Status | Notes |
|---|---|---|---|
| 1 | FOSS end goal | LOCKED (2026-11-26, flyboy-byte) | Commercial use must be permitted |
| 2 | Radio base: LoRa | LOCKED (2026-11-26, flyboy-byte) | Own protocol, not Meshtastic (see #22) |
| 3 | Collar includes GPS, audio, sensors, stimulus, solar plus small cell | LOCKED (2026-11-26, flyboy-byte) | Stimulus timing still OPEN |
| 4 | Fence logic runs on the collar | LOCKED (2026-11-26, design rule) | Mesh is not in the cue loop |
| 5 | First species | LOCKED (2026-11-26, flyboy-byte): both sheep and cattle | Owner can test on either. Two collar variants, shared electronics and firmware |
| 6 | v1 stimulus scope | LOCKED (2026-11-26, flyboy-byte): plan for audio and pulse | Design, hardware and firmware include both. Real pulse from Phase 1 (see #14); audio-only sessions on animals come before pulse sessions |
| 7 | Meshtastic fork vs compatible layer vs stock | SUPERSEDED by #22 | |
| 8 | Business model priority | LOCKED (2026-11-26, flyboy-byte): certified hardware kits and hosted service | Install/support and grants not prioritized now (parked, may still help fund pilots) |
| 9 | Licenses (hardware, firmware, server) | PARKED (2026-11-26, flyboy-byte): decide later | Repo stays private with no license (all rights reserved by default). Revisit before any public release or outside contributions. Candidates: CERN-OHL-S, GPL-3, AGPL |
| 10 | Product name | OPEN | "Open Pasture" is a working name but collides with github.com/codybmenefee/openPasture (Apache-2.0 grazing tool). Rename before public release |
| 11 | Budget, time commitment, test animals access | PARTLY LOCKED (2026-11-26, flyboy-byte) | Phase 1 prototype budget under $500. Can test on both sheep and cattle at any time. Time commitment OPEN (owner unsure) |
| 12 | Collaborator sidewinderzz | DONE (2026-11-26, flyboy-byte): invite sent | Not tracked further |
| 13 | Phase 1 kit | LOCKED (2026-11-26, flyboy-byte): cheapest viable kit | ~$407 T-Beam kit rejected as too expensive. Heltec Wireless Tracker based kit, ~$215 |
| 14 | Real pulse in Phase 1 | LOCKED (2026-11-26, flyboy-byte): yes | No 433 MHz triggering (owner, 2026-11-26). Main path (owner, 2026-11-26): purpose-built livestock stimulus/control system designed for sheep and cattle. Dog-collar hardwire hack is optional, only as a quick bench proof of concept |
| 15 | Firmware author | LOCKED (2026-11-26, flyboy-byte): Logan with Claude's help | |
| 16 | Target region | LOCKED (2026-11-26, flyboy-byte): Texas and New Mexico at most | |
| 17 | Regulatory effort | LOCKED (2026-11-26, flyboy-byte): minimal | Personal use and selling to friends only for now. Revisit regulations only if selling beyond that. Basic safety and welfare limits stay in the design regardless |
| 18 | Base station | LOCKED (2026-11-26, flyboy-byte): Raspberry Pi 4/5 + LoRa HAT + meshtasticd | Backhaul via home internet, Starlink or LTE. Pi model and power source OPEN |
| 19 | Collar board family | LOCKED (2026-11-26, flyboy-byte): small MCU + LoRa + GPS boards (LilyGO style) | Prefer on-board GPS and an FCC grant. Exact board OPEN |
| 20 | Repo purpose for now | LOCKED (2026-11-26, flyboy-byte): lock idea, context and spec | Building happens later on owner's machines; shipping/delivery not considered until more is locked |
| 21 | Spec document | LOCKED (2026-11-26): SPEC.md v0.1 is the single summary of the system | Update SPEC.md when decisions change |
| 22 | Firmware | LOCKED (2026-11-26, flyboy-byte): our own firmware and radio protocol | Not Meshtastic. Specs: firmware-spec.md, protocol-spec.md |
| 23 | Firmware toolchain | DEFAULT (2026-11-26, proposed): PlatformIO + Arduino + RadioLib, C++17, host unit tests | One codebase for ESP32-S3 and nRF52840 |
| 24 | Topology | DEFAULT (2026-11-26, proposed): star around base + max 1-2 repeater hops, time-slotted uplinks | No mesh flooding |
| 25 | Security | DEFAULT (2026-11-26, proposed): per-ranch AES-128-CCM, replay protection; pulse never commanded over the air | |
| 26 | Base radio | DEFAULT (2026-11-26, proposed): LoRa board in base mode on USB serial to the Pi | SPI HAT optional later |
| 27 | Backend stack | DEFAULT (2026-11-26, proposed): Postgres + PostGIS + TimescaleDB, FastAPI, Python ingest, PWA, Docker Compose | data-model.md |
| 28 | Repo layout | LOCKED (2026-11-26): firmware/, base/, server/, app/, hardware/, tools/, docs/ | |
| 29 | Reuse first | LOCKED (2026-11-26, flyboy-byte): don't reinvent the wheel | Before building any part, check docs/prior-art-github.md and reuse or integrate existing open projects where licenses allow. Build our own only where nothing fits (e.g. collar firmware, stimulus stage) |
