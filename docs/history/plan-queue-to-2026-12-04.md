# PLAN §3 as it stood on 2026-12-04 (Phase 1 engine queue)

Moved here 2026-12-04 when the plan was redone around audits and UI (owner). Kept whole; rows are history, the
live plan is [PLAN.md](../../PLAN.md) §3.

## 3. Now: Phase 1, one engine
Design: [sim/docs/ranch-engine.md](../../sim/docs/ranch-engine.md). Rule (#102): the engine serves the collar and the
business; cows only change when a test needs it.
| # | Step | Done when | State |
|---|---|---|---|
| E1 | `Runner` holds a `Simulation` instead of its own world; collars, radio and base become parts of it | live ranch, sandboxes, trials and viewer run one world; one checkpoint and clock | ~~next~~ **done 2026-12-01**: `Runner.world` is a `Simulation` (land, grass, weather, cows, clock); collars' clock checked equal; `state.npz` keeps the world's settings and `opsim-cows --from-ranch` opens it (tests/test_one_world.py). Live since 2026-12-01 |
| E2 | Part registry: collars, bases, troughs, gates as things with ids, added and removed while running | a collar can be fitted or taken off a cow in a sandbox ("Off fence", Monil audit #4) | **sim half done 2026-12-01**: collars are fitted parts; drills "Break one collar strap" / "Put it back on", kept across restarts (troughs and gates were already world parts). Per-cow **Off fence / Back on** built 2026-12-01 (#106): new `FENCE_OFF` message end to end, cow sheet buttons, tested through the real firmware in a sandbox |
| E3 | Faults as parts with a timeline (GPS spell, base outage, muddy panel, slowly failing battery) | drills survive a worker restart (was F5); a slowly failing battery exists (was F6) | **done 2026-12-01**: `sim/opsim/faults.py`; drills, `--fault`, ranch files and outages on one timeline kept in `state.npz`; failing battery via a new `leak_ma` collar-sim input; tests/test_one_world.py |
| E4 | Viewer shows collars: rings, cues, battery, radio links | tap a cow in the viewer, see her collar | **first half done 2026-12-01**: `Runner.collar_truth()`; the sandbox cow sheet shows "Inside the collar right now" (state, sound, battery, GPS, fence and metres to its line, faults, on/off the cow, distance to base). **Map half done 2026-12-01**: Herd movement card → "Show the simulator on the map": true collar positions (amber sounding, pink pulsing, brown dropped), a dashed line from the app's dot to her, radio lines from the base mast (red when unplugged) |
| — | Guided move: the merged trend design ([guided-move.md](../../sim/docs/guided-move.md)): line follows predicted positions, warning zone widens for cows trending at it | 3-seed trial: no cow loose, pulses ≤ v4 (gate changed 2026-12-02: v6 against an open move on the same cows; v7 is F24b) | **v6 built 2026-12-01**: gate passed (none loose on 3 seeds, 34/33/30 pulses vs v4's 39/40/52 on today's code); the map draws trends and the back line. Collar half (warn on time to the line) not built |

### Work queue (rewritten 2026-12-03): start here
**How to work it (owner, 2026-12-03):** every item built to its full scope and solid; "fast" means less testing (one
full pass at the end, no per-step runs, no long trials unless the item needs one), never thinner code. An item is done
only when its "done when" holds; otherwise it says what is missing. No deploy unless the owner asks. Item detail: §4b;
build sheets: [docs/build-sheets.md](../../docs/build-sheets.md).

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
[codex-engine-moves audit](../../docs/audits/codex-engine-moves-2026-12-01.md), [guided-move.md](../../sim/docs/guided-move.md).
**Audit fixes** (Claude, deployed 2026-12-02 as `5b1b0fb`): see §4b.

**Carried into later phases** (from the old tracks; history has the detail):
| Phase | Items |
|---|---|
| 2 collar | board layer for the Wio L1 (needs #51 Zephyr vs Arduino); firmware GPS/sleep power policy; firmware version in STATUS; event times before the first fix; collision loss at 100 collars; collar-off detection; Renode |
| 3 business | ranch-year report; bases needed per ranch; support load from alerts; battery by season (`tools/battery_budget.py` vs engine) |
| 4 show | Monil-audit proposals still open (Off fence/Back on done 2026-12-01, #106): training card, "Pulse paused" alert (now F11, W6), quieter map and tappable chips, paddock "resting" timing, escape check-list, phone trims ([audit §4](../../docs/audits/monil-rancher-audit-2026-12-01.md)); rotation checks and the live-ranch rotation are now W2 (F12, F13); simulated-data hygiene and NRCS 528 / lease reports (from openpasture) |
| cows, only if a test needs it | rest bouts (A2/A4), calves slowing mothers (C3), warnings rising over a week (B2), classes (C/D) |
