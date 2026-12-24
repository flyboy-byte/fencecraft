# Ranch planner: scope

2026-12-18. First working slice in the Fence tab, under "Plan grazing from a pasture".
With an empty ranch choose Draw pasture or Import outline, save, then reopen the planner.
On a saved pasture, Add to the map opens the water, gate or physical fence tool. Reopen the planner
after saving a mark. The current tab remembers the stay settings during this detour. Counts cover
the whole ranch. The preview checks the selected pasture. The number of stays rounds minimum rest
up to whole stays and includes the current one. At most 24 paddocks can be created in one plan.

Under Water, gates and marks, choose + Physical fence. Tap both ends of a straight
segment and name it. Dashed brown lines are shared ranch planning records. Mark bends as separate
segments. A line crossing the interior blocks preview and saving, even if it has a gate mark.
Split along a listed line only if the full straight cut makes sense. It extends past both posts
and changes the saved pasture after you name the pieces. Plan each side separately.
These lines do not change saved rotations, simulator movement, or manual fence sends.
Choose days per stay and rest to preview up to 24 equal-area strips on two axes, and wedges round a trough. Try up to three eligible troughs nearest the middle.
Start at the warning zone plus 20 m and try larger shared hubs when wedges pinch. Prefer the smallest
valid trial radius. Limit hubs to 10% of the pasture and keep the full circle inside (Codex proposal).
With the trough near a corner the wedges get too narrow and the preview says so.
Orange means no marked water beyond the warning zone plus 2.5 m on the rounded collar shape.
This planner check does not change manually drawn fences or rotation policy.

**Try a shared lane to water** is off by default. With this option, each saved paddock includes the same
blue rectangle. It reaches the inner edges of the two end strips and extends farther only to give the
trough at least half a lane width of clearance. The whole rectangle must fit inside the usable ground,
clear of keep-outs, and take up at most 10% of the pasture. If it cannot fit, the planner skips that
option. The original strips have equal area, but their exclusive acres can differ. The acreage and
head-days per acre for each stay exclude the blue ground. Existing paddocks and temporary move lanes
are unchanged.

These are geometry and grazing load figures, not a forage estimate. Ranking prefers fewer dry stays,
then less ground near boundaries, fewer warnings and fewer shared acres.

For each stay, inset the rounded collar polygon by twice the warning width. The percentage
lost includes the edges of keep-outs. Shared water access counts every day. Average the percentages
across equal-length stays. In battery-saving GPS mode a collar near a line can need continuous
fixes. Movement toward a line can also keep GPS on farther away. This comparison assumes uniform
use of the ground. It predicts neither time near a line nor battery life.

The editor still checks any return trip if you enable looping.
Review all warnings and confirm actual access yourself. The server checks the preview again on approval.
Saving retains the source, adds ordinary paddocks in one transaction and opens an unsaved, one-pass
rotation in the editor. Start separately after reviewing the route. Cancelling the rotation does
not remove saved paddocks. No change is made to an active fence.

The wider design below remains a proposal. Automatic gate routing, import of physical lines
and simulator scores are still open. The direction is LEANING (owner: "we need to just work toward that"); the details are PROPOSED (Claude).
Where it came from: [a rancher who ordered Monil](../../docs/interviews/2026-12-16-monil-buyer.md).

**The idea:** give it the ranch, say how you want to graze, and it drafts the paddocks and the schedule. The rancher adjusts and approves.
Nothing reaches a collar before that. It plans enclosures, never where a cow goes.

## Version 1
**In:** ranch outline (drawn, or KML/KMZ/GeoJSON: `importer.py`), real fences (new), water and gates (`marks.py`), ground to keep out of,
head count, rotation or strips, days per paddock, days of rest.

**Out:** two or three drafts on the map, each with its paddocks, schedule and a plain reason ("8 paddocks, 4 days each, 28 days of rest; every
one reaches the north trough"), and what it could not solve.

**How it decides:**
1. Count: paddocks = rest days / days in each + 1, rounded up. 28 days of rest at 4 days each is 8.
2. Candidate layouts: strips across the pasture at several headings, and wedges around each water point. Real fences are cut lines first.
3. Throw out any that break a hard rule:
   - the collar can't hold it (64 corners, 8 keep-outs) or `paddocks.check` refuses it
   - no water inside and no lane to water
   - too narrow for the warning zone on both sides plus GPS error
   - the next paddock in the order neither touches nor has a lane (`rotation.missing_lanes`)
4. Rank the rest by even area, short moves, few bends, few virtual edges where a real fence could serve.
5. The approved draft becomes ordinary saved paddocks and an ordinary rotation or strip plan. No second system to maintain.

Plain geometry, no AI model: it runs on a Pi 4, gives the same answer twice and can say why.

**Not in version 1:** grass estimates. Paddocks are equal in area unless the rancher says which ground is better.

## Build order
Each step is useful alone.

| # | Piece | Done when |
|---|---|---|
| 1 | Real fences: a line on the map, kept like marks | drawn, imported, shown, and split along |
| 2 | Draft engine: outline + water + count in, layouts out | tests on a square, an L shape, one trough in a corner, and a pasture cut by a real fence |
| 3 | "Plan my ranch" in the app: four questions, drafts, adjust, approve | a new sandbox goes from empty to a running rotation on a phone |
| 4 | Simulator score for each draft | drafts ranked on the same seeds by move time, warnings, pulses, escapes and cows left behind |

## Later, worth keeping
- **From a picture:** lay a photo or screenshot over the satellite map, match two or more points, trace it. Finding the fences in the picture
  automatically comes after that; the rancher checks every line either way.
- **Grass:** the rancher rates the ground, or satellite greenness does; areas shift to match.
- **Learn from the ranch:** paddocks that gave slow moves or many warnings get a suggested change, never a silent one.
- **Re-plan:** a trough goes dry or the herd grows, and it offers a new draft.

## Guide fixes from the first ranch data
From `tools/ranch_moves.py` on the 2026-12-16 pull. Simulated cows, collar-reported positions.

1. **Check the herd again before saying "Guided in".** All 7 guided moves had every cow inside when the final fence was sent. In 2, cows
   walked back out in the 15-20 min before every collar ran it: 14 of 30 in one, 4 of 50 in the other. The move still closed as complete.
   All were back in within 1 h and 6 h. Fix: at the end, count who is inside and keep the move open, saying who is out, until they are in.
   Test: replay both moves.
2. ~~Don't hold a tight fence for hours~~ **Dropped 2026-12-21, the numbers don't support it.** The long holds had many warnings because they were
   long: against each ranch's own rate before the move, the 9.2, 10.9 and 61 h holds cost -52, -69 and 0 extra warnings. The real extra cost sat in a few
   short steps (live move 5 step 1: +352 in 5.0 h; move 4 step 7: +214 in 1.9 h; one sandbox step: +166 in 5.1 h). Look at those three before changing any rule.
3. **Live batteries:** cause found 2026-12-21, see "Battery cost of a layout" below and PLAN.

## Next for Codex (PROPOSED, Claude, 2026-12-21)
The planner is Codex's (owner, 2026-12-21). In order of what a rancher gets from it; each stands alone.

0. **Shared water lane, cue exposure (OW-5).** See [the rotation trial](#water-lane-rotation-trial).
   A completed move can still leave the herd on shared ground. Follow-up in piece 4.
1. ~~Battery cost of a layout~~ Merged (#192). GPS is about 99 % of a simulated collar's energy, and it stays on whenever a cow is within 2 warning zones of a line
   (`need_continuous_gnss`, `gnss_mode` 1). So narrow strips and wedges drain collars, and the planner can say so before anyone saves one. Per
   paddock: the share of its area within 2 zones of an edge (`area.buffer(-2 * zone)`), shown as a plain label such as "hard on batteries"; rank on it after
   dry stays. `docs/research/collar-energy/geometry.py` has the arithmetic. Show a comparison between drafts, not days of battery: the currents aren't measured (#139).
2. ~~Any outline in the offline trial~~ Merged (#193). The preview exports the saved perimeter and holes for the offline comparison below.
3. ~~Every step of a rotation, guided~~ Merged (#195); it found the guide had nothing to close on a shared lane. With the 2026-12-22 and 23 guide fixes and the original narrow lane, 7 of 9 herds completed the rotation (seeds 1-9; 4 and 9 stall on the second move). Judge changes on whole rotations: short single moves pointed the wrong way. Was: `tools/planner_move_trial.py` runs one move on one synthetic layout. Run a whole draft paddock by paddock,
   including the return to the first, and report the step that was slowest or fell back.
4. ~~"Finished" but on the lane~~ Measured (#207, then four-day runs): herds stay on the lane for the whole stay. See "Destination grazing after a move".
   What to do about it is job OW-50.
5. **Gates and real fences in the route (job OW-51):** when the next paddock lies across a physical fence, name the gate to open, or say there is none.

## Water lane rotation trial

**PROPOSED (Codex)** Use the warning width plus 55 m on each side of the centre line.
With a 15 m zone this leaves 110 m between the two warning zones instead of 10 m.
The 890 × 490 m trial outline allows a width of about 147 m under the 10% cap when the lane spans
only the middle third. The trial uses 140 m. This tests length and width together.

**RAN** Compare `e81e943` with this change using a disposable PostGIS server and the host firmware simulator.

```sh
python tools/planner_move_trial.py --loop --cows 6 --after-min 600 --seeds 1 2 3 4 5 6 7 8 9
```

Each seed keeps one herd through west → middle → east → west. Each leg includes ten hours from the
request, even if the engine finishes early. An unfinished leg stops that run. Count full rotations
only where both versions completed. Shared ground is the intersection of the departing and arriving
paddocks at each ten-hour check. A cow can appear at each of the three checks.

**RAN** All nine herds completed the shorter, wider layout. The original stopped on the second leg
for seeds 4 and 9. Neither layout fell back to open mode. The table counts warnings / pulses for
the entire six-cow herd over three ten-hour legs. The two stalled runs have no comparable total.

| Seed | Original 40 m lane | Shorter 140 m lane |
|---|---:|---:|
| 1 | 2081 / 68 | 67 / 5 |
| 2 | 1725 / 41 | 66 / 4 |
| 3 | 794 / 39 | 59 / 7 |
| 4 | stalled at 2 | 24 / 3 |
| 5 | 2641 / 75 | 80 / 5 |
| 6 | 2420 / 88 | 67 / 5 |
| 7 | 2155 / 57 | 38 / 3 |
| 8 | 2039 / 68 | 40 / 3 |
| 9 | stalled at 2 | 38 / 3 |
| Same seven completed seeds | 13,855 / 436 | 417 / 32 |

**RAN** Warnings fell 97% and pulses fell 93% on the matched rotations. Cows still lingered on
the lane. Of 126 cow observations at the ends of those legs, 87 were on shared ground before
and 117 after. Counting each cow once per leg, we saw 63 of 126 reach exclusive destination
ground at least once before the change and 69 after, sampled once a minute. Neither measure establishes grazing.
Across all nine new runs, all 54 cows were on the lane at the end of the second leg.

**RAN (Claude, 2026-12-23)** Independent rerun of the same command. Seeds 1, 4 and 9 matched the table exactly. Six runs not tried before (seeds 10-12 with 6 cows, seeds 1-3 with 20 cows): the new lane completed
all six, with 35-75 warnings and 0-3 pulses for 6 cows and 234-314 and 17-20 for 20. The original completed two of the six, with 1,881 / 54 (6 cows) and 4,322 / 134 (20 cows). At the end of the second leg
every cow was on the lane in all six.

**UNCHECKED** The trial does not establish an optimal width, grazing on exclusive ground or results
on real cattle. A wider lane also puts more ground in the shared count.

## Destination grazing after a move

**OW-5 piece 4, 2026-12-24.** Compare the same west-to-east strips, first with one central trough
and the 140 m lane, then with a trough in each strip and no lane. The planner skips adding lanes
when every strip has water. This compares two working water layouts. It cannot isolate lane geometry
from the number and location of troughs.

With the host firmware built and OP_TEST_DB set to a disposable PostGIS server, run from the repo root in Bash.

```bash
set -e
out=$(mktemp -d)
for n in 6 20; do
    python tools/planner_move_trial.py --loop --cows "$n" --after-min 600 --seeds {1..12} > "$out/$n-lane.jsonl"
    python tools/planner_move_trial.py --loop --cows "$n" --after-min 600 --seeds {1..12} --separate-water > "$out/$n-separate.jsonl"
done
cat "$out"/*.jsonl | python tools/planner_grazing_report.py
```

At the first sync reporting engine completion, start each cow's clock at zero. At that sync and
every minute through minute 600 **from the move request**, count a cow only if inside the destination,
outside the source and in the simulator's feeding state (GRAZE without a stop or escape response).
First and tenth consecutive qualifying samples are separate times. Ten samples span nine minutes
and do not prove uninterrupted intake. A null means unobserved before the deadline. A later finish
leaves less observation time.

Report each layout on all seeds and separately on seeds that completed both rotations. Show planned,
reached and finished legs separately. Only a finished leg starts the clock. Its denominator includes
every cow, even those never observed feeding there. The median
delay covers only cows seen feeding there. Shared occupancy and exclusive feeding use all post-completion
cow samples. Audio and pulse totals cover the entire matched rotations, including the moves.

### What it found (48 rotations, run by Codex, analysed by Claude, 2026-12-24)

**RAN** Seeds 1-12, 6 and 20 cows, ten hours a move. One simulated rotation each; no real cattle.

| Layout, cows | Whole rotations finished | Move finished | Cows that ever fed on new ground after it | for ten samples running | Time spent feeding there |
|---|---|---|---|---|---|
| Lane, 6 | 12 of 12 | 12, 12, 12 | 66, 2, 31 of 72 | 25, 0, 12 | 4 %, 0 %, 1 % |
| Lane, 20 | 10 of 12 | 12, 10, 10 | 180 of 240, 11 of 200, 116 of 200 | 60, 0, 64 | 4 %, 0 %, 3 % |
| Trough in each strip, 6 | 0 of 12 | 6 of 12, 1 of 6, - | 28 of 36, 6 of 6 | 25, 5 | 35 %, 6 % |
| Trough in each strip, 20 | 0 of 12 | 2 of 12, 0 of 2 | 26 of 40 | 25 | 43 % |

(Numbers separated by commas are moves one, two and three.)

- **With the lane a move finishes and the herd stays on it:** 90-100 % of the time after finishing. A move is "finished" when every cow is inside the new paddock, and the lane is part of the new paddock.
- **Without it most moves don't finish in ten hours:** the herd stays at its own trough in the old paddock, and the guide only closes in behind cows that walk. Those that did move grazed the new ground.
- **The control could not have finished a rotation here:** the third move goes from the east strip to the west, which don't touch, and the engine asks for a lane. Compare moves one and two.
- **"Finished" says where the cows are allowed to be, not what they are eating.** Don't read it as a grazing record.

**Four-day stays (RAN by Claude, 2026-12-24, part done).** Same two layouts, `--after-min 5760`. Finished so far: six cows, seeds 1-3 of
both; twenty cows, seeds 1-2 of both. Seed 3 at twenty cows is still running.

| Layout, cows | Moves finished | Hours to finish | Time on the lane, day 1 to 4 | Time feeding on new ground, day 1 to 4 |
|---|---|---|---|---|
| Lane, 6 | 9 of 9 | 0.5-6.5 | 82, 74, 78, 69 % | 8, 9, 9, 12 % |
| Lane, 20 | 6 of 6 | 1.1-31.0 | 87, 58, 55, 60 % | 7, 19, 18, 16 % |
| Trough in each strip, 6 | 6 of 6 | 8.6-23.5 | none | 33, 32, 37, 33 % |
| Trough in each strip, 20 | 4 of 4 | 11.2-23.4 | none | 34, 33, 35, 35 % |

(The third move of the separate-trough runs was refused, as above: those strips don't touch.)

- **Days help a little, and don't fix the lane.** Six cows spend 76 % of the stay on it and twenty 65 %. They feed on the new ground 9 % and 15 % of
  the time, against 34 % with a trough in each paddock.
- Twenty cows with the lane also took 11,440 warnings and 560 pulses over six moves; with separate troughs, 2,130 and 107 over four.
- **Without a lane every move finished, within a day.** The ten-hour runs above stopped too soon to see it.
- So the planner ranks a lane layout after any other that has water in every stay, and says why. A trough in each paddock is the better plan.
- Simulated cows only, few seeds, and the two layouts also differ in number of troughs.
- Raw output: `docs/research/planner-stays/`. More seeds: `docs/background-runs.md` run 1.

## Compare layouts offline

In Preview layouts open Offline simulator and download the JSON. It includes private ranch locations and names.
In the simulator environment with libopsim built, try a compressed diagnostic first.

```sh
python -m opsim.planner_trial grazing-preview.json --cows 10 --seeds 3 --seconds 1800 > comparison.json
```

Use --full instead of --seconds to run the planned duration per stay, which can take hours. Each seed uses the same
initial herd, summer weather model, water and synthetic grass across drafts. Dry drafts are skipped.
There is no connection to a ranch.

New downloads include the original perimeter and keep-outs. Older rectangular exports still work.
For other old exports, download a fresh preview. The trial checks every layout against the source
outline. It treats the perimeter and keep-outs as physical wire, with no forage outside. This cannot
test containment by a virtual exclusion or show that cattle can find a route around an obstacle.
Internal paddock cuts remain virtual. A cow or calf outside the usable ground stops the trial.

North-aligned rectangles without holes retain the western start. Other outlines use the same
interior starting square across layouts, centred near the point farthest from an edge or keep-out.
The usual simulator herd distribution is sampled inside it. Very narrow ground can lack room to start.

Each stay switches directly to its fence through the simulated base. This tests delivery and response to a
sudden change. It cannot measure guided moves. Starting position can favor the first stay that covers it.

To check whether the first paddock drives the result, add --each-start to the example above.
This runs every cell once as the only stay, resetting the herd, grass, weather and firmware each time.
Compare the same seed across all starting cells. The stay number is the original cell number.
outside_before_send and outside_at_end count the entire herd against the requested cell, even if
a collar has not yet switched. started_out_ended_in and started_in_ended_out track the same animals
at both endpoints. Equal totals can hide an exchange. These counts cannot show intermediate crossings.
These independent trials say nothing about the route between cells or the effects of previous stays.

Time on an old or missing version is separate from time outside while running the requested fence.
first_all_inside_s is the first instant all collars run it and all cows are inside. Check the end count too.
An incomplete run stopped on a violation or missing activation at the end of a stay. Never compare its raw
cue totals to a full run. Completion alone says nothing about containment. No automatic winner or dispatch.

## What the simulator can and can't say
It can compare two layouts on the same model and find engine bugs. The cow model was never fitted to paddock moves, so it can't say how long real
cattle will take. Don't tune the cow model on its own output.

## Ask ranchers
Head, acres, water points and rotation today; approve the plan or let it run; what map they already have.
