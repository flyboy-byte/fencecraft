# Gemini: OW-20 attack on shared water-lane and guide-again rules, 2026-12-22

**Verdict:** Five concrete bugs/risks reproduce cleanly with 12 cows across two shared-water layouts: `quiet_again()` ignores doubled cooldowns for escapes and lets chronically pulsed herds retry, `_guide_again()` can orient the closing axis **backward** (permanently stalling behind a laggard) and leaves stale `move_waiting` alerts open while suppressing `late`/`silent` alerts, and cows on a shared lane get zero closing margin before the final fence lands.

**Commit:** `b9e7b66` · **Reviewer:** Gemini · **Job:** OW-20 (`docs/outside-work.md:37`) · **Time spent:** ~15 min

## Coverage
| Area | Covered? | How (ran / read / skimmed) |
|---|---|---|
| `server/engine/guide.py` (`setup`, `step`, `quiet_again`, `_contains`) | yes | read + ran adversarial Python harness (12 cows, 2 shared-water layouts) |
| `server/engine/moves.py` (`_guide`, `_guide_again`, `advance`) | yes | read + ran mocked `_guide_again()` check |
| `tests/test_guide_geometry.py` | yes | ran `.venv/bin/pytest -q tests/test_guide_geometry.py` (14 passed) |
| `tools/planner_move_trial.py --loop` (full PostGIS + `libopsim` sim) | no | `DOCKER=no` and no `OP_TEST_DB` in sandbox |

## Findings (most severe first)

### F1. `_guide_again()` + `guide.setup()` can aim the guide axis backward and stall permanently on a split shared-lane paddock
- **Severity:** BUG
- **Evidence:** RAN + READ
- **Where:** `server/engine/guide.py:192-221`, `server/engine/moves.py:527-531`
- **What's wrong:** When a horizontal shared water lane splits `fresh = dest.difference(current)` into two polygons (north + south blocks), `fresh.centroid` falls inside the shared lane (`fresh.covers(fresh.centroid)` is `False`), so `setup()` picks `fresh.representative_point()` — arbitrarily landing in the south half. If `_guide_again()` runs while most of the herd (11 of 12) is already in the north part of `dest` and 1 laggard remains in `old` at `(100, 300)`, the herd centroid is north of the goal, so `u0` points **southwest (`[-0.341, -0.94]`)**, yielding `start_m == dest_m == -444.2` (**0 m span**). Every subsequent `step()` hits `target >= dest_m - 1`, fails `_contains(destination)`, and waits forever.
- **How to see it:** With 400×400 m `opened`, two 200×400 m paddocks sharing a 40 m horizontal lane (`y=180..220`), 11 cows at `x=320..365, y=100..220`, and cow 12 at `(100, 300)`:
  - `way: [[124.2, 156.7], [100.0, 90.0]] start_m: -444.2 dest_m: -444.2 cow12_along: -316.1 u0: [-0.341, -0.94]`
  - `step()` returned `back_m=None reason=Waiting for every cow to be safely inside the new paddock before the final fence.`
- **Smallest fix (proposal):** For `setup()` (and especially `_guide_again()`), when `fresh` is a `MultiPolygon` or when `old` is provided, derive the axis from `old.centroid → fresh.centroid` (not `herd.centroid → representative_point()`), and fall back to ordinary `open` mode if `dest_m - start_m < MIN_STEP_M`.
- **Assumptions:** Synthetic 12-cow herd split after a give-up; `representative_point()` chose the south half.

### F2. `quiet_again()` checks escapes only over `RETRY_S` (2 h), ignoring doubled cooldowns (`wait` = 4–24 h)
- **Severity:** BUG
- **Evidence:** RAN + READ
- **Where:** `server/engine/guide.py:462-478` (contradicts docstring `guide.py:30-32`)
- **What's wrong:** `wait` doubles per give-up (`2 h, 4 h, 8 h, 16 h, 24 h`), but the SQL query filters escapes with `when(now - RETRY_S)` instead of `when(now - wait)`. An escape 3 hours ago during a 4-hour (or 24-hour) cooldown passes as "quiet". There is also no maximum retry cap: a herd can be re-pressed every 24 h indefinitely with `guide_since = now` wiping prior escape history (`moves.py:530`).
- **How to see it:** Mocked `quiet_again()` with `give_ups=2` (`wait=4 h`), `gave_up_at=now-4h`, and 1 `ESCAPE` at `now-3h`:
  - `[A1] quiet_again with give_ups=2 (wait=4h) and ESCAPE 3h ago -> True`
- **Smallest fix (proposal):** Pass `when(now - wait)` for the `ESCAPE` filter in `quiet_again()`. Consider a retry cap (e.g., stop auto-retrying after 3 give-ups and leave the rancher to restart manually).
- **Assumptions:** None.

### F3. `_guide_again()` leaves `guide_alert=True` open and suppresses `late` / `silent` alerts
- **Severity:** BUG
- **Evidence:** RAN + READ
- **Where:** `server/engine/moves.py:517-532`, `server/engine/moves.py:645-646`
- **What's wrong:** Giving up sets `plan["guide_alert"] = True` and raises `"Guiding stopped (...)"` (`moves.py:493-494`). When `_guide_again()` resumes guiding, it never calls `alerts.clear(conn, "move_waiting")` or pops `guide_alert`. The stale "stopped" alert stays on the rancher's phone until a step actually shrinks the fence (`moves.py:512`), and `moves.py:645` suppresses all `late` and `silent` collar alerts meanwhile.
- **How to see it:** Mocked `moves._guide_again()` with `guide_alert=True`:
  - `[A7] _guide_again() restarted=True, mode=guide, guide_alert=True, alerts_cleared=[]`
- **Smallest fix (proposal):** In `_guide_again()`, call `plan.pop("guide_alert", None)` and `alerts.clear(conn, "move_waiting")` when restarting.
- **Assumptions:** None.

### F4. Shared-lane cows excluded from `rear` get zero `BACK_MARGIN_M` / zone buffer before the final fence lands
- **Severity:** RISK
- **Evidence:** RAN + READ
- **Where:** `server/engine/guide.py:421-436`, `server/engine/guide.py:271-285`
- **What's wrong:** When `plan["shared"]` is `True`, any cow inside `destination` (including the shared water lane) is excluded from `rear`, so `target` jumps straight to `plan["dest_m"]`. `_contains(plan["destination"], ..., previous=plan["opened_rings"])` then runs with default `margin=0`. A cow sitting 2 m from removed old ground (stationary at her last fix, or just turning back after her fix) immediately triggers `{"final": True}` with zero `BACK_MARGIN_M` (15 m) or warning-zone protection against stepping back across the disappearing edge before the fence reaches her collar.
- **How to see it:** Tested with 12 cows on both the horizontal shared water lane (cow 12 at `(150, 182)`, 2 m from `y=180` cut line, and at `(5, 200)` far edge) and an L-shaped shared trough corridor (`y=0..40`, cow 12 at `(100, 20)`):
  - `[A3] shared-lane cow at x=5 m ... -> step()={'final': True}`
  - `[A4] shared-lane cow 2 m from removed old ground ... -> step()={'final': True}`
  - `[A5] L-shaped shared-trough cow at (100,20) inside corridor ... -> shared=True step()={'final': True}`
- **Smallest fix (proposal):** Even on shared layouts, pass a minimum clearance margin (or require cows on the shared part to be inside `destination.buffer(-zone)` or have two consecutive fixes inside) before allowing `{"final": True}`, and evaluate whether `planner_move_trial.py --loop` produces escapes at the lane mouth.
- **Assumptions:** No multi-fix trend recorded yet (stationary or newly turned cow).

### F5. `quiet_again()` accepts chronically pulsed herds and never verifies collars run the re-opened fence
- **Severity:** RISK
- **Evidence:** RAN + READ
- **Where:** `server/engine/guide.py:465-478`, `server/engine/moves.py:523-524`
- **What's wrong:**
  1. Checking `pulses <= PULSE_HOLD` only over the last `interval` (10 min) lets a herd taking **3 pulses every single report** (35–36 pulses in 2 h) qualify as "settled".
  2. `moves._guide_again()` selects only `id, lat, lon, last_fix` — it never checks `fence_running == plan["open"]`, so a collar that missed the re-opened fence download after give-up could still be running a shrunk step fence when guiding restarts.
- **How to see it:** Mocked `quiet_again()` with 35 pulses spread over 2 h (2 in the last 10 min):
  - `[A2] quiet_again with 35 pulses in 2h (2 in last 10m) -> True`
- **Smallest fix (proposal):** Add a cooldown-window pulse rate check (e.g., per cow-hour) or require zero pulses in the last 2–3 reports, and require `HERD_CONFIRM` (or all collars) running `plan["open"]` before restarting.
- **Assumptions:** 10-minute report interval (`interval = 600`).

### Also noted (not reproduced)
- **`moves.py:527` (`READ`):** `_guide_again()` looks up `old` by `plan["previous"]` without checking whether that fence version was reused or deleted; if `None`, it silently drops `shared=True`.
- **Attacks that didn't trigger (`READ`):** When all 12 cows started inside `old` (normal forward move, `from_old`), `setup()` produced a non-zero span (`-301.2` to `-108.7`) and a valid closing step (`back_m = -207.8`), though tilted diagonally because of `representative_point()`.

## Triage (filled in by the owner or his agent)
| Finding | Status | Where it went / why |
|---|---|---|
| F1 | done 2026-12-23 | the way starts at the cows still to go. Its end is the middle of the new ground, even on the lane: herds aimed at a point in one half stalled on the second move |
| F2 | done 2026-12-23 | an escape counts for the whole wait. No cap on retries: the wait grows to 24 h and an alert is raised, while a cap would leave the herd stuck again |
| F3 | done 2026-12-23 | the alert clears and late or silent cows show again |
| F4 | done 2026-12-23 | 2 m of room kept on shared ground, for up to 20 min. 5 m kept herds from finishing |
| F5 | done 2026-12-23 | three reports of pulses, and two thirds of the collars on the opened fence |
