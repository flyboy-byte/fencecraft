# Build sheets: W1 and W2, ready to implement

Written 2026-12-02 by Claude from the code at `bd163f1`, so a session can build without re-reading the code. The order
and the "why" are in [PLAN.md](../PLAN.md) §3 (work queue) and §4b (F-items). Line numbers drift: search for the quoted
names, not the numbers. Each sheet gives the change, the files, the test to write first, and the trap to avoid.
Codex's reports hold runnable reproductions for most items: turn each one into the test.

## How to build a batch fast (all batches)
1. **Edit loop.** Run only the affected tests:
   - `.venv/bin/pytest -q tests/<file>.py -k <name>`
   - `ninja -C firmware/build && firmware/build/op_tests` for firmware
   - `node --check app/web/<file>.js` for the app

   Write each item's test first, from the Codex repro where there is one.
2. **One full run per batch.** Run `.venv/bin/pytest -q`, about 11 min; Postgres comes from Docker. Read the summary
   line. Until F26 lands, count the skips: 8 is today's normal, and more means a layer didn't run.
3. **One deploy.** `deploy/vps/ship.sh "<what changed>"`, then
   `ssh flyboybyte 'sudo journalctl -u open-pasture-sim -u open-pasture-sandbox -u open-pasture-engine --since "-4 min" | grep -iE "error|traceback"'`.
4. **Docs in the same commit:**
   - `docs/manual.md` for anything a rancher or the owner would see; the website rebuilds itself.
   - PLAN §4b: strike the F-row and add the date.
   - The `sw.js` cache number, if any app file changed.
5. **Watch for Codex.** It may be working in this checkout: run `git status` first. Merge its reports; never
   overwrite its edits.

## W1: today's gaps and honest checks: **built 2026-12-02**

### F21: a brand-new base gets a counter reservation (Codex #63 R1)
- **Change**, in `base/agent/core.py` `radio_connected()`:
  - Remove the `if base_fc or collars:` guard, so a fresh store reserves from 0 too.
  - `usb_restore(start, [])` already sends one message with zero collars (`tools/opcodec` `usb_restore` loops
    `max(len, 1)`).
- **Checked 2026-12-02:** the base radio accepts a USB_RESTORE with n=0. The message is 6 bytes, and the handler in
  `base_radio.cpp` only rejects `n < 6`. No firmware change is needed.
- **Test** (`tests/test_agent.py`): a fresh store with one stored downlink connects twice, with no BASE_STATUS in
  between. Both restores are sent, and the second start is at least the first plus `FC_MARGIN`.
- **Trap:** the existing test `test_confirm_and_survive_restart` asserts the exact message list
  `[USB_SET_TIME, USB_RESTORE]`. Keep it passing.

### F23: a drill is applied once, to one collar (Codex #64 D1)
- **The API** (`server/engine/sandbox.py` `drill()`) gives each queued drill:
  - an `id` (`uuid4().hex`);
  - for collar drills without a `collar_id`, a target picked **now**:
    `SELECT id FROM collar WHERE NOT retired ORDER BY random() LIMIT 1`. For `refit`, pick a collar that is off
    (`collar_off` events, or leave it to the runner).
- **The runner** (`server/engine/sandbox_runner.py`, the `drills` block in `sync()`):
  - Before applying a drill, skip any `id` already in `runner.applied_drills`, a deque of the last 50.
  - After applying, add the id.
  - Saving: `state.save` writes `applied_drills` into meta, and `state.restore_world` reads it.
  - The checkpoint written right after applying a drill (added 2026-12-02) then carries the ids, so a database
    rollback and retry acknowledges the drill without applying it again.
- **Test** (`tests/test_sandbox_runner.py`): Codex's repro.
  1. Queue `gps_off` with no collar.
  2. Fail the transaction after the checkpoint (monkeypatch `set_meta` to raise once).
  3. Sync again.
  4. Expect exactly one collar with `gps_off` in `runner.faults`, and `drills_done` listing it once.
- **Trap:** keep `runner.drill()`'s random pick for the CLI. Only the API pre-picks.

### F26: honest checks (Codex #65 C1, C4, C5)
1. **`tests/test_e2e.py`:** replace the hard-coded `LIB = …/firmware/build/sim/libopsim.so` with
   `opsim.native.find_lib()`. It honours `OPSIM_LIB`, so the skip and the subprocess env use the same library.
2. **Markers:** in `pyproject.toml` `[tool.pytest.ini_options]`, register `markers = ["native: needs libopsim",
   "db: needs Postgres", "browser: needs Chromium", "slow: > 20 s"]`. Tag tests with them, either through their
   fixtures (`conftest.py`'s db fixture adds `db`) or by name. The edit loop is then `pytest -m "not slow"`.
3. **Release check** (`tools/check.sh`, new):
   - Runs the full suite with `-rs` and fails if any skip reason mentions the firmware library or Postgres.
     Chromium skips are allowed but listed.
   - Then runs `op_tests`.
   - Writes `runs/receipts/<commit>.json`: commit, passed/skipped/failed, skip reasons, firmware count, UTC time.
     `runs/` is git-ignored.
4. **`deploy/vps/ship.sh`:** before `push.sh`, require `runs/receipts/$(git rev-parse --short HEAD).json` with
   `failed == 0` and no required-layer skips. `SHIP_WITHOUT_RECEIPT=1` overrides, and says so in the
   hardening-log line. **Owner unsure (2026-12-02: "Idk"):** build it to warn first (print loudly,
   then deploy). Switch to refusing after a few batches if the receipts prove reliable, and ask again then.
- **Test:** run `tools/check.sh` once. Then call `ship.sh` on a commit with no receipt and expect the warning (later: a refusal) before
  anything reaches the server. This needs no deploy: stop it before `push.sh` with a dry-run flag.
- **Docs:** the AGENTS "How to work here" line changes from "after reading the pytest summary" to "after
  `tools/check.sh`".

## W2: trust and demo (one batch): **built 2026-12-02**
Tests: `tests/test_w2.py`, `tests/web/ui.test.mjs`. Changes from the sheet: F18 keeps the projection and adds
`stale_since` (PLAN's row wanted Codex's "3 days left" kept); F5's boot collapsing dropped (no herd-wide event list);
F12 warnings show in a confirm dialog, step by step, not beside each row; F13 marks a trough in each paddock (a
water mark becomes a simulator trough). F3 and the F13 seeding are run on the box after the deploy.

### F3: battery carries over (a check, not a build)
- Reuse the audit sandbox: its cookie is in a session scratchpad, so if that's gone, log in at `/mine` from the
  same browser.
- Read `GET /api/sandbox/…` `collar_truth` mAh, leave it until it sleeps, wake it, and read again.
- Pass: used mAh only grows, and the battery isn't 85 % everywhere.
- If it fails: `sim/opsim/state.py` `batteries` restore path.

### F4: re-send a fence a collar stored but never ran
- **Engine** (`server/engine/fences.py` `desired_downlinks`): each item gets `"attempt": n`. It is 0 by default and
  goes up when `alerts.fence_behind` finds a stored-but-not-running collar past start + grace. Keep the count in
  meta `fence_retry`: `{collar: [version, attempt, at]}`, at most one retry per report interval.
- **Agent** (`base/agent/core.py` `set_downlinks`): the "unchanged" check compares `attempt` as well, so a new
  attempt is re-sent.
- **Alert** (`alerts.py` `fence_behind`): if a collar acked the retry as "already have" (status 0 again) and still
  runs the old fence, the message becomes "#N holds fence V but hasn't switched: check her GPS/clock".
- **Test:** extend `tests/test_audit_2026_12_02.py`'s stored-fence test. Expect a second downlink for 1001 with
  attempt 1, then the "holds … hasn't switched" text after a second "stored" ack.

### F5: one time format, an overlay legend, quiet boots
- **Time:** `app/web/ui.js` (around lines 105-122) gets one formatter, `when(t)`:
  - In the sandbox: `Day N, 7:33 AM` (no seconds).
  - On the live ranch: a real date (`Wed 3 Dec, 7:33 AM`).
  - Replace the ad-hoc formats in the cow charts (`views.js`), history (`playback.js`) and the Off fence card.
- **Legend:** `app/web/app.js` `mapbar()`, when the simulator overlay is on, adds three entries: hollow ring
  "simulator's true position", dashed line "app dot → true position", red line "radio unplugged".
- **Boots:** in the event list, in a sandbox only, collapse BOOT events that hit ≥ 90 % of collars within 60 s into
  one line, "Simulator restarted".
- **Test:** `tests/web/*.test.mjs` for `when()`, then a phone screenshot.

### F9: Off fence waits for the collar (Codex #59 R1)
- **`app/web/views.js` `offFenceCard`** (around lines 184-189):
  - Pending = `fence_off_at` is set **and** `fence_running != 0` or `last_status < fence_off_at`. It shows "Taking
    her off fence: waiting for her collar (sent HH:MM)".
  - Confirmed = a report newer than `fence_off_at` with `fence_running == 0`. It shows "Off fence since HH:MM".
  - Back on mirrors this: pending until she runs the fence she was sent.
- **`app/web/ui.js` `kind()`:** check cue states (`out`, `cued`) **before** `off`. A pending-off cow still sounding
  shows amber.
- **Test:** `tests/web/` unit tests for `kind()` and the card text, with the base down (no new report), then a
  confirming report.

### F10: "learned the fence" says the real rule and its age (Codex #59 R2)
- **`server/engine/learning.py`:**
  - Return `{state, warnings_30d, pulses_7d, warnings_7d, last_warning_at}`.
  - New state: `learned_before` (met the rule, no warnings this week) as well as `learned` (met it this week).
- **Text:** one string, in `app/web/ui.js` `LEARNED_HELP`, used by both `views.js:256` and `report.js:49`: "Learned:
  at least 20 warnings in 30 days, and this week pulses on no more than 1 in 10 of her warnings. Counted from
  reports."
- **Test:** Codex's two synthetic cases: 20 warnings with 1 pulse this week, and 20 warnings 8 days ago.

### F12: rotation preflight when the plan is saved
- **`server/engine/rotation.py` `start()`**, which today checks only that paddocks exist and that no step repeats.
  For each transition, including last → first when the plan loops:
  - Do the paddocks touch? Use `paddocks` geometry, as `moves.prepare` does.
  - If not, is there a saved lane `get_meta(conn, moves.LANES_KEY)[f"{a}>{b}"]`?
  - Is there water in the destination? Use `marks.waters` inside its ring.
- Return `{"warnings": [...]}` per step and require `accept_warnings`, as moves do. Keep the runtime checks.
- **App** (`app/web/views.js`, the rotation editor) lists the warnings beside each step.
- **Test** (`tests/test_engine.py`): a 3-step plan where step 2 → 3 neither touches nor has a lane. Expect a warning
  at save time, and expect it still to start with `accept_warnings`.

### F13: the public ranch shows paddocks and a rotation
- **Ranch:**
  - `sim/ranches/demo.toml` `plan = "strip"` → `"static"`, so the simulated owner stops changing fences.
  - On the box: `FORCE_SIM=1 install.sh` (deploy/vps README).
- **Seeding** (`tools/seed_live_demo.py`, new, admin API, idempotent):
  - 4 named paddocks tiled over the demo pasture, plus lanes where needed.
  - A water mark in each paddock. The troughs come from `marks/seed`; add a mark if a paddock has none.
  - A rotation of 2 days each, looping (4 paddocks × 2 days: owner, 2026-12-02).
- **Run it** once after the deploy. It is safe to re-run: it finds paddocks by name.
- **Trap:** the live ranch is view-only to the public. The rotation runs through the engine, so check the
  `VISITOR_FENCED` logic doesn't stop it (that flag is sandbox-only).
- **Check:** `GET /api/state` shows paddocks, a running rotation, and a move within 2 ranch days.

### F15: escape alerts follow the collar's latest state (Codex #60 O1)
- **`server/engine/alerts.py` `on_event`** (around lines 106-133) and **`ingest.py`** (around lines 60-99):
  - An `escape` or `outside_fence` alert opens only if no newer report (by collar time) shows her inside.
  - It closes when a report **newer than the event** shows her inside.
  - Use `report.collar_time`, not arrival order.
- **Test:** Codex's two orderings: an old ESCAPE arriving after a newer inside report, and the reverse.

### F16: an inserted older report doesn't double-count warnings (Codex #60 O2)
- **`server/engine/ingest.py`** (around lines 45-61): when a report lands between two stored ones (by collar time),
  recompute the deltas for it **and** for the next one from the cumulative counters.
- **Test:** counters 0 at T0 and 20 at T0+1200, then 10 at T0+600 arriving late. The total stays 20.

### F17: a paddock's history counts only its own cows (Codex #61 G1)
- **`server/engine/paddocks.py`** (around lines 97-115 and 131-143) attributes by the fence each collar **ran**
  (`report.fence_version` → `fence.paddock_id`), not by position.
- **Test:** Codex's Home/East group case.

### F18: battery life from each collar's own reports (Codex #61 G2)
- **`server/engine/api.py`** fleet health (around lines 1013-1035): the trend uses the collar's own report times. If
  she has been quiet for more than 2 intervals, show `stale_since` and no projection.
- **Test:** Codex's case: 80 % to 60 % in a day, then quiet.

### F19: a failed health read never says "healthy" (Codex #61 G3)
- **`app/web/report.js`** (around lines 11-12, 29 and 53): a failed `fleet/health` read prints "Couldn't check
  collar health (error)". Never an empty list turned into a verdict.
- **Test:** a `tests/web/` unit test with the read rejected.

### W2 done when
Every row above passes its test, and the full suite (or `tools/check.sh`) is green. Then a phone walk at 412 px:
- Off fence: pending, then confirmed.
- A learned card.
- A rotation that warns at save time.
- A Day-N time format.
- The public ranch with paddocks, its rotation running, and a move within 2 ranch days.

After that, one deploy and the manual updated.

### W1 extra: the drill lock shares a key with the config lock
`server/engine/sandbox.py` `DRILL_LOCK = 0x4F52` (added 2026-12-02) is the same advisory-lock key as `fences.set_config`.
It's harmless (they only wait on each other) but wrong. Change it to `0x4F53`, and keep a comment listing the keys in
use: `0x4F51` fences and moves, `0x4F52` config, `0x4F53` drills.

## Testing a guided-move change without waiting hours (2026-12-02)
- Everyday: one seed, a short warm-up: `tools/herd_move_trial.py --modes guide --seeds 3 --grazed 1 --before-days 0.5`.
  A short warm-up changes the cows' learning, so its numbers don't compare with the gate's.
- Final gate only: all seeds and both modes at once, `--jobs 6`.
- Not built: replay from just before a failure. A restored checkpoint reboots the collars, so it may not reproduce it.
- The simulator got ~23 % faster (`sim/opsim/fast.py`), byte-identical output over 40 cows x 12 h.

## W3: move evidence: **done 2026-12-02** (`sim/docs/move-evidence.md`)

## W4: move numbers (one small tool, no product code): **built 2026-12-02**
Results: guided-move.md "Move mode numbers". The F28 R2 test is `firmware/common/tests/test_medium.cpp`.

### F28 R2 first: downlinks go through interference
- **Where:** the simulated medium in `firmware/sim/sim.cpp`. Uplinks are checked for collisions; downlinks are
  delivered without that check (Codex #66 R2 has the lines and a native probe).
- **Change:** run the downlink through the same overlap/collision test as uplinks, including base TX against collar
  TX at the same time.
- **Test:** a firmware-sim test where two collars' windows overlap a base downlink. The collision is counted, and the
  fence still arrives on a retry.
- **Trap:** sandbox runs get slightly lossier. Re-run `tests/test_sandbox_runner.py` and the guided delivery test, and
  expect only timing changes.

### F24c: the move-mode table
1. **`tools/airtime.py`:**
   - A Python mirror of `lora_airtime_ms(pl, sf, bw_hz, cr_denom, preamble)` (`firmware/common/src/proto.cpp`). The
     whole function is 8 lines.
   - **Test:** `tests/test_airtime.py` compares it with the C function over SF7-10 × BW125/250/500 × payloads
     10-64 B. It loads `libopsim` if it exports the function; if not, it checks against the values in
     `firmware/common/tests/test_core.cpp`.
   - Frame sizes come from `opcodec`: STATUS is 46 B, and fence chunks are `4 + kChunkData`.
2. **Workload per move** (`tools/airtime.py --move`):
   - Inputs: collars N ∈ {30, 100, 300}; report interval r ∈ {1, 2, 3, 5, 10} min; move length 12 h; fence steps
     every 2 reports; per-cow recovery fences for k laggers ∈ {0, 3, 10}.
   - Each step is one herd-fence download. Count chunks × collars, because each collar downloads it in its own
     window, plus acks.
   - Output: airtime per hour; the offered-load share of the channel; uplink slots used against `N_SLOTS`.
   - Check the 400 ms FCC dwell per frame.
   - **State the band case:** BW250 is outside the 500 kHz digital-modulation case (PLAN §4b), so give the
     SF9/BW500 numbers beside it.
3. **Battery** (`tools/battery_budget.py`, which has `per_day(p, fix_min, near_h, cues, pulses, report_min)`): a
   move day at each r, with `near_h` ≈ move hours, since the collar runs 1 Hz GPS near a moving line. Report:
   - extra mAh per move;
   - battery days at one move a week and one a day;
   - both with `Parts()` and `--sim` currents, all marked INF until T3/T4.
4. **Measured loss:** `opsim` short runs at `--report-min` 2 and 5 with 100 cows. Report measured delivery and loss,
   not just offered load (`channel_busy_fraction` is offered load).
5. **Output:** one table in `sim/docs/guided-move.md`, "Move mode numbers", and a recommended r with the reason.
   **Done when:** the owner picks r.
- **Trap:** today the engine has **one** ranch-wide config (`fences.set_config`, `config` table) sent to every collar.
  A herd-wide move-mode rate is just a config change. A **per-cow** 1-min rate for a lagging cow needs per-collar
  config, which is new: a W5 item.

## W5: move system v7 in the simulator (design: guided-move.md "Move system v7: the plan")
**Built 2026-12-02** except the lane-following cut and F27. Results and what changed: guided-move.md "v7 built in the
simulator".
Bands M1-M6 come from W3 (`sim/docs/move-evidence.md`). Until then, the gate uses the comparison only (v7 against v6
against open).

### F27 first: weather you can replay
- **`sim/opsim/scenario.py`/`simulation.py` weather:** add an optional `weather_trace` (a CSV or npz with source,
  place, UTC, units and hash) that the world samples by its own clock. The generator stays the default.
- **Scenes** in `sim/weather/`: `hot-clear`, `overcast-3d`, `cold-no-charge`, `wet-windy`, each a few days, plus a
  restart test.
- **Test:** the same trace and seed give the same samples and herd positions after save/restore; pause doesn't
  advance the weather.

### v7 part 1: the push fence (`server/engine/guide.py`)
- **A setting,** `GUIDE_VERSION = 6 | 7`. Default 6 until the gate passes. The trial passes it per run, and a ranch
  setting can switch it later. It is not a new mode (owner).
- **Projection:** `trends()` already gives each cow `(position along the axis, speed along it, vx, vy)` from
  `TREND_REPORTS`. Add:
  - **the behaviour forecast** (owner, 2026-12-02: "run it on what collars report"): the engine runs the cow model
    forward from **observed** positions and history, never from the simulator's truth, so it behaves the same on a
    real ranch.
    - Use `sim/opsim/cattle` as a predictor: seed a small `Herd` with each cow's last fixes, the land and the water,
      and step it for one report interval with several random seeds. Each cow's spread of end positions is her
      forecast.
    - Keep it cheap: only the cows near the line, a few seeds, and the result cached per report.
    - Trap: the engine then imports the sim's cattle package. Keep that import inside `guide.py`'s v7 path, so the
      engine still runs without the sim's data files.
  - **her history:** her share of past steps where she lagged (meta `guide_history`).
- **Step rule** (replaces "behind the rearmost cow's worst case"): choose the line `L` where the **projected** share
  of cows ahead of `L` when the fence lands is at least `STEP_SHARE` (start 0.9). Cows behind it are expected to hear
  it, and are counted.
  - **Hold** if that number is over `PRESS_MAX_PER_STEP` (start 2), or if warnings or pulses hit v6's existing
    `WARN_HOLD_PER_COW` / `PULSE_HOLD`.
  - **Give up** stays at v6's `PULSE_GIVE_UP` or any escape past the old paddock's edge.
- **Never** cut so a cow ends up outside **both** the new line and the old paddock: she must stay inside her own
  fence (part 3). `_contains()` stays as the encoded-polygon guard.
- **Lane-following cut:** `_cut(plan, line_m)` cuts straight across the axis today. For an L-shaped lane, cut along
  the lane's centreline. Measure `line_m` as distance along the path, not along the axis (shapely
  `LineString.project` / `interpolate`).
- **Old water:** today the line won't pass water only in the old ground until 9 in 10 are across. v7 relaxes this
  for the herd when its median "minutes since last near a trough" (from positions) is under `DRANK_RECENT_MIN` (start
  90).
- **Test** (`tests/test_guide_geometry.py` style, no DB):
  - a synthetic herd walking forward: the line advances every 2 reports;
  - a herd standing still: the line advances until ≤ 2 cows are pressed, then holds;
  - an L-lane: the cut follows the lane;
  - recent drinking passes old water, while thirsty cows hold.

### v7 part 2: move-mode reporting
- **Herd-wide:** at move start, `moves.start` saves the current config, then calls `fences.set_config` with
  `report_min = r` (W4's pick). `_end()` restores the saved config.
- **Per-cow (new):** `collar_config` (collar_id → config version), like `collar_fence`. `desired_downlinks` sends a
  collar its own config when it has one, using the same `DG_CONFIG` group, so the firmware needs nothing new.
- **Safety:**
  - In the engine now: restore on cancel, close or give-up.
  - On the collar later (W6): a deadline, so a dead server can't leave collars at 1-min reports.
- **Test:** `tests/test_engine.py`:
  - a config with `report_min = r` goes out at start and is restored at the end and on cancel;
  - a per-collar config goes to that collar only.

### v7 part 3: recovery (a), a lagging cow's own closing fence
- **Trigger:** at a step, any cow projected to be left behind the new line gets an **own fence = the old paddock
  minus nothing**, via `fences.assign(conn, version, [cid])`. It is contained inside the old paddock edge. She also
  gets a per-cow 1-min config.
- **Each report:** close her own fence toward the herd's line with the same projection (hers alone). When she's
  inside the herd's current fence, drop her own (`collar_fence` row removed), so she rejoins the herd fence.
- **Escape:** a cow past the old paddock's edge is a real ESCAPE. Today's alert stays; no recovery cueing.
- **(b), a guiding algorithm on its own,** is **not** built: it waits for the owner (#97).
- **Test:**
  - one cow held still in the old paddock while the herd moves: she gets an own fence, it closes, and she rejoins;
  - no cow is ever outside all her fences.

### The gate (fixed before running)
- **Command:**
  ```
  tools/herd_move_trial.py --modes open guide --guide-version 6 7 --grazed 1 --seeds 1 2 3 --weather <scene>
  ```
  Add `--guide-version` and `--weather` to the trial. Run hot-clear and overcast-3d. Record the code commit and the
  trace hash in the results.
- **Measures:**
  - time to 9 in 10 across;
  - cows needing recovery, and recovery time;
  - warnings and pulses per cow;
  - no cow outside all her fences for more than `OUT_MAX_MIN` (start 10);
  - battery used per move, and airtime offered.
- **Ship rule:** v7 finishes sooner than v6 on every seed, with pulses per cow ≤ the open move's and no cow out past
  `OUT_MAX_MIN`. With W3's bands, also inside M1-M3.
- **Then:** a map video (the scratchpad `guided.py` pattern, at 240x) for the owner, who decides. Until then v7 stays
  behind the setting.
