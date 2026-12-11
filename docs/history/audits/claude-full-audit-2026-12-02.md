# Full audit: built vs promised, does it work, the cows, the engine (Claude, 2026-12-02)

The owner asked for it on 2026-12-02. Four fresh read-only agents each took one area. Claude then checked the top claims
against the code before they went in this report.

- **Checked against:** `main` at `14e3cbe`, live `6934f08`.
- **Not repeated here:** Codex's own audits, `codex-engine-moves-2026-12-01.md` and
  `codex-collar-base-recovery-2026-12-02.md` (PR #56).
- **Status:** all findings and fixes are **PROPOSED (Claude)**. Nothing has been fixed; the owner picks.
- **Codex:** a brief to run the same audit independently is in `codex-brief-full-audit-2026-12-02.md`.

**Outcome (2026-12-02, same day):** the owner picked all fixes. Fixed: #1-#7, #9, #10, #13-#15 and most of #16.
Still open, with a plan: #8, #11 and #12, plus the smaller items listed in PLAN.md §4b.

**Tags:**
- **REPRODUCED:** an agent ran it and saw it.
- **DOCUMENTED:** the docs say so.
- **INFERRED:** from reading the code.
- **✓:** Claude re-read the cited code and it matches.

**Not covered:** the phone walkthrough stopped early. It did not get to open move completion, reload mid-move, a
guided move in the UI, Off fence / Back on, rotation, history playback or offline use.

**Leftovers:**
- The engine probes, each of which passes while its bug is present, are in the session scratchpad as
  `audit-engine/test_probes.py`. The scratchpad is temporary, so copy them into `tests/` when fixing.
- The phone screenshots are in the scratchpad's `audit-phone/`.

## P1: a demo viewer would hit these

**1. Alerts for a stalled or abandoned guided move never reach the rancher, and they flood the alert list.**
REPRODUCED ✓
- **Where:**
  - `guide.py:296-299` raises the stall alert (`move_waiting`).
  - `moves.py:333` raises the give-up alert ("Guiding stopped").
  - In the same `advance()` call, `moves.py:405-417` clears `move_waiting` whenever no cow is late or silent.
  - `alerts.py:86-91` only skips a duplicate while the earlier alert is still open, so every look adds a new cleared row.
- **What happened:** in the live sandbox, 200 of 200 alert rows were cleared `move_waiting` alerts, and the app said
  "Nothing needs you" while the move was stuck.
- **How to check:** the probes `test_guided_stall_alert_is_cleared_each_turn_and_piles_up` and
  `test_guided_give_up_alert_is_cleared_in_the_same_turn`.
- **Fix:** skip the late/silent clear when the guided move raised this turn, or give the guided move its own alert type.
  Size S.

**2. The "Unplug the base radio" drill shows nothing.** REPRODUCED ✓
- **Where:** `sandbox_runner.py:173` always tells the engine `"radio_connected": True`. So the top bar (`app.js:180-182`)
  and the radio alert (`alerts.py:171-183`) never see the radio go down. The drill only silences the collars
  (`run.py:411-414`).
- **What happened:** at 10x, the bar stayed green "Base online" for 37 ranch minutes. The drill hint at `views.js:468`
  promises it turns red.
- **Fix:** pass the simulator's base-down flag through as `radio_connected`. Size S.

**3. The "Break one pulse board" drill gives no alert and no safe mode.** REPRODUCED ✓
- **Where:**
  - The drill injects kind 1, which sets `scr_dead` (`run.py:402-404`, `firmware/sim/sim.cpp:442`).
  - A dead SCR is only noticed when the collar fires (`sim.cpp:239`), and then it counts as a misfire event, not a fault.
- **What happened:** after 2 h, no collar was in safe mode and there were 0 stim faults.
- **Fix:** either inject kind 3 (`arm_stuck`, which the idle checks catch), or reword the hint at `views.js:471`
  to "a misfire alert the next time she is pulsed". Size S.

**4. The sandbox app tells visitors water marks don't change the cows, but they do.** DOCUMENTED ✓
- **Where:**
  - The app's text is at `marks.js:134-135`, and `server/docs/engine.md` §Marks says the same.
  - The code has added drawn water as a real trough since `727991d` (`bridge.py:148-156`, `run.py:277-291`).
- **Fix:** reword both. Size S.

## P2: wrong, but a viewer would probably not notice

**5. A "Stop strips" or "Stop rotation" can be undone by the engine's next step running at the same moment.**
REPRODUCED (probe)
- **Where:**
  - `strips.py:158ff` and `rotation.py:99-158` read the plan before taking the move lock, then write that old copy back.
  - `api.py:636-647` takes no lock for stops.
- **Effect:** the owner sees "stopped", the job then saves "running" again. A stopped rotation can still start a move.
- **Fix:** take the lock first and re-read the plan under it, as `moves.advance` does. Size S.

**6. A fence a collar acked as "stored" but never switched to raises no alert and is never offered again.**
REPRODUCED (probe) ✓
- **Where:**
  - `alerts.py:213-231`: `fence_behind` excludes rows that are stored (`d.status=0`).
  - `base/agent/core.py:39-41` re-offers only downlinks that were never acked.
- **Fix:** once `active_from` plus a grace period has passed, count stored-but-not-running as behind. Size S-M.

**7. A guided move gives up because of a cow that isn't part of the move.** REPRODUCED (probe) ✓
- **Where:** `guide.py:257-262` counts ESCAPE and PULSE events for the whole ranch, including grouped and retired collars.
- **Fix:** count only the move's own cows. Size S.

**8. Batteries read exactly 85% on every collar after a sandbox woke, with "0 mAh solar".** REPRODUCED, cause INFERRED
- **Context:** this sandbox was made before today's battery-persistence deploy, so it may be the known one-time "old
  saves can't be recovered" case.
- **How to check:** wake a sandbox made after `6934f08` twice. The app text "Cell totals survive simulator restarts"
  is at `views.js:206-208`.

**9. The map buttons swallow taps while drawing a paddock.** REPRODUCED
- **What happened:** at 412 px, a corner tap hit "Land boundary", the map jumped to the whole ranch, and the paddock
  saved as a triangle.
- **Fix:** hide the map buttons while drawing (`app.js:246-285`).

**10. The cow sheet and status text read wrong to a rancher.** REPRODUCED
- The cow sheet shows "11 · fence running", a raw fence version (`views.js:358`).
- At 2 AM, with every cow lying, the status says "Grazing inside" (`ui.js:161`).
- An off-fence cow shows "Safe mode".
- Sandbox wakes show up as "boot" events that look like collar crashes.
- The simulator map overlay has no legend.

**11. The cows always head for the nearest trough in a straight line, even across a virtual line, and never switch to
another trough.** INFERRED
- **Where:** `world.py:77` `nearest_water`, `behaviour.py:198/238`.
- **Effect:** fits the old v3 guided run (482 pulses) and is why the engine needs its old-water rule.
- **Caveat:** the experiment to reproduce it didn't finish.

**12. The cows' fence behaviour is still off the real-cattle targets, and was not re-scored after the 11-30 and 12-01
changes.** DOCUMENTED
- **Scores in `sim/docs/cow-model.md` §9:**
  - B2 is 2.29 against a band of 0.5-1.3: warnings rise over a week.
  - B4 is 1.46 against ≥1.8.
  - G1 is 0.11.
- **Docs disagree:**
  - §9 still leads with "20/20".
  - `cow-fitting.md` disagrees with `params.py` (`thirst_trip_l` 19, `night_makeup` 0.3).
  - `sim/README.md` says "good enough" while the E gate is 6/9.
- **Meaning:** comparisons on the same cows, such as the guided-move gate v6 against v4, still hold. Pulse and warning
  counts as absolute cattle numbers do not.
- **How to check:** `python -m opsim.cattle.calibrate --fence --skip-behaviour`.

## P3: docs and polish (one fix pass)

**13. Docs are stale against the 12-01 and 12-02 build.** DOCUMENTED
- **`app/docs/features.md`:**
  - It shows groups, rest days, rotation and "Hasn't moved" as not built.
  - It is missing guided move, Off fence, learned-the-fence, drills and the collar inspector.
- **`server/docs/engine.md`:**
  - "Groups are not built".
  - The sandbox's "2 slots, sleeps after 5 min" (the live service runs 4).
  - Its alerts table is missing 5 alert types.
- **No engine doc exists** for rotations, strips, groups, guided move or Off fence.
- **`sim/docs/ranch-engine.md` and `sim/README.md`** say E2-E4 are not built.
  - E2 "add or remove parts while running" is overclaimed: there's a fixed collar array plus `dropped`.
  - E4 "viewer" was really built in the sandbox app.
- **`sim/README.md`** says pulse-fault injection from the command line is not built (`--fault pulse_fault` exists).
- **`sim/docs/guided-move.md`** opens with the v4 rules and v4's 12/17/3 row as current.
- **`deploy/README.md`** calls the repo private.
- **SPEC** uses "Phase 1" for the pulse, and its repo layout lists `firmware/boards` and `firmware/collar`, which
  don't exist.

**14. Numbers in the docs are wrong.** REPRODUCED
- **Python tests:** 233 collected (225 passed + 8 skipped). The docs say:
  - `PLAN.md:34` and `server/README.md:30`: 204.
  - `PLAN.md:63`: 223.
- **Firmware tests:** 41. `ROADMAP.md:37` says 40 and `firmware/docs/lora-network-scope.md:7` says 39.
- **Ranch-file settings:** 154. `PLAN.md:32` says 151 and `sim/README.md:101` says 150.
- **Sandboxes awake at once:** the live service runs 4. `PLAN.md:37,91`, `features.md:73` and `deploy/vps/README.md`
  say 2.

**15. PLAN §4b still lists a fixed item as open.** DOCUMENTED ✓
- "Learned the fence 25/30" (`PLAN.md:142`) was fixed by the 10% rule in `learning.py`.
- §4b's "in review" wording no longer fits the no-PR workflow.
- ROADMAP marks "one checkpoint, one clock" done, while the gap between the checkpoint and the database clock is still
  open (`PLAN.md:125`).

**16. Small engine and sim bugs.** REPRODUCED or INFERRED
- **Playback:** shows the destination as the herd fence about 80 min early, because `promote` keeps the closing
  `active_from` (`fences.py:202-207`).
- **Fault for a missing collar:** a fault for collar 49 on a 10-cow sandbox passes validation, then the ranch fails to
  start (`sandbox_settings.py:65-66`).
- **`collar_off` drill:** on a collar already lying in the grass, it moves that collar to the cow (`run.py:325-328`).
- **Crash-resume:** rolls back up to 60 sim seconds, including drills already marked done.
- **Drills posted at the wrong moment are lost:** the drill queue has no lock.
- **Off-fence cows still raise alerts:** `collar_silent`, `gps_lost` and `low_battery`.
- **Guided cancel message:** says "opened fence" when it is really the latest narrowed step.
- **Calves walk through real fences:** no crossing check.
- **Restore drops data silently:** `restore()` skips arrays whose shape changed, without saying so (`herd.py:306`).
- **Step size:** the cow model depends on it (per-step random draws). Production always steps at 1 s.
- **Mixed time formats** in the app.

## Checked and sound
- **E1:** one world and one clock.
- **E3:** the fault timeline and `leak_ma`.
- **#106 Off fence:** wired end to end and tested (firmware 41, engine, the real firmware in the sandbox).
- **Guided v6:**
  - Its constants match the doc.
  - The map draws its arrows and lines.
  - The 3-seed trial on Codex's code gives 34/31/30 pulses, none loose, 0 violations (`runs/herd-move-v6-codex/`).
- **Sandbox isolation:** one visitor can't read or change another's.
- **Public access and limits:** the public live ranch is view-only, request bodies and polygons are capped, and the
  move start/cancel/close actions lock and re-read under the lock.
- **Clocks:** ranch time is used throughout.
- **#97 holds:** nothing outside the cattle package sets a cow's position or goal.
- **Cow runs:** deterministic, save/restore is bit-exact, no NaN and no teleporting.
- **Cows:** individuals, with a plausible oestrus effect. Distances walked (6.7-7.3 km/day) are on the high side of
  normal.
- **App:** first open, the cow sheet, the move editor, the strap-break drill and the Alerts summary card all work
  well at 412 px with no page errors.
