# PLAN — where Fencecraft is on the road, and what's next

Status: **Phase 1 of [ROADMAP.md](ROADMAP.md): one engine** (#102, owner, 2026-12-01). Live release `5b1b0fb`
(2026-12-02, audit fixes) at https://ranch.flyboybyte.com with sandboxes at `/mine`; deploy with `deploy/vps/ship.sh`. Board chosen:
Wio Tracker L1 (#101), none bought; hardware paused. Last updated 2026-12-02.

Read [ROADMAP.md](ROADMAP.md) first: it says the order of the phases. The repo is in **rooms** (collar `firmware/`, base, engine `server/`, app, sim, pulse board `hardware/`, deploy), each with its code, its `docs/` and a README in one shape; index: [docs/README.md](docs/README.md). This file says where we are, the next steps of
the current phase, and every open item. Everything this file said before 2026-12-01 (the dated "done" table, parity
tables, tracks A/F/R/B-E, sim queue Q1-Q10, the older demo steps) is kept whole in
[docs/history/plan-to-2026-12-01.md](docs/history/plan-to-2026-12-01.md). Decisions and their why: [docs/decisions.md](docs/decisions.md).

## 1. Where we are
The whole system exists **in software**: real collar firmware (C++, 42 tests) runs on simulated cows in a simulated
pasture, talks over a simulated radio to a real base agent, engine, database and phone app, live on the VPS as a public
demo with a private sandbox per browser. Cows are fitted to real USDA steer collars (scoreboard 72/81). **No hardware
exists** and **no rancher has seen it** (0 interviews). Honest assessment: [where it stands](docs/audits/where-it-stands-2026-12-01.md).
Business: [business plan](docs/business/business-plan.md). The open competitor: [openpasture](docs/research/competitor-openpasture-2026-12-01.md) (#103).

## 2. Status by layer

Live verification **2026-12-02**: release **`6934f08`**, all four services active, public health check OK,
30 collars on herd fence 6, base online with zero backlog, and collar reports received after the simulator restart.
The live checkpoint now contains finite float64 battery state with shape `(30, 5)`; phone UI cache `pasture-61`
serves the battery inspector. Deployed via `ship.sh`; VPS-only DB backup `pre-20261202T133631Z.dump` and source
rollback copy `~/open-pasture-b1dde70-pre-continuity`. Tests used an isolated cluster, which was stopped and removed.
✅ built and tested · 🚧 partial, or built but unproven · ❌ not started · ⏸ paused or deferred by the owner
Feature by feature: [features.md](app/docs/features.md).

| | Layer | State | Evidence |
|---|---|---|---|
| ✅ | Collar firmware core | Fence check, cue state machine (audio, pulse, escape), hard limits, crypto, protocol, fence download, event queue. Not built: activity, bulk log and time-beacon messages | 42 C++ tests; [firmware-spec](firmware/docs/firmware-spec.md) |
| ✅ | Simulator | Firmware unchanged on simulated GPS, radio, battery, solar, pulse board; 30-100 cows; 154 settings in ranch files (margin added 2026-11-30) | [sim/README.md](sim/README.md), [sim/ranches/](sim/ranches/) |
| 🚧 | Cow model | Fitted to CPER steers. A/C scoreboard **72/81** over 3 seeds (2026-12-01, after water trips 12 → 19 L); E 6/9 on held-out steers (not re-run since); fence B+G 5/8; good enough under #102 | [cow-fitting](sim/docs/cow-fitting.md), [cow-model §9](sim/docs/cow-model.md) |
| ✅ | Base agent, engine, app | Ingest, Postgres+PostGIS, alerts, fence editor with keep-outs, delivery, history, heat map, exports | [engine.md](server/docs/engine.md); 240 Python tests passed 2026-12-02 (8 skipped) |
| ✅ | Public demo | Live: 30 cows, daily strip grazing, explainer, feedback form, IP log (30 days, placeholder). **View only since 2026-11-30** (#76); the admin can still edit. 2026-11-30 23:38 UTC: 30 collars, fence v4, no safety violations, 0 feedback | [deploy/vps/](deploy/vps/) |
| ✅ | Live data pipeline | `tools/vps-pull.sh`: per-day and per-fence learning, fence targets on live data | [sim/README.md](sim/README.md) |
| 🚧 | Sandbox | **Live 2026-11-30** at `/mine`: browser-owned ranch, presets, full app, fast-forward, all settings, move preview, **Move herd** (the fence opens to a new paddock and closes behind each cow). 4 ranches run at once (live unit `--max-awake 4`), others queue. Checked live with 3 test visitors; **no long soak or crowd test**. Accounts not built | [sandbox-scope](docs/history/scopes/sandbox-scope.md), [review](docs/history/audits/claude-pr-review-2026-11-30.md) |
| ✅ | Website | **Live 2026-12-02** at https://flyboy-byte.github.io/fencecraft/: landing page + the [manual](docs/manual.md) (truth tables), rebuilt by `.github/workflows/pages.yml` on push | [site/](site/) |
| ✅ | Research on commercial app screens | Done 2026-11-30, Monil audit 2026-12-01 | [screens](docs/research/commercial-app-screens.md), [audit](docs/audits/monil-rancher-audit-2026-12-01.md) |
| 🚧 | Demo capacity and security | Worker capped (75 % CPU, 320 MB); about 55 MB used with two ranches; live data reads 8 ms median during the 2-minute check. API rate and connection limits are on, shared by all visitors, not load tested | [demo operations](deploy/docs/demo-operations.md) |
| 🚧 | Longitudinal demo research | Built and deployed with collection **off** (opt-in; the flags are not set). Retention, coverage and export/restore never tried on the VPS | [demo operations](deploy/docs/demo-operations.md#data-collection) |
| 🚧 | PWA and Android app (TWA) | PWA live: installable, offline entry, one refresh at a time, says when its data is stale. Android package and signing not made; not tried on a range of real phones | [demo operations](deploy/docs/demo-operations.md#pwa-and-android-wrapper) |
| ⏸ | Pulse board | Scaffolded, requirements drafted, unanswered; nothing ordered | [STATE.md](hardware/stimulus/STATE.md) |
| ⏸ | Collar board, base hardware, mechanics, field tests | Board chosen: Wio Tracker L1 (#101), none bought; Pi 4 on hand; nothing run | [docs index "Paused hardware"](docs/README.md) |
| ❌ | Customer validation | 0 interviews; target 5+ interviews, 2+ pilot sites | [validation.md](docs/business/validation.md) |

## 3. Now: Phase 1, one engine
Design: [sim/docs/ranch-engine.md](sim/docs/ranch-engine.md). Rule (#102): the engine serves the collar and the
business; cows only change when a test needs it.
| # | Step | Done when | State |
|---|---|---|---|
| E1 | `Runner` holds a `Simulation` instead of its own world; collars, radio and base become parts of it | live ranch, sandboxes, trials and viewer run one world; one checkpoint and clock | ~~next~~ **done 2026-12-01**: `Runner.world` is a `Simulation` (land, grass, weather, cows, clock); collars' clock checked equal; `state.npz` keeps the world's settings and `opsim-cows --from-ranch` opens it (tests/test_one_world.py). Live since 2026-12-01 |
| E2 | Part registry: collars, bases, troughs, gates as things with ids, added and removed while running | a collar can be fitted or taken off a cow in a sandbox ("Off fence", Monil audit #4) | **sim half done 2026-12-01**: collars are fitted parts; drills "Break one collar strap" / "Put it back on", kept across restarts (troughs and gates were already world parts). Per-cow **Off fence / Back on** built 2026-12-01 (#106): new `FENCE_OFF` message end to end, cow sheet buttons, tested through the real firmware in a sandbox |
| E3 | Faults as parts with a timeline (GPS spell, base outage, muddy panel, slowly failing battery) | drills survive a worker restart (was F5); a slowly failing battery exists (was F6) | **done 2026-12-01**: `sim/opsim/faults.py`; drills, `--fault`, ranch files and outages on one timeline kept in `state.npz`; failing battery via a new `leak_ma` collar-sim input; tests/test_one_world.py |
| E4 | Viewer shows collars: rings, cues, battery, radio links | tap a cow in the viewer, see her collar | **first half done 2026-12-01**: `Runner.collar_truth()`; the sandbox cow sheet shows "Inside the collar right now" (state, sound, battery, GPS, fence and metres to its line, faults, on/off the cow, distance to base). **Map half done 2026-12-01**: Herd movement card → "Show the simulator on the map": true collar positions (amber sounding, pink pulsing, brown dropped), a dashed line from the app's dot to her, radio lines from the base mast (red when unplugged) |
| — | Guided move: the merged trend design ([guided-move.md](sim/docs/guided-move.md)): line follows predicted positions, warning zone widens for cows trending at it | 3-seed trial: no cow loose, pulses ≤ v4 (gate changed 2026-12-02: v6 against an open move on the same cows; v7 is F24b) | **v6 built 2026-12-01**: gate passed (none loose on 3 seeds, 34/33/30 pulses vs v4's 39/40/52 on today's code); the map draws trends and the back line. Collar half (warn on time to the line) not built |

### Work queue (2026-12-02): start here
Each batch is **one** commit series, **one** full test run, **one** deploy (the owner is credit-limited: no subagents).
Every batch updates `docs/manual.md` in the same commit (F25). The detail for each F-item is in §4b.
Order confirmed by the owner 2026-12-02.
| Batch | Items | Needs first | Done when | Size |
|---|---|---|---|---|
| W1 fix today's gaps | F21 (base with no counters gets a reservation), F23 (drill ids, no double hit) | — | Codex's #63 R1 and #64 D1 cases pass as tests | S |
| W2 trust and demo | F3, F4, F5, F9, F10, F12, F15-F19, then F13 (live rotation, sim owner static) | W1 | each row's "done when"; phone walk at 412 px; F13 visible on the public ranch | M |
| W3 move evidence (research, no code) | F24a: studies → `sim/docs/move-evidence.md`, bands M1-M6 | — (any time; cheap) | the file exists, every band sourced or "no data"; owner read it | S |
| W4 move numbers (no code change) | F24c: battery and airtime for move mode at 1, 2, 3 and 5 min (one small script, `tools/airtime.py`); F1 and F2 re-runs on today's cows | — | a table in guided-move.md; the owner picks the rate | S |
| W5 move system v7 in the simulator | F24b parts 1-3 behind a setting (push fence, move-mode config, recovery (a)); lane-following cut; old-water rule from positions | W3, W4 | F24b gate: against v6 and an open move, same cows, no `--grazed`; owner watches the map video and decides | L |
| W6 protocol and firmware | F11 (pulse-budget flag), F20 (safe version reuse), F22 (radio ceiling and renewal), move-mode deadline in firmware, collar part 4 (warn on time to the line) | W5 decision for part 4 | firmware tests and protocol-spec rows; sandbox shows each | M-L |
| W7 cows | F6 step size, F7 water memory, F8 refit, F24 cow side (mechanism from W3) | W3, W5 | cow-model bands incl. M1-M6; F1 gate re-run | L |
| W8 OpenCollar | F14 (licence check first, then Codex's gates) | W1-W7 | Codex #58 gates | L |

**Engine continuity repairs (built 2026-12-01, deployed 2026-12-02 as `6934f08`):** guided moves retain connected ground,
check the encoded polygon against cows and predicted positions, and finish only when every participating collar runs
the final fence. Physical batteries now checkpoint independently of firmware flash (including low charge and failing
cells); the sandbox collar inspector shows used/solar mAh and fault drain in mA. Existing pre-battery saves remain readable; their missing energy history cannot be recovered. Regression
checks: `tests/test_guide_geometry.py`, `tests/test_one_world.py`, and the guided delivery test in `tests/test_engine.py`.
The original [audit](docs/audits/codex-engine-moves-2026-12-01.md) remains as the record of what failed and why.
Verification: full candidate suite 223 passed / 8 skipped; final scoped checks 31 engine/geometry and 26 native/sandbox;
41 firmware tests; phone UI inspected. Final unchanged 3-seed move gate passed: no loose cows or escapes, pulses
34/31/30 (v4 ceilings 39/40/52). Failed attempts are preserved in the guided-move doc. No Docker or live DB used in tests.

**Carried into later phases** (from the old tracks; history has the detail):
| Phase | Items |
|---|---|
| 2 collar | board layer for the Wio L1 (needs #51 Zephyr vs Arduino); firmware GPS/sleep power policy; firmware version in STATUS; event times before the first fix; collision loss at 100 collars; collar-off detection; Renode |
| 3 business | ranch-year report; bases needed per ranch; support load from alerts; battery by season (`tools/battery_budget.py` vs engine) |
| 4 show | Monil-audit proposals still open (Off fence/Back on done 2026-12-01, #106): training card, "Pulse paused" alert, quieter map and tappable chips, rotation checks lanes/water when made, paddock "resting" timing, escape check-list, phone trims ([audit §4](docs/audits/monil-rancher-audit-2026-12-01.md)); paddocks and a rotation on the live ranch (owner's call); simulated-data hygiene and NRCS 528 / lease reports (from openpasture) |
| cows, only if a test needs it | rest bouts (A2/A4), calves slowing mothers (C3), warnings rising over a week (B2), classes (C/D) |

## 4. Open items, all in one place

### 4a. Open with the owner
Product and demo (these affect current work):
| # | Item | Default until answered |
|---|---|---|
| #30-#35 | "Those safety rules are dumb": which, and why, not said. **2026-12-02: the owner kept the pulse rule (after full sound, only heading out) for move system v7.** They run in the sim (sound ≥ 5 s before a pulse; 3 warning rounds then give up; no pulse standing or not heading out; no cue when a fence moves onto a cow; daily cap) | unchanged, proposals |
| #77 | What "believable cows" must cover (leaning: doubling warnings fixed, plus on-screen oddities) | that |
| #87 | How a herd move works (Claude's proposal): open the fence, close behind each cow once 9 in 10 are across; alert after 24 h; replaces the sandbox's staged move ([choices](docs/history/scopes/herd-move-scope.md) §7). With #89, the choices made while building | live as proposed (the owner asked for it to be built and deployed, 2026-11-30); change any choice on their word |
| #74 | Copy the best of each app (leaning). Research done 2026-11-30: [what to copy](docs/research/commercial-app-screens.md) §6 | Claude's order there is a proposal |
| #69 | What "really autonomous" must cover for the live ranch | recover a bad fence, say when down, backups (A12) |
| #66 | Sandbox details: one per browser? keep history on reset? lifetime? max speed? daily fence moves on? | [sandbox-scope](docs/history/scopes/sandbox-scope.md) §11 |
| — | Visitor IP log retention | 30 days (placeholder) |
| PR #14 | Merged without review; its cow plan order is a proposal | keep |
| #75 | Walking the herd: built as **Move herd** (live 2026-11-30); schedules or chains of moves are not | one move with a start time |
| — | Merged but not in our plan: research data collection (opt-in), Android wrapper prep, collar repair note | keep, collection flags off |
| — | Sandbox slots: 4 run at once (live unit; code default 2), unwatched ranches keep running capped at 60x (#85) | 4 |
| — | Six database dumps on the box (before the sandbox, steps 3-6 and paddocks) hold visitor IPs | delete all by 2026-12-30 (the visitor log's 30 days) |

Later (hardware is paused, or not needed yet):
| # | Item | Default |
|---|---|---|
| R7 | Pulse ceiling: docs ~0.7 J cattle / 0.34 J sheep; code 450 / 340 mJ | code values |
| #54 | How the collar judges movement (GPS cadence near the fence) | current firmware rules; move-mode reporting rate is F24c (W4) |
| #51 / #23 | Firmware framework: Zephyr vs Arduino | undecided |
| #13, #19 | Collar board | undecided |
| #43 | Pulse topology: SCR + cap (leaning) | Claude's design stays a proposal |
| #50 | Go/no-go criteria for the pulse board | ROADMAP's proposed criteria |
| #62 | Breeding states and alerts in the sim | not started |

### 4b. Known problems (found, not fixed)

**Full audit 2026-12-02** ([Claude](docs/audits/claude-full-audit-2026-12-02.md); Codex
[#56](docs/audits/codex-collar-base-recovery-2026-12-02.md) and [#57](docs/audits/codex-cows-world-engine-2026-12-02.md),
merged). **Fixed 2026-12-02 (owner: "fix all"):** Claude #1-#7, #9, #10, #13-#16 (except below);
Codex R1 counter reservation, R2 slot only after auth, R3 fence-active matched to this collar; C1 calves stop at wire,
C2 touching wall pieces, C3 no credit for a missed beep, E1 checkpoints keep world edits. Regression tests:
`tests/test_audit_2026_12_02.py`, `test_cow_world_audit.py`, `test_history_promote.py`, two in `test_one_world.py`,
one in `test_agent.py`, firmware `base_frames_that_fail_authentication_take_no_collar_slot`. C3 changes learning, so
cow scores were re-run (cow-model §9). **Still open, scoped:**
Scoped 2026-12-02 (PROPOSED, Claude; owner: "just wait, come back to this", so none started). Codex PRs #56/#57 merged 2026-12-02, findings fixed above; #58/#59 merged and scoped as F9-F14. Each item: steps, done when, size; suggested order.
| # | Problem | Steps | Done when | Size |
|---|---|---|---|---|
| F1 | Guided-move gate not re-run on the changed cows (walls C2, learning C3) | `tools/herd_move_trial.py --modes guide --grazed 1 --seeds 1 2 3 --jobs 3`; compare to 34/31/30 pulses, none loose | no cow loose, pulses no higher than v4 (39/40/52); numbers in guided-move.md | S (runs ~1 h) |
| F2 | Cow scores after C3 (missed beep no longer teaches) | `calibrate --fence` seeds 1-3 (seed 1 running in `runs/rescore-2026-12-02/`); update cow-model §9, drop its "20/20" lead, fix cow-fitting's settings list (`thirst_trip_l` 19, `night_makeup` 0.3) | §9 shows today's A/C, B, G per seed | S |
| F3 | Battery shows 85 % after a wake (audit #8) | wake a sandbox made after `6934f08` twice; read `collar_truth` battery and mAh | battery carries over; if not, fix `state.py` battery restore | S (check) |
| F4 | Stored fence never switched to: alerts now, nothing re-sends it (see scope audit: M) | engine: after `active_from` + grace, drop that collar's stored delivery row so `desired_downlinks` offers it again; test with the R3/#6 setup | the collar runs it a report later, alert clears | S-M |
| F5 | App polish: one time format; legend for the simulator overlay; sandbox wakes shown as "boot" | `ui.js` one formatter: **"Day N, 7:33 AM" in the sandbox, real dates on the live ranch** (CHOSEN, owner, 2026-12-02); legend entries when the overlay is on; mark boots in a sandbox wake as "simulator restarted" (or hide) | phone check at 412 px | S |
| F6 | Cow model depends on step size (latent; production steps 1 s) | scale the per-step draws (heading noise, pause, far step, `look_around`) by dt, or fix dt=1 in `opsim.cattle.fit`; test: dt 1 vs 5 within bands | dt 1 and 5 give the same daily totals within 5 % | S |
| F7 | Water choice: always the straight-line nearest trough, even across a virtual line; never another (audit #11) | pre-register bands first (cow-model §4: a cow told off a trough's side uses another within N h). Then: **she learns to avoid** (CHOSEN, owner, 2026-12-02): water by distance plus a learned cost for crossing a line she's been warned at (her own memory, no map knowledge, #97); re-fit B; rerun F1 | bands met; F1 gate passes | M-L |
| F8 | Fence behaviour off-band: B2 2.29, B4 1.46, G1 0.11 (audit #12) | after F7, fit B/G on held-out runs (E gate re-run) | B and G inside bands, E ≥ 6/9 | M |
| F9 | Off fence shows as done before the collar confirms (Codex #59 R1); the map hides a cow still being cued | card says "Taking off fence: waiting for her collar" until a fresh report shows no fence; same for Back on; `ui.kind` shows cue state before the request | request with the base down: stays pending, then confirmed | S |
| F10 | "Learned the fence" text still says the old rule; verdict has no evidence age (Codex #59 R2) | one shared explanation (app + weekly report) with counts, window and last warning; "met before" separate from this week | the two Codex cases read truthfully | S |
| F11 | No pulse-availability state (Codex #59 R3; needs a STATUS flag, see scope audit) | available / limited / paused / unknown with reason and age, from firmware telemetry only (GPS, daily cap, stim fault, off fence) | each cause shows its own state and action | M |
| F12 | Rotation problems (no lane, no water) found only when the step starts (Codex #59 R4; was §4b) | preflight every transition, loop included, when the plan is saved; keep the runtime checks | a 3-step plan missing a lane is flagged before it starts | S |
| F13 | Public ranch shows no paddocks, rotation or move (Codex #59 R5, Monil audit) | seed named paddocks, water and a rotation on the live sim (owner OK'd, 2026-12-02); a clear "try your own" link | a visitor can say where the herd is and what's next | S |
| F14 | Collar firmware isn't interchangeable; OpenCollar's C core can run in our world (Codex #58, #59 part A) | **after F1-F13** (owner, 2026-12-02). Codex's order: device boundary keeping our firmware; host the pinned OpenCollar core, one store per collar; its acceptance gates before any comparison; timed sounds; board image later | Codex's gates in [#58](docs/audits/codex-engine-completeness-opencollar-2026-12-02.md) pass | L |
| F15 | An open escape alert isn't squared with the collar's latest state (stays open after she's back, or closes on an old report) (Codex #60 O1) | reconcile `escape`/`outside_fence` with the newest report by collar time, not arrival order | both of Codex's orders give the right open/closed | S-M |
| F16 | A late, older report double-counts warnings (Codex #60 O2) | warnings from cumulative counters: recompute the deltas around an inserted report, in collar-time order | Codex's 0/10/20 case totals 20 | S |
| F17 | A paddock's history includes another group's moves and cues (Codex #61 G1) | attribute history by the fence each collar ran, not by place alone | Codex's Home/East group case | S |
| F18 | Battery life looks longer when a collar goes quiet (Codex #61 G2) | trend from that collar's own report times; a quiet collar shows "no new reading since …" | Codex's 80→60 % case keeps 3 days left | S |
| F19 | Weekly report says "healthy" when the health request failed (Codex #61 G3) | a failed read prints "couldn't check", never a verdict | Codex's 5 %-battery case | S |
| F20 | Fence version reuse (16-bit wrap) deletes a group's live fence (Codex #62 V1) | never reuse a version still held by a group, a pending fence or an offline collar; refuse with a clear error if none is free; keep engine identity separate from the wire number | Codex's seeded-wrap case keeps the group fence | M |
| F21 | **Today's R1 fix misses a brand-new base**: no reservation when the store has a downlink but no counters (Codex #63 R1) | always reserve before the radio may transmit (drop the `if base_fc or collars` guard; reserve from 0) | Codex's fresh-store case gives unique counters | S, **first** |
| F22 | The radio can run past its reserved range (Codex #63 R2) | firmware: the restore carries a ceiling; at the ceiling the radio stops sending downlinks and asks the Pi for a new range (protocol row + firmware test) | Codex's 1024-downlink case never reuses a counter | M |
| F23 | **Today's checkpoint-after-drill lets a retried drill hit a second collar** (Codex #64 D1) | each queued drill gets an id and its target is picked when queued; the checkpoint records applied ids; a retry acknowledges, never reapplies | Codex's rollback case touches one collar | S-M, **first** |
| F24 | **Moving the herd: the shrinking fence and the cow model, as one design** (owner, 2026-12-02: the cow gaps "need to be combined with more fence shrinking stuff") | see "F24 design" below | sandbox guided moves finish within study-based bands, with no `--grazed` thinning, no cow loose, pulses within budget | L |
| F25 | Manual rework (owner, 2026-12-02: "plan needs more manual rework") | every batch updates `docs/manual.md` in the same commit (the site rebuilds); add: the app screen by screen (what each card means), sandbox vs live ranch, the simulator's fault timeline, a glossary (fence version, zone, stored/running, report interval), and "how to check it yourself" per table; mark each table checked-against-code with a date | a cold reader answers "what will happen if…" from the manual alone (cold-read skill) | M, ongoing |

**F24 design: shrinking fence + moving cow (PROPOSED, Claude, 2026-12-02; manual §8b)**

*The loop that stalls today.* v6 closes the back line only after the rearmost cow walks on: it stays behind her
predicted position plus the zone plus 15 m, so no cow ever hears it. A cow walks on only for grass within 90 m, the
herd, or a nearer trough. In a sandbox, with no `--grazed` thinning, nobody has a reason to go, so nothing moves.
Trials hid this by thinning the old paddock's grass.

*The fix lives on both sides. Fence: the enclosure may press, within limits. Cow: she responds the way real cattle
do. #97 holds, because only the enclosure and the collar cues change.*

| Cow gap (manual §8b) | Fence side (`guide.py`) | Cow side (`sim/opsim/cattle`) | Check |
|---|---|---|---|
| Sees only 90 m; no reason to leave | **Press mode**: the back line may close to the rear cows' warning zone at a walking-pace rate, so the rearmost hear it and turn forward. Rate limits: warnings per cow per report, pulses per report (v6's hold and give-up stay), never a cow put outside. Shrinking also leaves less grass per cow behind the line | her grass search already counts the shrinking area; no change needed at first | time to 9 in 10 across, warnings and pulses per cow, no loose cow |
| Warned places remembered | each step's warnings land along the back line, so her memory ("dread") marks the old ground | already built (`learning.dread`, bears away from warned places) | dread points lie behind the line, not in the new ground |
| Lanes used only by chance | the back line follows the lane's path (cut along the route, not straight across the old-to-new axis), so an L-shaped lane still funnels | following others along a line already exists (herd pull) | an L-lane trial |
| Always the nearest trough | the old-water rule stays. The line passes old water only when the cows have drunk recently: last near a trough, from positions, time-limited. Preflight requires water in the new paddock (F12) | F7: a trough she was warned on the way to costs more (her own memory), so she uses the new one | no stall at old water in a hot-afternoon seed (v3 seed 1's 482-pulse case) |
| No real move timings | — | — | published studies first (owner): moving virtual-fence herding trials (e.g. Campbell et al., CSIRO/eShepherd, reported to herd cattle by moving the line: **to verify**) give the bands, fixed before tuning |

**F24b: the move system v7, the owner's design (LEANING, owner, 2026-12-02; written up by Claude for the next model
to build)**

*In the owner's words, condensed:* "If you design the whole system so that a cow never gets left behind then we just
run in circles." The closing fence is "literally a closing fence": not the paddock shrinking, but "a generated virtual
shrinking fence algorithm to push the cows". The algorithm decides when to shrink "based on projected and cow behavior
engine and their history". The second lever is a faster refresh during a move ("every couple minutes", even "one" for
a cow that is out), because "it's not like you move fences all the time". The third: "if the cow goes out, which is
inevitable", a strategy to get her back in, using "the same algorithm with a trend", decided by "the internal computer
that the cow is wearing combined with the server".

*Three parts and a collar half (PROPOSED shape, Claude; parts are owner's):*

1. **The push fence (algorithm).** During a move, the engine runs its own generated fence: an enclosure around the
   herd that starts as the old paddock and closes toward the new one. It is not a paddock and it is never saved as one.
   - Each step is chosen from each cow's projected path: the trend from her history plus the cow-behaviour model's
     forecast, i.e. where she is likely to head next, not only where she is.
   - It steps when the projection says most cows will be ahead of the new line by the time it lands, and holds when
     too many would hit it head-on.
   - Unlike v6, **a cow left behind is not a deadlock**: the fence keeps closing for the herd, and she goes to part 3.
   - Limits kept: v6's warning hold and pulse give-up, per-cow cue budgets, the old-water rule, and the lane-following
     cut (F24 design).
2. **Move mode (refresh).** At move start the engine sends a time-limited config: uplink every 2-5 min (owner: "every
   couple minutes") for the herd, 1 min for a cow that is out. Each fence step is pushed as soon as it is made.
   - The collar drops back to normal on its own when the move ends **or a deadline passes**, so a dead server can't
     drain batteries.
   - GPS is already 1 Hz near any line (firmware-spec §7). The extra cost is radio, not GPS.
   - Still to be numbered (F24c): battery per move from `tools/battery_budget.py`, and airtime per base. For example,
     100 collars every 2 min plus fence-step downlinks, against slot capacity (protocol-spec) and FCC dwell. The
     report interval's OTA range (1-60 min) already allows it: no hard-limit change.
3. **Recovery (a cow left behind the push fence).** "Inevitable", so it is designed for, not around.
   - **Owner, 2026-12-02:** "If she was out in a move she is still in the old paddock." So she isn't loose. She's on
     the old ground behind the closing line, and the old paddock's edge still holds her.
   - The engine gives her an **own fence = the old paddock** (minus nothing). She is contained, the collar's normal
     rules apply, and she never sits in OUTSIDE_ON_ACTIVATION. She is reported every minute.
   - Then one of the owner's two strategies (open; the simulator trial picks):
     - **(a) a second shrinking fence:** her own fence closes toward the herd with the same algorithm (her trend,
       her history), until it joins the herd's push fence.
     - **(b) a guiding algorithm on its own:** steer her with cues and no closing enclosure. This touches #97's
       "direction cues with no line", so it is the owner's call before building. Every pulse keeps today's rule.
   - Built on the per-collar own-fence path that groups use, so (a) needs no new collar behaviour.
   - A cow who runs past the old paddock's own edge is a real escape: today's ESCAPED and alert, unchanged.
4. **Collar half (merged design part 2, firmware later).** Warn on time to the line, not only distance, so the
   collar's audio starts earlier for a cow walking fast at a moving line. Better audio is what makes the push work.

*Owner's answers 2026-12-02:* pulse rule **kept** (a pulse only after the full sound escalation, only while heading out
across a line); move-mode rate **picked by the numbers** (F24c works out 1, 2, 3 and 5 min); recovery as in part 3.

*Conflicts with today's rules, as asked:*
- "You can shock him at any point during this." Today's core rule: a pulse only after the full audio escalation, only
  while heading out across a line. Changing it needs the owner and a dated why in decisions.md. Claude's reading:
  parts 1-3 need no change to that rule, because every cue in them is a normal cue at a real line.
- Cueing a cow toward the herd with no line in front of her is #97's open question ("direction cues with no line").
  Part 3 avoids it by always giving her a real line.

*Gates (fixed before building):*
- **Simulator first, behind a setting.**
- **Compare against v6 and an open move, same cows and seeds, no `--grazed`:** time to 9 in 10 across (F24a bands),
  cows needing recovery, recovery time, cues and pulses per cow, battery used per move, airtime per base.
- **Ship rule:** ship only if no cow stays out longer than a fixed limit, and pulses per cow are within budget.

*Not a new mode* (owner, 2026-12-02: "What we're doing is improving. It's definitely not a new mode"): v7 is the next
version of the guided move, built in place in `guide.py` behind a setting until its gate passes, then the default.
v6 stays only as the trial baseline.

*Order:* F24a (studies) → F24c (battery and airtime numbers for move mode) → part 1 in the simulator → part 3 →
part 2 on the simulated radio → the gate → the owner decides → firmware part 4 later. This supersedes "press mode"
above: press is part 1 with the projection.

**F24c: move-mode numbers, scoped (PROPOSED, Claude, 2026-12-02; one small tool, no product code)**

What it answers: what a move costs in battery and airtime if collars report every 1, 2, 3 or 5 minutes for the
length of a move, plus one fence step pushed every report. The owner picks the rate from this table (owner: "let
numbers pick").
- **Battery:** `tools/battery_budget.py` (read it first, including where its TX current and airtime come from) for a
  12 h move at each rate. Report extra mAh per move and days of battery per year at 1 move a week and at 1 a day.
  Sources: the firmware power policy and the simulator's `firmware.batt_mah` 3000 mAh. Tag the TX current INF until
  T3/T4 bench measurements.
- **Airtime:**
  - **What to count:** STATUS at SF8/BW250 (the protocol-spec default) for 30, 100 and 300 collars per base; uplink
    slots per interval against `N_SLOTS`; fence-step downlinks (chunks × collars, using the shared herd-fence copy);
    the FCC 400 ms dwell and channel use.
  - **Tools:** there is no airtime calculator yet (`tools/README.md`: "not built"; `loadgen.py` measures engine
    load, not radio). Write a small `tools/airtime.py` from the standard LoRa time-on-air formula (Semtech's), with
    frame sizes from `opcodec`. That one script is F24c's only code; it also fills the old "airtime calculator" gap.
  - **Baseline:** SPEC.md estimates about 2.8 % channel use with one hop (lora-network-scope §5).
  - **Watch for:** BW250 is already outside the FCC 500 kHz digital-modulation case (§4b). State the case each number
    assumes.
- **Collision check:** the simulated radio's measured loss at those rates, from a short `opsim.run` trial with
  `--report-min`. Prefer the measurement to the formula when they disagree.
- **Output:** a table in `sim/docs/guided-move.md` (rate × herd size → mAh per move, airtime share, expected loss),
  with a recommended rate and why.
- **Done when:** the owner picks a rate.

**F24a: the study search, scoped (PROPOSED, Claude, 2026-12-02; owner: scope it, don't run it yet)**

What it is: one research pass. Claude searches the web inline: no code, no subagents, about 15-25 searches, then
reads the 5-8 best papers. Output is one file, `sim/docs/move-evidence.md`, with every claim tagged DOCUMENTED (read
in the paper), REPORTED (secondhand) or INFERRED. Then the bands go into cow-model §4 as "M" targets, **before** any
tuning. The pass ends there: it changes no code.

*Questions it must answer (each becomes a band or a "no data" line):*
1. **Time to move.** After a virtual fence is moved or opened to new ground, how long until most of the herd is in
   it, by paddock size and grass contrast?
2. **What drives it.** Grass contrast, water, learned routine, leaders, or the cue itself? (This decides F24's cow
   side: the owner left the mechanism open.)
3. **Moving-line herding.** Trials that herd cattle by moving the virtual line: speed of the line, how many cues per
   cow, pulses per cow, how many lagged or escaped.
4. **Rear cows.** Do the last cows lag, double back or test the line, and how often?
5. **Water.** Do cattle walk back across a line to a known trough, and how fast do they switch to a new one?
6. **Lanes.** Walking speed and order (leaders, followers) along lanes and trails.
7. **Learning over moves.** Do cues per cow fall from the first move to the fifth?

*Where to look first (names to verify, not yet read):*
- **Moving-fence herding:** Butler et al. (2006), directional virtual fencing; Anderson (2007); Campbell et al.
  (CSIRO / eShepherd, 2017-2019), including the trial reported to herd cattle by moving the line.
- **Strip and rotational moves under virtual fences:** Lomax et al. (2019); Langworthy et al. (2021); Verdon et al.;
  Colusso et al. (2020).
- **Nofence on rangeland and pasture:** Boyd et al. (2022); Aaser et al.; Hamidi et al.
- **Ordinary rotational grazing and cattle movement:** Bailey and Provenza on grazing distribution and learning;
  lane and trailing walking speeds.
- **Vendor material:** eShepherd's moving fence, Nofence's moves, Halter's help pages. Tag it REPORTED, never
  DOCUMENTED.

*Search terms:* "virtual fence" moving boundary cattle herding; "virtual fencing" strip grazing time to move;
eShepherd "moving fence"; Nofence rotational grazing cattle "time"; cattle "gate opened" new paddock behaviour;
cattle trailing speed lane order leader.

*Bands to fill (a placeholder until sourced, never invented):*

| Band | Value |
|---|---|
| M1 | hours to 9 in 10 across |
| M2 | audio cues per cow per move |
| M3 | pulses per cow per move |
| M4 | share of cows lagging more than 2 h |
| M5 | first move against fifth (learning) |
| M6 | crossings back to old water |

Each band records its source, its herd (class, size, region) and how far that is from Texas/New Mexico cows.

*Done when:* the file exists with M1-M6 filled or marked "no data", each with a source, and the owner has read it.
Only then do steps 2-5 below start. Cost is roughly one cheap session; it can run any time, ahead of the build
batches.

*Order:* 1) studies and bands (F24a). 2) Press mode behind a setting, off by default; trial on the current cows without
`--grazed`. 3) The water rule from positions, then the lane-following cut. 4) F7 cow water memory. 5) The F1 gate:
v6-press against an open move on the same cows. Firmware is unchanged: the warning and pulse rules stay on the collar.

*Owner's call:* press mode means the fence itself makes the rear cows hear the sound to keep them moving, within the
v6 hold and give-up rules. That's a step beyond v6's "never cue anyone to move them". **Owner, 2026-12-02: "Not sure".** So: build it only
in the simulator, behind a setting that is off by default; trial it sound-only against v6 on the same cows and seeds;
show the owner the numbers and the map video, then he decides. Nothing reaches the live ranch until then.

**Scope audit (Claude, 2026-12-02, checked against the code; INFERRED where marked).** Changes to the table above:
- **Order (updated after Codex #60-#64, merged 2026-12-02).** First F21 and F23 (gaps in today's own fixes). Then batch 1 also
  takes F15-F19. F20 and F22 go with F11 (protocol/firmware batch). Batch 1 = F1-F5, F9, F10, F12, F13, with one test run and one deploy. Batch 2 = F11 (needs firmware).
  Batch 3 = F24 (the moving cow) with F6, F7, F8 together: all three change the fitted cows, so F2 and F1 run again after them. F25 (manual) runs alongside every batch. Then F14.
- **F1 baseline.** v4's 39/40/52 pulses were measured on the old cows. C2 and C3 changed the cows, so the old numbers
  no longer bound anything. Gate proposal: run v6 *and* an open move on the same new cows and seeds; ship if no cow is
  loose and v6 pulses ≤ open-move pulses. That is a gate change, so it needs the owner and a dated why. **CHOSEN (owner, 2026-12-02): v6 against an open move on the same cows and seeds.** Why: the cows changed, so the old v4 numbers bound nothing.
- **F2.** Seed 1 done 2026-12-02 on the fixed cows: 23 of 28 pass; B2 1.82 (was 2.29), B4 1.43, G1 0.153, A2 13.8 h, A4 6.44
  still miss (`runs/rescore-2026-12-02/seed1.txt`; calibrate exits 1 when anything misses). Seeds 2-3 come after it. Batch 3 makes these numbers
  provisional.
- **F3.** Reuse the existing audit sandbox (its checkpoint now holds batteries since `5b1b0fb`), so no new sandbox
  is used. Wake it twice and compare `collar_truth` mAh.
- **F4 is bigger than written.**
  - The agent skips a downlink whose tag and frames haven't changed (`base/agent/core.py:94`).
  - A collar answers "already have it" to a fence it still stores.
  - So a re-send only helps a collar that lost its stored copy, e.g. after a reboot.
  - Plan: the engine adds an attempt number to the item, and the agent treats a new attempt as new. If the collar
    still says "stored", the alert changes to "holds it but hasn't switched: check her clock/GPS".
  - Size: M (agent + engine + test).
- **F5 "boot" events.**
  - In a sandbox, a simulator wake reboots every collar within seconds.
  - Rule (INFERRED): boots on ≥90 % of collars within 60 s show once, as "simulator restarted", not per cow.
  - Sandbox only; a real ranch shows every boot.
- **F9.** Confirmed off = a report newer than `fence_off_at` with `fence_running = 0`. R3 now records the 0 from the
  collar's FENCE_ACTIVE. Back on is confirmed by a report running the fence it was sent. No new data is needed.
- **F10.** The old-rule wording is at `views.js:68,256` and `report.js:49`. Size S.
- **F11 needs a protocol change.**
  - The cap is a rolling 24 h inside the firmware (`limits.hpp:9-10`, `PULSE_MAX_PER_DAY` 20). The app only has
    calendar-day counts, so it can't tell when the cap is reached.
  - Plan: a new STATUS flag bit 128 "pulse budget spent" (bits 1-64 are used, flags are u16), plus firmware test,
    protocol-spec row and app state.
  - The hard limits stay compile-time; this only reports, never sets. **Flag OK'd (owner, 2026-12-02).**
  - Size M.
- **F12.** Lanes are remembered per paddock pair only after a move uses one (`moves.LANES_KEY`). Touching paddocks need
  none. So the preflight can say "needs a lane" but can't draw one. Water checks use marks. Size S.
- **F13 conflicts with the live sim.**
  - The live ranch's fake owner runs strip grazing through the engine (`run.py --plan strip`, fence "sim owner").
  - An engine rotation on top would fight it.
  - The choice: switch the live sim to `--plan static` and let an engine rotation run it, or only name paddocks that
    match its strips. **CHOSEN (owner, 2026-12-02): the engine rotation runs it; the sim owner goes `--plan static`.**
- **F14.**
  - Check OpenCollar's licence against #29 (reuse rule) before any code is vendored. Their core is pinned, not
    pasted.
  - Codex's gates come first; the comparison comes after.

| Problem | Where found | Size |
|---|---|---|
| Step 7 can't use the strip plan (rescoped: [demo-rotation-scope](docs/history/scopes/demo-rotation-scope.md)); ~~sandbox rotations replace a visitor's paddock~~ fixed in code 2026-11-30: each new strip contains the old, so a move finishes at once. Needs 2-3 paddocks and a lane, water in each (S3). Sandbox rotations can replace a visitor's paddock right after their move (S4) | sim audit | design, before step 7 |
| Move trials never tried a lane, cows with calves, no water, a night start or a radio outage | sim audit §3 | trial before step 7 |
| Warnings rise over a week instead of staying flat (B2 2.29, band 0.5-1.3); top-tenth cows not distinct enough (B4); cows avoid the virtual line more than steers avoid a real fence (G1 0.11) | cow-model §9 | biggest sim-fidelity gap for the fence |
| Cows with calves and yearlings never scored (C, D), yet a third of the demo herd is pairs | cow-model §9 | medium |
| E misses on held-out steers: long-day distance (E2), resting step (E5, GPS model), hour pattern (E8) | cow-fitting | small |
| Radio loss 5.8 % at 100 collars, mostly collisions despite slots | engine.md soak | medium; matters at scale |
| GPS error near the line raises false "escaped / outside" alerts | engine.md soak | **rancher-facing** |
| Fence takes up to ~10 min to reach every collar (one report interval) | demo | expected by design; say so in the app |
| Events before the first GPS fix are stamped 0 | slot-timing scope | welfare log gap |
| No firmware version in STATUS; no remote update path | firmware-update scope | blocks any fleet |
| Session tokens can't be revoked; OP_SECRET optional in compose (R2) | repo audit | security, before multi-user |
| Agent's SQLite buffer has no size cap; no data retention job | engine.md | ops |
| Never run on a Pi; arm64 never built | engine.md | blocks Scale 1 base |
| Repeater forwarding, timing and loops unspecified | repeater scope | before any repeater |
| BW250 default is outside the FCC 500 kHz digital-modulation case | lora-network scope | pick SF9/BW500 after T5 |
| ACTIVITY message never sent; heat and calving alerts (#62) would need new firmware or must work from positions | checked 2026-11-28 | blocks activity features |
| Sandbox checkpoint and database clock can diverge after a crash | `sandbox_runner.py`, `sim/opsim/state.py` | Fast-forward completion waits for both writes (live). General crash reconciliation needs a checkpoint timestamp. |

**Open from 2026-12-01 (the app/paddock build day)**
| Item | Where | Size |
|---|---|---|
| Rotation plan, guided moves, strip grazing, split and drills never run in a live sandbox (the box's 5-a-day sandbox quota was used up); checked by tests, the local ranch and `tools/herd_move_trial.py` only | HANDOFF | check first thing |
| Snapping: logic unit-tested (`tests/web/snap.test.mjs`), never seen snapping in a browser; lanes in Move herd don't snap | `app/web/snap.js` | small |
| Guided move: 3 seeds of a cow model never fitted to moves; not tried with a lane, calves, night start, radio outage; trial pulses windows differ from older open runs | [guided-move.md](sim/docs/guided-move.md) | trial more before claiming |
| Rotation: a move that needs a lane waits unless one was drawn between those two paddocks before; no lane editor inside the plan; days count from the herd being in, so the calendar's later dates are optimistic | `rotation.py` | small-medium |
| Rest target 30 d is a Claude guess (PROPOSED), now a ranch setting | `paddocks.py` | owner's call |
| Paddock page "stays" count only fences sent from a saved paddock; history from before 2026-12-01 strips (no paddock id) is missing | `paddocks.stays` | expected |
| "Hasn't moved" fired on 8 of 30 live cows resting through the evening; rule tightened (85 % of the rest moved), but the cows themselves lie still through the dusk bout (A2/A4 misses) | alerts.py, R track | R item |
| Cow scoreboard 72/81: A2 rest 13+ h, A4 lying bouts 5-6/day, C3 mothers walk no less than dry cows; E (CPER) not re-run since the 19 L water change | cow-fitting.md | R |
| ~~Drills end early on a worker restart (not checkpointed)~~ fixed 2026-12-01 (E3, fault timeline) | faults.md F5 | — |
| Paddock chips are HTML markers: many paddocks (50+) may crowd the map; no clustering | `map.js` | when it shows |
| ~~Guided move stalls while any cow is unheard~~ (fixed by v6, 2026-12-01: waits only for a cow unheard 3 reports) | audit §3 | — |
| Rotation finds a missing lane only when it reaches that step (12 ranch h in) | audit §3 | S |
| ~~"Learned the fence" shows 25/30 still learning~~ (fixed 2026-12-01: pulses ≤10 % of the week's warnings, `learning.py`) | audit §1 | — |
| A full test run went red after a deploy (test-only; fixed `64390c0`): read the pytest summary before `ship.sh` | process | — |

**Sandbox limits as they are** (differ from sandbox-scope): 4 awake, never sleep (unwatched capped at 60x, since
2026-12-01), 5 new per address per day (3), 32 in all; every settings change resets and clears history; no ranch-file export; all ranches run
in one process, so a native crash stops them all until it restarts.

### 4c. Unknowns only the outside world can answer
Hide and wool impedance (sets real pulse energy) · real collar loss rates and breakaway forces · TX/NM NRCS payment
schedules and whether an open system qualifies · 2026 tariffs and FCC Covered List effect on the BOM · highway escape
liability in Texas · neck sizes at the first ranch · real GPS time-to-first-fix under brush · whether a university would
trial the board. Each has a "where to get it" in its scope doc (each room's `docs/` folder, e.g. [firmware/docs/](firmware/docs/), [base/docs/](base/docs/)).

---

## 5. Sending the demo to ranchers (Phase 4, any time)

2026-11-28 (owner): the link has **not** been sent to anyone. Sandbox and cows go first (#78).

**Before sending:** don't deploy within 15 minutes of sharing (collars reboot and show "Check collar"; today every
deploy that restarts the engine does this, §6b).
Check `tools/vps-pull.sh` or the map: all green, fence delivered. History charts fill over the first day.

**Questions worth asking them** (from validation.md, shortened):
1. What do you run, how many head, what kind of country?
2. Have you tried or looked at virtual fence (which one)? What stopped you or what bugs you?
3. Looking at the demo: what would you use first? What's missing?
4. What would you pay per head, once, with no subscription?

Log answers in `docs/interviews/` (one file per person, no names unless they agree).

The Android release still needs a package ID and signing certificate. The TWA runbook now includes a generator and exact Nginx route for the public association.
