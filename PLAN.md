# PLAN — where Fencecraft is on the road, and what's next

Status: **Phase 1 of [ROADMAP.md](ROADMAP.md): one engine** (#102, owner, 2026-12-01). Live release `7801f72` (W4, 2026-12-02)
at https://ranch.flyboybyte.com with sandboxes at `/mine`; deploy with `deploy/vps/ship.sh`. Board chosen:
Wio Tracker L1 (#101), none bought; hardware paused. Last updated 2026-12-02.

Read [ROADMAP.md](ROADMAP.md) first: it says the order of the phases. The repo is in **rooms** (collar `firmware/`, base, engine `server/`, app, sim, pulse board `hardware/`, deploy), each with its code, its `docs/` and a README in one shape; index: [docs/README.md](docs/README.md). This file says where we are, the next steps of
the current phase, and every open item. Everything this file said before 2026-12-01 (the dated "done" table, parity
tables, tracks A/F/R/B-E, sim queue Q1-Q10, the older demo steps) is kept whole in
[docs/history/plan-to-2026-12-01.md](docs/history/plan-to-2026-12-01.md). Decisions and their why: [docs/decisions.md](docs/decisions.md).

## 1. Where we are
The whole system exists **in software**: real collar firmware (C++, 49 tests; it also builds for the real board, never run on one) runs on simulated cows in a simulated
pasture, talks over a simulated radio to a real base agent, engine, database and phone app, live on the VPS as a public
demo with a private sandbox per browser. Cows are fitted to real USDA steer collars (scoreboard 72/81). **No hardware
exists** and **no rancher has seen it** (0 interviews). Honest assessment: [where it stands](docs/audits/where-it-stands-2026-12-01.md).
Business: [business plan](docs/business/business-plan.md). The open competitor: [openpasture](docs/research/competitor-openpasture-2026-12-01.md) (#103).

## 2. Status by layer

Live verification **2026-12-02, evening**: release **`7801f72`**, all four services active, 30 collars, the live
rotation running (4 paddocks x 2 days) with its first move waiting for 27 cows to be across. Release check for it: 255
Python tests passed, 8 skipped (all need Chromium), 45 firmware tests. `main` is ahead by the simulator speed-up
(`2ba18ef`, identical output) and docs; they go out with the next deploy. Earlier live checks are in git history.

✅ built and tested · 🚧 partial, or built but unproven · ❌ not started · ⏸ paused or deferred by the owner
Feature by feature: [features.md](app/docs/features.md).

| | Layer | State | Evidence |
|---|---|---|---|
| ✅ | Collar firmware core | Fence check, cue state machine (audio, pulse, escape), hard limits, crypto, protocol, fence download, event queue. Not built: activity, bulk log and time-beacon messages | 45 C++ tests; [firmware-spec](firmware/docs/firmware-spec.md) |
| ✅ | Simulator | Firmware unchanged on simulated GPS, radio, battery, solar, pulse board; 30-100 cows; 154 settings in ranch files (margin added 2026-11-30) | [sim/README.md](sim/README.md), [sim/ranches/](sim/ranches/) |
| 🚧 | Cow model | Fitted to CPER steers. A/C scoreboard **72/81** over 3 seeds (2026-12-01, after water trips 12 → 19 L); E 6/9 on held-out steers (not re-run since); fence B+G 5/8; good enough under #102 | [cow-fitting](sim/docs/cow-fitting.md), [cow-model §9](sim/docs/cow-model.md) |
| ✅ | Base agent, engine, app | Ingest, Postgres+PostGIS, alerts, fence editor with keep-outs, delivery, history, heat map, exports | [engine.md](server/docs/engine.md); 255 Python tests passed 2026-12-02 (8 skipped) |
| ✅ | Public demo | Live: 30 cows, a rotation over 4 paddocks (F13), explainer, feedback form, IP log (30 days, placeholder). **View only since 2026-11-30** (#76); the admin can still edit. 2026-11-30 23:38 UTC: 30 collars, fence v4, no safety violations, 0 feedback | [deploy/vps/](deploy/vps/) |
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

### Work queue (rewritten 2026-12-03): start here
**How to work it (owner, 2026-12-03):** every item built to its full scope and solid; "fast" means less testing (one
full pass at the end, no per-step runs, no long trials unless the item needs one), never thinner code. An item is done
only when its "done when" holds; otherwise it says what is missing. No deploy unless the owner asks. Item detail: §4b;
build sheets: [docs/build-sheets.md](docs/build-sheets.md).

| # | Item | State (dated per row) | Missing for done |
|---|---|---|---|
| 1 | Live ranch first move stuck ("waiting for 27") | **cause found for this code 2026-12-04, not for the box.** The rotation's moves are open moves: the old paddock stays open until 27 are across. (a) F7 made it worse: fear of the new trough, learned while a fence stood in front of it, sent a herd that had crossed back to the old trough (seed 1, hour 58: 30 across, then back). Fixed (row 2). (b) Left: on some seeds the herd never goes over (seed 2 here; live code seed 1), and an open move only waits; nothing draws cows over (#97). Likeliest cause on the box: (b), INFERRED, not checked there. Trial rows now carry each cow's chosen trough, her fear and the herd centre. Runs: `runs/live-trial-2026-12-04/{new,onway}/` | (b) decided 2026-12-04 (#109): a rotation's moves are now guided (`rotation.MOVE_MODE`); live-layout trial: every move finishes on both seeds (seed 2's second move, stuck before, 10.2 h; first moves 2.3-4.9 h, slower than open's ~1 h) (`runs/live-trial-2026-12-04/guided/`); deploy when the owner asks |
| 2 | F7 water memory | **built and tested 2026-12-03; fixed 2026-12-04:** she also remembers where she was warned, and the fear holds only while that place is on her way to the trough (ahead, or under 25 m behind, within 50 m of the straight walk). Live-layout trial seed 1: second move now finishes (8.2 h, was stuck). Test: `test_past_where_she_was_warned...` | F1 rerun. F2 done 2026-12-04: 23 of 28, same misses (A2, A4, B2, B4, G1) as before F7, as expected: the scoring ranch has one trough and F7 acts only with two or more (`runs/rescore-2026-12-04/seed1.txt`) |
| 3 | Move-mode report rate expires on the collar | **built and tested 2026-12-03**: collar expiry (firmware test); engine expects the usual rate at the same time; a reboot gets the fast setting resent (engine test) | — |
| 4 | F11 pulse availability | **built and tested 2026-12-03**: firmware flag test, app card test | seen in a browser |
| 5 | F20 safe fence-number reuse | **built and tested 2026-12-03**: skips group, stored-not-running and offline-running numbers at the wrap (Codex #62 case) | — |
| 6 | F22 radio counter ceiling | **built and tested 2026-12-03**: firmware stop and Pi top-up | — |
| 7 | F6 step size | **done 2026-12-04**: pooled over 6 seeds within 5 % (3.5 %; the code before was already 3.8 %): heading wobble scales with the step; `python -m opsim.cattle.stepcheck` (pooled over seeds). Results: `runs/f6-2026-12-03/new.txt` (this code) and `old.txt` (before) | the pooled check within 5 % |
| 8 | F27 replayable weather | **built and tested 2026-12-03**: header (source, place, start, units), hash kept in checkpoints, ranch-file option, UTC traces supported, restart replays. Scenes are synthetic | a real recorded trace |
| 9 | App: v6/v7 and report rate on the move screen | built | check at 412 px |
| 10 | Trial `--water front` and v7 tuning | **run 2026-12-04: gate not passed** (pulses over open on 2 seeds, a cow out 17 min; cows behind piled up to 8). A cap on cows behind in all was tried and reverted (rerun worse: a herd fence switched on with two cows outside and no fence of their own, 148 min loose). Tables in guided-move.md | cause found 2026-12-04 (v7 had dropped v6's 15 m back margin in three places), fixed with tests; a gate run when the owner wants one. v6 stays default |
| 11 | Lane-following cut (`guide._cut`) | **built and tested 2026-12-03**: the way is the shortest walk through the opened fence; U-lane test; straight moves unchanged | a trial with a real lane |
| 12 | F29 ranch manager | **built and tested 2026-12-03**: `sim/opsim/manager.py`, slices A-C against a real engine (tests/test_manager.py) | run it on the live ranch (needs a deploy) |
| 13 | Collar warn on time to the line | not started; waits on the v7 decision | firmware + test |
| 14 | F8 refit, F24 cow side | **parked 2026-12-04** (owner: reason first, long runs only when they change a decision). Fit rule written (cow-model §10), `calibrate --fence-seeds` built; the blind grid was stopped. Next time: reason which setting drives B2/G1 (warning-spot memory too strong keeps cows off the line, so near-line grass builds up and draws them later) and check one change | one reasoned change, checked |
| 15 | F14 OpenCollar | **gates 1-3 built and tested 2026-12-04.** Gate 1: `sim/opsim/devices.py`, one collar boundary (sample in, sound or pulse out) with our firmware and theirs behind it; `drive()` runs either in the same world and passes the cows only sounds and pulses. Gate 2: their unchanged core (pin checked, no local changes) built with our shim `sim/opencollar/oc_bank.c`, one core and one flash image per collar (`sim/opsim/opencollar.py`). Gate 3: `tests/test_opencollar.py`, 15 cases (published vectors, no fence, bad signature, wrong herd/collar, staged, 32-bit versions, poor/no fix, timed beeps, reboot outside, track mode and rearm, pause, two-collar flash with a power cut, flash carry-over). Observed: a reboot clears their auto shut-off (RAM only) | gate 4 (model timed sounds, check cow response) before any comparison; `Runner` (full ranch) still builds our collars only: theirs don't speak our radio |
| 16 | F3 battery over a sandbox wake; W2 phone walk | not started | the checks themselves |

**History:** W1-W5 were built 2026-12-02 (detail in §4b and HANDOFF); the 2026-12-03 batch is items 2-9, 12 above.

**Engine continuity repairs** (Codex, deployed 2026-12-02 as `6934f08`): guided moves keep connected ground and
check cows against the encoded polygon; batteries checkpoint apart from flash. Detail:
[codex-engine-moves audit](docs/audits/codex-engine-moves-2026-12-01.md), [guided-move.md](sim/docs/guided-move.md).
**Audit fixes** (Claude, deployed 2026-12-02 as `5b1b0fb`): see §4b.

**Carried into later phases** (from the old tracks; history has the detail):
| Phase | Items |
|---|---|
| 2 collar | board layer for the Wio L1 (needs #51 Zephyr vs Arduino); firmware GPS/sleep power policy; firmware version in STATUS; event times before the first fix; collision loss at 100 collars; collar-off detection; Renode |
| 3 business | ranch-year report; bases needed per ranch; support load from alerts; battery by season (`tools/battery_budget.py` vs engine) |
| 4 show | Monil-audit proposals still open (Off fence/Back on done 2026-12-01, #106): training card, "Pulse paused" alert (now F11, W6), quieter map and tappable chips, paddock "resting" timing, escape check-list, phone trims ([audit §4](docs/audits/monil-rancher-audit-2026-12-01.md)); rotation checks and the live-ranch rotation are now W2 (F12, F13); simulated-data hygiene and NRCS 528 / lease reports (from openpasture) |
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

**Battery life is set by paddock size (found 2026-12-04, first ranch-year report, `runs/ranch-year-2026-12-04-nm/`).**
The NM dry-cow ranch (600 x 400 m, 40 cows) used 250-380 mAh a collar a day in the simulator; the worst collar would
last about 8 days from full in winter. The paper estimate with the same currents is 37-139 mAh/day. Why (worked out,
not run): the collar keeps its GPS on at 1 Hz within 3 warning-zone widths of the line (`Collar::need_continuous_gnss`,
45 m at the 15 m zone, #33), and in this paddock that band is about a third of the ground, so a cow grazing evenly has
the GPS on about 8 h a day (25 mA x 8 h ~ 200 mAh). The paper assumed 3 h near a fence, true only of big paddocks.
Options (PROPOSED, Claude; owner's call, firmware rule #33): judge "near" by time to the line at her speed instead of a
fixed distance (the same idea as item 13, warn on time to the line), or a duty-cycled fix (every 5-10 s) in the band
when she is grazing slowly. The report's currents are datasheet-class until a board is measured.
**Built 2026-12-04, off by default:** `CollarIdentity::gnss_mode` 1 = 1 Hz within 2 zones or when she would reach the
warning zone within 60 s at her speed; elsewhere in the band a fix every 10 s or more (about a quarter of the time on).
Firmware test `collar_gnss_by_time_to_the_line`; in the simulator `--set gnss_mode=1`. Turning it on is the owner's call
(#33); a ranch-year run with it gives the battery number to decide on.

**A stuck charger switch keeps the cap at 250 V (found 2026-12-04, `ranch_year --faults`).** The simulator billed it
as 1 W nonstop (fixed in `firmware/sim/sim.cpp`); on a real board the firmware latches the fault but can't turn a
stuck switch off, so the cap stays charged until the switch frees. Hardware is paused: for the pulse board, a supply
cut the firmware controls (or the dump held on by the fault latch). Not designed.

**Full audit 2026-12-02** ([Claude](docs/audits/claude-full-audit-2026-12-02.md); Codex
[#56](docs/audits/codex-collar-base-recovery-2026-12-02.md) and [#57](docs/audits/codex-cows-world-engine-2026-12-02.md),
merged). **Fixed 2026-12-02 (owner: "fix all"):** Claude #1-#7, #9, #10, #13-#16 (except below);
Codex R1 counter reservation, R2 slot only after auth, R3 fence-active matched to this collar; C1 calves stop at wire,
C2 touching wall pieces, C3 no credit for a missed beep, E1 checkpoints keep world edits. Regression tests:
`tests/test_audit_2026_12_02.py`, `test_cow_world_audit.py`, `test_history_promote.py`, two in `test_one_world.py`,
one in `test_agent.py`, firmware `base_frames_that_fail_authentication_take_no_collar_slot`. C3 changes learning, so
cow scores were re-run (cow-model §9). **Still open, scoped:**
Scoped 2026-12-02 (PROPOSED, Claude; owner: "just wait, come back to this", so none started). Codex PRs #56/#57 merged 2026-12-02, findings fixed above; #58/#59 scoped as F9-F14; #60-#64 as F15-F23; #65/#66 as F26-F28 (and corrections to F24c and the trial recipe); #67 as F29. Each item: steps, done when, size; suggested order.
| # | Problem | Steps | Done when | Size |
|---|---|---|---|---|
| F1 | Guided-move gate not re-run on the changed cows (walls C2, learning C3) | `tools/herd_move_trial.py --modes guide --grazed 1 --seeds 1 2 3 --jobs 3`; compare to 34/31/30 pulses, none loose | no cow loose, pulses no higher than v4 (39/40/52); numbers in guided-move.md | S (runs ~1 h) **Run 2026-12-02: not passed** (seed 3: one cow loose, 33 pulses vs open 25; seeds 1-2 pass). Table in guided-move.md. **Owner, 2026-12-02: keep the guided move and keep working on it until it's right** ("keep the newest move, we need to keep working on it till it's perfected") |
| F2 | Cow scores after C3 (missed beep no longer teaches) | `calibrate --fence` seeds 1-3 (seed 1 running in `runs/rescore-2026-12-02/`); update cow-model §9, drop its "20/20" lead, fix cow-fitting's settings list (`thirst_trip_l` 19, `night_makeup` 0.3) | §9 shows today's A/C, B, G per seed | S **done 2026-12-02:** seeds 1-3 each 23/28, misses A2, A4, B2, B4, G1 (cow-model §9). Left for W7 (F8 refit) |
| F3 | Battery shows 85 % after a wake (audit #8) | wake a sandbox made after `6934f08` twice; read `collar_truth` battery and mAh | battery carries over; if not, fix `state.py` battery restore | S (check) |
| F4 | ~~Stored fence never switched to: alerts now, nothing re-sends it (see notes below: M)~~ | engine: after `active_from` + grace, drop that collar's stored delivery row so `desired_downlinks` offers it again; test with the R3/#6 setup | the collar runs it a report later, alert clears | S-M **done 2026-12-02 (W2):** `alerts.retry_stored` re-sends (an `attempt` the agent compares) at most once a report interval, 3 times; a re-ack without switching names her: "holds fence V but hasn't switched" |
| F5 | ~~App polish: one time format; legend for the simulator overlay; sandbox wakes shown as "boot"~~ | `ui.js` one formatter: **"Day N, 7:33 AM" in the sandbox, real dates on the live ranch** (CHOSEN, owner, 2026-12-02); legend entries when the overlay is on; mark boots in a sandbox wake as "simulator restarted" (or hide) | phone check at 412 px | S **done 2026-12-02 (W2):** one `when()` ("Day N, 7:33 AM" / "Wed, Dec 3, 7:33 AM"); overlay legend in the map bar. Boot collapsing dropped: the app has no herd-wide event list, only each cow's |
| F6 | Cow model depends on step size (latent; production steps 1 s) | scale the per-step draws (heading noise, pause, far step, `look_around`) by dt, or fix dt=1 in `opsim.cattle.fit`; test: dt 1 vs 5 within bands | dt 1 and 5 give the same daily totals within 5 % | S |
| F7 | Water choice: always the straight-line nearest trough, even across a virtual line; never another (audit #11) | pre-register bands first (cow-model §4: a cow told off a trough's side uses another within N h). Then: **she learns to avoid** (CHOSEN, owner, 2026-12-02): water by distance plus a learned cost for crossing a line she's been warned at (her own memory, no map knowledge, #97); re-fit B; rerun F1 | bands met; F1 gate passes | M-L |
| F8 | Fence behaviour off-band: B2 2.29, B4 1.46, G1 0.11 (audit #12) | after F7, fit B/G on held-out runs (E gate re-run) | B and G inside bands, E ≥ 6/9 | M |
| F9 | ~~Off fence shows as done before the collar confirms (Codex #59 R1); the map hides a cow still being cued~~ | card says "Taking off fence: waiting for her collar" until a fresh report shows no fence; same for Back on; `ui.kind` shows cue state before the request | request with the base down: stays pending, then confirmed | S **done 2026-12-02 (W2):** `ui.offFenceStatus` (pending until a later report confirms, both ways); `kind()` checks cues first |
| F10 | ~~"Learned the fence" text still says the old rule; verdict has no evidence age (Codex #59 R2)~~ | one shared explanation (app + weekly report) with counts, window and last warning; "met before" separate from this week | the two Codex cases read truthfully | S **done 2026-12-02 (W2):** `learned_before` state, 30-day count and last warning; one `LEARNED_HELP` text |
| F11 | No pulse-availability state (Codex #59 R3; needs a STATUS flag, see notes below) | available / limited / paused / unknown with reason and age, from firmware telemetry only (GPS, daily cap, stim fault, off fence) | each cause shows its own state and action | M |
| F12 | ~~Rotation problems (no lane, no water) found only when the step starts (Codex #59 R4; was §4b)~~ | preflight every transition, loop included, when the plan is saved; keep the runtime checks | a 3-step plan missing a lane is flagged before it starts | S **done 2026-12-02 (W2):** `rotation.preflight` at save (409 with warnings, `accept_warnings` to start) |
| F13 | ~~Public ranch shows no paddocks, rotation or move (Codex #59 R5, Monil audit)~~ | seed named paddocks, water and a rotation on the live sim (owner OK'd, 2026-12-02); a clear "try your own" link | a visitor can say where the herd is and what's next | S **built 2026-12-02 (W2):** `sim/ranches/live.toml` (demo with `static`; demo.toml stays strip for sandboxes), SIM_RANCH points at it; `tools/seed_live_demo.py` (4 paddocks x 2 days, a trough marked in each, looping); run on the box after the deploy |
| F14 | Collar firmware isn't interchangeable; OpenCollar's C core can run in our world (Codex #58, #59 part A) | **after F1-F13** (owner, 2026-12-02). Codex's order: device boundary keeping our firmware; host the pinned OpenCollar core, one store per collar; its acceptance gates before any comparison; timed sounds; board image later | Codex's gates in [#58](docs/audits/codex-engine-completeness-opencollar-2026-12-02.md) pass | L |
| F15 | ~~An open escape alert isn't squared with the collar's latest state (stays open after she's back, or closes on an old report) (Codex #60 O1)~~ | reconcile `escape`/`outside_fence` with the newest report by collar time, not arrival order | both of Codex's orders give the right open/closed | S-M **done 2026-12-02 (W2):** an ESCAPE/OUTSIDE older than a report showing her inside opens nothing; an old RETURN can't close a newer escape |
| F16 | ~~A late, older report double-counts warnings (Codex #60 O2)~~ | warnings from cumulative counters: recompute the deltas around an inserted report, in collar-time order | Codex's 0/10/20 case totals 20 | S **done 2026-12-02 (W2):** `ingest` recomputes the next report's warnings when one lands between |
| F17 | ~~A paddock's history includes another group's moves and cues (Codex #61 G1)~~ | attribute history by the fence each collar ran, not by place alone | Codex's Home/East group case | S **done 2026-12-02 (W2):** history counts reports (and pulses, by the report before) whose fence is the paddock's |
| F18 | ~~Battery life looks longer when a collar goes quiet (Codex #61 G2)~~ | trend from that collar's own report times; a quiet collar shows "no new reading since …" | Codex's 80→60 % case keeps 3 days left | S **done 2026-12-02 (W2):** trend from her first to last report; `stale_since` when quiet 2+ intervals |
| F19 | ~~Weekly report says "healthy" when the health request failed (Codex #61 G3)~~ | a failed read prints "couldn't check", never a verdict | Codex's 5 %-battery case | S **done 2026-12-02 (W2):** weekly report and More tab say "Couldn't check collar health (error)" |
| F20 | Fence version reuse (16-bit wrap) deletes a group's live fence (Codex #62 V1) | never reuse a version still held by a group, a pending fence or an offline collar; refuse with a clear error if none is free; keep engine identity separate from the wire number | Codex's seeded-wrap case keeps the group fence | M |
| ~~F21~~ **done 2026-12-02 (W1)** | **Today's R1 fix misses a brand-new base**: no reservation when the store has a downlink but no counters (Codex #63 R1) | always reserve before the radio may transmit (drop the `if base_fc or collars` guard; reserve from 0) | Codex's fresh-store case gives unique counters | S, **first** |
| F22 | The radio can run past its reserved range (Codex #63 R2) | firmware: the restore carries a ceiling; at the ceiling the radio stops sending downlinks and asks the Pi for a new range (protocol row + firmware test) | Codex's 1024-downlink case never reuses a counter | M |
| ~~F23~~ **done 2026-12-02 (W1)** | **Today's checkpoint-after-drill lets a retried drill hit a second collar** (Codex #64 D1) | each queued drill gets an id and its target is picked when queued; the checkpoint records applied ids; a retry acknowledges, never reapplies | Codex's rollback case touches one collar | S-M, **first** |
| F24 | **Moving the herd: the shrinking fence and the cow model, as one design** (owner, 2026-12-02: the cow gaps "need to be combined with more fence shrinking stuff") | design and scopes in [guided-move.md](sim/docs/guided-move.md) "Move system v7" | sandbox guided moves finish within study-based bands, with `--grazed 1` only (multiplier 1 = no thinning; leaving the flag out also runs 0.25, Codex #65 C2), no cow loose, pulses within budget | L |
| F25 | Manual rework (owner, 2026-12-02: "plan needs more manual rework") | every batch updates `docs/manual.md` in the same commit (the site rebuilds); add: the app screen by screen (what each card means), sandbox vs live ranch, the simulator's fault timeline, a glossary (fence version, zone, stored/running, report interval), and "how to check it yourself" per table; mark each table checked-against-code with a date | a cold reader answers "what will happen if…" from the manual alone (cold-read skill) | M, ongoing |
| ~~F26~~ **done 2026-12-02 (W1)** | Faster, honest checks (Codex #65 C1, C4, C5) | 1) `tests/test_e2e.py` finds the firmware library the way the others do (`find_lib()`), so an out-of-tree build doesn't silently skip the fullest test; 2) a "release" check that **fails** if a required layer (native firmware, Postgres) was skipped; 3) pytest markers for a fast edit loop vs the batch run; 4) a small receipt (commit, results, skips) that `ship.sh` checks before deploying | a skipped native layer fails the release check; `ship.sh` refuses a commit without a receipt | S-M |
| F27 | Weather you can replay (Codex #65 candidate A) | an optional frozen weather series (source, place, UTC, units, hash) beside today's generator; scenes: hot clear afternoon, overcast days, cold (no charging), wet and windy, a restart; never fetch "today's" weather for a simulated date | same trace and seed give the same result after a restart; F24c battery numbers use the scenes | M |
| F28 | Radio simulation fidelity (Codex #66) | **for v7 (W4/W5):** ~~downlinks go through the same interference checks as uplinks (R2)~~ **done 2026-12-02**, plus the high-lagger case (many recovery fences at once). **Later (Phase 2):** more than one base and a fixed repeater (R1, R3), flash writes that can fail (R5), mixed firmware versions (R6), per-path delivery and energy logs (R7). Never: a radio message that commands a pulse, or a cow destination | R2 before F24c's numbers count; the rest with the board work | M now, L later |
| F29 | A simulated ranch manager (Codex #67, `docs/audits/codex-sim-owner-scope-2026-12-02.md`): a policy that runs the ranch through the engine's own workflows, keeps a decision log, follows up and does timed field work. It sits beside the scripted stress owner (keep that one: its awkward edits are good tests); one manager per herd | slices: **A** what the manager can see (collar reports only, never the sim's truth) and a replayable decision log, run in shadow first; **B** runs one rotation with saved paddocks, pause and override, and copes with stale collars, missing lanes and rejected requests; **C** follow-up and field tasks (inspect, refit a collar, mend a base) that take ranch time. Later: **D** grazing and weather response (after F27); **E** ranch-year workload (ROADMAP Phase 3) | A: the same observations give the same decisions even when hidden state changes; B: a full rotation cycle with no duplicate moves; C: an outage is seen, checked and fixed with time passing, and a restart doesn't redo or skip work | M (A-C), L (D-E) |

**F24 (move system v7), F24a (study search), F24c (move-mode numbers):** full design and scopes are in
[sim/docs/guided-move.md](sim/docs/guided-move.md) §"Move system v7: the plan". Owner's answers so far: pulse rule kept;
report rate picked by the numbers; recovery: a lagging cow is still in the old paddock, so she gets her own fence
(a) closing toward the herd or (b) a guiding algorithm (b needs the owner, #97); v7 improves the guided move, not a
new mode.

**Notes per item (scope audit, Claude, 2026-12-02, checked against the code; INFERRED where marked):**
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
| Move trials never tried a lane, cows with calves, no water, a night start or a radio outage | sim audit §3 | trial before step 7 → W5 gate (F24b) |
| Warnings rise over a week instead of staying flat (B2 2.29, band 0.5-1.3); top-tenth cows not distinct enough (B4); cows avoid the virtual line more than steers avoid a real fence (G1 0.11) | cow-model §9 | biggest sim-fidelity gap for the fence → F8 (W7); seed 1 now B2 1.82 |
| Cows with calves and yearlings never scored (C, D), yet a third of the demo herd is pairs | cow-model §9 | medium |
| E misses on held-out steers: long-day distance (E2), resting step (E5, GPS model), hour pattern (E8) | cow-fitting | small |
| Radio loss 5.8 % at 100 collars, mostly collisions despite slots | engine.md soak | medium; matters at scale → measured again in W4 (F24c) at move-mode rates |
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
| Sandbox checkpoint and database clock can diverge after a crash | `sandbox_runner.py`, `sim/opsim/state.py` | Fast-forward completion waits for both writes (live). General crash reconciliation needs a checkpoint timestamp. → with F23 (W1) |

**Open from 2026-12-01 (the app/paddock build day)**
| Item | Where | Size |
|---|---|---|
| Rotation plan, guided moves, strip grazing, split and drills never run in a live sandbox (the box's 5-a-day sandbox quota was used up); checked by tests, the local ranch and `tools/herd_move_trial.py` only | HANDOFF | check first thing → W2 phone walk |
| Snapping: logic unit-tested (`tests/web/snap.test.mjs`), never seen snapping in a browser; lanes in Move herd don't snap | `app/web/snap.js` | small |
| Guided move: 3 seeds of a cow model never fitted to moves; not tried with a lane, calves, night start, radio outage; trial pulses windows differ from older open runs | [guided-move.md](sim/docs/guided-move.md) | trial more before claiming → W5 gate |
| Rotation: a move that needs a lane waits unless one was drawn between those two paddocks before; no lane editor inside the plan; days count from the herd being in, so the calendar's later dates are optimistic | `rotation.py` | small-medium → F12 (W2) |
| Rest target 30 d is a Claude guess (PROPOSED), now a ranch setting | `paddocks.py` | owner's call |
| Paddock page "stays" count only fences sent from a saved paddock; history from before 2026-12-01 strips (no paddock id) is missing | `paddocks.stays` | expected |
| "Hasn't moved" fired on 8 of 30 live cows resting through the evening; rule tightened (85 % of the rest moved), but the cows themselves lie still through the dusk bout (A2/A4 misses) | alerts.py, R track | R item |
| Cow scoreboard 72/81: A2 rest 13+ h, A4 lying bouts 5-6/day, C3 mothers walk no less than dry cows; E (CPER) not re-run since the 19 L water change | cow-fitting.md | R → F2/F8 (W4, W7) |
| ~~Drills end early on a worker restart (not checkpointed)~~ fixed 2026-12-01 (E3, fault timeline) | faults.md F5 | — |
| Paddock chips are HTML markers: many paddocks (50+) may crowd the map; no clustering | `map.js` | when it shows |
| ~~Guided move stalls while any cow is unheard~~ (fixed by v6, 2026-12-01: waits only for a cow unheard 3 reports) | audit §3 | — |
| Rotation finds a missing lane only when it reaches that step (12 ranch h in) | audit §3 | S → F12 (W2) |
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
