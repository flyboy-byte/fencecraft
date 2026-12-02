# Competitor: openpasture / OpenCollar (2026-12-01)

Status: **research** (Claude, 2026-12-01). Read today: openpasture.dev (home, /opencollar, /collar/build, /notes, /about,
/pricing, /docs), github.com/open-pasture/openpasture and /opencollar, and the simulator source
(`simulation/README.md`, `simulation/collar-sim/src/*.rs`, 2,505 lines). Their claims are theirs (**REPORTED**); what
the source does is **DOCUMENTED** (read in code). The older `codybmenefee/openPasture` (Sentinel-2 forage) is archived and
"superseded by open-pasture/openpasture".

## Who and where they are
- **openpasture**, "early-stage company in the last stretch of R&D", led by Cody Menefee. Software: Rust server + web
  UI + macOS desktop app, AGPL-3.0, v0.2.2, 267 commits, last push 2026-11-30. Collar (OpenCollar): Apache-2.0 firmware,
  CERN-OHL-W hardware.
- **Collar, prototype stage:** nRF9151 (LTE-M cellular), u-blox MAX-M10S GNSS, IMU, bq24074 charger, 2 × 1.2 W panels,
  6600 mAh pack (assembled V1 said to use 2 × 26650 LiFePO4). **No stimulus hardware listed: audio cue only** (buzzer not
  yet wired, 2026-09-25). First GPS fix 2026-09-25; firmware "boots and loads a boundary"; protocol "drafted"; field test
  "not started" (2026-09-26). LoRa relay collars ("anchors" and "nodes") are in the protocol and the sim.
- **Business:** assembled collar "target $249" (not a quote); **$50 refundable reservations** taken by Stripe; first
  early-adopter batch targeted Q1 2027; software free self-hosted, hosted subscription "later, no prices". Sheep first,
  then cattle. Pitch: no leased-collar subscription.
- **App breadth beyond fencing:** daily move decisions by an LLM (Codex/Claude) or a heuristic, an MCP server,
  SMS/email alerts, and **official reports: NRCS 528, organic season, lease head-days, paddock record, welfare**.

## Their simulator (`collar-sim`), read in source
| | openpasture `collar-sim` | Fencecraft sim |
|---|---|---|
| Purpose | Fake collars that talk to their real server over the real collar protocol, to test the app | A ranch world (cows, land, weather, water) with the real collar firmware on each cow, behind a real base agent and engine |
| Cows | 4 modes: grazing (random walk with herd pull), resting, following neighbours, fleeing 20 s from the edge after a cue; a "stubborn" flag ignores 40 % of cues | Fitted to USDA steer collars; thirst, heat, shade, troughs, grass eaten and regrowing, day rhythm, calves, classes, learning the cue; scoreboard 72/81 bands |
| Collar firmware | Re-implemented in Rust (their `op-geo` geofence + cue policy, protocol slots and acks): the same logic as their firmware, not the firmware binary | The actual C++ firmware core (40 C++ tests) compiled into `libopsim` and run per cow |
| GNSS | Fix noise 1.5-4 m, 7-12 sats, ~3 % dropouts | GPS model with error, dropouts, time to first fix, hot/cold starts |
| Radio | HTTP per collar (LTE-M modelled as "it reaches the server"); LoRa anchors listed in device info only | LoRa airtime, slots, collisions, loss with distance, base store-and-forward |
| Battery | Linear 0.4 % an hour | Per-part currents, solar by sun angle and cloud, charge temperature gate |
| Time | Real time only (sleeps between fixes) | 1x to 240x, fast-forward, pause; checkpoints |
| Physical world | One wall polygon per paddock | Land boundary, internal fences and gates, troughs, shade, terrain-free grass grid |
| Faults | Fix dropouts, `--drop` | GPS spells, collar resets, base outages, pulse-board fault, muddy panel (drills) |
| Who sees it | A developer, locally (`collar-sim farm`, port 7991) | Anyone: public live ranch + a private sandbox per browser at ranch.flyboybyte.com/mine |
| Moves | **"A slow back line pushes a small herd into a corner"** is a passing test: they sweep cattle with a moving fence | Open-wait-close and guided moves; no sweep; cows choose their own way (#97) |
| Product hygiene | Excellent: simulated collars are flagged everywhere, kept out of reports and texts, refuse to run against a real farm | Sandboxes are separate schemas; the demo is labelled; no real farm exists to protect yet |

**Reading (INFERRED):** their simulator is a **protocol and app test harness** with a cartoon herd; ours is a **ranch
world** with the real firmware in it. Ours is much deeper on cows, radio, power, time and faults, and is public. Theirs
is cleaner about keeping simulated data out of real records, which we'll need once a real collar exists.

## Where each is ahead
| They are ahead | We are ahead |
|---|---|
| A physical collar prototype exists (GPS fix, boundary loaded) | The real firmware runs in the sim; pulse logic, caps and escape state tested (they have no stimulus yet) |
| Taking $50 reservations; a stated price ($249) and a batch date (Q1 2027) | A public demo anyone can use, plus own-ranch sandboxes |
| Official reports (NRCS 528, organic, lease head-days) | Paddock rotation, guided and open moves, strip grazing, groups, rest targets, history playback |
| LLM / MCP daily move advice | Cow model fitted to real collar data, with a scoreboard |
| Cellular: no base station to install | No cellular bill and no coverage needed; one base for the ranch (LoRa) |
| Sheep first (their market) | Cattle first (Texas panhandle / eastern NM, #16) |

## What to take from them (proposals)
1. **Simulated-data hygiene before the first real collar:** mark simulated collars and herds, keep them out of exports
   and reports, refuse to mix. Small now, painful later.
2. **Reports ranchers hand to someone:** NRCS 528 grazing records and lease head-days are what an EQIP or a landlord
   asks for. Our paddock stays already hold the data.
3. **Reservations as validation:** a refundable deposit page is the cheapest proof that anyone wants it (our 0
   interviews vs their paying reservations). Owner's call; money and promises are involved.
4. Don't copy: sweeping a herd with a moving back line (it presses cows; #97 and Halter's own help say no).

## Sources
openpasture.dev (home, /opencollar, /collar/build, /notes, /about, /pricing, /docs) ·
[open-pasture/openpasture](https://github.com/open-pasture/openpasture) (`simulation/`, read 2026-12-01) ·
[open-pasture/opencollar](https://github.com/open-pasture/opencollar) ·
[codybmenefee/openPasture](https://github.com/codybmenefee/openPasture) (archived).
