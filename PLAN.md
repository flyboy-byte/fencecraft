# PLAN — where Fencecraft is on the road, and what's next

Status: **audits and UI** (plan redone 2026-12-04, owner); engine work paused. Road: [ROADMAP.md](ROADMAP.md) Phase 1. Live release `0b0297a` (2026-12-05 evening: Codex #77 fixes, #74-#77 merged; check 375 passed, none skipped)
at https://ranch.flyboybyte.com with sandboxes at `/mine`; release with `tools/release.sh`. Board chosen:
Wio Tracker L1 (#101), none bought; hardware paused. Last updated 2026-12-04.

Read [ROADMAP.md](ROADMAP.md) first: it says the order of the phases. The repo is in **rooms** (collar `firmware/`, base, engine `server/`, app, sim, pulse board `hardware/`, deploy), each with its code, its `docs/` and a README in one shape; index: [docs/README.md](docs/README.md). This file says where we are, the next steps of
the current phase, and every open item. Everything this file said before 2026-12-01 (the dated "done" table, parity
tables, tracks A/F/R/B-E, sim queue Q1-Q10, the older demo steps) is kept whole in
[docs/history/plan-to-2026-12-01.md](docs/history/plan-to-2026-12-01.md). Decisions and their why: [docs/decisions.md](docs/decisions.md).

## 1. Where we are
The whole system exists **in software**: real collar firmware (C++, 50 tests; it also builds for the real board, never run on one) runs on simulated cows in a simulated
pasture, talks over a simulated radio to a real base agent, engine, database and phone app, live on the VPS as a public
demo with a private sandbox per browser. Cows are fitted to real USDA steer collars (scoreboard 72/81). **No hardware
exists** and **no rancher has tried it** (one second-hand conversation, §5). Honest assessment: [where it stands](docs/audits/where-it-stands-2026-12-01.md).
Business: [business plan](docs/business/business-plan.md). The open competitor: [openpasture](docs/research/competitor-openpasture-2026-12-01.md) (#103).

## 2. Status by layer

Live verification **2026-12-05, evening**: release **`0b0297a`**, all four services active, 30 collars reporting (newest
35 s old), base online, site 200. Release check on it: 375 Python tests passed, none skipped; firmware 50; board built. Earlier live checks are in git history.

✅ built and tested · 🚧 partial, or built but unproven · ❌ not started · ⏸ paused or deferred by the owner
Feature by feature: [features.md](app/docs/features.md).

| | Layer | State | Evidence |
|---|---|---|---|
| ✅ | Collar firmware core | Fence check, cue state machine (audio, pulse, escape), hard limits, crypto, protocol, fence download, event queue, pre-fix events dated at the first fix, firmware build in BOOT. Not built: activity, bulk log and time-beacon messages | 50 C++ tests; [firmware-spec](firmware/docs/firmware-spec.md) |
| ✅ | Simulator | Firmware unchanged on simulated GPS, radio, battery, solar, pulse board; 30-100 cows; 154 settings in ranch files (margin added 2026-11-30) | [sim/README.md](sim/README.md), [sim/ranches/](sim/ranches/) |
| 🚧 | Cow model | Fitted to CPER steers. A/C scoreboard **72/81** over 3 seeds (2026-12-01, after water trips 12 → 19 L); E 6/9 on held-out steers (not re-run since); fence B+G 5/8; good enough under #102 | [cow-fitting](sim/docs/cow-fitting.md), [cow-model §9](sim/docs/cow-model.md) |
| ✅ | Base agent, engine, app | Ingest, Postgres+PostGIS, alerts (escapes checked against the fence, phone delivery status), fence editor with keep-outs, delivery, lanes, rotations, training week, spare-collar swap, history, heat map, exports incl. grazing record; agent outbox cap | [engine.md](server/docs/engine.md); 375 Python tests passed 2026-12-05, none skipped |
| ✅ | Public demo | Live: 30 cows, a rotation over 4 paddocks (F13), explainer, feedback form, IP log (30 days, placeholder). **View only since 2026-11-30** (#76); the admin can still edit. 2026-11-30 23:38 UTC: 30 collars, fence v4, no safety violations, 0 feedback | [deploy/vps/](deploy/vps/) |
| ✅ | Live data pipeline | `tools/vps-pull.sh`: per-day and per-fence learning, fence targets on live data | [sim/README.md](sim/README.md) |
| 🚧 | Sandbox | **Live 2026-11-30** at `/mine`: browser-owned ranch, presets, full app, fast-forward, all settings, move preview, **Move herd** (the fence opens to a new paddock and closes behind each cow), drills incl. a dead collar and a spare (O59), rest when unwatched (seen live 2026-12-05). 4 ranches run at once (live unit `--max-awake 4`), others queue. Checked live with 3 test visitors; **no long soak or crowd test**. Accounts not built | [sandbox-scope](docs/history/scopes/sandbox-scope.md), [review](docs/history/audits/claude-pr-review-2026-11-30.md) |
| ✅ | Website | **Live 2026-12-02** at https://flyboy-byte.github.io/fencecraft/: landing page + the [manual](docs/manual.md) (truth tables), rebuilt by `.github/workflows/pages.yml` on push | [site/](site/) |
| ✅ | Research on commercial app screens | Done 2026-11-30, Monil audit 2026-12-01 | [screens](docs/research/commercial-app-screens.md), [audit](docs/audits/monil-rancher-audit-2026-12-01.md) |
| 🚧 | Demo capacity and security | Worker capped (75 % CPU, 320 MB); about 55 MB used with two ranches; live data reads 8 ms median during the 2-minute check. API rate and connection limits are on, shared by all visitors, not load tested | [demo operations](deploy/docs/demo-operations.md) |
| 🚧 | Longitudinal demo research | Built and deployed with collection **off** (opt-in; the flags are not set). Retention, coverage and export/restore never tried on the VPS | [demo operations](deploy/docs/demo-operations.md#data-collection) |
| 🚧 | PWA and Android app (TWA) | PWA live: installable, offline entry, one refresh at a time, says when its data is stale. Android package and signing not made; not tried on a range of real phones | [demo operations](deploy/docs/demo-operations.md#pwa-and-android-wrapper) |
| ⏸ | Pulse board | Scaffolded, requirements drafted, unanswered; nothing ordered | [STATE.md](hardware/stimulus/STATE.md) |
| ⏸ | Collar board, base hardware, mechanics, field tests | Board chosen: Wio Tracker L1 (#101), none bought; Pi 4 on hand; nothing run | [docs index "Paused hardware"](docs/README.md) |
| ❌ | Customer validation | No rancher has tried it; one second-hand conversation (§5). Target 5+ interviews, 2+ pilot sites | [validation.md](docs/business/validation.md) |

## 3. Now: audits and UI (plan redone 2026-12-04, owner)
**Week of 2026-12-07 (owner's goals, in his order):**
1. **App ready to send to anyone:** fix every UI bug, polish (section 5 of [open-items](docs/open-items.md)).
   **Polish, not a redesign** (owner, 2026-12-07, after seeing openpasture's app beside ours: ours is the better UI
   underneath, theirs is better finished). Keep our layout and wording; give the map room; then every screen (O101).
2. **Sim fully capable with openpasture, both ways (owner):** their OpenCollar logic in our world (the lab's compare,
   finished and documented), and our herd driving their server over their collar protocol.
3. **A bigger contribution to openpasture** than the README fix (owner: "something bigger"), e.g. our herd for their
   collar-sim; study openpasture more and write it up here.
4. **The project in three parts (owner's leaning for now, not settled):** the FOSS idea (Fencecraft, independent), working with
   openpasture, and the business. For now: folders and README sections in one public repo.
5. **Enclosures, fastening, form factor:** a research write-up by Saturday.
6. Also picked: collar firmware clean (track mode fixed, not dropped; O63-O65); moves that finish (O100); sim cows that push (O71).
   These lift the engine pause for those items only.
Results so far: [docs/test-results.md](docs/test-results.md).

**Why:** the engine push turned into long runs and trials instead of visible progress (owner, 2026-12-04: "find a
stopping point so I can start doing the audits again and work on UI"). Engine and sim tuning is **paused**: no long runs
or trials unless the owner asks. The old Phase 1 queue (E1-E4, items 1-16) is kept whole in
[docs/history/plan-queue-to-2026-12-04.md](docs/history/plan-queue-to-2026-12-04.md). Inputs to this plan: Codex
[audit #68](docs/audits/codex-intent-readiness-parity-2026-12-04.md) and its handoff (#70, folded into HANDOFF.md).

**How to work it (owner):** reason first, short checks while editing; every item built to full scope ("fast" = less
testing, never thinner code). An item is done only when its "done when" holds. One full `tools/check.sh` on the
candidate before a deploy; no deploy unless the owner asks. Commit to `main`.

**Order:** A, then B, C, D in any order, then E. F after the UI work.

### A. One phone workflow a rancher can trust: preview → opening → progress → confirmation → stay → recovery
| # | Item | Done when | State |
|---|---|---|---|
| A1 | Move card says what is known (#69, Codex) | scheduled opening, observed crossing and fresh confirmation of the new fence are separate facts; collars to check show last contact and a map button; controls wait for fresh data | **done 2026-12-04** (merged `e12abb9`, tests fixed `a343336`): engine and phone-card tests pass |
| A2 | Rotation stay starts when the move finishes (#68 P1) | a closing move at zero confirmed, a delayed confirmation and a cancel don't eat the paddock's days | **done 2026-12-04** in #69 (`rotation.advance`; test covers complete and cancelled). Manual takeover outcome: not covered |
| A3 | Experiments only in the sandbox, enforced (owner 2026-12-04) | the API refuses guided-move v7 and move-time report rates outside `/mine`; the normal ranch's guided move is v6 | **done 2026-12-04**: `POST /api/move` on the live ranch answers 403 for `guide_version` 7, `report_min` or `lag_report_min`; the engine still runs them for a sandbox (tests/test_push_fence.py) |
| A4 | One roster for preview and progress (#68 P1) | preview, progress and close-now count the same eligible collars (no groups, no off-fence) | **done 2026-12-04**: preview, tally and close-now count non-group, on-fence collars; close-now's `fences.promote`/`create` clears every non-group own fence (v7 catch-up ones included) and `_end` drops the temporary report rates (read in code, moves.py:307, fences.py:203) |
| A5 | Phone walk W2 on a full stack (390 and 412 px, PostGIS) | one scripted scenario: scheduled move, one silent collar, one late acknowledgement, a cancel and a close-now, a rotation leg; screenshots in the PR/commit | **done 2026-12-04**: `tests/test_phone_walk.py` (both widths passed; screenshots in `runs/phone-walk/`, not committed). Fixed on the way: the paddock editor's pinned Save bar covered "Put the herd here now" and "Delete paddock"; the two phone tests expected old wording; `tools/check.sh` now runs the phone tests with Chrome. Left: after close-now the move note counts 1 "outside or unconfirmed" (position) beside "2 not confirmed active" (fence): two facts, wording reads as a clash |
| A6 | Doc truth for the move | manual, features.md (one row says "no chain of moves", another lists rotations) and SPEC's stale licence sentence agree with the code | **done 2026-12-04**: features.md move row; SPEC openness and licence rows match LICENSE; manual's move section was updated with #69 |

### B. UI from the Monil audit ([audit](docs/audits/monil-rancher-audit-2026-12-01.md) §4, PROPOSED)
| # | Item | Done when | State |
|---|---|---|---|
| B1 | Training flow (Monil's first week) | a new herd can be put through a training week from the app; it shows who has learned the fence | **done 2026-12-04**: `engine/training.py` (settle 1 d sound only, exposure 2 d, control 4 d; phases switch the collar training setting through the normal config path), `/api/training` start/stop, in `/api/state`; Herd tab card with phase stepper, heard/felt meters and who is still to meet both; tests/test_training.py. Per-cow warnings and pulses added 2026-12-04, not yet deployed |
| B2 | "Learned the fence" count | doesn't call a herd that has run the same line for days "still learning" | **done (rule changed 2026-12-01, learning.py)**: checked live 2026-12-04: 27 learned, 3 still learning on the settled herd |
| B3 | Quieter map, tappable chips | first screen reads at a glance: inside/outside dots, paddocks visible | **done 2026-12-04** in the redesign: one floating status card, legend moved into Layers, chips above the map controls |
| B4 | Paddock resting timing | each paddock shows days rested and when it is ready | **present**: paddock chips and sheet show rest days and a bar to "Ready after N days rested" (setting on the Fence tab) |
| B5 | Escape check-list and phone trims | a cow out has a short what-to-do list; audit §4 trims done | **done 2026-12-04**: cow sheet "Outside the fence" card with four steps grounded in the collar's escape rule; phone trims came with the redesign |
| B6 | Pulse availability card (F11) and v6 move screen at 412 px | seen in a browser | **seen 2026-12-04** at 390 px (cow sheet "Pulse: available"); move screen redone |

### C. App and engine bugs from audit #68
| # | Item | Done when | State |
|---|---|---|---|
| C1 | Ranch manager points at the wrong ranch (P1) | every read and write in one run goes to one named ranch; mismatched or missing target fails closed; shared-ranch acting needs an explicit target; checked through the real HTTP client on a disposable app | **done 2026-12-04**: `web(..., ranch=)` sends one `X-Ranch` on every call; `--ranch` is required; a sandbox run checks `GET sandbox` first and never logs in with the password; tests/test_manager.py (local HTTP stub) |
| C2 | Ranch manager log (P2) | logs the observation and request (or a replayable digest); unknown write results reconciled by action id; a cut last line doesn't stop a restart; a failed read is "unavailable", not "no rotation" | **done 2026-12-04**: the request goes in the log; a cut last line is skipped; a failed rotation read is unavailable; a write is logged with an action id before sending, and an unanswered one is settled from the ranch's rotation before anything else (tests/test_manager.py). Limit: a person starting the identical rotation in that gap is taken for the manager's |
| C3 | Short fast-forward from pause skips jobs (P2) | a skip that lands in one tick runs move, strip, rotation and alert jobs at the target; checked after a restart | **done 2026-12-04**: `Session.sync(jobs=True)` at the skip's target (`sandbox_runner.py`); tests/test_sandbox_runner.py asserts the jobs ran at the target time |
| C4 | OpenCollar: a second bank wipes the first (P1) | one live bank per process enforced, or separate state per bank; two-bank test | **done 2026-12-04**: one open bank per process, enforced (a second raises; a closed bank refuses calls); tests/test_opencollar.py |
| C5 | Live-layout trial misses samples (P2) | samples scheduled from the observation start; move outcomes from move history; expected vs actual sample counts recorded; fractional warm-up test | **done 2026-12-04**: `sample_due()` counts hours from the observation start; move outcomes from the engine's move log; the result records samples expected vs taken, moves started and moves still active at the end; tests/test_live_ranch_trial.py |

### D. Study tools: results that can't lie (audit #68; code fixes only, no long runs)
| # | Item | Done when | State |
|---|---|---|---|
| D1 | Resumed trials reuse old results (P1) | job key covers resolved ranch content, seed, sim revision and the native library's hash; edited-same-path and new-binary tests | **done 2026-12-04**: job key = settings + content of named `.toml`/`.csv` inputs + libopsim's bytes; each result records commit, binary and input hashes (tests/test_trial_jobs.py). Seed and scoring window are settings already. Old run folders rerun from scratch under the new names |
| D2 | Ranch-year passes with missing seasons (P1) | complete / incomplete / failed states; non-zero exit when requested evidence is missing; missing battery is "unknown", never "solar keeps up"; seasons covered shown beside every number | **done 2026-12-04**: `evidence()` complete / incomplete / failed with missing and failed seasons; a banner on the report; exit 1 unless complete; an unmeasured battery is unknown; failed rows kept; tests/test_ranch_year.py |
| D3 | Bases line uses the wrong herd (P1) | report reads the same resolved settings as the trial; reach sites and capacity count labelled apart; radio SF/BW passed to the capacity model | **done 2026-12-04**: later ranch files win and `--cows` over all; reach sites and the capacity count said apart (no sites or channel plan for the count); `sf`/`bw` passed to the capacity model; tests/test_ranch_year.py |
| D4 | Battery over a sandbox wake (F3) | battery state checked across two sleeps/wakes of a sandbox | **done 2026-12-04**: `state.py` keeps each battery (`6934f08`); tests/test_battery_resume.py saves and resumes twice. Not read on the live box |

### E. Release (when the owner asks)
**Latest: `0b0297a`, deployed 2026-12-05 evening** (owner: "merge and deploy"). Check on that commit: 375 passed, none
skipped, firmware 50, board built; live after: four services active, 30 collars reporting, base online. Earlier the same
day `4dcceda` (the O8-O59 batch). What shipped, item by item: [open-items](docs/open-items.md) Closed (O5-O62).
History of the 2026-12-04 release (`8792a08`) and the hand fix of the live herd: git history of this file.

### Built 2026-12-04 night and 2026-12-05 (live)
Escape alerts checked against the fence (at-the-line vs outside); lanes for rotations, on the map, deletable; training
card per cow (counts only); hand move during a rotation; agent outbox cap; log out everywhere; fence evidence by collar
time; phone alerts bundled urgent-first with per-alert delivery status; tracks break at GPS gaps; spare-collar swap
(tap list) and the sandbox "Collar dies / Fit a spare" drills; grazing record CSV; firmware dates pre-fix events and
reports its build; paddock chips declutter; group picker dialog; Codex #74-#77 all acted on. Open from them: O60.

### F. OpenPasture and OpenCollar (after the UI work; PROPOSED by Codex, owner put it in the plan 2026-12-04)
| # | Item | Done when |
|---|---|---|
| F1 | One OpenPasture paddock in the sandbox | a licensed fixture of their paddock geometry, source and coordinates kept, previewed with our fence checks; bad geometry refused without sending **Done 2026-12-04:** `tests/fixtures/openpasture/` (their Apache-2.0 `op-geo` paddock with pond and barn; their app is AGPL now), tests/test_openpasture_paddock.py |
| F2 | Timed sounds for OpenCollar (old F14 gate 4) | their timed beeps modelled before any cow comparison **Looked at 2026-12-04, not done:** `devices.drive` already counts each beeped second as sound, so repeats make one episode. How much weaker a 300 ms beep (volume rising, no rising pitch) is than our tone has no data behind it; picking a number would decide the comparison. Needs a source or the owner |
| F3 | One world, two cores | same land, herd, seed and time on our collar and theirs (each in its own process until C4); command, what each core applied and what the operator saw; one late report and one restart |

### December 5 audit follow-up
See the [audit snapshot](docs/audits/codex-december-update-2026-12-05.md). Training now waits for application
acknowledgements before starting the settling or exposure clock. The manager repairs a truncated journal tail and
scopes new journals to their ranch. Trial keys include source revision and keep raw season artifacts by job. Ranch-year
records collection status and the safety verdict separately, and uses resolved radio settings for base sizing.
Previously active private ranches can pick up the new default end date at wake. Explicit durations and finished runs
keep their existing behavior. Rest status survives a worker restart.
F3 now has a two-process fixture replay with the same position trace, a position gap and a collar reboot. It is a
delivery and recovery check. OpenCollar timed-sound calibration, a late end-to-end transport report and app transport
remain open.

### Cattle workflow
The Herd tab and cow sheet now share move status with the Fence tab. Position age and GPS speed are separate from
contact and fence delivery. The map's arrival marker uses observed crossing. A sandbox drill can target a named
cow and reports queued, applied, or unavailable. Trough placement is available from the sandbox Herd tab for a
behavior comparison. These workflows use the existing cow model and fencing policies.

### Paused (engine; resume only when the owner asks)
v7 front-water gate rerun (`runs/v7-margin-2026-12-04`), `gnss_mode=1` ranch year (`runs/ranch-year-gnss1-2026-12-04`):
both resume with the same `--out`, but D1 should land first. F8 cow refit, collar warn on time to the line, a lane trial,
support load and cost per head (Phase 3), Renode (Phase 2). Detail: the history file above.

## 4. Open items, all in one place
**Since 2026-12-04 the list is [docs/open-items.md](docs/open-items.md); since 2026-12-07 it is the whole backlog**
(every piece of work, grouped by area, not yet ordered into goals; the PLAN §4b rows still open are in it as O85-O99).
What follows is the detail behind older rows; some finished ones are not struck through here.
**Test lab (off since 2026-12-07):** its findings are in open-items "Test lab findings" (O63-O84). Biggest: track
motion mode pulses standing cattle (O64); low grass and compare setups were lab bugs (O71, O74); the cow model has no
pulse strength (O70). Audit: [docs/audits/opus-lab-2026-12-07.md](docs/audits/opus-lab-2026-12-07.md).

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
| ~~#51 / #23~~ | Firmware framework | Zephyr (owner, 2026-12-04) |
| ~~#13, #19~~ | Collar board | Seeed Wio Tracker L1 (#101); none bought |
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
Firmware test `collar_gnss_by_time_to_the_line`; in the simulator `--set gnss_mode=1`. On in the simulated ranches since 2026-12-04 (owner); the firmware default stays 0
(#33); a ranch-year run with it gives the battery number to decide on. **Run 2026-12-05:** worst winter collar 8 → 16 days, pulses +22 %, escapes 3 → 9 (one seed; battery-estimate.md, Q13).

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
| ~~F6~~ | Cow model depends on step size (latent; production steps 1 s) | scale the per-step draws (heading noise, pause, far step, `look_around`) by dt, or fix dt=1 in `opsim.cattle.fit`; test: dt 1 vs 5 within bands | dt 1 and 5 give the same daily totals within 5 % | S | **done 2026-12-04:** 1 s vs 5 s steps within 5 % pooled over 6 seeds (`10da5be`)
| ~~F7~~ | Water choice: always the straight-line nearest trough, even across a virtual line; never another (audit #11) | pre-register bands first (cow-model §4: a cow told off a trough's side uses another within N h). Then: **she learns to avoid** (CHOSEN, owner, 2026-12-02): water by distance plus a learned cost for crossing a line she's been warned at (her own memory, no map knowledge, #97); re-fit B; rerun F1 | bands met; F1 gate passes | M-L | **done 2026-12-04:** a warning on the way to a trough raises that trough's cost for her, by place (`learning.py` water_fear, `6d1ae51`); F1 not rerun
| F8 | Fence behaviour off-band: B2 2.29, B4 1.46, G1 0.11 (audit #12) | after F7, fit B/G on held-out runs (E gate re-run) | B and G inside bands, E ≥ 6/9 | M |
| F9 | ~~Off fence shows as done before the collar confirms (Codex #59 R1); the map hides a cow still being cued~~ | card says "Taking off fence: waiting for her collar" until a fresh report shows no fence; same for Back on; `ui.kind` shows cue state before the request | request with the base down: stays pending, then confirmed | S **done 2026-12-02 (W2):** `ui.offFenceStatus` (pending until a later report confirms, both ways); `kind()` checks cues first |
| F10 | ~~"Learned the fence" text still says the old rule; verdict has no evidence age (Codex #59 R2)~~ | one shared explanation (app + weekly report) with counts, window and last warning; "met before" separate from this week | the two Codex cases read truthfully | S **done 2026-12-02 (W2):** `learned_before` state, 30-day count and last warning; one `LEARNED_HELP` text |
| ~~F11~~ | No pulse-availability state (Codex #59 R3; needs a STATUS flag, see notes below) | available / limited / paused / unknown with reason and age, from firmware telemetry only (GPS, daily cap, stim fault, off fence) | each cause shows its own state and action | M | **done 2026-12-04:** available / limited / paused / unknown from telemetry (`ui.pulseAvailability`, `6d1ae51`); seen in a browser (B6)
| F12 | ~~Rotation problems (no lane, no water) found only when the step starts (Codex #59 R4; was §4b)~~ | preflight every transition, loop included, when the plan is saved; keep the runtime checks | a 3-step plan missing a lane is flagged before it starts | S **done 2026-12-02 (W2):** `rotation.preflight` at save (409 with warnings, `accept_warnings` to start) |
| F13 | ~~Public ranch shows no paddocks, rotation or move (Codex #59 R5, Monil audit)~~ | seed named paddocks, water and a rotation on the live sim (owner OK'd, 2026-12-02); a clear "try your own" link | a visitor can say where the herd is and what's next | S **built 2026-12-02 (W2):** `sim/ranches/live.toml` (demo with `static`; demo.toml stays strip for sandboxes), SIM_RANCH points at it; `tools/seed_live_demo.py` (4 paddocks x 2 days, a trough marked in each, looping); run on the box after the deploy |
| F14 | Collar firmware isn't interchangeable; OpenCollar's C core can run in our world (Codex #58, #59 part A) | **after F1-F13** (owner, 2026-12-02). Codex's order: device boundary keeping our firmware; host the pinned OpenCollar core, one store per collar; its acceptance gates before any comparison; timed sounds; board image later | Codex's gates in [#58](docs/audits/codex-engine-completeness-opencollar-2026-12-02.md) pass | L |
| F15 | ~~An open escape alert isn't squared with the collar's latest state (stays open after she's back, or closes on an old report) (Codex #60 O1)~~ | reconcile `escape`/`outside_fence` with the newest report by collar time, not arrival order | both of Codex's orders give the right open/closed | S-M **done 2026-12-02 (W2):** an ESCAPE/OUTSIDE older than a report showing her inside opens nothing; an old RETURN can't close a newer escape |
| F16 | ~~A late, older report double-counts warnings (Codex #60 O2)~~ | warnings from cumulative counters: recompute the deltas around an inserted report, in collar-time order | Codex's 0/10/20 case totals 20 | S **done 2026-12-02 (W2):** `ingest` recomputes the next report's warnings when one lands between |
| F17 | ~~A paddock's history includes another group's moves and cues (Codex #61 G1)~~ | attribute history by the fence each collar ran, not by place alone | Codex's Home/East group case | S **done 2026-12-02 (W2):** history counts reports (and pulses, by the report before) whose fence is the paddock's |
| F18 | ~~Battery life looks longer when a collar goes quiet (Codex #61 G2)~~ | trend from that collar's own report times; a quiet collar shows "no new reading since …" | Codex's 80→60 % case keeps 3 days left | S **done 2026-12-02 (W2):** trend from her first to last report; `stale_since` when quiet 2+ intervals |
| F19 | ~~Weekly report says "healthy" when the health request failed (Codex #61 G3)~~ | a failed read prints "couldn't check", never a verdict | Codex's 5 %-battery case | S **done 2026-12-02 (W2):** weekly report and More tab say "Couldn't check collar health (error)" |
| ~~F20~~ | Fence version reuse (16-bit wrap) deletes a group's live fence (Codex #62 V1) | never reuse a version still held by a group, a pending fence or an offline collar; refuse with a clear error if none is free; keep engine identity separate from the wire number | Codex's seeded-wrap case keeps the group fence | M | **done 2026-12-04:** `fences._free_version` never reuses a held number (`6d1ae51`)
| ~~F21~~ **done 2026-12-02 (W1)** | **Today's R1 fix misses a brand-new base**: no reservation when the store has a downlink but no counters (Codex #63 R1) | always reserve before the radio may transmit (drop the `if base_fc or collars` guard; reserve from 0) | Codex's fresh-store case gives unique counters | S, **first** |
| ~~F22~~ | The radio can run past its reserved range (Codex #63 R2) | firmware: the restore carries a ceiling; at the ceiling the radio stops sending downlinks and asks the Pi for a new range (protocol row + firmware test) | Codex's 1024-downlink case never reuses a counter | M | **done 2026-12-04** with tests (`6d1ae51`)
| ~~F23~~ **done 2026-12-02 (W1)** | **Today's checkpoint-after-drill lets a retried drill hit a second collar** (Codex #64 D1) | each queued drill gets an id and its target is picked when queued; the checkpoint records applied ids; a retry acknowledges, never reapplies | Codex's rollback case touches one collar | S-M, **first** |
| F24 | **Moving the herd: the shrinking fence and the cow model, as one design** (owner, 2026-12-02: the cow gaps "need to be combined with more fence shrinking stuff") | design and scopes in [guided-move.md](sim/docs/guided-move.md) "Move system v7" | sandbox guided moves finish within study-based bands, with `--grazed 1` only (multiplier 1 = no thinning; leaving the flag out also runs 0.25, Codex #65 C2), no cow loose, pulses within budget | L |
| F25 | Manual rework (owner, 2026-12-02: "plan needs more manual rework") | every batch updates `docs/manual.md` in the same commit (the site rebuilds); add: the app screen by screen (what each card means), sandbox vs live ranch, the simulator's fault timeline, a glossary (fence version, zone, stored/running, report interval), and "how to check it yourself" per table; mark each table checked-against-code with a date | a cold reader answers "what will happen if…" from the manual alone (cold-read skill) | M, ongoing |
| ~~F26~~ **done 2026-12-02 (W1)** | Faster, honest checks (Codex #65 C1, C4, C5) | 1) `tests/test_e2e.py` finds the firmware library the way the others do (`find_lib()`), so an out-of-tree build doesn't silently skip the fullest test; 2) a "release" check that **fails** if a required layer (native firmware, Postgres) was skipped; 3) pytest markers for a fast edit loop vs the batch run; 4) a small receipt (commit, results, skips) that `ship.sh` checks before deploying | a skipped native layer fails the release check; `ship.sh` refuses a commit without a receipt | S-M |
| ~~F27~~ | Weather you can replay (Codex #65 candidate A) | an optional frozen weather series (source, place, UTC, units, hash) beside today's generator; scenes: hot clear afternoon, overcast days, cold (no charging), wet and windy, a restart; never fetch "today's" weather for a simulated date | same trace and seed give the same result after a restart; F24c battery numbers use the scenes | M | **done 2026-12-04:** `--weather trace:NAME` replays a frozen series with headers (`6d1ae51`)
| F28 | Radio simulation fidelity (Codex #66) | **for v7 (W4/W5):** ~~downlinks go through the same interference checks as uplinks (R2)~~ **done 2026-12-02**, plus the high-lagger case (many recovery fences at once). **Later (Phase 2):** more than one base and a fixed repeater (R1, R3), flash writes that can fail (R5), mixed firmware versions (R6), per-path delivery and energy logs (R7). Never: a radio message that commands a pulse, or a cow destination | R2 before F24c's numbers count; the rest with the board work | M now, L later |
| ~~F29~~ | A simulated ranch manager (Codex #67, `docs/audits/codex-sim-owner-scope-2026-12-02.md`): a policy that runs the ranch through the engine's own workflows, keeps a decision log, follows up and does timed field work. It sits beside the scripted stress owner (keep that one: its awkward edits are good tests); one manager per herd | slices: **A** what the manager can see (collar reports only, never the sim's truth) and a replayable decision log, run in shadow first; **B** runs one rotation with saved paddocks, pause and override, and copes with stale collars, missing lanes and rejected requests; **C** follow-up and field tasks (inspect, refit a collar, mend a base) that take ranch time. Later: **D** grazing and weather response (after F27); **E** ranch-year workload (ROADMAP Phase 3) | A: the same observations give the same decisions even when hidden state changes; B: a full rotation cycle with no duplicate moves; C: an outage is seen, checked and fixed with time passing, and a restart doesn't redo or skip work | M (A-C), L (D-E) | **done 2026-12-04:** slices A-C (`sim/opsim/manager.py`, `6d1ae51`; C1/C2 fixes in §3)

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
| ~~Events before the first GPS fix are stamped 0~~ dated by the first fix (2026-12-05) except one already sent and ones from before a reset | slot-timing scope | welfare log gap |
| ~~No firmware version~~ (BOOT event carries the build, 2026-12-05); no remote update path | firmware-update scope | blocks any fleet |
| ~~Session tokens can't be revoked~~ ("Log out everywhere", 2026-12-04); OP_SECRET optional in compose (R2) | repo audit | security, before multi-user |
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
- 2026-12-04: a Gallagher user, second-hand ([notes](docs/interviews/2026-12-04-gallagher-user.md)): ~$300 a collar,
  ~$2 a month, good warranty, ~3 ft accuracy.

The Android release still needs a package ID and signing certificate. The TWA runbook now includes a generator and exact Nginx route for the public association.
