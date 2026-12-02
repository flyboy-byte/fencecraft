# Guided moves: closing the fence in behind the herd (#100, 2026-12-01)

Owner asked for "area shrinking to guide cows". Built as a Move herd mode (`server/engine/guide.py`, wired in
`moves.py`): the opened fence (old paddock + lane + new paddock) is sent as usual, then its back edge closes in
toward the new paddock in steps until only the new paddock is left. Cows choose their own way (#97): only the enclosure
changes. Rules (PROPOSED, Claude): the back stays the warning zone + 15 m behind the rearmost cow's latest fix; no step
without a fix from the latest report for every cow; at most one step per two reports; a step must gain 10 m; it never
passes water that is only in the old ground until the move's share of the herd (9 in 10) is across; >3 pulses in a
report holds; >8 pulses in a report or any escape gives up (the opened fence goes back, the move finishes as an
ordinary one, an alert says so).

## Trials (`tools/herd_move_trial.py --modes open guide`, 30 simulated cows, two 7.8 ha paddocks, a trough in each, move asked at 7 am)
| Version | Seeds | Result |
|---|---|---|
| v1: 5 m behind the last cow; back recorded before the fence was sent | 1-3 | never stepped: a corner bug made the first step fail and the bookkeeping then blocked every later one ("1 steps") |
| v2: bugs fixed, 5 m margin | 2 | 7 steps, 6.5 h; **2 cows outside a new fence, 1 escape, 11 pulses in one report**: fixes are up to a report old and the fence lands a report later |
| v3: zone + 15 m margin, latest-report fixes | 1-3 | seeds 2-3 good (22 and 10 pulses); **seed 1: back closed past the old trough on a hot afternoon, several escapes, 482 pulses** |
| **v4 (built): + old-water rule + give-up valve** | 1-3 | done 12.3 / 10.5 / 6.2 h; pulses 12 / 17 / 3; warnings 241 / 490 / 133; no cow loose, no escape |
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

