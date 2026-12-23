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
The phone can also try a straight shared water lane across dry strips. This is common ground in every
saved paddock, not a temporary move lane. Try a half-width of the zone plus 5 m and at most 10% of the
pasture (proposed defaults). Reject disconnected lanes, holes in the lane and invalid transitions.
Blue ground stays open. Exclusive acres and optional head-days per acre omit this shared ground.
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

0. **First: cows stuck on the water lane (2026-12-22).** `tools/planner_move_trial.py --loop --after-min 600`, 6 cows, seeds 1-3: in the last two moves of each rotation
   nearly every cow ended on the lane and took 690-1,390 warnings and 23-38 pulses in 10 h (the whole herd). Same with the guide as it was before that day, so it is the lane: half-width
   is the zone plus 5 m, so almost all of it is warning zone. Find the width, or the layout, where they don't; until then the app warns on lane drafts. This takes in piece 4.
1. ~~Battery cost of a layout~~ Merged (#192). GPS is about 99 % of a simulated collar's energy, and it stays on whenever a cow is within 2 warning zones of a line
   (`need_continuous_gnss`, `gnss_mode` 1). So narrow strips and wedges drain collars, and the planner can say so before anyone saves one. Per
   paddock: the share of its area within 2 zones of an edge (`area.buffer(-2 * zone)`), shown as a plain label such as "hard on batteries"; rank on it after
   dry stays. `docs/research/collar-energy/geometry.py` has the arithmetic. Show a comparison between drafts, not days of battery: the currents aren't measured (#139).
2. ~~Any outline in the offline trial~~ Merged (#193). The preview exports the saved perimeter and holes for the offline comparison below.
3. ~~Every step of a rotation, guided~~ Merged (#195); it found the guide had nothing to close on a shared lane. Fixed 2026-12-22 and 23: 7 of 9 herds complete the rotation (seeds 1-9; 4 and 9 stall on the second move). Judge changes on whole rotations: short single moves pointed the wrong way. Was: `tools/planner_move_trial.py` runs one move on one synthetic layout. Run a whole draft paddock by paddock,
   including the return to the first, and report the step that was slowest or fell back.
4. **"Finished" but on the lane.** #190 found 4, 6 and 4 of 6 cows still on shared ground when a move finished. Measure how long until they graze ground
   that is only the new paddock's, with and without a water lane, before proposing any rule.
5. **Gates and real fences in the route:** when the next paddock lies across a physical fence, name the gate to open, or say there is none.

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
