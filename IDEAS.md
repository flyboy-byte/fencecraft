# Idea log

Append new ideas at the bottom. Format: `- YYYY-MM-DD [area] idea`.

## 2026-11-26 (initial brain dump)
- 2026-11-26 [concept] FOSS virtual-fence collar for sheep and cattle as a possible business
- 2026-11-26 [network] LoRa Meshtastic mesh with GPS on every collar
- 2026-11-26 [collar] Audio cue module (rising or directional tones)
- 2026-11-26 [collar] Sensor package (IMU, temperature, battery and solar telemetry)
- 2026-11-26 [collar] Stimulus (pulse) module with hardware-limited output
- 2026-11-26 [power] Solar panel plus small battery for charging, no routine battery swaps
- 2026-11-26 [architecture] Run fence logic on the collar. Mesh only for telemetry, config and alerts
- 2026-11-26 [business] Money from certified hardware, support and hosting, not software licenses
- 2026-11-26 [business] Fully FOSS end goal. Avoid non-commercial licenses (e.g. CC BY-NC-SA)
- 2026-11-26 [validation] Contacts (non-immediate family) already use commercial systems, including Monil. Interview them
- 2026-11-26 [validation] Ask commercial users about containment rate, winter battery, sheep fit, subscription cost
- 2026-11-26 [differentiation] Sheep support, no subscription lock-in, works without cell service
- 2026-11-26 [differentiation] Bluetooth or mesh relay for weak coverage (Monil plans this for 2027)
- 2026-11-26 [differentiation] Self-hostable server and open API
- 2026-11-26 [prototype] Bench test first with no stimulus: GPS, mesh, buzzer, on-device fence
- 2026-11-26 [prototype] Test on a person walking a boundary before any animals
- 2026-11-26 [risk] FCC Part 15 certification and Meshtastic compliance
- 2026-11-26 [risk] Patent freedom-to-operate review for geofenced collars
- 2026-11-26 [risk] Sheep welfare data is thin. Need protocol and oversight
- 2026-11-26 [feature] Escalation and lockout logic modeled on Nofence-style audio scale
- 2026-11-26 [feature] Training mode: audio only inside a physical fence
- 2026-11-26 [feature] Heat and health alerts from activity and rumination proxies
- 2026-11-26 [feature] Rotation planning and grazing heat maps (commercial vendors plan these)
- 2026-11-26 [hardware] Evaluate nRF52840 versus ESP32-S3 with SX1262
- 2026-11-26 [hardware] LiFePO4 with NTC charge cutoff for winter
- 2026-11-26 [hardware] Capacitor bank for stimulus pulses so the GPS does not brown out
- 2026-11-26 [funding] NRCS and university partnerships, grants
- 2026-11-26 [team] Add collaborator sidewinderzz to the private repo

## 2026-11-26 (deep research pass)
- 2026-11-26 [differentiation] Sheep-first: commercial sheep options are thin (Nofence, Monil) and small-flock economics are an open funding gap (SARE project on goat producers)
- 2026-11-26 [feature] Per-animal "escape" state: after 3 audio zones, stop stimulus until the animal returns (Nofence pattern)
- 2026-11-26 [welfare] Audio-only first release could be a legitimate v1 (cuts welfare, legal and FCC-stimulus risk) while stimulus is validated
- 2026-11-26 [welfare] Hardware pulse energy cap independent of firmware; start below commercial figures (0.7 J cattle, 0.34 J sheep)
- 2026-11-26 [flock] Social effect: partial collar coverage failed in a trial. Sell collars for the whole flock, or study lead-animal strategies
- 2026-11-26 [flock] Lamb/ewe protocol; consider no collars on lambs at launch
- 2026-11-26 [mesh] Position every 5-15 min is likely enough because the fence runs on the collar
- 2026-11-26 [mesh] Purpose-built message layer with priority alerts instead of stock Meshtastic chat features
- 2026-11-26 [mesh] Solar router nodes on high ground as the "tower" equivalent, but cheap and open
- 2026-11-26 [fcc] Use a pre-certified LoRa module with modular approval to avoid intentional-radiator testing
- 2026-11-26 [ip] Defensive publication of novel features as open prior art
- 2026-11-26 [ip] FTO search on audio-then-pulse, escape-state and multi-zone escalation claims
- 2026-11-26 [funding] Ask NRCS state office whether an open-source or self-assembled system could qualify for EQIP VF payment scenarios
- 2026-11-26 [funding] SARE, NFWF, PERC, NIFA, university partnership grants for pilots
- 2026-11-26 [business] Sell flock-sized kits with install and training, price well below ~$100/animal/year subscription costs
- 2026-11-26 [business] Offer a hardware-only "no subscription" tier plus optional hosted service
- 2026-11-26 [safety] Handling-safe pulse test mode and warnings (pacemaker/ICD risk noted by Nofence)

## 2026-11-26 (Phase 1 planning)
- 2026-11-26 [prototype] Phase 1 on 3x LILYGO T-Beam Supreme + SenseCAP Solar Node P1 router, under $500
- 2026-11-26 [prototype] Simulate pulse with LED + log in Phase 1; no HV hardware until Phase 3
- 2026-11-26 [prototype] Use the T-Beam IMU for early activity/rumination data
- 2026-11-26 [prototype] Use GPS error from static test to size the boundary zone
- 2026-11-26 [hardware] Consider RAK WisBlock (nRF52840) for the low-power collar in Phase 2

## 2026-11-26 (budget revision)
- 2026-11-26 [prototype] Owner: first kit too expensive. Use Heltec Wireless Tracker V1.1 (~$33) for collars and the base node
- 2026-11-26 [stimulus] Owner wants a real pulse now: strap a cheap 433 MHz dog training collar receiver (Petrainer) on the animal and trigger it from the collar board
- 2026-11-26 [stimulus] Hard intensity cap in firmware constant; bench test with the included test bulb first
- 2026-11-26 [stimulus] Measure the dog collar's real output energy later and compare with Nofence 0.34 J sheep / 0.7 J cattle
- 2026-11-26 [sheep] Wool vs electrode contact: longer contact points or a shorn patch; daily skin checks
- 2026-11-26 [stimulus] Owner: do not trigger dog collars over 433 MHz. Hardwire a hacked receiver through an optocoupler as a proof of concept, then build our own energy-capped pulse stage
- 2026-11-26 [stimulus] Owner: build a control system designed for agriculture and large animals (sheep and cattle), not a repurposed dog collar. Dog-collar hack is optional bench PoC only
- 2026-11-26 [scope] Owner: match commercial feature set — fencing, welfare, grazing history and intensity, movement/distance, battery and device logging. See app/docs/features.md
- 2026-11-26 [regs] Publish our stimulus limits openly (most vendors don't) as a trust differentiator
- 2026-11-26 [regs] Use IEC 60335-2-76 energizer limits as the outer safety envelope; stay far below
- 2026-11-26 [regs] Market as interior/rotational fencing; require a physical perimeter in terms of use
- 2026-11-26 [regs] Customer guide: neighbor fencing agreements, keep fence along roads
- 2026-11-26 [regs] Voluntary welfare standard modeled on Australian state rules (user training, min animal age, collar weight)
- 2026-11-26 [regs] Source UN 38.3-tested cells; ship as UN3481
- 2026-11-26 [regs] Owner: keep regs minimal; TX/NM only; revisit only if selling beyond personal and friends
- 2026-11-26 [base] Pi 4/5 base station with RAK6421 HAT + meshtasticd, home internet or Starlink, store-and-forward
- 2026-11-26 [radio] Dev on cheap ESP32 boards; real collar on nRF52840 (Wio Tracker L1 / RAK4631) for battery life and existing FCC grant
- 2026-11-26 [herd] Tracking-only sealed trackers (T1000-E, WisMesh Tag) for animals that don't need a stimulus collar
- 2026-11-26 [mesh] Avoid LongFast for herds; MediumFast/ShortFast, hop limit 1-2, chatter disabled
- 2026-11-26 [backend] MQTT -> Python ingest -> Postgres/PostGIS/Timescale -> FastAPI -> PWA map; Docker Compose
- 2026-11-26 [backend] Versioned fence polygons with collar acks; scheduled fence moves run by the server
- 2026-11-26 [firmware] Owner: our own firmware and protocol, not Meshtastic
- 2026-11-26 [protocol] Time-slotted uplinks from GPS time: slot = hash(collar_id) mod N
- 2026-11-26 [security] Pulse is never commanded over the air; air can only change fences/settings within hard limits
- 2026-11-26 [base] Base radio = same LoRa board in base mode on USB serial to the Pi
- 2026-11-26 [firmware] Fence in local int32 meters vs origin; delta-encoded vertices for download
- 2026-11-26 [prior-art] AgOpenCollar (Codeberg, AGPL) uses nearly our stack: study, maybe collaborate
- 2026-11-26 [integration] OpenPasture (Sentinel-2 grazing recommendations) outputs fence geometry for VF tools: import their fences
- 2026-11-26 [name] "Open Pasture" name collides with codybmenefee/openPasture; pick a new name
- 2026-11-26 [shortcut] Traccar protocol decoder for our collars = maps/alerts/reports early
- 2026-11-26 [ml] Train activity classifier on public cattle IMU datasets before own data
- 2026-11-26 [gap] No open-source livestock stimulus design exists; publishing one is a differentiator
- 2026-11-26 [sim] Test fence logic with herd simulations before animals

## 2026-11-26 (gap audit)
- 2026-11-26 [audit] Gap audit of v0.1 specs: docs/audits/gap-audit-2026-11-26.md. 22 gaps, defaults in decisions #30-#42
- 2026-11-26 [safety] Species not OTA-settable; floors on audio scale and zone width; max 2 pulses per event
- 2026-11-26 [safety] Never pulse a standing animal; filtered heading-outward with hysteresis
- 2026-11-26 [fence] Collars preload scheduled fences and switch on their own clock; OUTSIDE_ON_ACTIVATION state
- 2026-11-26 [security] 32-bit persisted frame counter; per-collar keys derived from the ranch key
- 2026-11-26 [alerts] ntfy for escape alerts (FOSS, self-hostable)
- 2026-11-26 [test] Replay harness with recorded GPS tracks is Phase 1 test zero
- 2026-11-26 [correction] Owner never chose the Heltec; earlier "Use Heltec" lines were Claude's pick. Board is OPEN (firmware/docs/hardware-options.md)
- 2026-11-26 [base] Owner has a Pi 4 on hand; base uses it. Antenna-site power still open
- 2026-11-26 [stimulus] Scoped the pulse stage: hardware/docs/stimulus-scope.md. Halter ~0.1 J typical / 0.45 J max; low-voltage capacitor-discharge topology as a starting point (proposal)
- 2026-11-26 [stimulus] Owner: SCR fence-charger topology, dialed back; control and trigger must be perfect (#43). Claude's proposed control design: hardware/docs/stimulus-scope.md §8
- 2026-11-26 [correction] SCR topology is the owner's proposal, NOT locked (owner: "I'm not locking that in. Just proposing"). #43 set to OPEN
- 2026-11-26 [stimulus] Research notes on SCR chargers, gate triggering, HV interference and open collars: hardware/docs/stimulus-scope.md §9. No open dog-collar output stage exists; current-controlled (TENS-style) stimulators are an open-design alternative to compare
- 2026-11-26 [stimulus] Owner on SCR topology after research: "Open, but good". Perfboard first: "not a bad idea" (leaning, not locked)
- 2026-11-26 [stimulus] Owner: lean hard SCR + cap with the discussed trigger; delegated design. Claude's proposed design v0: hardware/stimulus/DESIGN.md (250 V max, LT3750 charger, BT151 SCR, SMD electrolytic per variant, interlock, active dump, CDI coil on the bench)
- 2026-11-26 [cost] Owner target ~$100 per collar. Claude estimate: ~$102 at batch 5, ~$74 at ~50 (firmware/docs/hardware-options.md)
- 2026-11-26 [system] Proposed system integration doc: docs/system-integration.md (collar interfaces, timing priorities, end-to-end flows, server-on-Pi recommendation, failure table)
- 2026-11-26 [system] Owner: server on Pi or cloud, doesn't matter (#44). Stack must run on both; Pi first by default
- 2026-11-26 [backend] Owner: design the engine to run fast on a Pi. Proposal: drop TimescaleDB and MQTT, one Python engine, own multi-arch Postgres+PostGIS image, SSD, pre-set targets P1-P7 (server/docs/backend-engine.md)
- 2026-11-26 [system] Owner: Starlink = no port forwarding, users need a forward-facing app. Proposal #45: outbound-only base; cloud front + Pi base agent by default
- 2026-11-26 [hardware] Proposed hardware architecture: one sealed top pod + chain electrodes (Nofence pattern) + breakaway link; RF up / HV down; 8-pin budget; Wio Lite has no public schematic, so map one board before a batch; HIL test rig (firmware/docs/hardware-architecture.md)
- 2026-11-26 [hardware] Owner's family (Monil users): Monil uses 2 electrodes on each side of the neck. Added layout option C (strap electrodes at neck sides) to firmware/docs/hardware-architecture.md
- 2026-11-26 [hardware] Monil detail (owner's family): one electrode each side of the neck, pulse goes across the neck. Fits our single floating secondary
- 2026-11-26 [hardware] Owner: collar layout (chains vs side electrodes vs split) waits until the box is designed
- 2026-11-26 [hardware] Owner: the box (enclosure) is a long way off; don't scope it yet
- 2026-11-26 [electrical] Proposed electrical architecture: ~45 mAh/day typical, ~53 days dark, solar 3-7x; LoRa ~130 dB budget, plan 2-5 km from a 10 m mast; base ~$165; 50 head all-in ~$79/head (firmware/docs/electrical-architecture.md)
- 2026-11-26 [roadmap] ROADMAP.md: what the system looks like at each scale (bench, personal, friends, business, wider) plus the shocker track; no dates, not a plan (owner's ask)
- 2026-11-26 [process] Owner: keep nothing locked, every decision says why. decisions.md rewritten: CHOSEN/LEANING/PROPOSED/OPEN/PARKED + Why column; lock wording removed from all docs. ROADMAP.md gains chunks C1-C12 to scope one by one
- 2026-11-26 [roadmap] Owner: roadmap covers scales 0-3 only; scale 0 gets the most steps. Scale 4 and the business chunk removed; scale 0 now 14 steps (0.1-0.14)
- 2026-11-26 [plan] Owner's two orders (#49): 1) firmware + simulator (fake cows, GPS, backend, VPS week runs, fake owner); 2) pulse board design, order 1-2, bench, go/no-go on works + profitable (#50). Claude proposes Zephyr for native_sim + Renode (#51). sim/docs/simulator.md
- 2026-11-26 [sim] Owner: two sim modes, fast and a live 1-2 day run with normal cow movement, with a web page on the laptop (#52). Maybe later on the VPS with a TWA web app (#53)
- 2026-11-26 [sim] The first cow model had cows walking ~73 % of the time (~56 km/day) through a runaway "join the walkers" rule; fixed to ~18 % and ~7 km/day, pinned by tests/test_world.py. Earlier run numbers are void
- 2026-11-26 [firmware] Owner: movement processing needs figuring out at some point, not necessarily now (#54)
- 2026-11-26 [firmware] Owner: test movement strategies in the sim, lock nothing. Owner's idea: 5-10 min between decisive decisions with continuous GPS between. Results so far in sim/docs/movement-strategies.md
- 2026-11-27 [sim] Owner: accurate, useful cattle-on-ranch sim he can leave running; fence edits, shapes and sizes to watch relearning. Built: herd rhythm, leaders, water trips, shade, fence plans, live fence editing, relearn chart
- 2026-11-27 [plan] Owner: next is the real ranch app + backend driven by the sim, run on the VPS (maybe Pi), then the shocker board. Scoped (not built): server/docs/app-backend-scope.md
- 2026-11-27 [app] Owner: "keep building this all out fully" (#55). Built base agent, engine, fence pipeline, ranch app, alerts, sim radio port and resume, Compose files (server/docs/engine.md). Found and fixed on the way: a late Pi confirmation never ACKed the collar's alert; the GPS alert cried wolf after a restart
- 2026-11-27 [plan] Owner: complete the simulator first, ahead of the VPS deploy and the pulse board (#56)
- 2026-11-27 [sim] Owner: take the sim to the extreme; first dial cow behaviour to an over-engineered level (#57). Comes ahead of the other proposed sim pieces (S1 soak already started)
- 2026-11-27 [plan] Owner: gamify it: a full ranch sim with geofencing as a public demo on the VPS, PWA + TWA, anyone can use it, cows live there, no commitment to hardware (#58). Accounts vs temporary browser IDs open (#59)
- 2026-11-27 [sim] Owner: support all cattle classes, dry cows, cow-calf pairs and yearlings (#60)
- 2026-11-27 [design] Owner: calves never get collars ("just not worth it"); yearlings and older can (#61)
- 2026-11-27 [demo] Owner: one fully public editable ranch first, log visitor IPs; per-visitor ranches if strangers show up (#59)

## 2026-11-27 — hardware reference stored for later (PR #5)
- `docs/research/ref/`: competitor collars side by side (Nofence, Halter, Gallagher eShepherd, Vence, Monil) and a Monil
  collar file; `docs/research/ref/img/monil-collars-on-gate.jpg` is the owner's family photo (metadata stripped). Vendor figures
  are claims; sources conflict on Monil band size and warranty and on eShepherd weight.
- Flagged, not fixed: AGENTS.md pulse target (~0.7 J cattle) vs the firmware cattle ceiling (450 mJ). For when the
  hardware path resumes.

## 2026-11-27 — breeding states and fence data (Claude, PROPOSED #62)
- Heat and calving as sim states plus engine alerts; targets in sim/docs/cow-model.md §4F.
- Fence data: Norway Nofence raw GPS (open, browser download), review's per-day warning counts for B2, hot-wire baseline
  and a "knows hot wire" cow trait (§4G).

## 2026-11-27 — LoRa network scope check; sensor network idea (owner, LEANING #63)
- Owner idea: once collars are deployed the LoRa network exists, so water-level sensors, rain gauges, remote gate control
  and similar are a short step. Recorded as LEANING #63; design is separate work after the collar path.
- Claude check (PROPOSED), `firmware/docs/lora-network-scope.md`: the star + fixed repeaters scope matches how LoRa vendors deploy;
  repeater forwarding, timing, loops and slots are not yet specified; BW250 default falls outside the 500 kHz digital-modulation case.
- 2026-11-27: second research pass added to firmware/docs/lora-network-scope.md (measured numbers and sources).
## 2026-11-27 — repeater hop scoped (Claude, PROPOSED)
- base/docs/repeater-scope.md: the `repeated` flag is inside the authenticated header so a keyless repeater cannot set it; repeater downlink would
  arrive before the collar window; open items and where to get the missing info. Scoping only, no design change.
- 2026-11-27: second research pass added to base/docs/repeater-scope.md (measured numbers and sources).
## 2026-11-27 — firmware update path scoped (Claude, PROPOSED)
- firmware/docs/firmware-update-scope.md: hard limits change only by a new image, so updates are a safety control; USB-only means every collar off the animal;
  LoRa image transfer is days per collar at the current cadence (est.); no firmware version in STATUS. Scoping only.
- 2026-11-27: second research pass added to firmware/docs/firmware-update-scope.md (measured numbers and sources).
## 2026-11-27 — base station power and uptime scoped (Claude, PROPOSED)
- base/docs/base-station-scope.md: the uplink (Starlink about 25-40 W) dominates the base power budget, not the Pi (about 3-5 W); Pi storage and watchdog
  hardening not specified; restore untested. Scoping only.
- 2026-11-27: second research pass added to base/docs/base-station-scope.md (measured numbers and sources).
## 2026-11-27 — business and regulation gaps scoped (Claude, PROPOSED)
- docs/business/business-and-regulation-scope.md: 2026 FCC Covered List and test-lab rules, tariffs on the BOM, TX/NM tax on SaaS and the TX ranch exemption,
  what EQIP pays, highway escape liability, and open business-model questions. Not legal or tax advice; regulations still PARKED.
## 2026-11-27 — pulse stage (go/no-go evidence) scoped (Claude, PROPOSED)
- hardware/docs/pulse-stage-evidence-scope.md: evidence, gaps and unknowns; research only, no design. See the doc.
## 2026-11-27 — collar fit, loss and strap-off detection scoped (Claude, PROPOSED)
- firmware/docs/collar-fit-scope.md: evidence, gaps and unknowns; research only, no design. See the doc.
## 2026-11-27 — uplink slots vs the GPS-time dependency scoped (Claude, PROPOSED)
- firmware/docs/slot-timing-scope.md: evidence, gaps and unknowns; research only, no design. See the doc.
## 2026-11-27 — cow behaviour expansion plan (Claude, PROPOSED)
- sim/docs/cow-expansion-plan.md: phased plan (close open items, fence behaviours, classes and breeding, environment, sheep), data to get, gates. Plan only, nothing coded.
## 2026-11-27 — real-time demo + sandbox (owner, LEANING #64)
- Owner: keep the live demo in real time; add a sandbox where visitors change everything, with their own herds and
  fences; accounts get scoped there. Per IP or link: open (owner leans IP). Scope: sim/docs/sandbox-scope.md.
- Claude idea (PROPOSED): a replay slider on the real-time demo (play back the last day fast, for the viewer only).
- 2026-11-27 owner: sandbox owned by a browser id (#65).
- 2026-11-27 owner: sandbox is the next chapter; scope fully, build later (#66). Scope rewritten in full.
- 2026-11-27: sandbox on the same subdomain, open to anyone (#67); only tuning knobs to match commercial systems (#68); drop the owner login from the public demo (#69, PROPOSED).
- 2026-11-27 owner: do rounds of 5 questions to narrow direction and tidy the docs, then keep scoping the sandbox. Every doc read and stale facts fixed first.
- 2026-11-28 owner: end goal is real collars to sell, demo and sim as the proving ground (#70); a rancher's needs beat fun in the sandbox (#71).
- 2026-11-28 owner: month goals are sandbox live, rancher feedback and believable cows (#72); cattle only for now, "bc more immediate data on cows" (#73); rename now (#10).
- 2026-11-28 owner: sandbox takes the best of each commercial app (#74, leaning); walk-the-herd is the first missing feature (#75); live ranch view only once sandboxes exist (#76).
- 2026-11-28 owner: believable cows = no doubling warnings plus on-screen oddities (#77, leaning); sandbox and cows first (#78); link not sent yet; first name list rejected.
- 2026-11-28 owner: region is mainly the Texas panhandle south toward Midland (#16); admin login stays and the ranch runs mostly on its own (#69, leaning).
- 2026-11-28 owner: only PLAN says what's next (#79); short reading list without moving files (#80); hardware docs stay, documented as paused (#81); safety rules #30-#35 stay proposals, "dumb"; "Linecamp" rejected.
- 2026-11-28 owner: "Idk just log the state": name still undecided; parity, features, plan and roadmap lined up.
- 2026-11-30 owner: yes to all three after the PR review: repo is public on purpose (#83), they asked Codex for all 150 settings (#82), the name is Fencecraft (#10).
- 2026-11-30 owner: go right into deploying the sandbox after the compact (#84).

## 2026-11-29 — sandbox operator controls (owner, #82)
- Owner asked for all simulator knobs, a commercial-style ranch workflow, fast-forward, and cattle movement information. The Advanced editor keeps the full catalog available on a separate screen within the Ranch tab.

## 2026-11-30 — sandbox live (#84)
- Deployed with five fixes. New proposal (Claude, #85): 2 simulator slots, held 5 minutes, visitors queue.
- 2026-11-30 owner: the live demo needs history playback and timestamps, to click a cow and see where it was shocked (#86).

## 2026-11-30 — closing the app gaps (#74, #75)
- Owner, after the app research: "Scope what we do to get there. Then put a plan in place." Claude proposes #87 (open, wait, close behind each cow); scopes in app/docs/herd-move-scope.md and app-gaps-scope.md; order in PLAN.md §7.

## 2026-11-30 — paddock facts and marks built (#88)
- Owner: "Ya do that" to step 4, "keep this well documented", "keep coding". Claude's choices while building: length is the
  outer line, US units, water warning only once water is marked (#88).

## 2026-11-30 — steps 5 and 6
- Owner: "Prep to compact with resume prompt giving permission for 5 and 6". Step 5 is built on a branch; step 6 (Move
  herd) is to be built as proposed (#87).
- 2026-11-30 owner: "Close the prs if they are still open, and keep documenting so[ ]I can audit"; then "Oh ya finish and
  deploy it" (step 6). Move herd is live (`876c135`); the choices in it are still Claude's (#87, #89).

## 2026-11-30 — after the sim audit
- Owner: "Fix all that, fix the date bug, and scope out step 7 … scope out how to improve cows … a better gap.md for just
  the simulator". Chosen the same day: saved paddocks (#90), the sandbox on its own faster clock (#91), the live demo stays
  real time (#92), effort goes into the simulator (#93). One deploy at the end, when everything is tested.

- 2026-11-30 [simulator, owner #97] Moving a virtual fence must never tell the cows to head toward the requested paddock. Their movement follows their own state and the world; the land fix only removes the hidden physical obstruction.

- 2026-11-30 [simulator, owner #96] Build the independent open cattle simulator; Fencecraft is its optional collar integration. Owner confirmed the decision and requested continued implementation on PR #46.

- 2026-11-30 [cows, requested plan] Owner requested a separate PR for developing the cows themselves after PR #46. Codex proposal: frozen A/C/E baseline, measurement/decision diagnostics, then targeted rhythm, class, resource and social experiments; details in sim/docs/cow-development.md, order in PLAN.md §7.

- 2026-11-30 [realism, requested framework] Owner requested a new PR, distinct from #47, defining the realism needed and how to attain it. Codex proposal: multiple behavioural patterns and controlled responses, appropriate observation resolution, independent validation, rancher review and explicit uncertainty; sim/docs/realism-framework.md.
- 2026-11-30 [process, owner #98] Build fast: features test themselves (watchable scene + quick check), owner gives feedback; full suite only before deploy. Queue Q1-Q5 in PLAN.md §7.
- 2026-11-30 [process, owner #99] Full autonomy: build, merge and deploy without waiting; features over bugs. Add Q6 server sim logs and Q7 automated sandbox review.
- 2026-12-01 [guided move, owner idea] Close the guided move's fence by an algorithm over each cow's trend (predicted position, close rate follows the herd) instead of waiting for every cow's fresh fix; the v5 "one cow in ten late" tolerance did not help in the trial and left 3 cows briefly outside (sim/docs/guided-move.md). Separately, cues that steer by direction without a line would change #97: not decided.
- 2026-12-01 [hardware, owner #101] Collar board is the Seeed Wio Tracker L1 (nRF52840 + SX1262 915 MHz + L76K GNSS); owner showed the $50.99 Amazon kit listing.
- 2026-12-01 [direction, owner #102] One ranch engine that is a test harness, a business simulator and a demo at once; test the business without hardware money; cows only as good as the collar and business need. Docs merged into one flow: ROADMAP (phases) → PLAN (now); old PLAN/ROADMAP in docs/history/.
- 2026-12-01 [competition, owner #103] openpasture is a peer, room for both; maybe contribute to theirs or use their code where better, later (e.g. our herd driving their collar protocol). Corrected 2026-12-01: an earlier wording made it a check-before-building rule; the owner didn't say that.
