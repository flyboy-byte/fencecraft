# Decision log

**Nothing here is locked.** Every row is the current answer and can change. To change one, edit the row, keep the old
text struck through or in Notes, and write **why** with a date. Owner direction (2026-11-26): keep nothing locked in,
and make each decision say why.

**Status values**
| Status | Meaning |
|---|---|
| CHOSEN (owner) | The owner's current choice. Build on it. Change it only with the owner and a dated why |
| LEANING (owner) | The owner's direction, said as an idea, not a final choice |
| PROPOSED (Claude) | Claude's suggestion. Build on it if useful, drop it freely, never cite it as the owner's choice |
| OPEN | Not decided |
| PARKED | Deliberately left for later |
| SUPERSEDED / DONE | Replaced, or finished |

**Why column:** *(owner)* = the owner's stated reason; *(inferred)* = Claude's reading of the docs, not the owner's words;
*not recorded* = ask the owner if it matters.

| # | Decision | Status | Why | Notes |
|---|---|---|---|---|
| 1 | FOSS end goal, commercial use allowed | CHOSEN (owner, 2026-11-26) | *(inferred)* Openness, repairability and trust are the project's principles (README) | |
| 2 | Radio base: LoRa | CHOSEN (owner, 2026-11-26) | *(inferred)* Works without cell service or towers (README principle) | Own protocol (#22) |
| 3 | Collar has GPS, audio, sensors, stimulus, solar + small cell | CHOSEN (owner, 2026-11-26) | *(inferred)* Parity with commercial collars (features.md) | |
| 4 | Fence logic runs on the collar | CHOSEN (design rule, 2026-11-26; who: not recorded) | *(inferred)* The animal must be fenced even when the radio, base or internet is down | Radio never in the cue loop |
| 5 | Species: sheep and cattle from the start | CHOSEN (owner, 2026-11-26) | *(owner)* Can test on either at any time | Two variants, shared electronics and firmware |
| 6 | v1 stimulus: audio and pulse | CHOSEN (owner, 2026-11-26) | *(owner)* Wants a real pulse, not audio only | Audio-only animal sessions before pulse sessions |
| 7 | Meshtastic fork vs layer vs stock | SUPERSEDED by #22 | | |
| 8 | Business model: hardware kits + hosted service | CHOSEN (owner, 2026-11-26) | not recorded | Install/support and grants parked |
| 9 | Licences | PARKED (owner, 2026-11-26) | *(owner)* Private for now; decide before any public release | Candidates: CERN-OHL-S, GPL-3, AGPL |
| 10 | Product name | OPEN | *(recorded)* "Open Pasture" collides with codybmenefee/openPasture (Apache-2.0) | Rename before going public |
| 11 | Phase 1 budget under $500; test animals available; time commitment open | CHOSEN in part (owner, 2026-11-26) | *(owner)* Budget-sensitive; owner unsure of time | |
| 12 | Collaborator invite | DONE (owner, 2026-11-26) | | Not tracked further |
| 13 | Phase 1 kit: cheapest viable; ~$407 T-Beam kit rejected | CHOSEN (owner, 2026-11-26) | *(owner)* First kit too expensive | The Heltec board was Claude's pick, wrongly recorded as the owner's (corrected). Board OPEN: hardware-options.md |
| 14 | Real pulse in Phase 1; no 433 MHz triggering; purpose-built livestock stage | CHOSEN (owner, 2026-11-26) | *(owner)* Wants a real pulse now, designed for large animals, not a triggered dog collar | Dog-collar hack only as an optional bench proof |
| 15 | Firmware author: owner with Claude's help | CHOSEN (owner, 2026-11-26) | | |
| 16 | Region: Texas and New Mexico | CHOSEN (owner, 2026-11-26) | *(owner)* Own operation, family and friends | |
| 17 | Regulatory effort: minimal for now | CHOSEN (owner, 2026-11-26) | *(owner)* Personal use and friends only; revisit if selling wider | Basic safety and welfare limits stay regardless |
| 18 | Base station on a Raspberry Pi (Pi 4 on hand) | CHOSEN (owner, 2026-11-26) | *(owner)* Has a Pi 4 | Radio side per #22/#26. Antenna-site power OPEN |
| 19 | Collar board family: small MCU + LoRa + GPS boards | CHOSEN (owner, 2026-11-26) | *(owner)* On-board GPS, FCC grant preferred | Exact board OPEN |
| 20 | Repo purpose: idea, context and spec first | CHOSEN (owner, 2026-11-26) | *(owner)* Build later on the owner's machines | |
| 21 | SPEC.md is the one-page summary | CHOSEN (2026-11-26; who: not recorded) | *(inferred)* One place to read, so docs don't drift | |
| 22 | Own firmware and radio protocol, not Meshtastic | CHOSEN (owner, 2026-11-26) | *(inferred)* Meshtastic airtime and flooding don't scale to a herd (mesh-limits.md); tiny fixed packets and authenticated commands | firmware-spec.md, protocol-spec.md |
| 23 | Firmware toolchain: PlatformIO + Arduino + RadioLib, C++17, host tests | PROPOSED (Claude, 2026-11-26) | *(inferred)* One codebase for ESP32 and nRF52; RadioLib covers the SX1262 on both | |
| 24 | Topology: star + 1-2 repeater hops, slotted uplinks | PROPOSED (Claude, 2026-11-26) | *(inferred)* Predictable airtime; no flooding | |
| 25 | Security: AES-128-CCM, replay protection, pulse never commanded over the air | PROPOSED (Claude, 2026-11-26) | *(inferred)* A neighbour must never move a fence or fire a pulse | Refined by #38 |
| 26 | Base radio: LoRa board on USB serial to the Pi | PROPOSED (Claude, 2026-11-26) | *(inferred)* Same board and firmware as the collar; no HAT driver work | |
| 27 | Backend: one Python engine, Postgres + PostGIS (no TimescaleDB, no MQTT), PWA, Docker Compose | PROPOSED (Claude, 2026-11-26) | Owner: design the engine to "run fast on a pi"; official PostGIS/Timescale images are amd64-only and the data is small | backend-engine.md |
| 28 | Repo layout: firmware/, base/, server/, app/, hardware/, tools/, docs/ | CHOSEN (2026-11-26; who: not recorded) | *(inferred)* One folder per layer | |
| 29 | Reuse first | CHOSEN (owner, 2026-11-26) | *(owner)* "Don't reinvent the wheel" | Check prior-art-github.md; watch licences |
| 30 | Compile-time floors on OTA values (audio ≥ 5 s, zone ≥ 5 m) | PROPOSED (Claude, gap audit G2) | A 0 s audio scale would pulse with no warning | |
| 31 | Escalation: zones 1-2 end in a pulse, zone 3 in ESCAPED; distance backstop | PROPOSED (Claude, G3-G4) | Made the pulse cap (2) and zone count (3) agree; "zone" was undefined | |
| 32 | Heading-outward filter; a standing animal is never pulsed | PROPOSED (Claude, G5) | GPS jitter looks like movement | |
| 33 | 1 Hz GPS near fences; scale length tied to zone width | PROPOSED (Claude, G6-G7) | 30 s fixes let a trotting cow clear the zone | |
| 34 | OUTSIDE_ON_ACTIVATION state; server-side fence validation | PROPOSED (Claude, G8, G21) | Moving a fence onto an animal must never cue it; bad polygons must never reach a collar | |
| 35 | Pulse counters: rolling 24 h, persisted | PROPOSED (Claude, G9) | A reset loop could zero the daily count | |
| 36 | Stim stage hardware safety (edge fire, ARM/FIRE, rate limit, energy by C and V) | PROPOSED (Claude, G10) | Stuck pins and boot glitches must not fire | Detailed in hardware/stimulus/DESIGN.md |
| 37 | Battery temperature limits | PROPOSED (Claude, G11) | Li-ion in a sealed pod in TX/NM sun | |
| 38 | 32-bit persisted frame counter; per-collar keys | PROPOSED (Claude, G12-G13) | Nonce reuse breaks CCM; one shared key exposes the herd if a collar is lost | |
| 39 | Timestamps in STATUS/EVENT; flash event queue | PROPOSED (Claude, G14-G15) | Welfare log needs event time; escape alerts happen out of range | |
| 40 | Burst fence download; collars switch on their own clock | PROPOSED (Claude, G16) | ~70 min per collar otherwise; moves must land together | |
| 41 | Base radio holds keys and downlink queues | PROPOSED (Claude, G17) | The 1 s downlink window is too short for a USB round trip | |
| 42 | Alert table + ntfy; missing tables added | PROPOSED (Claude, G19-G20) | No alert path existed; coverage and config acks need data | |
| 43 | Stimulus topology: SCR capacitor discharge, fence-charger style, dialed back, with the §8 trigger | LEANING (owner, 2026-11-26) | *(owner)* "The SCR powered fence charger is easy, we just do that and dial it back. Control and trigger has to be perfect." | Owner: "not locking that in, just proposing" → "open, but good" → "lean hard scr and cap with the discussed trigger"; detailed design delegated to Claude (PROPOSED): hardware/stimulus/DESIGN.md |
| 44 | Where the engine runs: Pi or server | CHOSEN (owner, 2026-11-26): either | *(owner)* "Either pi or server. It don't matter" | So the stack must run unchanged on both |
| 45 | Outbound-only ranch links; cloud front + Pi base agent by default | PROPOSED (Claude, 2026-11-26) | *(owner's point)* Starlink can't port-forward and users need a forward-facing app | system-integration.md §5 |
| 46 | Collar layout (chains vs side electrodes vs split pods) | OPEN, deferred (owner, 2026-11-26) | *(owner)* "Don't need to lock in the collar design until we designed the box"; the box is "a long ways from now" | Monil uses one electrode each side, pulse across the neck (owner's family) |
| 47 | Cost target ~$100 per collar | CHOSEN (owner, 2026-11-26) as a goal | *(owner)* "Design it as cheaply as possible" | Estimate: ~$102 at 5, ~$74 at ~50 (hardware-options.md) |
| 48 | Perfboard first for the pulse stage | LEANING (owner, 2026-11-26) | *(owner)* "Perf first is not a bad idea" | hardware/stimulus/SCOPE.md §5 |
| 49 | Project order: (1) firmware core + simulator harness with GPS, fake cows, backend in the loop, long VPS runs; (2) full pulse board design, order 1-2, bench test, go/no-go. Real-hardware power and accuracy after | CHOSEN (owner, 2026-11-26) | *(owner)* "Code is cheap and easy"; the shocker is the hardest part and decides the project | ROADMAP.md Scale 0; docs/sim/simulator.md. #48 perfboard-first becomes optional |
| 50 | Go/no-go for the whole project: the shocker must work and be profitable | CHOSEN (owner, 2026-11-26) | *(owner)* "We'll only move forward on the whole project if the shocking board works and is profitable" | Exact criteria PROPOSED (Claude) in ROADMAP.md Order 2; owner to set them before the boards arrive |
| 51 | Firmware framework: Zephyr instead of Arduino (revises #23) | PROPOSED (Claude, 2026-11-26) | Zephyr has a host build (native_sim), Renode support for the real nRF52840 binary, an SX126x driver and a Wio Tracker L1 board file; Arduino has none of the sim story | docs/sim/simulator.md §1. Owner's call |
| 52 | Simulator has two modes: fast, and a live real-time run left going for a day or two with normal cow movement, watched on a web page on the laptop | CHOSEN (owner, 2026-11-26) | *(owner)* "The fast one your doing, and the one I can let run for a day or 2 with normal cow movement, and a website on the laptop for visuals" | sim/README.md |
| 53 | Later: put the sim on the VPS with a TWA web app for it | LEANING (owner, 2026-11-26) | not recorded | Owner's words: "We could even possibly later design the sim to go on the boat with like a twa web app" ("boat" read as the VPS: Claude's reading of a likely transcription slip) |
| 54 | How the collar processes movement (including whether to slow GPS near a fence while still) | OPEN, deferred (owner, 2026-11-26) | *(owner)* "We'll have to figure out how we process movement at some point. IDK if now" | Sim: battery use is nearly all GPS, much of it near-fence cows barely moving (HANDOFF.md). Claude's gating idea is only a proposal; real accelerometer data would be needed. Strategies tried so far, as info only: docs/sim/movement-strategies.md |
| 55 | Build the base agent, engine and ranch app now, driven by the simulator | CHOSEN (owner, 2026-11-27) | *(owner)* "Sure let's keep building this all out fully" | Supersedes the same day's "don't build yet". The technical choices inside (#27, #34, #42, #45 and docs/design/engine.md) are still PROPOSED |
| 56 | Complete the simulator first, before the VPS deploy and the pulse board | CHOSEN (owner, 2026-11-27) | not recorded | Owner's words: "we're going to complete the simulator first". What "complete" covers is not defined yet; Claude's proposed list is in HANDOFF.md. Refines the order in #49 and the plan that followed #55 |
| 57 | Take the simulator to the extreme, starting with an over-engineered cow behaviour model | CHOSEN (owner, 2026-11-27) | not recorded | Owner's words: "What I want with this is now to take it to the extreme. First we dial cow behavior to a over engineered level". Replaces the earlier "cows only need to be believable enough" framing. Design and targets (PROPOSED, Claude): docs/sim/cow-model.md |
| 58 | Build it all out as a full ranch sim with geofencing, a public demo on the owner's VPS where the cows live; app (PWA + TWA) built from there; anyone can use it; no commitment to hardware | CHOSEN (owner, 2026-11-27) | *(owner)* "Going to almost gamify this" | Owner's words: "the idea now is fully build it all out, there's no commitment to hardware, we basically build a full ranch sim that has geofencing, and the finished product is on my vps almost as a demo ... anyone can load it up, move fences, deploy cows to different parts of pasture. ... and the cows just live there". Pauses the hardware path (#49 order 2, #50); nothing in it is cancelled. Builds on #53, #56, #57 |
| 59 | Who owns what in the demo: first one fully public ranch anyone can edit, with visitor IPs logged; per-visitor ranches only if strangers start using it | CHOSEN (owner, 2026-11-27) | *(owner)* "Fully public editable version first, we could log visitors from ips ig, then if anyone besides me that I don't tell about it, we'll go the full route" | Replaces the same day's OPEN row (Claude had proposed a watch-only home ranch plus private ranches). "The full route" read as per-browser ranches (Claude's reading). How long IPs are kept: not decided |
| 60 | The sim supports all cattle classes: dry cows, cow-calf pairs and yearlings | CHOSEN (owner, 2026-11-27) | not recorded | Owner's words: "Idk. I want to support all". How each class differs, and that calves wear no collar by default, are Claude's proposals (docs/sim/cow-model.md) |
| 61 | Calves never wear collars; animals a yearling or older can | CHOSEN (owner, 2026-11-27) | *(owner)* "it's just not worth it" | Owner's words: "Cavs will never have colars, it's just not worth it but a yearling or older mine" (owner then corrected "mine": "Might*"). The sim already does this. Settles the calf default in #60 |
| 62 | Add breeding states (heat, close to calving, calving, fresh) to the sim cows, with heat and calving alerts in the engine; targets from papers until real data | PROPOSED (Claude, 2026-11-27) | *(inferred)* owner asked for calving and heat data and said "decide how to use that and make it useful" | Targets docs/sim/cow-model.md §4F. Order: after the real-data fit (§4E). No open data found; authors would need asking (owner's call). |
| 63 | A sensor and control network on the same LoRa network: water level, rain gauges, gate control and similar | LEANING (owner, 2026-11-27) | Owner: if this becomes a business and gets deployed, the LoRa network is already there, so sensing modules for water, remote gate control and rain gauges are a short step; the real design is a separate job, he wants it recorded as an idea | Idea only, after the collar path. Scope check and open questions (own protocol vs LoRaWAN, gate-control safety) in docs/scope/lora-network-scope.md section 5 |
| 64 | Keep the real-time public demo; add a **sandbox** where a visitor changes everything (speed included), with separate herds and fences per visitor, and scope accounts there | LEANING (owner, 2026-11-28) | *(owner)* a speed slider on the shared real-time ranch would change it for everyone (Claude's point); owner: "If not speed up, then we keep a real time demo, and a sandbox, sandbox can change everything, and sandbox is where we scope and add the whole element of accounts and separate herds and fences" | Who owns a sandbox: per IP or link OPEN (owner: "preferably ip idk"; Claude recommends a link, PROPOSED). Options and costs: docs/scope/sandbox-scope.md |
| 65 | A sandbox belongs to a **browser id**: a random id made on first visit and kept in that browser | CHOSEN (owner, 2026-11-28) | not recorded | Owner's answer to #64's "IP or link": "Browser id". The IP is used only for limits (new sandboxes per day), PROPOSED. Clearing site data or another device starts a new sandbox; a "copy my sandbox link" to move it is a Claude idea, not decided. docs/scope/sandbox-scope.md §3 |
| 66 | The sandbox is the next chapter: scope it fully now, build later | CHOSEN (owner, 2026-11-28) | *(owner)* "This imo is the next page in this" | Owner on S1 vs S3: "Nah it's not a big deal". Full scope with Claude's recommended design (a Postgres schema per ranch, one sandbox runner, phases P1-P5): docs/scope/sandbox-scope.md (PROPOSED) |
| 67 | The sandbox is for anyone who finds the site, on the **same subdomain** as the live ranch (`/mine`) | CHOSEN (owner, 2026-11-28) | *(owner)* "sandbox is for any user who finds it and wants to experiment with it. it should be the same subdomain" | docs/scope/sandbox-scope.md §4.1 |
| 68 | The sandbox exposes only the settings that tune it toward matching commercial geofencing systems and their apps, not all 150 knobs | CHOSEN (owner, 2026-11-28) | *(owner)* "all the knobs dont need to be exposed. just parts that would tune it so that we could attempt to match commerical geofencing apps and their ui's" | Proposed list of ~10 settings (Claude): sandbox-scope.md §3a. No vendor names in the public page (PROPOSED) |
| 69 | No owner/admin login on the public demo; owner tasks (feedback, visitors) over ssh; the login stays in code for real ranches | PROPOSED (Claude, 2026-11-28) | Owner: "honestly idk why we need admin and owner login". Claude: on the demo it only reads feedback and visitors and changes live collar settings, all doable over ssh | Owner to confirm; then hide the login button in public mode. sandbox-scope.md §4.4 |
