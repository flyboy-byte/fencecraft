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

## W1: today's gaps and honest checks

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

## W2: trust and demo (one batch)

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
