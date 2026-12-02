# Audit: the simulator, Move herd, and the rest of 2026-11-30's work

Claude (Opus 5.5), 2026-11-30, at the owner's request ("audit the sim, and everything built today … especially the sim
and moving cows"). Nothing was changed while auditing: no code, no deploy, no push. Tests run on the audited code
(`b0e54e2`): firmware 40 of 40; `test_herd_move.py`, `test_herd_move_sim.py`, `test_collar_fences.py` 28 passed. The
findings below are things those tests don't cover.

**How each finding was checked** is in its last column: *read* (the code, line given), *live* (the server's database
or sim files, read-only), *ran* (a test or command). *Inferred* means reasoned from the code, not seen happen.

## What became of it (same day)
The owner: "Fix all that". Fixed in code 2026-11-30 with tests: S1 (`tests/test_fake_owner.py`), S2 (and the demo's
random edits off, #94), S3's shrink (the strip holds at the end of the field; step 7 itself rescoped in
[demo-rotation-scope](../../../sim/docs/demo-rotation-scope.md)), S4, M1-M5 (`tests/test_herd_move.py`, #95), and both UI bugs
in §4. The trial gaps (§3) are in [sim/docs/gap.md](../../../sim/docs/gap.md) T4. Deployment is recorded in PLAN §3.

## In short
- **One bug will show on the public demo tomorrow.** The simulated owner forgets where its fence is whenever the sim
  restarts, so its next daily move pulls the fence **back** 40 m instead of forward (S1).
- The simulated owner's random fence edits happen **60 times less often** than set, so the long sim runs exercised
  them far less than their reports suggest (S2).
- **Step 7 as written would show nothing**: the demo's next paddock always contains the current one, so a move would
  finish within one report. It needs a new paddock layout first (S3).
- Move herd: besides the two known problems, **a move can wait forever with no alert** (M2), and the 4-minute miss
  in the trials comes from how closing works, so it will recur (M3).
- **The move trials never tried a lane, cows with calves, a paddock without water or a night start** (§3). The
  timing numbers rest on a cow model never fitted to moves.

## 1. The simulator

| # | Finding | Effect | Fix idea | Checked |
|---|---|---|---|---|
| **S1** | The fake owner's fence is not saved. On every restart (`--resume`) it starts again from `front = 200 m` and the next move is put a day after the restart. The live fence is at 280 m (fence v4, 2026-11-30 02:08 UTC). The next move, due about **2026-12-01 20:34 UTC (1:34 pm MST)**, a day after the last restart, will send a fence to 240 m: a 40 m pull-back. | Any cow east of 240 m is left outside her fence (no cue until she walks back in) and shows red on the public demo. At writing the cows were at 41-107 m, by the trough, so maybe none will be. It also happened after earlier restarts: the live fences went 29 → 19 → 23 → 26 acres. **Every deploy that restarts the sim repeats it.** | On resume, take `front` (and any keep-out) from the fence the engine has, or save the owner's state with the herd's. | read `run.py:213-217`, `scenario.py` `FakeOwner`; live `live.json` (fence ring x 5-280), `fence` table |
| **S2** | `FakeOwner.tick` runs once every 60 simulated seconds (`run.py:281`), but its edit chance is worked out per second (`edit_rate = edits_per_week / (7 × 86400)`). | "3 edits a week" is really one every ~20 weeks. The live ranch made 0 edits in 3 days. The sim soaks and safety runs since 2026-11-26 barely saw keep-outs, shrinks or a fence moved onto cows, though those were meant to be tested. Their "0 violations" is still true but covers less. | Multiply by the 60 s (or pass the elapsed time). Then **turn edits off on the demo** (`edits_per_week = 0` in `demo.toml`): one of the edits deliberately leaves 10 % of the herd outside, which looks like a failure to a visitor. Keep edits on in soak runs. Owner's call. | read `scenario.py:191`, `run.py:281`; live `fence` table (4 fences, all daily moves) |
| **S3** | The demo's strip plan keeps the west edge where it is and moves the front east, so each new paddock contains the old one. | Done as a Move herd (step 7), every cow is "across" at once; it closes and finishes within one report interval. Visitors would see nothing walk. At the end of the strip it jumps back to 200 m, which is a shrink onto most of the herd. | Before step 7, give the demo ranch 2-3 paddocks joined by a lane (or a moving back fence), each with water in reach; the demo has one trough, at 40 m. | read `scenario.py` `FakeOwner.rings`, `tick` *(inferred effect)* |
| **S4** | Sandbox presets use the same strip owner (the default plan), every 2 ranch days. Its "Simulated rotation" is held back only **while** a visitor's move runs. | Right after a visitor's move finishes, the next rotation can replace their new paddock and leave the herd outside it. It is mostly hidden because a sleeping sandbox restarts the owner's timer (S1). | Stop the rotation in a sandbox once the visitor sends a fence of their own, or ask the owner. | read `sandbox_runner.py:69-90`, `run.py:60` |

### The cow model, as it bears on moves
How a simulated cow finds a new paddock: she looks for better grass 6-90 m around her, keeps with the herd, drifts
toward water when thirsty, and **avoids places where she was warned** (each spot 20 m across, fading by half in
2 days, `params.py:75-77`). She knows nothing of gates, lanes or a fence opening, and nobody drives her.

So after the fence opens, the old line itself holds her back for days, unless the grass across is clearly better.
That explains the trials: with the old paddock grazed down most herds crossed within an hour or two, and with it not
grazed they took about a day. Cattle used to rotational moves often walk to fresh feed quickly (*inferred*, general
grazing practice, nothing measured here). The 24 h alert default and every timing in
[herd-move-scope](../../../app/docs/herd-move-scope.md) §5-5a rest on this unfitted part of the model.

Water: a cow heads for the nearest trough on the ground, whichever fence she is under. A cow closed into a paddock
without water keeps walking to the old trough and is warned. That is realistic, and it is why the trials put a trough
in each paddock.

## 2. Move herd (engine)

| # | Finding | Effect | Fix idea | Checked |
|---|---|---|---|---|
| M1 | Known: closing can start within the first report after the switch, going by the half of the herd heard since. | Starts earlier than "9 in 10 of the herd" says; nobody is closed out. | Wait one report interval after the switch, or count cows not yet heard as still to go. | PLAN §6b |
| **M2** | Once a cow is given the new fence ("closed"), the move finishes only when her collar **runs** it. If her collar goes silent first (dead battery, out of radio reach, lost collar), the move waits forever. The 24 h alert lists only cows not yet across, so it names nobody, and if everyone else is done it never fires. | The move hangs with no alert. A new move is refused (409) until someone cancels or closes by hand. Step 7's automatic owner would stall the same way. | Count "given the new fence, not running it after a few report intervals" as late, and name those in the alert. | read `moves.py:304, 308-313` *(inferred)* |
| **M3** | The 4-minute miss (one close in 240) will recur. The engine decides "across" from the last report, up to 10 min old, and the fence reaches the collar at the **next** report. A grazing cow 5 m inside the edge can wander back out in between. | A cow can be loose for minutes without cues. In the trials it happened once in 8 moves. | Cheap: require two reports in a row inside the core, or widen the 5 m margin (`ACROSS_PAD_M`) to 15-20 m. Firmware option (bigger): a per-collar fence that switches on only once she is inside it. | read `moves.py:26-27, 170, 301-303`; trial §5a |
| M4 | The 24 h alert's text is set once (a second raise is ignored), so it keeps naming the cows late at hour 24 even after they arrive. | A slightly wrong message. | Update the message on each raise. | read `alerts.py:30-35` |
| M5 | Known: the app's "N fenced in the new paddock" counts cows **given** the fence, not running it. | | | PLAN §6b |

These hold up when read: the opened fence is always a superset of both paddocks, and Cancel sends a new version, so a
stored fence can't come back. Only cows across are ever closed. A different fence ends a move. Moves and fence edits
share one lock.

## 3. What the trials did not try
The 8 engine trials and the 28 first-design runs all used **two touching 7.8 ha paddocks, 30 dry cows, a trough in
each, a 7 am start** (`tools/herd_move_trial.py`). Never tried:

| Not tried | Why it matters |
|---|---|
| **A lane** (paddocks apart) | It's the usual case on a real place. A lane must be 2 × zone + 5 m wide (35 m with the demo's 15 m zone) and is mostly warning zone. Lanes were drawn only in the phone test, on a ranch with no cows. |
| **Cows with calves, yearlings** | A third of the demo herd is pairs with uncollared calves. Whether a calf comes along when her mother is closed in was never looked at. |
| No water in the new paddock, or water far off | The app warns about it, but no trial ran it. |
| A night start, a radio outage during a move, two moves in a row, keep-outs, more than 30 cows | Each changes M1-M3. |
| Seeds | 4 per setting. |

**For step 7 and any timing claim: run a trial with a lane and the demo herd (pairs, yearlings) first.**

## 4. The rest of the day's work (lighter pass)
- **Live ranch (read-only, 2026-11-30):** no alert has ever been raised; 91 pulses and 0 escapes in 3 days; collars
  booted 570 times in all (19 per collar). Each sim restart reboots every collar, and 2026-11-30 alone had 7. The fix
  deployed that day, after which deploys leave the sim running, should cut this.
- **Visitor addresses:** older than 30 days are deleted (oldest kept: 2026-11-28). The per-address sandbox count
  (`sandbox_creation`) is cleared only when someone makes a sandbox on a later day, so a day's addresses can sit
  there longer than a day. Small.
- **Research collection** is off on the live server (neither switch is set).
- **UI bugs found earlier today:** a collar's "today" counts reset at midnight UTC (5 pm in New Mexico), so the herd
  list says 0 warnings where the cow's panel shows 16 in 24 h. Replay opens showing only cows that have reported
  inside the stretch (1 of 30 at the start).
- **Not audited:** the sandbox worker and its limits (`sandbox_runner.py`, `sandbox.py`), research export, marks, and
  the app's JavaScript in depth. Codex's audit (PR #45) covered parts of the sandbox.

## 5. Suggested order (PROPOSED, Claude)
1. **S1** before the next deploy that restarts the sim, since each restart repeats it. Deploying the fix also
   restarts the sim, so it needs the owner's go like any deploy.
2. Engine batch: **M1, M2, M3**, then a trial.
3. **S2**, with random edits off on the demo (owner's call).
4. **Step 7 redesigned (S3):** 2-3 paddocks and a lane, water in each, run through a trial with the demo herd (§3)
   before it goes live.
