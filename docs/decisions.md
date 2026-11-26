# Decision log

Status values: LOCKED (owner said so; only these carry `flyboy-byte`), PROPOSED (Claude's suggestion, not reviewed by the owner: build on it if useful, drop or change it freely, never cite it as the owner's decision), OPEN, PARKED, SUPERSEDED, DONE.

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
| 13 | Phase 1 kit | LOCKED (2026-11-26, flyboy-byte): cheapest viable kit; ~$407 T-Beam kit rejected as too expensive | Board choice is NOT decided. The Heltec Wireless Tracker kit was Claude's pick, wrongly recorded here as the owner's (corrected 2026-11-26, owner). Board: OPEN, see docs/hardware-options.md |
| 14 | Real pulse in Phase 1 | LOCKED (2026-11-26, flyboy-byte): yes | No 433 MHz triggering (owner, 2026-11-26). Main path (owner, 2026-11-26): purpose-built livestock stimulus/control system designed for sheep and cattle. Dog-collar hardwire hack is optional, only as a quick bench proof of concept |
| 15 | Firmware author | LOCKED (2026-11-26, flyboy-byte): Logan with Claude's help | |
| 16 | Target region | LOCKED (2026-11-26, flyboy-byte): Texas and New Mexico at most | |
| 17 | Regulatory effort | LOCKED (2026-11-26, flyboy-byte): minimal | Personal use and selling to friends only for now. Revisit regulations only if selling beyond that. Basic safety and welfare limits stay in the design regardless |
| 18 | Base station | LOCKED (2026-11-26, flyboy-byte): Raspberry Pi base station. Owner has a Pi 4 on hand (stated 2026-11-26), so the base uses it. Base power at the antenna site OPEN | Radio side superseded by #22/#26: own firmware on a USB base-radio board, not a HAT + meshtasticd (fixed 2026-11-26). Backhaul via home internet, Starlink or LTE. Pi model and power source OPEN |
| 19 | Collar board family | LOCKED (2026-11-26, flyboy-byte): small MCU + LoRa + GPS boards (LilyGO style) | Prefer on-board GPS and an FCC grant. Exact board OPEN |
| 20 | Repo purpose for now | LOCKED (2026-11-26, flyboy-byte): lock idea, context and spec | Building happens later on owner's machines; shipping/delivery not considered until more is locked |
| 21 | Spec document | LOCKED (2026-11-26): SPEC.md v0.1 is the single summary of the system | Update SPEC.md when decisions change |
| 22 | Firmware | LOCKED (2026-11-26, flyboy-byte): our own firmware and radio protocol | Not Meshtastic. Specs: firmware-spec.md, protocol-spec.md |
| 23 | Firmware toolchain | PROPOSED (Claude, 2026-11-26): PlatformIO + Arduino + RadioLib, C++17, host unit tests | One codebase for ESP32-S3 and nRF52840 |
| 24 | Topology | PROPOSED (Claude, 2026-11-26): star around base + max 1-2 repeater hops, time-slotted uplinks | No mesh flooding |
| 25 | Security | PROPOSED (Claude, 2026-11-26): per-ranch AES-128-CCM, replay protection; pulse never commanded over the air | |
| 26 | Base radio | PROPOSED (Claude, 2026-11-26): LoRa board in base mode on USB serial to the Pi | SPI HAT optional later |
| 27 | Backend stack | PROPOSED (Claude, 2026-11-26): Postgres + PostGIS, FastAPI, Python ingest, PWA, Docker Compose. Revised same day: no TimescaleDB, no MQTT; one engine process; built to run fast on a Pi 4 | docs/backend-engine.md (owner: "the engine that we design around this and if it can run fast on a pi") |
| 28 | Repo layout | LOCKED (2026-11-26): firmware/, base/, server/, app/, hardware/, tools/, docs/ | |
| 29 | Reuse first | LOCKED (2026-11-26, flyboy-byte): don't reinvent the wheel | Before building any part, check docs/prior-art-github.md and reuse or integrate existing open projects where licenses allow. Build our own only where nothing fits (e.g. collar firmware, stimulus stage) |
| 30 | OTA value floors | PROPOSED (Claude, 2026-11-26, gap audit G1-G2) | Compile-time floors AUDIO_MIN_S = 5, ZONE_MIN_M = 5. Out-of-limit CONFIG rejected whole |
| 31 | Escalation and escape | PROPOSED (Claude, 2026-11-26, gap audit G3-G4) | Zone = one audio cycle. Zone 1 and 2 end in a pulse, zone 3 ends in ESCAPED (max 2 pulses/event). Backstop: ESCAPED when more than 3 x zone width outside |
| 32 | Heading-outward filter | PROPOSED (Claude, 2026-11-26, gap audit G5) | Smoothed speed >= 0.3 m/s and outward component >= 50%, 2 consecutive fixes. Stationary 10 s ends the cycle; a standing animal is never pulsed |
| 33 | Fix rate and scale length near boundary | PROPOSED (Claude, 2026-11-26, gap audit G6-G7) | 1 Hz GNSS within 3 x zone width of any edge. Server rejects scale_s x 1 m/s > zone width |
| 34 | Fence activation and validation | PROPOSED (Claude, 2026-11-26, gap audit G8, G21) | OUTSIDE_ON_ACTIVATION state (no cues until back inside). Server validates polygons (simple, <= 64 vertices, exclusions inside, min width >= 2 x zone + 5 m) and warns before moving a fence onto animals |
| 35 | Pulse counters | PROPOSED (Claude, 2026-11-26, gap audit G9) | Rolling 24 h; last 20 pulse timestamps persisted in flash and reloaded at boot |
| 36 | Stim stage hardware safety | PROPOSED (Claude, 2026-11-26, gap audit G10) | Edge/pulse-train fire (DC-stuck can't fire), separate ARM and FIRE, hardware RC rate limit >= 1 s, energy cap by C and voltage clamp, non-strapping pins pulled low, pre-fire cap-voltage check |
| 37 | Battery temperature | PROPOSED (Claude, 2026-11-26, gap audit G11) | No charge below 0 or above 45 C; SAFE above 60 C. Chemistry: see docs/hardware-options.md |
| 38 | Frame counter and keys | PROPOSED (Claude, 2026-11-26, gap audit G12-G13) | 32-bit persisted frame counter (low 16 bits on air), nonce = network ID + source ID + counter + direction. Per-collar keys derived from the ranch key; separate beacon key |
| 39 | Timestamps and event queue | PROPOSED (Claude, 2026-11-26, gap audit G14-G15) | uint32 GPS time in STATUS (28 B) and EVENT (16 B). Unacked events queued in flash (64) and resent until acked |
| 40 | Fence delivery | PROPOSED (Claude, 2026-11-26, gap audit G16) | Burst download with the `more` flag; fences carry active_from and collars switch on their own clock |
| 41 | Base radio holds keys and queues | PROPOSED (Claude, 2026-11-26, gap audit G17) | Base-radio board does crypto, ACKs and per-collar downlink queues; the Pi does all logic. Replaces "Pi does decrypt/encrypt" |
| 42 | Alerts and missing tables | PROPOSED (Claude, 2026-11-26, gap audit G19-G20) | alert table + ntfy push. Add collar_config_state, raw_log, uplink (rssi/snr/repeater) |
| 43 | Stimulus topology | OPEN. Owner's idea (2026-11-26), NOT locked: SCR capacitor-discharge, fence-charger style, dialed back | Owner floated it ("we just do that and dial it back... control and trigger has to be perfect") and then said explicitly: "I'm not locking that in. Just proposing." After the research (§9): "Open, but good" (2026-11-26). Then "lean hard scr and cap with the discussed trigger. Keep deciding best design for all of that" (2026-11-26): strong owner leaning, still not a lock; detailed choices delegated to Claude (PROPOSED) in hardware/stimulus/DESIGN.md Control/trigger design (PROPOSED, Claude) in docs/stimulus-scope.md §8 |
| 44 | Where the server runs | Owner indifferent (2026-11-26, flyboy-byte): "Either pi or server. It don't matter" | Follows from it: one Docker Compose stack that runs unchanged on the Pi 4 or a cloud server. First deployment on the Pi (Claude's default, PROPOSED). docs/system-integration.md §5 |
| 45 | No inbound connections to the ranch | PROPOSED (Claude, 2026-11-26) from the owner's point: "if it's pi and it's using starlink your screwed on port forwarding. Bc the user needs a forward facing app" | Base makes outbound links only. Default: engine on a cloud server + Pi base agent (HTTPS up, outbound WebSocket for downlinks). Self-host: full engine on the Pi behind Cloudflare Tunnel or WireGuard-to-VPS. docs/system-integration.md §5 |
