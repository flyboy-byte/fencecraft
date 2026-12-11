# Guided moves: closing the fence in behind the herd (#100, 2026-12-01)

Owner asked for "area shrinking to guide cows". Built as a Move herd mode (`server/engine/guide.py`, wired in
`moves.py`): the opened fence (old paddock + lane + new paddock) is sent as usual, then its back edge closes in
toward the new paddock in steps until only the new paddock is left. Cows choose their own way (#97): only the enclosure
changes. Rules as built (v6, PROPOSED, Claude; the v4 rules are history below): the back stays behind each cow's
*predicted* worst case when the fence lands (her trend, plus 0.1 m/s for every second her fix is old) with the warning
zone + 15 m; it waits only for a cow unheard 3 reports; it holds while warnings run over 0.5 a cow a report; at most one
step per two reports; a step must gain 10 m; ~~it never
passes water that is only in the old ground until the move's share of the herd (9 in 10) is across~~ (no water hold
since 2026-12-09, owner leaning: it needed a head count and stranded a sandbox move for days); >3 pulses in a
report holds; >8 pulses in a report or any escape gives up (the opened fence goes back, the move finishes as an
ordinary one, an alert says so). Escapes and pulses count only the move's own cows; the stall and give-up alerts
stay open until the next step or the move ends (audit 2026-12-02).

## Geometry and delivery guards (2026-12-01, Codex)
The [engine audit](../../docs/history/audits/codex-engine-moves-2026-12-01.md) reproduced two cases that the rectangular trials
missed. The implementation now holds a step if cutting would disconnect the enclosure; it never discards the smaller
piece. After cutting and simplifying, it checks the collar's encoded, decimetre polygon against each last fix and
predicted delivery-time path toward ground removed by the move, including extra room for late fixes. A final fence
requires everyone inside the actual destination and protects their predicted path against newly removed ground.
The original trend calculation still reserves the zone plus 15 m along the moving line; polygon validation does not
apply that clearance a second time in a different direction. Unchanged outer edges remain the existing collar's
responsibility; predicting a cow beyond one must not stall a step elsewhere. Being past a plane alone is insufficient. These guards use observations/predictions, not perfect knowledge of unobserved movement.

Sending that final fence enters **closing**. The move remains running until every participating collar reports the
new fence; it no longer says "finished" while a collar is still waiting. No movement target is sent to cows.
Regression checks: `tests/test_guide_geometry.py`; delivery flow: `tests/test_engine.py`'s guided-move test.

Attempt log (same three seeds, 30 cows, grass multiplier 1, two days before and two days after; no thresholds retuned):
- First repair applied the margin/prediction guard to every boundary, including unchanged ones: pulses 32/24/37,
  moves completed, but seed 3 had one cow in OUTSIDE_ON_ACTIVATION for 2.2 minutes at hour 24.23 (after final delivery).
  **Gate failed; not deployed.** It also held final closure until 14.17 h in seed 3 versus v6's 6 h. Results kept in
  `runs/engine-continuity-2026-12-01/guided-initial.json`.
- Refined repair protects current polygon membership exactly, and prediction/margins against ground actually being
  removed. A dedicated test covers an unchanged edge versus a moving one. Re-encoding slivers below 0.2 m are ignored
  only in the prediction mask, never in current membership. Pulses 34/32/30; seed 2 briefly outside at hour 22.24
  (3.9 minutes, after final delivery). **Gate failed; not deployed.** Results: `guided-scoped.json` in the same run folder.
- Third repair (pre-run rationale, 2026-12-01): final closure had duplicated the original trend's zone + 15 m
  clearance with a second polygon-buffer margin measured in a different direction. Keep the original clearance;
  use polygon checks to prevent actual/predicted exclusion rather than impose another margin. All four geometry
  regressions and the same original containment/pulse gate still apply; no model/cue parameters or bands changed.
  **Gate passed:** no loose cows, no escapes, no invariant violations on all three seeds. Pulses **34/31/30**
  (v4 ceiling 39/40/52); warnings 727/538/706. Final fences sent at 13.0/13.17/6.0 h; all collars confirmed at
  **13.33/13.67/6.33 h**. Results: `guided-final.json` in the same run folder. Synthetic cows, same limited
  scenario as the original gate; this does not establish real-cattle performance.


**Gate changed 2026-12-02 (owner):** the walls (C2) and learning (C3) fixes changed the cows, so v4's pulse counts no
longer apply. New gate: v6 and an open move on the same cows and seeds; ship if no cow is loose and v6 pulses ≤ the
open move's.

**Run 2026-12-02 (F1): not passed** (`--modes guide open --grazed 1 --seeds 1 2 3`, `runs/f1-2026-12-02/`, with the
downlink interference of F28 R2 in). Pulses and warnings are over the 2 days from the move being asked.

| Seed | v6 done | v6 pulses | v6 loose | Open done | Open pulses | Open loose |
|---|---|---|---|---|---|---|
| 1 | 23.7 h | 34 | 0 (1 escape) | 19.0 h | 46 | 1 (2 min; 1 escape) |
| 2 | 7.0 h | 27 | 0 | 6.5 h | 30 | 0 |
| 3 | 24.2 h | 33 | **1 (4 min)** | 20.3 h | 25 | 1 (2 min) |

v6 passes seeds 1 and 2 and fails seed 3 on both counts (a cow outside at a switch 11 h after the move finished;
33 pulses against 25). It is slower than the open move on all three. Three seeds of a cow model not fitted to moves.

**Why seed 3's cow was loose** (replay with more detail, `runs/f1-seed3-why/`): not the move itself. 11 h after the
move finished, cow 22's collar was in SAFE (no cues; the replay doesn't record why), she was 7 m past the **far** side
of the new paddock (collar margin -8.6 m), and was flagged "outside" when the collar came back. So the gate's counts
over 2 days mix the move with ordinary time on the new fence. PROPOSED (Claude), not applied: judge loose cows and
pulses from the move being asked until it is complete, and report the rest beside it. The gate stands as written until
the owner changes it.

## Trials (`tools/herd_move_trial.py --modes open guide`, 30 simulated cows, two 7.8 ha paddocks, a trough in each, move asked at 7 am)
| Version | Seeds | Result |
|---|---|---|
| v1: 5 m behind the last cow; back recorded before the fence was sent | 1-3 | never stepped: a corner bug made the first step fail and the bookkeeping then blocked every later one ("1 steps") |
| v2: bugs fixed, 5 m margin | 2 | 7 steps, 6.5 h; **2 cows outside a new fence, 1 escape, 11 pulses in one report**: fixes are up to a report old and the fence lands a report later |
| v3: zone + 15 m margin, latest-report fixes | 1-3 | seeds 2-3 good (22 and 10 pulses); **seed 1: back closed past the old trough on a hot afternoon, several escapes, 482 pulses** |
| v4 (replaced by v6): + old-water rule + give-up valve; *these numbers don't reproduce, see v6 below* | 1-3 | done 12.3 / 10.5 / 6.2 h; pulses 12 / 17 / 3; warnings 241 / 490 / 133; no cow loose, no escape |
| Open move, same window (1 day) | 1-3 | done 12.0 / 7.2 / 6.2 h; pulses 18 / 19 / 9; warnings 265 / 378 / 190; no cow loose, no escape |

Reading: with the safeguards, guiding is as safe as opening the way in these runs, with somewhat fewer pulses, and no
faster (one seed slower). Its real use is that cows can't drift back once the back has passed them. Three seeds of a
cow model never fitted to moves: a direction, not a claim about real cattle. Results: `runs/herd-move-guide*/`,
`runs/herd-move-open1/`.

## v5 tried and not shipped (2026-12-01, commit `f0c7fbd`, never deployed, reverted in `bbaa824`)
A real sandbox run (240x) stalled after step 1 on "Waiting to hear where 6 cows are": a step needs every cow's fix from
the latest report, and with radio loss one is nearly always late. v5 let one cow in ten be one report late, with 60 m more
room behind her. Trial, seeds 1-3, same layout: done 12.3 / 10.3 / 6.2 h (v4: 12.3 / 10.5 / 6.2: no faster), no escape,
no violation, but **1 / 0 / 2 cows briefly outside (6.6 min each)** where v4 had none. The trial shows 4-6 of 30 cows
unheard at a time, more than a tenth, so the tolerance rarely applied. Not attributed to v5 without an old-code rerun.

## v6 built: the trend design (2026-12-01, owner + Claude) and a corrected baseline
**Baseline corrected.** The v4 row above (12 / 17 / 3 pulses, none loose) does not reproduce: the committed v4 code
(`2646bca`), run again on 2026-12-01 evening, gives exactly today's v4 numbers below (seed 3: 2 loose, 52 pulses, both
runs identical, so the trial is deterministic). The table row came from a run made before that commit (10:44 vs 10:58).
So **v5's "1 / 0 / 2 cows briefly outside" was v4's own behaviour, not v5's** (same counts, seed for seed).

v6 (`server/engine/guide.py`): each cow's trend from her last fixes; the back line stays behind her predicted worst case
when the fence lands (her trend back, plus 0.1 m/s of room for every second her fix is older than the latest report);
no waiting for every fresh fix (only for a cow unheard 3 reports); the closing fence's warning zone widens 15 m while
cows at the back trend toward it; it holds while warnings run over 0.5 a cow a report. Trial, same layout, seeds 1-3
(`runs/herd-move-v4-e1`, `runs/herd-move-v6`):
| | Seed 1 | Seed 2 | Seed 3 |
|---|---|---|---|
| v4 (today) | 12.3 h, **1 cow loose**, 39 pulses, 688 warnings | 10.5 h, none loose, 40 pulses, 957 warnings | 6.2 h, **2 loose**, 52 pulses, 886 warnings |
| **v6** | 13.0 h, none loose, 34 pulses, 727 warnings | 12.7 h, none loose, 33 pulses, 563 warnings | 6.0 h, none loose, 30 pulses, 706 warnings |
Gate (no cow loose, pulses no higher than v4): **passed** on all three. Not faster (seed 2 held early on warnings); the
owner: "V6 didn't need to be fast but the sim should be able to visualize it working". So the map draws it: each cow's
trend arrow to where she could be when the next fence lands (red: walking back at the line), the back of the fence
now (thick purple) and where it could close to next (dashed). Still three seeds of a cow model never fitted to moves.

## Idea: a boundary computed from each cow's trend (owner, 2026-12-01) — built as v6 (above)
The owner's idea, after the v5 result: shrink the fence by an **algorithm over each cow's trend**, a calculated circle
that closes as the herd trends toward the new ground, rather than waiting for fresh fixes. Cows learn a cue and carry it
to a line that moves (eShepherd's moving fence, Nofence's moves), so steering by the line is sound.
- Per cow: direction and speed from her last few fixes, and so where she can be by the next report (worst case).
- The back line stays behind the *predicted* rearmost cow, not the last-reported one: a late cow is no reason to wait,
  and one walking back toward the old ground meets the line sooner and is warned.
- The close rate follows the herd: faster while most cows trend forward, holds while many press the line (warnings and
  pulses).
- Unchanged: no cow put outside the line, pulse only after the full audio escalation and only while heading out,
  give up on any escape. Cows still choose their own way (#97): only the line moves.
- Gate: the same 3-seed trial; ship only with no cow loose and no more pulses than v4.

**Not part of this idea, and the owner's call:** cues that steer a cow by direction with no line in front of her
(audio-only "this way", or a pulse for walking the wrong way). That would change #97 and the firmware rule that a pulse
only fires while heading out across a line. Halter's help says it does not pulse to enforce a move; Monil and Nofence do
not steer. If wanted: audio-only first, in the simulator, then a separate decision on any pulse.

## Merged design (owner + Claude, 2026-12-01) — part 1 built as v6; parts 2-3 not built
The owner wants both ideas together: the line follows the cows' predicted positions, **and** cows are kept in by cues
driven by their trend, not only by where they last were. The cue loop is on the collar (the radio is never in it), so the
two halves split by where they run:
1. **Engine (buildable now, in `guide.py`):** per cow, a trend from her last fixes; the back line stays behind her
   *predicted* worst-case position (no waiting for every fresh fix); the close rate follows the herd; the warning zone
   on the closing fence widens for cows trending toward the line, so the collar's existing approach warning starts
   earlier. Same safeguards as v4: nobody put outside the line, give up on any escape, old-water cap.
2. **Collar (firmware, later):** warn on **time to the line** (distance over closing speed), not only distance, so a cow
   walking fast at the back line is warned sooner than one drifting. Audio first; the pulse rule is unchanged (only after
   the full audio escalation, only while heading out across a line).
3. **Direction cues with no line** (audio-only "this way", or a pulse for the wrong direction) stay a separate decision:
   they would change #97. Try audio-only in the simulator first if wanted.
Gate for 1: the 3-seed trial, shipping only with no cow loose and pulses no higher than v4. Gate for 2: a firmware
test on the host, then the simulator.

## Move system v7: the plan (2026-12-02)
Moved here from PLAN.md §4b (F24) so the plan stays a list. Order of work: PLAN.md §3 work queue (W3 studies, W4
numbers, W5 build). v7 is the next version of this guided move, not a new mode (owner).

**F24b: the move system v7, the owner's design (LEANING, owner, 2026-12-02; written up by Claude for the next model
to build)**

*In the owner's words, condensed:* "If you design the whole system so that a cow never gets left behind then we just
run in circles." The closing fence is "literally a closing fence": not the paddock shrinking, but "a generated virtual
shrinking fence algorithm to push the cows". The algorithm decides when to shrink "based on projected and cow behavior
engine and their history". The second lever is a faster refresh during a move ("every couple minutes", even "one" for
a cow that is out), because "it's not like you move fences all the time". The third: "if the cow goes out, which is
inevitable", a strategy to get her back in, using "the same algorithm with a trend", decided by "the internal computer
that the cow is wearing combined with the server".

*Three parts and a collar half (PROPOSED shape, Claude; parts are owner's):*

1. **The push fence (algorithm).** During a move, the engine runs its own generated fence: an enclosure around the
   herd that starts as the old paddock and closes toward the new one. It is not a paddock and it is never saved as one.
   - Each step is chosen from each cow's projected path: the trend from her history plus the cow-behaviour model's
     forecast, i.e. where she is likely to head next, not only where she is.
   - It steps when the projection says most cows will be ahead of the new line by the time it lands, and holds when
     too many would hit it head-on.
   - Unlike v6, **a cow left behind is not a deadlock**: the fence keeps closing for the herd, and she goes to part 3.
   - Limits kept: v6's warning hold and pulse give-up, per-cow cue budgets, the old-water rule, and the lane-following
     cut (background section below).
2. **Move mode (refresh).** At move start the engine sends a time-limited config: uplink every 2-5 min (owner: "every
   couple minutes") for the herd, 1 min for a cow that is out. Each fence step is pushed as soon as it is made.
   - The collar drops back to normal on its own when the move ends **or a deadline passes**, so a dead server can't
     drain batteries.
   - GPS is already 1 Hz near any line (firmware-spec §7). The extra cost is radio, not GPS.
   - Still to be numbered (F24c): battery per move from `tools/battery_budget.py`, and airtime per base. For example,
     100 collars every 2 min plus fence-step downlinks, against slot capacity (protocol-spec) and FCC dwell. The
     report interval's OTA range (1-60 min) already allows it: no hard-limit change.
3. **Recovery (a cow left behind the push fence).** "Inevitable", so it is designed for, not around.
   - **Owner, 2026-12-02:** "If she was out in a move she is still in the old paddock." So she isn't loose. She's on
     the old ground behind the closing line, and the old paddock's edge still holds her.
   - The engine gives her an **own fence = the old paddock** (minus nothing). She is contained, the collar's normal
     rules apply, and she never sits in OUTSIDE_ON_ACTIVATION. She is reported every minute.
   - Then one of the owner's two strategies (open; the simulator trial picks):
     - **(a) a second shrinking fence:** her own fence closes toward the herd with the same algorithm (her trend,
       her history), until it joins the herd's push fence.
     - **(b) a guiding algorithm on its own:** steer her with cues and no closing enclosure. This touches #97's
       "direction cues with no line", so it is the owner's call before building. Every pulse keeps today's rule.
   - Built on the per-collar own-fence path that groups use, so (a) needs no new collar behaviour.
   - A cow who runs past the old paddock's own edge is a real escape: today's ESCAPED and alert, unchanged.
4. **Collar half (merged design part 2, firmware later).** Warn on time to the line, not only distance, so the
   collar's audio starts earlier for a cow walking fast at a moving line. Better audio is what makes the push work.

*Owner's answers 2026-12-02:* pulse rule **kept** (a pulse only after the full sound escalation, only while heading out
across a line); move-mode rate **picked by the numbers** (F24c works out 1, 2, 3 and 5 min); recovery as in part 3.

*Conflicts with today's rules, as asked:*
- "You can shock him at any point during this." Today's core rule: a pulse only after the full audio escalation, only
  while heading out across a line. Changing it needs the owner and a dated why in decisions.md. Claude's reading:
  parts 1-3 need no change to that rule, because every cue in them is a normal cue at a real line.
- Cueing a cow toward the herd with no line in front of her is #97's open question ("direction cues with no line").
  Part 3 avoids it by always giving her a real line.

*Gates (fixed before building):*
- **Simulator first, behind a setting.**
- **Compare against v6 and an open move, same cows and seeds, `--grazed 1` only (multiplier 1 = no thinning; leaving the flag out also runs 0.25, Codex #65 C2):** time to 9 in 10 across (F24a bands),
  cows needing recovery, recovery time, cues and pulses per cow, battery used per move, airtime per base.
- **Ship rule:** ship only if no cow stays out longer than a fixed limit, and pulses per cow are within budget.

*Not a new mode* (owner, 2026-12-02: "What we're doing is improving. It's definitely not a new mode"): v7 is the next
version of the guided move, built in place in `guide.py` behind a setting until its gate passes, then the default.
v6 stays only as the trial baseline.

*Order:* F24a (studies) → F24c (battery and airtime numbers for move mode) → part 1 in the simulator → part 3 →
part 2 on the simulated radio → the gate → the owner decides → firmware part 4 later. This supersedes "press mode"
(background section below): press is part 1 with the projection.

### v7 built in the simulator (2026-12-02): behind `guide_version: 7`, default stays v6
Built: `server/engine/push.py` (line rule, a lagging cow's own closing fence, rejoin, lag history),
`forecast.py` (the cow model run forward on collar reports only), move-mode `report_min` and per-cow
`lag_report_min` (`collar_config`), trial flags `--guide-version`, `--report-min`, `--lag-report-min`.

**Trial** (`--modes guide open --guide-version 6 7 --report-min 2 --lag-report-min 1 --grazed 1 --seeds 1 2 3`,
`runs/v7-gate/`; both guided versions ran at 2-min reports, the open move at 10):

| Seed | v6 done, pulses, loose | v7 done, pulses, loose | Open done, pulses, loose |
|---|---|---|---|
| 1 | 12.2 h, 35, 1 (2 min) | 12.7 h, 41, 0 | 19.0 h, 46, 1 (2 min) |
| 2 | 6.3 h, 24, 0 | 6.2 h, 26, 1 (1.5 min) | 6.5 h, 30, 0 |
| 3 | 23.8 h, 40, 0 | 22.7 h, 23, 0 | 20.3 h, 25, 1 (2 min) |

**Gate: not passed, by one line.** Pulses at or under the open move on every seed, and no cow out past 10 minutes.
But it was not sooner than v6 on seed 1 (12.7 against 12.2 h).

**Read with care:** v7 barely pushed (1, 0 and 2 steps; hardly any cow left behind at the end). The old-water rule
holds the line until 9 in 10 are across, so in this two-paddock layout most of the move is the cows walking on their
own, in v6 and v7 alike. The sheet's relaxation ("most drank lately") was tried and removed: the line passed the
trough and cows came back thirsty and ended up outside. **To test the push itself, the next trial needs water that
isn't at the far back of the old paddock.**

Not built: the lane-following cut, weather scenes (F27; today's generator was used), the collar's own deadline for the
fast report rate (a dead server would leave it on), any app control (API only).

**Trial with the trough at the front (2026-12-04, `--water front`, the rest as above; `runs/v7-front-2026-12-04/`):**

| Seed | v6 done, pulses, loose | v7 done, pulses, loose | Open done, pulses, loose |
|---|---|---|---|
| 1 | 12.5 h, 39, 1 (0.6 min) | 10.2 h, 49, 1 (6.6 min), 1 escape | 13.3 h, 62, 2 (13.8 min) |
| 2 | 12.8 h, 40, 0 | 9.2 h, 43, 0 | 13.3 h, 40, 0 |
| 3 | 22.3 h, 34, 0 | 22.3 h, 44, 2 (17.1 min) | 23.3 h, 32, 3 (9.3 min) |

**Gate: not passed.** v7 pushed this time (7-11 steps) and was 2-3 h sooner on seeds 1-2, but pulses went over the open
move's on seeds 2-3 and a cow was out 17 min on seed 3. Why (read from the step logs): each step could leave two more
behind and nothing capped the total, so cows behind piled up to 8 (seed 2) and 6 (seed 3); they drew the extra cues and
pulses. Tried 2026-12-04: `push.room_behind`, never more than the step share (a tenth) behind in all. Rerun of v7 alone
on the same seeds (`runs/v7-front-capped-2026-12-04/`): seed 1 8.0 h, 67 pulses, 2 loose, **148 min**; seed 2 10.2 h, 52,
0; seed 3 14.8 h, 33, 2 loose 35 min, 1 escape. Never more than 3 behind, as meant, but worse: on seed 1 a herd fence
switched on with two cows 6-13 m outside it and no fence of their own ("outside at switch", the line jumped 34 m in
one step while 3 were behind). **Reverted** (the per-step limit only, as before; the float fix to the share kept).
Three seeds can't say whether the cap causes that or only changed the timing. The next step is design, not tuning:
how a cow is handed between her own fence and the herd's, and never moving the herd line past a cow who has no fence
of her own yet. v6 stays the default.

**Cause found by reading the code (2026-12-04, no new run):** v6 puts its back line at rearmost cow - zone -
`BACK_MARGIN_M` (15 m: "a report is up to an interval old and the fence lands a report later"). v7 left that margin out
in three places: where `herd_line` puts the line (one zone behind the cows), the check of who a step leaves behind, and
the check for rejoining the herd (both `_contains` with margin 0, so a cow 1 cm inside counted as held). A cow that
drifted back a few metres before the fence reached her collar was then outside it with no fence of her own: the seed 1
incident. Fixed in all three; tests: `herd_line` places the line with the margin, and a cow 5 m inside the new back
edge is left behind (given her own fence) instead of held. Not yet trialled: the next gate run is the owner's call.

**F24a: the study search, scoped (PROPOSED, Claude, 2026-12-02; owner: scope it, don't run it yet)**

What it is: one research pass. Claude searches the web inline: no code, no subagents, about 15-25 searches, then
reads the 5-8 best papers. Output is one file, `sim/docs/move-evidence.md`, with every claim tagged DOCUMENTED (read
in the paper), REPORTED (secondhand) or INFERRED. Then the bands go into cow-model §4 as "M" targets, **before** any
tuning. The pass ends there: it changes no code.

*Questions it must answer (each becomes a band or a "no data" line):*
1. **Time to move.** After a virtual fence is moved or opened to new ground, how long until most of the herd is in
   it, by paddock size and grass contrast?
2. **What drives it.** Grass contrast, water, learned routine, leaders, or the cue itself? (This decides F24's cow
   side: the owner left the mechanism open.)
3. **Moving-line herding.** Trials that herd cattle by moving the virtual line: speed of the line, how many cues per
   cow, pulses per cow, how many lagged or escaped.
4. **Rear cows.** Do the last cows lag, double back or test the line, and how often?
5. **Water.** Do cattle walk back across a line to a known trough, and how fast do they switch to a new one?
6. **Lanes.** Walking speed and order (leaders, followers) along lanes and trails.
7. **Learning over moves.** Do cues per cow fall from the first move to the fifth?

*Where to look first (names to verify, not yet read):*
- **Moving-fence herding:** Butler et al. (2006), directional virtual fencing; Anderson (2007); Campbell et al.
  (CSIRO / eShepherd, 2017-2019), including the trial reported to herd cattle by moving the line.
- **Strip and rotational moves under virtual fences:** Lomax et al. (2019); Langworthy et al. (2021); Verdon et al.;
  Colusso et al. (2020).
- **Nofence on rangeland and pasture:** Boyd et al. (2022); Aaser et al.; Hamidi et al.
- **Ordinary rotational grazing and cattle movement:** Bailey and Provenza on grazing distribution and learning;
  lane and trailing walking speeds.
- **Vendor material:** eShepherd's moving fence, Nofence's moves, Halter's help pages. Tag it REPORTED, never
  DOCUMENTED.

*Search terms:* "virtual fence" moving boundary cattle herding; "virtual fencing" strip grazing time to move;
eShepherd "moving fence"; Nofence rotational grazing cattle "time"; cattle "gate opened" new paddock behaviour;
cattle trailing speed lane order leader.

*Bands to fill (a placeholder until sourced, never invented):*

| Band | Value |
|---|---|
| M1 | hours to 9 in 10 across |
| M2 | audio cues per cow per move |
| M3 | pulses per cow per move |
| M4 | share of cows lagging more than 2 h |
| M5 | first move against fifth (learning) |
| M6 | crossings back to old water |

Each band records its source, its herd (class, size, region) and how far that is from Texas/New Mexico cows.

*Done when:* the file exists with M1-M6 filled or marked "no data", each with a source, and the owner has read it.
Only then do steps 2-5 below start. Cost is roughly one cheap session; it can run any time, ahead of the build
batches.

*Order:* 1) studies and bands (F24a). 2) Press mode behind a setting, off by default; trial on the current cows without
`--grazed`. 3) The water rule from positions, then the lane-following cut. 4) F7 cow water memory. 5) The F1 gate:
v6-press against an open move on the same cows. Firmware is unchanged: the warning and pulse rules stay on the collar.

*Owner's call:* press mode means the fence itself makes the rear cows hear the sound to keep them moving, within the
v6 hold and give-up rules. That's a step beyond v6's "never cue anyone to move them". **Owner, 2026-12-02: "Not sure".** So: build it only
in the simulator, behind a setting that is off by default; trial it sound-only against v6 on the same cows and seeds;
show the owner the numbers and the map video, then he decides. Nothing reaches the live ranch until then.

**F24c: move-mode numbers, scoped (PROPOSED, Claude, 2026-12-02; one small tool, no product code)**

What it answers: what a move costs in battery and airtime if collars report every 1, 2, 3 or 5 minutes for the
length of a move, plus one fence step pushed every report. The owner picks the rate from this table (owner: "let
numbers pick").
- **Battery:** `tools/battery_budget.py` (read it first, including where its TX current and airtime come from) for a
  12 h move at each rate. Report extra mAh per move and days of battery per year at 1 move a week and at 1 a day.
  Sources: the firmware power policy and the simulator's `firmware.batt_mah` 3000 mAh. Tag the TX current INF until
  T3/T4 bench measurements.
- **Airtime:**
  - **What to count:** STATUS at SF8/BW250 (the protocol-spec default) for 30, 100 and 300 collars per base; uplink
    slots per interval against `N_SLOTS`; fence-step downlinks (chunks × collars, using the shared herd-fence copy);
    the FCC 400 ms dwell and channel use.
  - **Tools:** no airtime command yet (`tools/README.md`), but the formula exists and is tested:
    `lora_airtime_ms()` in `firmware/common/src/proto.cpp:140`, used by the simulated radio, with a test in
    `test_core.cpp`. `tools/airtime.py` wraps or mirrors it, tested against it over a parameter grid (Codex #65 C3).
    It adds the workload: fence chunks, acks and retries, per-cow recovery fences, report schedules.
  - **Name outputs right:** `run.py`'s `channel_busy_fraction` is offered load (summed airtime). Measured loss and
    occupied time are different numbers.
  - **Baseline:** SPEC.md estimates about 2.8 % channel use with one hop (lora-network-scope §5).
  - **Watch for:** BW250 is already outside the FCC 500 kHz digital-modulation case (§4b). State the case each number
    assumes.
- **Collision check:** the simulated radio's measured loss at those rates, from a short `opsim.run` trial with
  `--report-min`. Prefer the measurement to the formula when they disagree.
- **Output:** a table in `sim/docs/guided-move.md` (rate × herd size → mAh per move, airtime share, expected loss),
  with a recommended rate and why.
- **Done when:** the owner picks a rate.

## Following the lane (2026-12-03, Claude, built)
Before: progress was measured along one straight axis (herd middle to new paddock middle) and the back line was
perpendicular to it. In an L- or U-shaped lane that line cut along the lane instead of across it.

Now (`server/engine/guide.py` `_walk`, `Way`): the way is the shortest walk inside the opened fence from the herd's
middle to the new paddock's middle (corners of the opened fence as waypoints). Progress is distance along that walk
(extended straight past both ends); each sample point of the walk owns the ground nearest it, and the back line keeps
the ground whose sample is past the line. With nothing in the way the walk is one straight segment and every number is
exactly the old axis one (test `test_a_straight_way_is_the_old_axis`), so the v6 trial results stand. Moves started
before this have no `way` and use their axis as before.

Checked: `tests/test_guide_geometry.py` U-lane case (progress grows up, across and down the lane; a line half-way up
keeps the lane's whole width above it and drops the paddock behind; the result is one piece). Not checked: a trial
with a real lane (none of the trials has one yet). On the inside of a corner progress jumps by a few metres where the
nearest part of the walk changes; the 15 m margin covers it.

## Move mode numbers (F24c, 2026-12-02, Claude)

From `python tools/airtime.py` (paper arithmetic on real frame sizes; the airtime formula is checked against the
firmware in `tests/test_airtime.py`). "Load" is **offered** airtime, not delivery. A 20-corner fence, a back-line step
every 2 reports, no laggers. SF9/BW500 (the FCC 500 kHz case) is within 3 points of SF8/BW250 everywhere.

| Collars | Report 1 min | 2 min | 3 min | 5 min | 10 min |
|---|---|---|---|---|---|
| 30 | 14 % | 7 % | 5 % | 3 % | 1 % |
| 100 | 47 % | 23 % | 16 % | 9 % | 5 % |
| 300 | 140 % | 70 % | 47 % | 28 % | 14 % |

Ten laggers on their own fences add 2-4 points at 100 collars. The longest frame is 103 ms (FCC dwell limit 400 ms).

**Measured in the simulator** (100 cows, 6 ranch hours, seed 1, static fence, with downlinks now meeting
interference, F28 R2):

| Report | Uplinks lost | Downlinks delivered |
|---|---|---|
| 2 min | 13 % | 72 % |
| 3 min | 11 % | 72 % |
| 5 min | 11 % | 74 % |
| 10 min | 16 % | 70 % |

Read with care: a static fence, so no stepping downloads were on the air; and the downlink figure is a **pessimistic**
bound, because a neighbour's signal at a collar is worked out with the collar-to-mast path model (two collars at
head height will really hear each other less). Fences are re-offered at the next window, so a lost frame costs time,
not the fence.

**Battery** (currents INFERRED until T3): a 12 h move costs about **322 mAh** more than a normal day (11 % of the
cell), nearly all of it 1 Hz GPS near the moving line. The report rate adds only 0.3-3 mAh of it. With no sun at all:
about 26 days at a move a week, 7 days at a move a day.

**So battery doesn't pick the rate; airtime does. Recommendation (PROPOSED, Claude): 2 min up to about 30 collars,
3 min up to about 100.** 1 min gains little on a back line that waits two reports to step, and at 100 collars offers
47 % of the channel. 300 collars on one base doesn't fit move mode below 5 min. **Not picked yet (owner, 2026-12-02):** "We shouldn't fully pick permanently until we do more testing on mesh and
battery etc". Until then 2 / 3 min are working values only: keep the rate a setting, never a constant. Still to test:
repeaters / more than one hop (F28 R1, R3), and measured battery current on a real board (T3).

### Background: the first combined design (superseded by F24b above, kept for its gap table)
**F24 design: shrinking fence + moving cow (PROPOSED, Claude, 2026-12-02; manual §8b)**

*The loop that stalls today.* v6 closes the back line only after the rearmost cow walks on: it stays behind her
predicted position plus the zone plus 15 m, so no cow ever hears it. A cow walks on only for grass within 90 m, the
herd, or a nearer trough. In a sandbox, with `--grazed 1` only (multiplier 1 = no thinning; leaving the flag out also runs 0.25, Codex #65 C2), nobody has a reason to go, so nothing moves.
Trials hid this by thinning the old paddock's grass.

*The fix lives on both sides. Fence: the enclosure may press, within limits. Cow: she responds the way real cattle
do. #97 holds, because only the enclosure and the collar cues change.*

| Cow gap (manual §8b) | Fence side (`guide.py`) | Cow side (`sim/opsim/cattle`) | Check |
|---|---|---|---|
| Sees only 90 m; no reason to leave | **Press mode**: the back line may close to the rear cows' warning zone at a walking-pace rate, so the rearmost hear it and turn forward. Rate limits: warnings per cow per report, pulses per report (v6's hold and give-up stay), never a cow put outside. Shrinking also leaves less grass per cow behind the line | her grass search already counts the shrinking area; no change needed at first | time to 9 in 10 across, warnings and pulses per cow, no loose cow |
| Warned places remembered | each step's warnings land along the back line, so her memory ("dread") marks the old ground | already built (`learning.dread`, bears away from warned places) | dread points lie behind the line, not in the new ground |
| Lanes used only by chance | the back line follows the lane's path (cut along the route, not straight across the old-to-new axis), so an L-shaped lane still funnels | following others along a line already exists (herd pull) | an L-lane trial |
| Always the nearest trough | the old-water rule stays. The line passes old water only when the cows have drunk recently: last near a trough, from positions, time-limited. Preflight requires water in the new paddock (F12) | F7: a trough she was warned on the way to costs more (her own memory), so she uses the new one | no stall at old water in a hot-afternoon seed (v3 seed 1's 482-pulse case) |
| No real move timings | — | — | published studies first (owner): moving virtual-fence herding trials (e.g. Campbell et al., CSIRO/eShepherd, reported to herd cattle by moving the line: **to verify**) give the bands, fixed before tuning |

## Move system v8: the wrapping fence (built 2026-12-07, trial)
Owner, 2026-12-07: the shrinking fence "needs to be more dynamic, shrinking in more areas". v6 closes one straight line
behind the rearmost cow, so one slow cow holds the whole width and empty ground at the sides stays open. v8
(`server/engine/wrap.py`, shape PROPOSED, Claude) keeps, for each cow, room around where she is and could be when the
fence lands, plus a way from there to the new paddock, and to the old water while the water hold applies. Everything
else closes. The fence only shrinks. Same holds, give-up and pulse rules as v6; a step never leaves a cow or her
predicted position outside. openpasture's sweep also bends its back edge around the animals; the code here is ours.

Private ranches only ("Trial: fence wraps the herd"); `tools/herd_move_trial.py --modes guide --guide-version 6 8`.
**Gate (set before the first run):** against v6 on the same seeds, no cow loose, no escape, pulses no higher, and
either done sooner or clearly less ground left open along the way.

**Outer ring (2026-12-07).** Owner: v8 "should have [been] designed ... so that if the cows got out they still are
guided in and are still in the larger fence", with pulses allowed on the moving line. Before this, a cow behind any
moving fence was left with no fence: the collar stops cueing once she is out. Now every v8 step carries the opened
ground as an outer ring and the collar falls back to it by itself (`Collar::fall_back`). Pulse conditions and hard
limits are unchanged; the event's pulse count carries across lines.
