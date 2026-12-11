# PLAN: the one state file

**Live `2fa6b53` (2026-12-11, owner's word; 399 tests passed).** Off fence confirmed only once saved (#102); guided steps never lose a keep-out in fallback and wait for 2/3 of the herd before shrinking (#108, #130), a give-up never waits; strips never close the current one; a split into 3+ pieces is refused. Earlier live: `4dd7e19` (pulse board v1 numbers in the demo).

This is the only file that says where Fencecraft stands and what is next. No other plan, handoff or open list. When
something ships, breaks or is decided, change this file. History (every older plan, list, handoff and the detail behind
old items): [docs/history/](docs/history/). Why things are the way they are: [docs/decisions.md](docs/decisions.md).

## What it is
An open-source GPS virtual-fence collar for cattle you buy once, a LoRa base, a self-hosted engine and a phone app. All
of it runs today **in software**: the real collar firmware on simulated cattle, live at https://ranch.flyboybyte.com
with private ranches at `/mine`. **No hardware is built** (board chosen: Seeed Wio Tracker L1, none bought). No rancher
has used it yet; the owner has talked to some who are interested.

## How we work (owner)
- **Build, check simply, ship on the owner's word, then reason from what happened.** While building: only the one test
  file touched. The full check runs once, inside `tools/release.sh "what changed"`. No batches of sims or trials; the
  owner tries things in his private ranch and we read what it did.
- **Ask with the question tool**, 2-4 options, the recommended one first. Never a list of questions in a reply or a doc.
- **Pulses are part of the design.** Hard limits stay compile-time constants in the collar.
- Owner choices are CHOSEN; things he describes in his own words are LEANING; Claude's numbers are PROPOSED.
- Commit straight to `main`. The repo is public: pushing publishes. **Send nothing to openpasture without his OK.**

## This week's goals (owner, 2026-12-07)
1. The app ready to send to anyone: polish, not a redesign (ours is the better design; openpasture's is better finished).
2. Collar firmware clean, and safe moving fences.
3. The sim working with openpasture both ways, a bigger contribution to them, and a study of their project.
4. More on collar hardware, circuits and the business.
5. Enclosures, fastening and form factor: a research write-up by the end of the week.
6. The project in three parts (FOSS idea, working with openpasture, the business): a leaning, not decided.

## Next, in order (take the top open one)
**v1 readiness (2026-12-11, owner: no "ready" without the table; after Codex PRs #111 and #112):** [hardware/stimulus/docs/readiness-v1.md](hardware/stimulus/docs/readiness-v1.md). **Re-released to fab/B at 92ce20b** (owner): Q1 → AO3422 (switches from a 3.0 V cell), R35 on a land covering its whole terminal; patched in place, all tracks identical, DRC 0, 19/19. Collar firmware now follows the charge schedule (was a fixed 40 kHz that stalls ~265 V; not run on a board). Bench sketch: `p` refused with FIRE high, stage-1 charge watchdog, 1.05 V stop (≤ 150 V), the SCR judged 30 ms after FIRE. Manufacturing data checked; an experimental bench build, full voltage unproven (T1's winding capacitance: 40 pF stalls below 312 V). Open: an independent look at the Q1/R35 delta. Not ordered. Collar pulse budget (Codex PR #113, fixed 1a2b1bc): every FIRE edge now spends the budget (a partial discharge read MISFIRE and spent nothing: 37 edges in a fault probe, now 20), and the history is saved before FIRE (a failed save had let a reboot hand back the day's 20; now no save, no FIRE, SAFE).

**Pulse module first (#117, owner 2026-12-08):** the pulse module is the dominant priority; the list below stands as the
order for the rest, not a reason to move effort off the pulse module. Pulse state: `hardware/stimulus/BLOCKS.md` B9.
2026-12-08: every option (A, B film, MARXE, D, E, F) has run the whole-stage safety sequences in sim (`hardware/stimulus/options/`).
With the output SCR shorted, D, B and E put mA of DC through the animal; F puts none (sim), A should not either (transformer, reasoned, not run). A 1 J store needs its own dump and charge timings (MARXE done).
The XR6014D second-source charger is on the board, not fitted. Open: per pulse vs per shock; XR saturation current.
Energy (2026-12-08): the target is a research assumption, not a spec: 0.45 J delivered into 500 Ω, method in
`hardware/stimulus/options/energy-decision.md` (no outreach, owner). A sized to it in sim: 17.5 µF film, 12 µH series
L (SCR di/dt 52 % of rating), core N·Ae ≈ 100 turn·cm² unchanged; dry-skin pulses capped by core saturation. Next:
the core/winding choice for N·Ae 100, a second film-cap maker (JURCC is the only one, thin stock).
**Converged (2026-12-08, owner asked):** A is the first-generation candidate, PROPOSED (Claude):
`hardware/stimulus/CANDIDATE.md`, ready for independent electrical review (not yet built or ordered). 16.8 µF
(KNSCHA 10 + JURCC 6.8 µF), 12 µH as transformer leakage, T1-T8 pass in sim incl. no DC to the animal with the SCR
shorted. ~~D is the fallback if the transformer can't be wound~~ (no fallback: transformer only, owner 2026-12-09). Charge-rise firmware rule done (`STIM_FAULT_NO_RISE`, < 50 V at 0.3 s, host tests). **Reviewed** (`docs/audits/claude-pulse-candidate-review-2026-12-09.md`):
A holds, ~~D live fallback~~ (ruled out 2026-12-09); three physical blockers (transformer can't fit ETD39 as specced, likely ETD49-class ≥ 250 g;
SCR/D4 surge margin; 25 kV insulation). Simulation stops here. Bench steps and purchases: owner's call. 1 J cap is nominal, ~1.07 J at tolerance accepted (owner, #113). Then the physical items in CANDIDATE.md (wind one transformer first).
**Board A (2026-12-09, owner: "just make the pulse board ... figure out how to order it"):** laid out, routed, DRC-clean,
fab files built and checked (`hardware/stimulus/board/`, `gen/gen_board_a.py`, `gen/fab_a.py`). 95 × 83 mm (3.74 × 3.27 in), 84 JLC-placed
parts all in stock, 4 hand-soldered, transformer off board on wire pads. Not released, not ordered: one audit round,
then `checks/release.py`, then the owner orders (steps: `hardware/stimulus/ORDERS.md`). Est. $90-120 for 2 assembled [unchecked]; Codex's catalog model for v1 (#101, 2026-12-11): ~$116 for 5 PCBs / 2 assembled, ~$130 for 5 assembled, + $15-40 freight; $86 of it is the 28 Extended-part feeder fees.
**Round 1 audit (2026-12-09, Claude + ChatGPT merged):** provenance fixed (byte-stable zip, one commit), swap pads for the
SCR and D4 added (J4 GND, J5 gate), datasheet pin check done; documentation set (drawn schematic, wiring, assembly,
handling sheet) done 2026-12-09, plus assembly drawing and a multimeter-only bring-up plan (owner). Round 2 pack:
`hardware/stimulus/audit/A-r2-2026-12-09/` at 4c35fe5, all 17 checks pass. Round 2 (independent Claude, 2026-12-09): 9 findings, all fixed (wired schematic, staged 150 V bring-up, two DRC rule bugs found and fixed, board copper unchanged); round 3 pack `hardware/stimulus/audit/A-r3-2026-12-09/` at 52a1930, 18 checks, 16 pass, the 2 advisory fails are unchosen options; Round 3 (Claude + ChatGPT merged, 2026-12-09): provenance closed, nothing wrong in copper or fab files; Claude says order, ChatGPT says not yet (GP3-10: no one qualified has signed off energising it); small doc and test fixes done same day (T8 battery-pull, ESP32 bench drive `hardware/stimulus/docs/bench-drive-a.md`, HV-HV rule case; the flaky rules-fire case traced to KiCad reporting one DRC error per track). GP3-10 accepted for ordering (the owner chose to order; ChatGPT withdrew it as a purchase blocker in round 4). Round 4 (delta, 2026-12-09): nothing wrong in the diff, notes fixed. **Not ordering yet (owner, 2026-12-09, #118):** an engineering audit series of the circuit theory comes first, E1-E12, each with the datasheets in the pack: `hardware/stimulus/review/ENGINEERING-AUDIT.md`. Three kinds of readiness evidence, kept apart (not gates; the owner decides what to do with each): **before ordering** = audit round with no open BLOCKER/BUG, docs set,
**Parts stage (2026-12-09, Claude in session, #118):** the datasheet pass found the OV cut and the FIRE interlock didn't work with the real ARM pump (STATE.md P1-P3; the system sim had idealised the pump). Fixed with the owner's OK: OV cut is one TP2021 on VBAT (325 V nominal, 311-340 V worst case), lighter pump load, series resistor on FIRE; board re-routed. Then: J1/J3/D20 swapped to -40 °C parts, U1/U5 to Diodes, C6 datasheet found; new `checks/stress.py` puts every part against its ratings at 340 V and at the 418 V fault ceiling. It found the VCAP pin over the MCU limit at fault (P13), fixed with the owner's OK: R27 82.5k, store = 133.8 × VCAP (312 V reads 2.33 V; docs, bench sketch, sim updated). P12 proposed as provisioning, `vmax_mv` 300 V for board A. Then part swaps, no circuit change: R35 and R40 to a 2 mΩ alloy part (the 0 Ω jumpers were rated 10 A max; R35 carries the 207 A pulse, P14), R16/R17 to 300 V dump resistors (P5). Q1's drain peak simulated with the clamp, 44 V of 60 V at fault (P10 closed). Owner then chose to raise the OV cut (over capping the firmware at 300 V) and to keep C6B and measure it at bring-up: R10 41.2k 0.1 %, cut 333 V nominal, 322-345 V worst case (the 312 V target always fits; worst case 1.10 J, #113 updated), TVS backup to 2 × SMBJ180A (fault ceiling 442 V), silkscreen "DANGER 345 V"; system sim T4 peak 335 V. Open: only P6's bring-up measurement; C1/C2 kept (JLC basic, 4.4M stock). Still not ordering.
release.py; **bench operation** = the handling sheet plus bring-up stage 1 (≤ 150 V, bare board); **open physical questions** = the three items (transformer, SCR surge, insulation) that only bench measurement settles. In parallel with the board order,
the cheapest first measurement is still a bought fence-energiser spare transformer (owner's purchase), needing no board.
Reordered 2026-12-07 (owner, #115): evidence first. Why: [the three-part thesis](docs/audits/claude-three-part-thesis-2026-12-07.md).
| # | Item | Done when |
|---|---|---|
| 1 | ~~**Release firmware 3 and the walk page**~~ | **DONE 2026-12-08** (`e566c15`, owner's word). The deploy's apt step upgraded PostGIS past the running Postgres (16.15) and the API went 503; fixed by upgrading Postgres to 16.16 (VPS hardening log), and `deploy/vps/install.sh` now upgrades both together. Next: the owner walks a real fence on `/walk/` and sends the saved walk |
| 2 | **Ranchers see the demo** | 3-5 ranchers walked through it with `docs/business/rancher-walkthrough.md`, adding *buy outright, or pay for setup and service?* and *what would you not give up from your current system?*; each written up in `docs/interviews/` without names. The owner does the talking; we prepare the walkthrough and the questions |
| 3 | **One Wio L1 tracker, no pulse** | A priced order for one Wio Tracker L1 + cell + panel for the owner to buy (money: his call); a firmware build that only logs GPS fixes, current and LoRa reception to flash; a test plan: static at a surveyed point, walked along a real fence, carried by hand at cow height; what each result changes in the sim (GPS error model, battery draw, range) **2026-12-07:** the order list is now `hardware/collar/bom.py` (Wio L1 Lite $28.90; no IMU on the board, and 6 V panels over-drive its solar input: both covered in the BOM) **2026-12-07:** the owner finds a $239 gateway expensive: buy **two** L1s ($58), one as collar, one as base radio on USB, for an end-to-end over-air test. Base build for the L1 to write. |
| 4 | ~~**Pulse requirements, before any board**~~ — settled 2026-12-08: owner picked **1 J stored** as the bench starting point, capacitors swapped bigger or smaller from there (#113). Constant now 1000 mJ (`limits.hpp:62`); levels 0.25/0.5/1.0 J (`bf159e9`). **Pulse board sprint started 2026-12-08:** day 1 simulated a 250 V discrete charger on a $0.96 TDK flash transformer (1 J in 2.2 s at 3.5 V). Then the owner set the architecture (#116): the collar's real pulse stage, not a bench board; output transformer to kV; ~~600 V~~ ~300 V single rail (owner reversed it after Claude's 600 V reason proved wrong); 1 J per shock as 3-4 pulses of ~0.33 J; patents not an input for now. **2026-12-08 later:** ChatGPT audit fixes (checks now the current design, DESIGN.md current-only); every block specced with options in `hardware/stimulus/BLOCKS.md`, first-pass circuits for storage, OV cut, ARM detect, dump, FIRE interlock, SCR and delivery sense; `sim/system.py` runs them through 7 safety sequences, all pass (sim only). Multipliers simulated (owner asked): a ground-triggered Marx cascade fails, an opto-triggered 10-stage Marx passes (0.147 J into 400 Ω from 0.16 J stored, all catalog, ~$5); owner: carry **both** the transformer and the Marx to the schematic and decide on measured parts (#116 i). Then a Claude/ChatGPT review exchange; owner set first-generation constraints (#116 j: buildable, affordable, reproducible now; custom magnetics never a prerequisite; no assumed miniaturization; compare finished modules). Module comparison: BLOCKS.md B9. **2026-12-08 later:** owner: design every architecture we went round on, carry all six to the board, lock nothing (#116 k). Done: six output variants (transformer, Marx, ladder, direct 312 V, hybrid trigger, split rail) in `hardware/stimulus/gen/gen_sch.py`, each simulated on the same loads; data round in BLOCKS.md B9 (capability across 25-3200 Ω and hair breakdown 0.3-6 kV, part stress, module cost/size/stock). Biggest findings: transformer routes need a film store (electrolytic ESR cuts them 58-90 %); transformer routes deliver 27× more into dry than wet skin, the others are flat. Since: film stores fitted (6.8 µF / 3.3 µF PP), every placed part has an LCSC number, first all-variant board file (unrouted, zoned; one-variant boards 62 × 42 mm direct to 62 × 142 mm ladder, all six 62 × 320 mm). Depth round 2: single-fault table (B, D, E are DC-coupled: a shorted output switch lets charger DC through the animal until firmware stops ARM; A, F fail to no output), di/dt inductor L1 for D/E, and a **FIRE drive bug fixed**: the opto LEDs (Marx, CW, split) and the SCR gate hung off a decaying edge and would likely not trigger at -40 °C; now a Schmitt buffer + switch (system sim PASS, 71 mA gate). Depth round 3: split rail's negative dump + OV cut designed (logic-checked); CW's OV cut is a choice (330 V caps the ladder at ~2.97 kV), not a fault; dump resistors in rating; for B/D/E a shorted output switch can only be stopped by a firmware rule (VCAP must rise on schedule after ARM, PROPOSED, not built). Audit hand-off: `hardware/stimulus/AUDIT.md`. Open: hair breakdown voltage (measurement), IPC-2221B spacing confirmed from the standard, J1 connector -25 °C, Marx switch stress (needs a vendor SCR model), trigger coil for E, the VCAP-rise firmware rule, layout. `hardware/stimulus/STATE.md` |
| 5 | **openpasture** (issue [open-pasture/openpasture#35](https://github.com/open-pasture/openpasture/issues/35) posted 2026-12-07 on the owner's word: collaboration, sim, LoRa; offered a reproducible case of the stalled move; no licence offer. Check for a reply each session) | Why their 20-minute move stalled at 6-7 of 12 (read their sweep rules first); [their study](docs/research/competitor-openpasture-2026-12-01.md) updated; an issue drafted offering our sim with their core, the stalled move as a reproducible case, and a question about a shared device schema, for the owner's OK (their rule: an issue before anything bigger than a fix) **2026-12-07 (owner):** a shared collar design with them (their Starling on our top unit) is an option, not a focus now. |
| 6 | **Device-message boundary, on paper** | `server/docs/device-messages.md`: one transport-free set of messages (position, status, event, fence ack, config) mapped from today's base-agent frames, and how an LTE collar or OpenCollar would arrive the same way. No code until openpasture answers or an LTE collar is on the table (owner, #115) **2026-12-07, related:** the base can be any off-the-shelf LoRa gateway (`firmware/gateway/`, Semtech UDP; tested against a fake forwarder only) |
| 7 | **Enclosure research** (`hardware/docs/collar-enclosure-research.md`) | How cattle collars are built (Nofence, Gallagher, Halter, Vence, openpasture's CC-BY collar docs): top unit and weight, strap, buckle, sizes and weights, sealing, UV and cold, antennas, buzzer, panel, pulse contacts, tamper, repair, small-batch routes and costs; a recommended first form factor; claims tagged **2026-12-07: superseded by a concept, not a research doc:** `hardware/collar/` (top-unit CAD in SolidCraft, on OpenCollar's strap standard) |
| 8 | **Collar hardware on paper** | Real sizes and weights of the Wio L1, cell, panel and pulse board; how the pulse reaches the cow through hair; a priced shopping list for 1 and 5 collars (not ordered); a rough box in SolidCraft; accelerometer or not (the L1 has no IMU). Off-the-shelf boards through the first 5-10 collars; a carrier board only after hand-building 5 shows where wiring fails **2026-12-07:** BOM with mass and cost done (`hardware/collar/bom.py`: $99 finished at ~100, 683 g); pulse board left out (requirements first) |
| 9 | **Business** | A one-page answer to Gallagher (price over 5 years, 3 ft accuracy, warranty); cost of goods at 1, 50 and 500 from real part prices; service priced with site visits in it (one panhandle visit is a day); a proposed price and model, PROPOSED until ranchers (item 2) answer **2026-12-07:** `tools/ranch_quote.py`: a first ranch's kit, our cost, five years against Nofence, Gallagher, Halter, Vence |
| 10 | **App polish, screen by screen** | Aimed first at what item 2's ranchers see. Every screen walked at 390 and 412 px (screenshots to the owner), each problem fixed: map and move card (closed ground darkened like openpasture), Herd tab, cow sheet, Fence tab and Move herd, alerts, More, private-ranch start; a newcomer can make a ranch, draw a paddock and move the herd unaided | **2026-12-11 (Claude):** Map, Fence, Alerts, Herd and History walked at 390 px on the live demo with the new JS swapped in: "1 escapes" → "1 escape" (all tiles), herd rows show 🔋 so the pulse count isn't cut off, "30 running · 0 stored · 0 not yet received" → "All 30 collars have this fence", a finished move says how long ago, a closed alert says "resolved", and a map console error on first load (zone styled before the style loaded) is guarded. Deployed 4dd7e19. Not walked yet: cow sheet, Move herd, private-ranch start, 412 px |
**Waiting for a real GPS track (item 3)**, not before: wrapping fence v8 (the owner may still try one in his private
ranch), road sides and urgent alerts ("more aggressive on largest borders"), more cow-model work. **Waiting for the
owner:** the three-part README and folders.

**Phone collar app (2026-12-11, owner asked):** `app/android/`: the collar firmware in a native Android app, in the
background all day on the phone's GPS (GPS on only while the firmware's is), tones, a vibration per pulse, walk logs
that `tools/walk_replay.mjs` replays. Built (APK in `runs/apk/`), native sources checked on the PC (same result as the
wasm on the synthetic walk). 0.2.0 adds a report after each run, every line tied to the file it checks (GPS on-time vs `battery-estimate.md`, noise vs zone width, tones where the rules forbid them); a self-audit of what the data does and doesn't apply to is in `app/android/README.md`. Released 2026-12-11 as GitHub release `phone-collar-v0.2.0` (a tool, not latest; signed with the owner's developer key `ff739cf5…`, `tools/release_phone_collar.sh`). **Not yet installed on a phone.** Next: owner sideloads it and carries it for a day.

## Codex audits (2026-12-11, merged #94-#100, triaged by Claude)
Each report's Triage section says taken / done / declined. Open from them, in order:
- ~~**Pulse record says more than it saw**~~ (B-I2) — DONE 2026-12-11 deployed 4dd7e19: the sequencer reads HIT
  (`StimHal::hit_mv`, peak over the 50 ms check) and EV_PULSE's value carries the level plus none / seen / not_seen;
  `/api/events` and the CSV show it; the pulse counts either way. Threshold `HIT_SEEN_MIN_MV` 150 mV is PROPOSED, set it
  from bring-up. Sim and phone model HIT as always seen (no open-electrode model). Wio StimHal written 2026-12-11
  behind `FC_PULSE_BOARD=y` (off by default; builds both ways, never run; pads INFERRED, `firmware/collar/README.md`).
  Still open: check the pads on a Wio in hand; `hardware/stimulus/pinmap.csv` still lacks HIT and the pads (it feeds
  the schematic generator, so it changes with the next design pass, not now). Done (B-I1): the Wio, the sim
  (cattle) and the phone collar all model pulse board v1, 15 µF / 312 V, OV cut 333 V (owner, 2026-12-11: "Switch to v1");
  levels now give 183 / 258 / 312 V instead of 224 / 250 / 250. Deployed 4dd7e19; sim numbers quoted before
  2026-12-11 are on the old 10 µF / 250 V board.
- ~~**Escape alert stuck behind backfill**~~ (#95 F1) — DONE 2026-12-11, deployed 4dd7e19: while a backlog drains
  the agent sends up to 50 queued events ahead (`early`), the engine applies them once and the ack never passes unsent
  rows (`tests/test_engine.py` early_event, `tests/test_agent.py`). An older engine ignores `early`. Still open: a
  freshness target and a real modem trial (#94's steps).
- **v1 shell has 0 mm at the floor** (#99): print an inert mock-up (proxy board and transformer), three assemble / swap /
  reopen cycles, before any CAD change.
- **Business** (#98): finished cost $99 → $150 cuts a 100-head kit's contribution from $8.8k to $3.0k; log landed cost,
  yield and rework on the first order. Rancher walkthrough gains: time to a working replacement, and who fixes it.
- **Release manifest** (B-R1): add the all-severity DRC record and source hashes at the next release.
- **Phone collar 0.3.0: two modes** (2026-12-11, owner: "Both, as two modes"; released: GitHub `phone-collar-v0.3.0`, not latest; GPS log every 5 min default or 1 min): Collar (the
  firmware, as 0.2.0) and GPS log (Codex #110's day logger as `LoggerService`, one fix attempt a minute, misses logged
  with why), each ending in a report tied to project files; the day log's checks time to a fix against the battery
  budget's 5 s hot-fix assumption. #110 itself replaced the collar; merged its code beside it instead. Not on a phone yet.
- **Guided move and strip geometry** (#108, 2026-12-11, on main, not deployed): a guided step that would lose a keep-out
  in the outline fallback is refused (the move waits), a strip that would close the current one stops the plan, a split
  into 3+ pieces is refused. A step now waits for 2/3 of the herd to run the last one (#130, owner). Open: F5 (v8 smoothing reopens
  ground; v8 experimental). #109: realdata qualifies days by distinct fixes; field-move capture list is reference.
- **Off fence survives a failed save** (#102) — DONE 2026-12-11 on main, not deployed: Off confirmed only once on flash,
  `SF_OFF_UNSAVED` flag, app shows "going off" until saved.
- **Inert collar mock-up** (#99, #103, #104, #105), one print for all of: floor clearance, seal gland / bosses / vent /
  feedthrough, antenna placement, strap balance without extra steel, tones at the ear, wet and thermal run.
- **Solar input over the limit** (#103 F1): the panel's 5.1 V shunt is over the Wio's 5 V solar input; pick a panel /
  charger path before the lid pocket is frozen.
Reference only: `base/docs/shared-cellular-backhaul.md` (#94), `base/docs/mast-installation-tradeoff.md` (#106: feeder loss eats most of a taller mast's gain unless the radio goes up too; LMR-400 at 20 m keeps +4.7 of +6 dB), `base/docs/remote-base-solar-recovery.md` (#107: an 8 W base needs ~150 W panel / 720 Wh in the panhandle; measure the whole box first). Declined for now: multi-site bases (#96), one mast until a
survey says otherwise.

## Decided 2026-12-07 (owner)
- Moving fences carry an **outer ring**: a cow through the moving line is held by the bigger fence (#111), on every
  guided move.
- An **escaped cow is guided home** (#112): GPS every second, sound while she heads away, silence when she turns, the
  warnings remembered across her turns, then a pulse. Numbers PROPOSED: 2 pulses an escape, 30 min, 2 warned turns, a
  turn counts after 3 s.
- ~~**Cattle pulse ceiling 1-2 J**~~ reopened the same day (#113): **requirements first**, no energy target until the
  pulse requirements (Next 4) are in. ~~The collar constant is still 2 J in code; the level table still stops at 0.3 J.~~ Now 1 J, levels 0.25/0.5/1.0 J (2026-12-08).
- **Evidence first** (#115): Next reordered; business docs stay public; a device-message boundary designed now, built
  later.
- App: polish, not a redesign. The three-part split: a leaning.
- **Subscriptions allowed for optional service** (#8 changed; owner: "the foss and business are different but can
  coexist"): self-hosting stays free; managed hosting, updates, setup
  and custom work can be paid. No price approved. ChatGPT's PRs #78 (research brief) and #79 (commercial thesis) stay
  open as context; arithmetic in #79 checked, its competitor prices not fetched.

## Live, and not
- **Live:** everything up to `e566c15` (header). Before that, up to `7e7c917`: phone polish step 1, the wrapping-fence trial, the track-mode fix, the move's
  water-hold message, the openpasture bridge (local tool).
- **Not live:** the L1 base-radio build (`firmware/base_l1/`, board firmware only; nothing on the server changes).
- **Built, never checked on anything real:** all of it. Results so far: [docs/test-results.md](docs/test-results.md).

## Design review (2026-12-08)
Owner and Claude walked every subsystem: [docs/design-review-2026-12-08.md](docs/design-review-2026-12-08.md). Leanings, not rulings: LoRa + base first (coverage varies by ranch), solar stays, a dead strip at the fence beats false beeps, fence or nothing (pulse is the critical path). Cheapest next tests are listed there. §8 adds the pulse-stage discussion with ChatGPT as reviewer: three kinds of failure, equipment accountability, open questions on panic and perimeter.

## Radio: 500 kHz (2026-12-08)
Collar and base now default to **SF9/BW500** (build settings `FC_LORA_SF`, `FC_LORA_BW_KHZ`; gateway `OP_DATR`), the FCC
single-channel case; BW250 needed hopping. SF9 vs SF8 (OpenCollar's plan) is picked at the two-L1 range test (owner).
Not yet: the simulator still models SF8/BW250 (82 vs 77 ms a status frame, receive sensitivity fixed at -124 dBm either
way), `tools/battery_budget.py` likewise.

## Last session (2026-12-11, pulse board v1 readiness and Codex audits)
Owner: no "ready" without the table (verified / board-only / not checked), fear of an order wasted on a simple miss. Done:
- Readiness table `hardware/stimulus/docs/readiness-v1.md`, rewritten after Codex's challenges: manufacturing data checked,
  an experimental bench build, full voltage and iron recovery not proven. Claude's own overclaims withdrawn (Q1 "full on",
  lamp 47 %, "every unknown has an iron fix").
- Codex PRs #111-#114 merged and triaged. Fixed: Wio ARM at a fixed 40 kHz (now the charge schedule); every FIRE edge spends
  the pulse budget and the history is saved before FIRE (fail closed, owner: SAFE); bench sketch `p`/watchdog/1.05 V stop/30 ms
  SCR reading; ≥ 7 µH coil on the dummy load.
- **Bring-up now runs on a Wio with the collar firmware (owner, 2026-12-11: no separate test bench).** Console commands
  `vcap`, `charge`, `pulse`, `run`, `fire`, `stop` in `firmware/collar/src/main.cpp` (pulse-board build, unprovisioned only;
  `charge`/`pulse` use the real PulseSequencer). Builds for the Wio; never run. ESP32 sketch retired. Buy a Wio with the board.
- **Board faults no longer silence a collar (#131, owner 2026-12-11):** slow charge, no rise or a failed save skip one pulse
  and alert; only over voltage, charged-on-its-own or an uncommanded drop latch. 67 host tests pass.
- Codex PRs #115 (order assessment: yes-after) and #116 (startup interlock) merged and triaged: stage 1 now 130 V
  (C2), T4★ wording (C1), C3 closed by the Wio drive, S1 noted (firmware never fires during ARM start). No copper change.
- Proportionality assessment (`docs/audits/proportionality-claude-2026-12-11.md`) acted on (#132): lockout at the 1 J energy
  ceiling not 327 V; `cal` sets vmax and charge timeout per collar; withheld-pulse counters by gate (1 sim day: 0 withheld).
  68 host tests; both Wio builds clean. Lamp off the collar version (STATE Open).
- v1 re-released at 92ce20b (owner): Q1 AO3422, R35 land; patched in place (tracks identical), rebuild check, schematic and
  renders rebuilt, 20/20; Codex's delta check clean (D1 RISK accepted, T0 joint check).
- Next: the owner pastes `hardware/stimulus/review/PROMPT-assess-v1-2026-12-11.md` to an outside model; then the order call.
  Open: T1's winding capacitance (only a board shows it); CP2 HIT sim still 0.5 Ω (NOTE).

## Last session (2026-12-10, sim assessment, `tools/ranch_diag.py`)
Owner: "why can't we dial in cows, fences and moves"; asked for a top-down look, not another research doc. Method: one
reproducible 50-head sandbox ranch, every true fence crossing logged with each layer's state (truth kept apart from the
collar's belief). Findings (Claude, seeds 1-2, so SEEN not settled):
- Clean runs (Starting paddock; big paddock then guided move into it; plain send) **do not strand cows**: all moves
  completed, every step-out returned within minutes. The cow model and the move logic held up in these.
- **GPS sleep is what lets cows out.** Same seed, 4 days: demo preset (`gnss_mode = 1`, owner 2026-12-04, battery) 29
  line crossings and 4 escapes; continuous GPS 11 crossings, 0 escapes. A firmware power setting, not the cows. **Presets now continuous GPS (owner, #122).**
- **The app contradicted the firmware.** The "Outside the fence" card said the collar stays quiet after an escape; since
  #112 it guides her home (sound while she heads further out, 30 min). Card now says which case (escaped vs fence
  switched on while outside, which really is silent).
- Not reproduced: Logan's screenshot (4 cows 150-250 m out, 2 h after a move). Needs his sandbox's history; run
  `tools/vps-pull.sh` or send the ranch export.
- Open (firmware, owner's call): an escaped cow stays ESCAPED until 5 m past the warning zone, and gets no outward
  warning between the zone and 5 m outside (proposal: sound only there, #124). ~~OUTSIDE_ON_ACTIVATION is never guided home~~ built as a PROPOSAL, sound
  only, no pulse (#123, tests in `test_cue.cpp`).

## Last session (2026-12-10, review framework)
Added `hardware/stimulus/docs/engineering-review-framework.md` (self-audit stages A1-A8, checklists, reasoning methods, review split; no pass/block gates),
`electrical-math-workbook.md` and `parts-selection-method.md` (all PROPOSED, nothing decided; no hardware or board file changed).
Found while writing: handling sheet bleeder τ fixed to 0.15 s (was 0.17 s, 16.8 µF); E3's double-fault 1.81 J used 16.8 µF
(1.61 J at 15 µF + 10 %, checked 2026-12-10; correction lines added in E3 and STATE P12). Owner picks: whether v1 adopts these audit methods (a decisions row), and the pre-layout fresh-context circuit review.

## Last session (2026-12-10, pulse board)
Pulse board v1 (rev B, #120): engineering topics 1-4 reasoned and written (`hardware/stimulus/review/v1-engineering-log-2026-12-10.md`, 14 weak
points for auditors), store 10 + 5 µF (#121), T2 core note (EI steel and nanocrystalline kept open, owner), layout brief
(`hardware/stimulus/docs/v1-layout-brief.md`). Layout runs L1-L8 in `hardware/stimulus/STATE.md`: best is **68 × 60 mm (2.68 × 2.36 in), 0 DRC
errors, 4 open connections** (U2 GND pin, VCAP_ADC, HIT to J1/J2); 62, 65 and 70 mm wide and pre-routing were worse. Next: hand-route
those 4 in `gen/gen_board_b.py`, then renders and the fit check with the owner. Nothing ordered; release.py not run.
**Later the same day:** v1 fully routed at 68 × 60, 0 errors, 0 open (H13), 18 checks pass, fit-check page with renders
(`hardware/stimulus/STATE.md`). Codex #89 (checked): it does not fit the v0 top unit (29 mm clear height; ~26 mm under the
board plus top parts, T2 ~45 mm cube). **Owner chose: grow the top unit around rev B + T2 (#127).** Next: resize the top-unit
CAD around the board, T2 and cells, re-check balance (#89 F2), then fab files for rev B. PRs #78-#91 all merged (Codex audits
#89-#91 as records; their findings open for the owner). Fixed #90 F2: a failed GPS suspend left the GPS rail off for good
(`firmware/collar/src/board_hal.cpp`; builds for the Wio, not run on a board). Open from Codex: #90 F1 (a fallback battery
or temperature reading can clear a real alert), #91 F1 (walk replay motion mode 0 vs the Wio's 1), #91 F2 (walk page calls a
clean 30 m walk "standing"), #89 F3 (first-100 cost leaves out the pulse stage).
**Top unit v1 built (#128):** concept 1, 75 × 141 × 58 mm, 0 interferences (`hardware/collar/cad/top-unit-v1.json`, renders in `hardware/collar/renders/`). Balance (Codex #89 F2): top ~463 g (inferred) vs the 315 g counterweight. **Owner, 2026-12-10: weights wait until parts are ordered and can be weighed** ("plan the weights till I have ordered stuff"). 
**Base clock fixed (Codex #92 F1):** the base radio held the Pi's time frozen from connect, so every uplink after the first carried the connect time. Now `BaseRadio` anchors the Pi's UTC to its own ms clock (`utc_now()`), and the agent re-sends the time hourly (`TIME_RESYNC_S`). Tests: `base_time_advances_between_syncs` (firmware, 63 pass), `test_time_is_resent_hourly` (agent, 9 pass). Not built for the base board or run on hardware. **#92 F2 fixed:** `OP_RANCH_CLOCK=wall` (default in `deploy/compose.yml`, the real-ranch setup) keeps the ranch clock on the engine's UTC, so an old backlog no longer hides silence; `radio` (default elsewhere, so the VPS demo is unchanged) keeps the old behaviour. Test `test_old_backlog_does_not_wind_back_a_real_ranch_clock`. **Deployed 2026-12-10 at 974cf5d** (owner asked; all four services up, base online). v1 pulse board: stage 2 of 3 (#129); Claude self-review round 1 in `hardware/stimulus/audit/FINDINGS-B-round1-claude-self-2026-12-10.md` (F-B1 fixed); outside review prompt `hardware/stimulus/review/PROMPT-v1.md`. **Later 2026-12-10: v1 reached stage 3 (owner accepted the hardware-only points):** fab files, schematic, bring-up and handling sheets, AUDIT round 5 (self-review, not independent). **Released to `hardware/stimulus/fab/B/` (dcd34dc; re-releasable until ordered); nothing ordered.** Outside review still wanted when there are Codex credits. #92 itself (Codex's audit file) still open as a PR.

## Last session (2026-12-09)
**Overnight runner (2026-12-10, owner asked):** `tools/overnight.py` (bench, ablation, sensitivity, stepcheck; assessment in `docs/research/overnight-compute-2026-12-10.md`). Tested on tiny runs only; nothing run at scale or on the owner's laptop (start with `bench`). Also fixed: `calibrate --seed N` now moves the fence seeds (they were always 1 2 3).

**Pulse board v1 (2026-12-10, #120):** the one board we order is a merge of the proof design (old rev A) and PR #80's collar layout, letter B, middle size, in the top unit; keeps J2 and the lamp. Owner: reason through the engineering before choosing one layout. Topics in order: HV isolation, store caps, pulse loop, wires and edges, then size (`hardware/stimulus/STATE.md`). First draft route 59 × 56: 24 DRC errors, not chased. PR #80 closed with a thank-you (owner OK), its content on main. Settled 2026-12-10: power feed splits at the cell (LEANING); store 10 + 5 µF KNSCHA, 0.73 J, worst fault 0.98 J (#121, CHOSEN). Collar architecture A (LEANING): pulse stage and T2 in the top unit, electrodes run down the strap from it (as eShepherd, Nofence and the owner's field photo). Topic 4 (2026-12-10): T2 core reasoned (`hardware/stimulus/docs/t2-core-2026-12-10.md`; EI steel and nanocrystalline kept open; T2 must give ≥ 7 µH series L); Wio L1 measured from Seeed's DXF (50.8 × 52 mm; its 4 pads are all the pulse board's); box arrangement held until T2 is real. All v1 layout constraints in `hardware/stimulus/docs/v1-layout-brief.md`. Audit trail with 14 weak points: `hardware/stimulus/review/v1-engineering-log-2026-12-10.md`.

**PR #80 (draft, Shelby's AI):** a collar-size layout of pulse board A (57 × 55 / 60 × 52 mm). Owner: take it into consideration;
recorded in `hardware/stimulus/STATE.md` "Open" with what it needs (rebase for F1/D4, screw near P1, HV under the caps). Review
from the repo, no packs: `hardware/stimulus/README.md` (owner, 2026-12-09).

**Pulse board engineering audit E1-E12 done (Claude in session, 2026-12-09, `hardware/stimulus/review/ENGINEERING-AUDIT.md`, summary at its end).**
No BLOCKER. Owner said yes to two circuit changes, both on the board with 12 checks passing: **F1**, a 1 A fuse on the charger branch (a shorted Q1
put ~6 W in R3, E4-1), and **D4 = S5MC** (the 1 A reverse clamp carried up to 262 A of freewheel current, E7-1). Bench plan gained **T9**, the
FIRE interlock test (no bench test checked it, E11-3). Open: bench measurements a multimeter can't make (T2 leakage and di/dt, freewheel current,
HIT calibration) and collar firmware/layout items (ARM high-drive pin, watchdog, dump-failed check, two OV comparators: owner). Not ordered;
an independent reviewer per audit (PROPOSED) is the owner's call.

Pulse board A, parts stage (Claude in session; owner calls via the question tool). Detail: `hardware/stimulus/STATE.md`
P1-P17, decisions there and in #113/#116. **Stopped at:** parts stage done, 12 checks pass (`ae03a11`), not ordered.
- Fixed before any money was spent: the OV cut and FIRE interlock didn't work on the real ARM pump (P1-P3); the VCAP pin
  went over the MCU limit at the fault ceiling (P13, R27 82.5k); a 0 Ω link rated 10 A carried the 207 A pulse (P14).
- New `checks/stress.py`: every fitted part against its ratings at 345 V (normal) and 442 V (fault), -40..85 °C.
- Owner: **OV cut raised** (322-345 V, worst case 1.10 J, TVS 2 × SMBJ180A, "DANGER 345 V"); **C6B kept**, measured at
  bring-up; **transformer only**, every other output ruled out, D too; T2 doesn't gate board A (leaning: any transformer
  on the pads for a first firing test; board A is the CDI ignition topology).
- **Guided move stuck in the sandbox (owner report, fast-forward):** a move sat 3+ ranch days "holding behind the old
  water" with 46 of 50 cows in the new paddock. Cause: the back had closed past the trough while 9 in 10 were across;
  cows spread to graze, the count fell (a cow counts only 20 m in from the edge: 38 of 50), and the hold re-armed
  behind the back line, so no step could pass. **Owner (LEANING, 2026-12-09): no water hold at all** ("a rancher isn't
  going to move somewhere ... there's no water, and cows will follow each other too"); counting before moving won't
  work on a real ranch. Removed from v6, v7 and v8 (`d105036` then this fix); test
  `test_the_back_line_closes_past_the_old_water`. The move screen's "no water in the new paddock" warning stays.
  **Not deployed yet** (owner: deploy once this is in).
  The first release try (2026-12-09) stopped on 2 older failures, both fixed: the walk page's `collar.wasm` was stale
  after the charge-rise fault (`9285a78`), and the home-pulse monitor test's fake lacked `audio_scale_s` (`bf159e9`).
  Live `5c432c6` (2026-12-09); the sandbox move stepped again at once (fences 20, 21). **Cows "getting out" of the
  target (owner report):** sandbox logs show 364 leave events by all 50 cows, 325 under fence 15 (the step frozen
  2026-06-08 23:26 to 06-11 12:35 ranch time by the water hold), 362 with no warning zone: they walked back into the
  opened ground their collars still allowed (old paddock + lane + target) to graze it, not out of any fence. No
  ESCAPE events; 23 pulses, none inside the target. The stall was the cause; the final fence still waits for all.
- Outside the repo: ADHD output mode always on (the i-have-adhd plugin's flag), and a `big-picture` rundown skill.
- **Next on the board:** the pre-order audit round (Claude, ~1-2 h), only when the owner says go. Then, on owner's word
  only, `release.py`. Not run: a deploy (nothing user-visible changed).

## Last session (2026-12-08)
**Later the same day (pulse stage):** the owner set the pulse stage as the collar's real stage (not a bench board), 300 V
single rail, 1 J per shock as 3-4 pulses, no custom-magnetics dependency, no assumed miniaturisation (#116 a-j). Then,
on the owner's word, all six output architectures we had gone round on were designed and carried as fitting variants
(#116 k): netlist generator `hardware/stimulus/gen/gen_sch.py`, sims in `hardware/stimulus/sim/`, data in BLOCKS.md B9,
audit hand-off in `hardware/stimulus/AUDIT.md` (for Codex / ChatGPT). Nothing chosen, nothing built, nothing bought
(the owner won't buy reference gear). Next: film store for the transformer variants, LCSC numbers, KiCad files.
Released item 1 (live `e566c15`; Postgres/PostGIS mismatch fixed on the box, install.sh now upgrades them together).
Built: gateway base (Semtech UDP forwarder, `base/agent/gateway.py`), the ~$29 L1 base radio (`firmware/base_l1`), collar
BOM + top-unit CAD + ranch quote (all unbuilt, unmeasured). Design review with the owner (`docs/design-review-2026-12-08.md`,
§8 the pulse stage with ChatGPT reviewing; leanings, not rulings). Owner calls: **cattle pulse 1 J stored**, caps swapped
from there (#113, constant 1000 mJ); slower current-limited charging; mechanical (enclosure, strap, electrodes) waits for
real hardware; no welfare trial ("independent validation" was ChatGPT's wording); firmware limits enough, no hardware rate
limit; **radio to 500 kHz**, SF9 default, SF9 vs SF8 at the range test (`963aebf`). Pulse board sprint planned, not started
(`hardware/stimulus/STATE.md`: rev A bench board, 3 days to fab files; LT3750 found nearly out of stock). OpenCollar
protocol v2 compared read-only: same principles, not compatible on the air; their fence-geometry vectors are a cheap
check on ours. No contact with the openpasture author until he answers the emails or #35 (no replies, checked
2026-12-08). Not run: a release (main is ahead of live; nothing user-visible changed).

**Open for the owner:** could a virtual fence ever be a ranch's outside boundary (`SPEC.md:98` says keep a physical
perimeter, provenance unknown)? How should a frightened run differ from a deliberate push? Both from ChatGPT's review,
§8 of the design review. The welfare shut-off question (2026-12-07, "Idk") is related.

**Overnight lab (`runs/lab-2026-12-08`, pinned `8624be8`, ~6 h, 74 jobs, 0 failed, canary matching):**
*Still valid for containment and pulse rules; its energy / charge / stim-fault figures predate pulse board v1 (15 µF, 312 V). Not re-run (Claude, 2026-12-11): sim cows don't react to energy, and no open decision depends on it. Re-run when one does (e.g. after bench numbers replace the charger model).*
- Walk page carried stale firmware (`test_committed_collar_wasm_is_todays_firmware`) after the 1 J change: rebuilt,
  test now checks pulses ≤ 1.0 J (`20d93d4`). The live walk page is still the old build, but
  only the ceiling constant differs, so walks behave the same until the next release.
- 1 safety violation, `000065-sim-9`: collar 13 pulsed after 10.18 s of a 15 s warning, 18 min in, fence active at
  626 s, before its config downlink. Same as lab audit A3's early cases: the collar runs its 10 s default until the
  config arrives; the monitor compares with the commanded 15 s. Not from today's changes. ~~Open: pulse before the ranch config?~~ Owner (2026-12-08): pulsing on defaults is fine; the
  sim's monitor now checks against the warning length the collar was running (`OpSimPulse.audio_scale_s`): the same
  run's first hour re-run, same pulse, 0 violations.
- Stim faults appear only where `pulse_fault` was injected (2 runs, 2 each); slow charging (0.5 W) at level 3 showed no
  misfires. That was at 0.3 J; levels now reach 1 J (2-3 s at a current-limited charge, est):
  `CHARGE_TIMEOUT_MS` 3000 is the arithmetic risk, already in `hardware/stimulus/STATE.md`.
- Compare (our core vs OpenCollar's, 12 runs): inside 0.986 vs 0.991 mean; ours lower in 1 of 12 (0.832 vs 0.901).
  Pairs: a shorter warning sound (5 s) lowers containment in both audio-scale pairs; zone-width pairs disagree with each
  other (one run's worst is 50 m, the other's 5 m): noise at one pair each. Simulated cows are uncalibrated (A5).

## Last session (2026-12-07)
Strategy (ChatGPT PRs #78/#79, still open as context): FOSS, openpasture and business as three projects (#115);
subscriptions allowed for optional service (#8); pulse energy reopened, requirements first (#113). Posted
[openpasture#35](https://github.com/open-pasture/openpasture/issues/35); plan on no reply. Built: Walk the fence (owner:
"dope idea"); with it found and fixed a firmware gap (first fix out of SAFE slept the GPS 30 s, `96bab45`), then GPS
sleep by her own speed (`95e02f9`); firmware 3 finished (item 1). Traced openpasture's stalled sweep: our cow model
ignores loudness, their collar's only cue to direction (their `cue.h`); a search behaviour was tried and reverted (no
gain with position-based sound). Stopped at a good point: item 1 needs only the owner's word to release.

**Open for the owner:** a welfare shut-off like OpenCollar's (stop cueing after 3 escape cycles in 24 h until a person
clears it)? Asked 2026-12-07, answer "Idk". Cow loudness modelling: only if sweeps or openpasture matter again.

## Later (not this week)
Buying hardware (needs money; on the books, LEANING owner 2026-12-08: one Wio Tracker L1 Lite as collar + one Heltec Wireless
Tracker V1.1 as base, for a GNSS side-by-side; not ordered. Both build: `firmware/collar/boards/`) · GPS log beside a fence (waits for the board) · the test lab (off) · cow-model work ·
GPS mode default and false warnings near the line · Android app packaging · shared ranch logins · offline herd data ·
backup restore practice · event queue rewrites ~1 KB of flash twice per event (`collar.cpp:144`, `:531`): append records instead · delete old database dumps holding visitor IPs by 2026-12-30. Every older item with its detail:
[history/open-items-to-2026-12-07.md](docs/history/open-items-to-2026-12-07.md).
