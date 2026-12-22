# Cold Read: Fencecraft (OW-14, 2026-12-22)

**Verdict:** A newcomer gets the right core picture (software-complete cattle virtual-fence sim + ordered, untested pulse board), but contradicting order status text within the same files—and a live-VPS key note inside public `PLAN.md`—undermine trust until cleaned up.

**Commit:** `6f258d8` · **Reviewer:** Fresh Gemini research subagent (no prior context)

**Files read (8, started at `README.md`):** `README.md`, `PLAN.md`, `ROADMAP.md`, `hardware/stimulus/README.md`, `hardware/stimulus/STATE.md`, `docs/decisions.md`, `CONTRIBUTING.md`, `docs/README.md`. No `docs/history/` or dated audits read.

## 1. What I believe this project is
Fencecraft is an open-source (GPL-3.0-or-later) virtual-fence GPS collar system for **cattle**, designed as a buy-once alternative to subscription collars (Nofence, Halter, Vence). Each collar holds its own geofence and decides cues locally on-device (rising tone first, then a capped high-voltage pulse if the cow keeps walking out); the radio is never in the cue loop and cannot command a pulse over the air. LoRa (US 915 MHz) moves status, alerts, and fence updates between collars and a base station, which forwards to a self-hostable engine (PostgreSQL/PostGIS) and a phone PWA. Right now it is a **software-complete simulated ranch + an ordered-but-untested high-voltage pulse board**.

## 2. Built and working today vs planned / ordered / unproven

**Actually built and working (software/sim):**
- Live demo & website: simulated 30-cow ranch at `demo.fencecraft.flyboybyte.com` (`/mine` sandboxes), rancher website, manual, system map.
- Ranch app & engine: map, paddocks (KML/KMZ/GeoJSON import), rotations/lanes, guided moves, strip grazing, groups, spare-collar swaps, herd/chute-day records, ntfy + web push alerts (web push not yet tried on a real phone), history, heat map, exports.
- Collar firmware core (C++17): geofence, warning state machine, hard limits, radio protocol. Host-tested and runs in sim; builds for Seeed Wio Tracker L1 and (bench-only) Heltec T096 under Zephyr.
- Base agent software: Python Pi agent tested against sim; portable C++ `base_agent`/`base_host` runs in Zephyr `native_sim`; `firmware/base_esp32/` builds.
- Herd simulator: fitted to 17,553 days of USDA collar data (fence behavior still off target).
- Android phone collar app (0.3.0): released on GitHub, not yet installed on a phone.

**Ordered, waiting on hardware:**
- Pulse board v1 (file letter B, 68 × 60 mm): ordered from JLCPCB on 2026-12-15 (5 assembled, $228.38); placement check approved 2026-12-21, in production. **Never built or powered on.**
- Dev boards: 1× Wio Tracker L1 and 1× Heltec Mesh Node T096 ordered 2026-12-15.

**Planned / unchosen / unproven:**
- Output transformer (T2), whole collar enclosure/strap/electrodes/solar clamp, collar power budget & range, final remote-base hardware (LILYGO not yet bought), cue behavior beyond basic boundary (parked interim), bench/field/animal/rancher tests (zero).

## 3. Top 5 confusions, stale lines, and contradictions (READ)

1. **Contradiction — Is pulse board v1 ordered or not?**
   - Ordered/in production: `README.md:54`, `PLAN.md:52`, `ROADMAP.md:23`, `hardware/stimulus/STATE.md:3`.
   - Not ordered / waiting on order: `README.md:6` (badge: "released"), `README.md:142-143`, `hardware/stimulus/README.md:5` and `:41`, `hardware/stimulus/STATE.md:9`, `:19`, `:24`.
   - Stale mid-step in `PLAN.md`: `:39` says "still preparing data, with nothing to confirm yet," while `:52` says placement approved 2026-12-21.

2. **Contradiction — Are the Wio L1 and Heltec T096 bought, or still to buy?**
   - `PLAN.md:27` and `:59` say "ordered 2026-12-15 (owner)."
   - `README.md:59` says "are being bought."
   - `PLAN.md:55` still says "Buy a Wio Tracker L1 with it" and `:58` says "repeat the day he pays."

3. **Stale/conflicting hardware details (`README.md` vs `hardware/stimulus/`):**
   - Pulse energy: `README.md:100` says `1 J stored`, while `hardware/stimulus/README.md:3-5` says `~0.73 J stored`. `hardware/stimulus/STATE.md:30-31` shows ~1 J is the worst-case ceiling (0.98 J at 345 V / +10% C) and 0.73 J is nominal at 312 V.
   - Pinmap status: `hardware/stimulus/README.md:54-55` says `(HIT and the Wio pads still to add)`, while `hardware/stimulus/STATE.md:51-52` says they are in `pinmap.csv` since 2026-12-11.
   - Check provenance: `hardware/stimulus/STATE.md:105` cites `33b943a`, while `:4-5` says v1 released at `d5a124e`.

4. **Too many base architectures with no clear canonical plan:**
   - `README.md:24` & `:79` pitch Raspberry Pi; `:102` pitches cellular-connected base; `:52` lists three implementations (Pi Python, Zephyr `base_host/`, `base_esp32/` LTE); `PLAN.md:28-38` adds Wio UART + nRF52840/BG95 *and* LILYGO T-SIM7670G S3; `docs/decisions.md:56` still lists `#2, 18 | LoRa to a Raspberry Pi base | CHOSEN`.

5. **Dated headers, leftover status text, and a public ops leak:**
   - `PLAN.md:166-170` footer is still `## Last session (2026-12-15)` telling you to approve JLC's placement check (already done 2026-12-21).
   - `ROADMAP.md:3` and `:19` are dated `2026-12-11` despite `2026-12-15` edits.
   - **`PLAN.md:128` exposes a live-VPS ops note (`old Spaceship key in /root/dns-filter-retired-20261124.tgz is unrevoked`) in a public planning doc.**
   - `README.md:115` clones `fencecraft`, while code paths still say `open-pasture`.

## 4. One concrete suggestion
Keep **one** "Where this stands today" box at the top of `README.md` (4 lines: *Software demo live* · *Pulse board v1 ordered Dec 15, in production, untested* · *Wio L1 + T096 ordered Dec 15* · *Not started: T2, enclosure, field/cow tests*), and strip conflicting pre-order prose out of `hardware/stimulus/README.md`, `STATE.md`, and `PLAN.md` item 1 the moment an order is placed.

## Triage (filled in by the owner or his agent)
| Item | Status | Where it went / why |
|---|---|---|
| 1. Contradictory v1 order status | done | README, stimulus README, STATE and PLAN say ordered and in production |
| 2. Contradictory Wio/T096 order status | done | same pass |
| 3. Energy (0.73 J vs 1 J) & pinmap drift | done | ~0.73 J stored, 1 J ceiling; pinmap line fixed |
| 4. Unclear canonical base architecture | done | decision row 2 says the Pi is the house base and the remote base is open |
| 5. Public ops note (`PLAN.md:128`) & stale headers | done | server note removed from PLAN; old "last session" and "week of" sections removed; ROADMAP dated |
