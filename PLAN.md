# PLAN — where Fencecraft is on the road, and what's next

Status: **Phase 1 of [ROADMAP.md](ROADMAP.md): one engine** (#102, owner, 2026-12-01). Live release `62d29df`
(2026-12-01) at https://ranch.flyboybyte.com with sandboxes at `/mine`; deploy with `deploy/vps/ship.sh`. Board chosen:
Wio Tracker L1 (#101), none bought; hardware paused. Last updated 2026-12-01.

Read [ROADMAP.md](ROADMAP.md) first: it says the order of the phases. The repo is in **rooms** (collar `firmware/`, base, engine `server/`, app, sim, pulse board `hardware/`, deploy), each with its code, its `docs/` and a README in one shape; index: [docs/README.md](docs/README.md). This file says where we are, the next steps of
the current phase, and every open item. Everything this file said before 2026-12-01 (the dated "done" table, parity
tables, tracks A/F/R/B-E, sim queue Q1-Q10, the older demo steps) is kept whole in
[docs/history/plan-to-2026-12-01.md](docs/history/plan-to-2026-12-01.md). Decisions and their why: [docs/decisions.md](docs/decisions.md).

## 1. Where we are
The whole system exists **in software**: real collar firmware (C++, 40 tests) runs on simulated cows in a simulated
pasture, talks over a simulated radio to a real base agent, engine, database and phone app, live on the VPS as a public
demo with a private sandbox per browser. Cows are fitted to real USDA steer collars (scoreboard 72/81). **No hardware
exists** and **no rancher has seen it** (0 interviews). Honest assessment: [where it stands](docs/audits/where-it-stands-2026-12-01.md).
Business: [business plan](docs/business/business-plan.md). The open competitor: [openpasture](docs/research/competitor-openpasture-2026-12-01.md) (#103).

## 2. Status by layer
✅ built and tested · 🚧 partial, or built but unproven · ❌ not started · ⏸ paused or deferred by the owner
Feature by feature: [features.md](app/docs/features.md).

| | Layer | State | Evidence |
|---|---|---|---|
| ✅ | Collar firmware core | Fence check, cue state machine (audio, pulse, escape), hard limits, crypto, protocol, fence download, event queue. Not built: activity, bulk log and time-beacon messages | 40 C++ tests; [firmware-spec](firmware/docs/firmware-spec.md) |
| ✅ | Simulator | Firmware unchanged on simulated GPS, radio, battery, solar, pulse board; 30-100 cows; 151 settings in ranch files (margin added 2026-11-30) | [sim/README.md](sim/README.md), [sim/ranches/](sim/ranches/) |
| 🚧 | Cow model | Fitted to CPER steers: E 6/9 held out; A 15/20 (20/20 before the fit); fence B+G 5/8; cow-calf and yearling classes never scored | [cow-fitting](sim/docs/cow-fitting.md), [cow-model §9](sim/docs/cow-model.md) |
| ✅ | Base agent, engine, app | Ingest, Postgres+PostGIS, alerts, fence editor with keep-outs, delivery, history, heat map, exports | [engine.md](server/docs/engine.md); all 154 Python tests passed 2026-11-30, the phone-browser ones included |
| ✅ | Public demo | Live: 30 cows, daily strip grazing, explainer, feedback form, IP log (30 days, placeholder). **View only since 2026-11-30** (#76); the admin can still edit. 2026-11-30 23:38 UTC: 30 collars, fence v4, no safety violations, 0 feedback | [deploy/vps/](deploy/vps/) |
| ✅ | Live data pipeline | `tools/vps-pull.sh`: per-day and per-fence learning, fence targets on live data | [sim/README.md](sim/README.md) |
| 🚧 | Sandbox | **Live 2026-11-30** at `/mine`: browser-owned ranch, presets, full app, fast-forward, all settings, move preview, **Move herd** (the fence opens to a new paddock and closes behind each cow). 2 ranches run at once, others queue. Checked live with 3 test visitors; **no long soak or crowd test**. Accounts not built | [sandbox-scope](sim/docs/sandbox-scope.md), [review](docs/audits/claude-pr-review-2026-11-30.md) |
| ✅ | Research on commercial app screens | Done 2026-11-30, Monil audit 2026-12-01 | [screens](docs/research/commercial-app-screens.md), [audit](docs/audits/monil-rancher-audit-2026-12-01.md) |
| 🚧 | Demo capacity and security | Worker capped (75 % CPU, 320 MB); about 55 MB used with two ranches; live data reads 8 ms median during the 2-minute check. API rate and connection limits are on, shared by all visitors, not load tested | [demo operations](deploy/docs/demo-operations.md) |
| 🚧 | Longitudinal demo research | Built and deployed with collection **off** (opt-in; the flags are not set). Retention, coverage and export/restore never tried on the VPS | [demo operations](deploy/docs/demo-operations.md#data-collection) |
| 🚧 | PWA and Android app (TWA) | PWA live: installable, offline entry, one refresh at a time, says when its data is stale. Android package and signing not made; not tried on a range of real phones | [demo operations](deploy/docs/demo-operations.md#pwa-and-android-wrapper) |
| ⏸ | Pulse board | Scaffolded, requirements drafted, unanswered; nothing ordered | [STATE.md](hardware/stimulus/STATE.md) |
| ⏸ | Collar board, base hardware, mechanics, field tests | Board chosen: Wio Tracker L1 (#101), none bought; Pi 4 on hand; nothing run | [docs index "Paused hardware"](docs/README.md) |
| ❌ | Customer validation | 0 interviews; target 5+ interviews, 2+ pilot sites | [validation.md](docs/business/validation.md) |

**2026-12-01 ~14:50 UTC `bea3e1c`** (A5-A8, move skips groups; deployed with `deploy/vps/ship.sh`, backups `pre-20261201T14*.dump` on the VPS). **2026-12-01 06:30 UTC feature release `81e3b27`** (#99, no owner wait): Q1/Q2/Q5/Q6/Q7. Backup `pre-fleet-20261201T0627Z` (VPS only); old code `~/open-pasture-1bce301-pre-fleet-20261201T0627Z`; box_check passed; four services active. `python tools/fleet.py` reads every ranch.

**2026-11-30 land repair:** release `1bce301` installed 2026-12-01 03:42 UTC; all four services active, live herd 30/30 on fence v5. VPS-only database/state backup and retained old release; no PR. Boundary API verified with a disposable ranch, then deleted. No artificial destination steering (#97). See [land fix](sim/docs/sim-land-scope.md) for validation limits and rollback.

## 3. Now: Phase 1, one engine
Design: [sim/docs/ranch-engine.md](sim/docs/ranch-engine.md). Rule (#102): the engine serves the collar and the
business; cows only change when a test needs it.
| # | Step | Done when | State |
|---|---|---|---|
| E1 | `Runner` holds a `Simulation` instead of its own world; collars, radio and base become parts of it | live ranch, sandboxes, trials and viewer run one world; one checkpoint and clock | next |
| E2 | Part registry: collars, bases, troughs, gates as things with ids, added and removed while running | a collar can be fitted or taken off a cow in a sandbox ("Off fence", Monil audit #4) | |
| E3 | Faults as parts with a timeline (GPS spell, base outage, muddy panel, slowly failing battery) | drills survive a worker restart (was F5); a slowly failing battery exists (was F6) | |
| E4 | Viewer shows collars: rings, cues, battery, radio links | tap a cow in the viewer, see her collar | |
| — | Guided move: the merged trend design ([guided-move.md](sim/docs/guided-move.md)): line follows predicted positions, warning zone widens for cows trending at it | 3-seed trial: no cow loose, pulses ≤ v4 | ready to build; `f0c7fbd` (v5) on main, **not deployed**, didn't help |

**Carried into later phases** (from the old tracks; history has the detail):
| Phase | Items |
|---|---|
| 2 collar | board layer for the Wio L1 (needs #51 Zephyr vs Arduino); firmware GPS/sleep power policy; firmware version in STATUS; event times before the first fix; collision loss at 100 collars; collar-off detection; Renode |
| 3 business | ranch-year report; bases needed per ranch; support load from alerts; battery by season (`tools/battery_budget.py` vs engine) |
| 4 show | Monil-audit proposals still open: training card, "Pulse paused" alert, quieter map and tappable chips, rotation checks lanes/water when made, paddock "resting" timing, escape check-list, phone trims ([audit §4](docs/audits/monil-rancher-audit-2026-12-01.md)); paddocks and a rotation on the live ranch (owner's call); simulated-data hygiene and NRCS 528 / lease reports (from openpasture) |
| cows, only if a test needs it | rest bouts (A2/A4), calves slowing mothers (C3), warnings rising over a week (B2), classes (C/D) |

## 4. Open items, all in one place

### 4a. Open with the owner
Product and demo (these affect current work):
| # | Item | Default until answered |
|---|---|---|
| #30-#35 | "Those safety rules are dumb": which, and why, not said. They run in the sim (sound ≥ 5 s before a pulse; 3 warning rounds then give up; no pulse standing or not heading out; no cue when a fence moves onto a cow; daily cap) | unchanged, proposals |
| #77 | What "believable cows" must cover (leaning: doubling warnings fixed, plus on-screen oddities) | that |
| #87 | How a herd move works (Claude's proposal): open the fence, close behind each cow once 9 in 10 are across; alert after 24 h; replaces the sandbox's staged move ([choices](app/docs/herd-move-scope.md) §7). With #89, the choices made while building | live as proposed (the owner asked for it to be built and deployed, 2026-11-30); change any choice on their word |
| #74 | Copy the best of each app (leaning). Research done 2026-11-30: [what to copy](docs/research/commercial-app-screens.md) §6 | Claude's order there is a proposal |
| #69 | What "really autonomous" must cover for the live ranch | recover a bad fence, say when down, backups (A12) |
| #66 | Sandbox details: one per browser? keep history on reset? lifetime? max speed? daily fence moves on? | [sandbox-scope](sim/docs/sandbox-scope.md) §11 |
| — | Visitor IP log retention | 30 days (placeholder) |
| PR #14 | Merged without review; its cow plan order is a proposal | keep |
| #75 | Walking the herd: built as **Move herd** (live 2026-11-30); schedules or chains of moves are not | one move with a start time |
| — | Merged but not in our plan: research data collection (opt-in), Android wrapper prep, collar repair note | keep, collection flags off |
| — | ~~The 30 PRs (#15-#44) are still open on GitHub, though merged by hand (#16 not used)~~ CLOSED 2026-11-30 on the owner's word; branches kept ([record](docs/audits/claude-pr-review-2026-11-30.md#closed-2026-11-30)) | — |
| — | Sandbox slots: 2 run at once, a watched ranch keeps its slot 5 min (#85). The box has room for more | 2 |
| — | Six database dumps on the box (before the sandbox, steps 3-6 and paddocks) hold visitor IPs | delete all by 2026-12-30 (the visitor log's 30 days) |

Later (hardware is paused, or not needed yet):
| # | Item | Default |
|---|---|---|
| R7 | Pulse ceiling: docs ~0.7 J cattle / 0.34 J sheep; code 450 / 340 mJ | code values |
| #54 | How the collar judges movement (GPS cadence near the fence) | current firmware rules |
| #51 / #23 | Firmware framework: Zephyr vs Arduino | undecided |
| #13, #19 | Collar board | undecided |
| #43 | Pulse topology: SCR + cap (leaning) | Claude's design stays a proposal |
| #50 | Go/no-go criteria for the pulse board | ROADMAP's proposed criteria |
| #62 | Breeding states and alerts in the sim | not started |
| ~~#9~~ | ~~Licences~~ | GPL-3.0-or-later, applied 2026-11-30 (owner: "gpl3 for now") |

### 4b. Known problems (found, not fixed)

| Problem | Where found | Size |
|---|---|---|
| ~~Invisible physical field border blocks the owner’s `dif2` move~~ | [land fix](sim/docs/sim-land-scope.md), confirmed against running sandbox 2026-11-30 | fixed and deployed `1bce301`, 2026-12-01 03:42 UTC; land boundary drawn and enforced; saved move preserved. Cows retain natural movement (#97) |
| ~~A herd move can start closing within the first report interval after the opened fence switches on, going by the half of the herd heard since~~ | live check 2026-11-30 | fixed and deployed 2026-11-30 (#95) |
| ~~During a herd move the app's "N fenced in the new paddock" counts cows given the new fence, whether or not their collar runs it yet~~ | read 2026-11-30 | fixed in code 2026-11-30: "N given the new paddock, M running it" |
| ~~**The sim's fake owner forgets its fence on restart**:~~ fixed and deployed 2026-11-30 (the next live strip went forward); the next daily move pulls the fence back 40 m (live: 280 → 240 m, due about 2026-12-01 20:34 UTC); every deploy that restarts the sim repeats it (S1) | [sim audit](docs/audits/sim-and-moves-audit-2026-11-30.md), 2026-11-30 | small; **public-facing** |
| ~~The fake owner's random edits run 60× less often than set~~ fixed and deployed 2026-11-30; (once-a-minute call, per-second chance), so soaks barely exercised keep-outs and fences moved onto cows (S2) | sim audit | small; turn edits off on the demo when fixed (owner's call) |
| Step 7 can't use the strip plan (rescoped: [demo-rotation-scope](sim/docs/demo-rotation-scope.md)); ~~sandbox rotations replace a visitor's paddock~~ fixed in code 2026-11-30: each new strip contains the old, so a move finishes at once. Needs 2-3 paddocks and a lane, water in each (S3). Sandbox rotations can replace a visitor's paddock right after their move (S4) | sim audit | design, before step 7 |
| ~~A move waits forever, with no alert,~~ fixed in code 2026-11-30 (named in the alert): if a cow given the new fence goes silent before running it; another move is refused until cancelled (M2) | sim audit (read, not seen) | small |
| ~~A cow can wander back out between the report that says "across" and the next report~~ fixed in code 2026-11-30 (two reports):, which delivers her fence: the trials' 4-minute miss, will recur (M3). Fix: two reports in a row, or a wider margin | sim audit | small |
| Move trials never tried a lane, cows with calves, no water, a night start or a radio outage | sim audit §3 | trial before step 7 |
| Warnings rise over a week instead of staying flat (B2 2.29, band 0.5-1.3); top-tenth cows not distinct enough (B4); cows avoid the virtual line more than steers avoid a real fence (G1 0.11) | cow-model §9 | biggest sim-fidelity gap for the fence |
| Dry cows fell from 20/20 to 15/20 when fitted to steers (A2, A4, A8, A11, A14) | cow-model §9 | fit overreach or easy targets: unknown |
| Cows with calves and yearlings never scored (C, D), yet a third of the demo herd is pairs | cow-model §9 | medium |
| E misses on held-out steers: long-day distance (E2), resting step (E5, GPS model), hour pattern (E8) | cow-fitting | small |
| Radio loss 5.8 % at 100 collars, mostly collisions despite slots | engine.md soak | medium; matters at scale |
| GPS error near the line raises false "escaped / outside" alerts | engine.md soak | **rancher-facing** |
| Fence takes up to ~10 min to reach every collar (one report interval) | demo | expected by design; say so in the app |
| ~~A sim restart makes every collar "Check collar" for ~10 min~~ | demo 2026-11-27 | fixed 2026-11-27 (firmware) |
| ~~Every engine restart also restarts the sim (`Requires=` in its unit), so each deploy reboots the collars for 1-3 min even when `install.sh` prints "sim left running"~~ | live deploy 2026-11-30 | fixed and deployed 2026-11-30; a second install on the box left the sim's process and start time unchanged |
| ~~The sim retries a refused fence or settings call at every step when the engine answers with an error other than 400, 409 or 422 (a 500, say), instead of waiting~~ | reading `sim/opsim/bridge.py` `flush`, 2026-11-30; not seen live | fixed with step 4: waits 5 s; deployed 2026-11-30 |
| ~~The demo banner squeezes into a narrow column on a phone~~ | live check 2026-11-30 | fixed 2026-11-30 |
| Events before the first GPS fix are stamped 0 | slot-timing scope | welfare log gap |
| No firmware version in STATUS; no remote update path | firmware-update scope | blocks any fleet |
| Session tokens can't be revoked; OP_SECRET optional in compose (R2) | repo audit | security, before multi-user |
| Agent's SQLite buffer has no size cap; no data retention job | engine.md | ops |
| Never run on a Pi; arm64 never built | engine.md | blocks Scale 1 base |
| Repeater forwarding, timing and loops unspecified | repeater scope | before any repeater |
| BW250 default is outside the FCC 500 kHz digital-modulation case | lora-network scope | pick SF9/BW500 after T5 |
| ACTIVITY message never sent; heat and calving alerts (#62) would need new firmware or must work from positions | checked 2026-11-28 | blocks activity features |
| Sandbox checkpoint and database clock can diverge after a crash | `sandbox_runner.py`, `sim/opsim/state.py` | Fast-forward completion now waits for both writes in review. General crash reconciliation needs a checkpoint timestamp. |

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
| Drills end early on a worker restart (not checkpointed) | faults.md F5 | small |
| Paddock chips are HTML markers: many paddocks (50+) may crowd the map; no clustering | `map.js` | when it shows |
| Guided move stalls while any cow is unheard ("Waiting to hear where 3 cows are", 2.5+ ranch h in the 2026-12-01 sandbox run; outcome not recorded) | audit §3 | S-M |
| Rotation finds a missing lane only when it reaches that step (12 ranch h in) | audit §3 | S |
| "Learned the fence" shows 25/30 still learning on the settled live herd (rule: no pulse in the last 20 warnings) | audit §1 | S |
| A full test run went red after a deploy (test-only; fixed `64390c0`): read the pytest summary before `ship.sh` | process | — |

~~Also found 2026-11-30 while scoping, not yet harmful: **an existing sandbox never gets database changes** (`schema.sql` is
applied only when it is created), so the next new table would break older sandboxes.~~ Fixed in code 2026-11-30 (§7
step 3), deployed 2026-11-30: the engine applies it to every sandbox at start; one that can't take it shows "reset to try
again".

**Found in the pull requests before the deploy, all fixed 2026-11-30** ([review](docs/audits/claude-pr-review-2026-11-30.md)).
| Problem | Fix |
|---|---|
| ~~Rolling back after the database move shows an empty ranch, and upgrading again stops the engine~~ | `deploy/vps/rollback-live.sql`; the engine removes empty leftovers and stops with a message if both layouts hold data |
| ~~With 3 visitors and 2 simulator slots, ranches reload every few seconds~~ | a watched ranch keeps its slot 5 min; others queue and are told (#85) |
| ~~Setting any of four values to 0 stops the sandbox; one error stops it until reset~~ | zero refused; 3 retries (5 s, 30 s, 2 min), a safety violation stops at once |
| ~~A sandbox is deleted 14 days after creation, even if used daily~~ | each visit extends it and its cookie |
| ~~Installer doesn't update the web server config or start the sandbox service~~ | `install.sh` runs the worker when switched on and flags an old nginx site; steps in [deploy/vps](deploy/vps/README.md) |

Codex's [current state audit](docs/audits/current-state-audit-2026-11-30.md) (PR #45) found three more: Cancel not
replacing a stored fence, a busy sandbox holding up engine start, and long playback dropping fence changes. All three
were fixed with step 6 ([what was done](docs/audits/work-log-2026-11-30.md)).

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

**As of 2026-11-27, about 8:45 pm:** 0 feedback entries and no fence edits by visitors. The visitor log shows about a dozen
addresses (including ours and a script); whether the link has gone to anyone is not recorded.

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
