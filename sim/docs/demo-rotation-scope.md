# Step 7: the demo ranch walks its own herd (scope, 2026-11-30)

[old PLAN](../../docs/history/plan-to-2026-12-01.md) §7 step 7, herd-move H4. Written by Claude after the [sim audit](../../docs/history/audits/sim-and-moves-audit-2026-11-30.md)
found that step 7 as first written could not work. Everything here is PROPOSED (Claude) unless marked otherwise.

## 1. Why the first version couldn't work
The demo's simulated owner strip-grazes: the west edge stays put and the front moves 40 m east each day, so **each new
paddock contains the old one**. Done as a Move herd, every cow is "across" before the fence even opens. The move
finishes within one report and visitors see nothing walk (audit S3). And at the end of the field it jumped back to
200 m, a fence pulled onto most of the herd (stopped 2026-11-30: it now holds the whole field).

## 2. Can it work now?
**Yes, now that saved paddocks exist (#90, built 2026-11-30).** The demo needs paddocks that are *beside* each other,
not nested, and an owner that asks for a move to the next one. The engine, the app and the move rules need nothing
new. The work is in the simulator's fake owner, the demo ranch file and one trial.

## 3. What a visitor would see
Three paddocks side by side across the 600 × 400 m field, each with a trough:

```
  x = 5          200          400          595 m
  ┌────────────┬────────────┬────────────┐
  │   West     │   Middle   │   East     │   each about 19 acres
  │   ● trough │   ● trough │   ● trough │
  └────────────┴────────────┴────────────┘
```
- The herd grazes one paddock for **3 days** (the strip moved daily; a few days per paddock is closer to real
  rotational grazing and gives the grass behind time to regrow).
- Then the owner asks for **Move herd to the next paddock**, at 7 am ranch time (cows lie at night). The fence opens
  over both. The app shows "Moving to Middle: 12 of 30 across", purple rings round the cows that have arrived, and
  the fence closing behind each one. Replay shows it afterwards.
- West → Middle → East → West, and round again.

Adjacent paddocks need no lane. A later version could put a gap between two paddocks and draw a lane, once the lane
trial (§6) has passed.

## 4. Build
| # | Work | Where | Size |
|---|---|---|---|
| 7a | A `rotate` fence plan: a list of paddocks (local rectangles, each named), days per paddock, the hour to move. It asks for a move through a new `request_move(paddock)` beside `submit`; it never sends a plain fence once the first paddock is set | `sim/opsim/scenario.py` | S |
| 7b | `BridgeBackend`: at start, make sure the paddocks exist (`GET`/`POST /api/paddocks`, by name, so a restart doesn't add them twice); `request_move` posts `/api/move` with the paddock's id. On 409 (a move or scheduled fence already running) wait and retry later, unlike fences, which drop it. Save the plan's state (fixed 2026-11-30 for every plan) | `sim/opsim/bridge.py` | S-M |
| 7c | `SimBackend` (no engine): keep sending plain fences, as now. The local-only sim has no Move herd | `sim/opsim/backend.py` | S |
| 7d | Sandbox: `RanchCommands` doesn't know the move or paddock paths and raises on them. Teach it `/api/paddocks` and `/api/move` (through `paddocks.add` and `moves.start`), and stop once the visitor fences (as now) | `server/engine/sandbox_runner.py` | S |
| 7e | Troughs: the engine marks the sim's troughs **once per ranch** (`marks.seed`), so the live ranch would never get the two new ones. Change the seed to add missing troughs by place, not once | `server/engine/marks.py` | S |
| 7f | `demo.toml`: `plan = "rotate"`, the three paddocks, `more_water`. `plan = "strip"` stays for other presets and soaks | `sim/ranches/demo.toml` | S |
| 7g | Taking over on the live ranch: its fence is the 280 m strip, not a saved paddock. The first rotation move goes to Middle, which overlaps the strip, and the opened fence joins them; no special case. Check it in the rehearsal | rehearsal script | S |

## 5. Checks before it goes live
1. **A trial with the demo herd and layout:** `tools/herd_move_trial.py` gains `--layout demo3` and `--cattle
   "dry=12,pairs=10,yearlings=8"`; 4 seeds, 3 days per paddock, a full cycle (9 days). It passes if every move
   finishes, no safety violations, nobody is loose from a close, and the 24 h alert fires in at most 1 move in 4.
   **The trials so far used dry cows only** (audit §3). Calves follow their mothers in the sim; check none is left
   behind in the old paddock.
2. Phone check of the live view during a move (a view-only visitor).
3. Rehearse upgrade and rollback from the live release, as for every step.

## 6. Not in this step
- **Lanes** in the demo: run a lane trial first (`--layout lane`, two paddocks 60 m apart, a 40 m lane). Nothing
  has ever tried one with cows.
- A chained schedule a rancher sets in the app (#75 "chains of moves later").
- Moving the demo toward the Texas panhandle (#16, A13).

## 7. Risks
| Risk | What it would look like | Handling |
|---|---|---|
| The herd takes a day to cross (as in the ungrazed trials) | "Move waiting" alert on the public demo | 3 days per paddock grazes the old one down first, which made moves take 1-12 h in the trials. If it still happens, start the next move earlier in the day, or let the alert stand: it is what a rancher would be told |
| A move hangs on a silent collar | Move never finishes; the owner can't start the next | The alert now names her (audit M2). The fake owner closes by hand after 48 h, as a rancher would |
| A deploy restarts the sim mid-move | The move carries on: it lives in the engine | Nothing to do; the plan's next move is saved with its state |
| Visitors find it boring for 3 days at a time | Nothing happens between moves | Replay; or 2 days per paddock. Owner's call |

## 8. Done when
A week on the live ranch, checked with `tools/vps-pull.sh`: at least two moves finished, no safety violations,
nobody loose from a close, and any 24 h alert explained ([old PLAN](../../docs/history/plan-to-2026-12-01.md) §7).

## 9. Owner's choices (defaults until said otherwise)
| Choice | Default |
|---|---|
| Paddocks on the demo | three side by side, each with water |
| Days per paddock | 3 |
| Move time | 7 am ranch time |
| A lane on the demo | not until the lane trial passes |
