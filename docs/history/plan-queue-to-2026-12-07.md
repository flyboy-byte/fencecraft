# PLAN §3 as it stood until 2026-12-07

Moved out of PLAN.md on 2026-12-07 when the week plan replaced it. All items here are done or superseded.

## 3. Now: audits and UI (plan redone 2026-12-04, owner)
**Week of 2026-12-07 (owner's goals, in his order):**
1. **App ready to send to anyone:** fix every UI bug, polish (section 5 of [open-items](../open-items.md)).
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
Results so far: [docs/test-results.md](../test-results.md).

**Why:** the engine push turned into long runs and trials instead of visible progress (owner, 2026-12-04: "find a
stopping point so I can start doing the audits again and work on UI"). Engine and sim tuning is **paused**: no long runs
or trials unless the owner asks. The old Phase 1 queue (E1-E4, items 1-16) is kept whole in
[docs/history/plan-queue-to-2026-12-04.md](../history/plan-queue-to-2026-12-04.md). Inputs to this plan: Codex
[audit #68](../audits/codex-intent-readiness-parity-2026-12-04.md) and its handoff (#70, folded into HANDOFF.md).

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

### B. UI from the Monil audit ([audit](../audits/monil-rancher-audit-2026-12-01.md) §4, PROPOSED)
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
day `4dcceda` (the O8-O59 batch). What shipped, item by item: [open-items](../open-items.md) Closed (O5-O62).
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
See the [audit snapshot](../audits/codex-december-update-2026-12-05.md). Training now waits for application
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

