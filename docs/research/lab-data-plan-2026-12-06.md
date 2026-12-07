# How the lab gets decisive data (decision, 2026-12-06)

Written by Claude after the lab's first day ([findings](lab-first-day-2026-12-06.md)). **PROPOSED (Claude)**: the order
below is my call; the owner's part is Q15 in open-items.

## The problem
The simulator runs the real firmware, but what it says about battery, GPS and cows is only as good as the numbers under
it, and most are assumptions. More random runs add little: the first day's 600 random sims mostly repeated one finding.
Data becomes decisive when (1) a result is a *paired* difference, with enough pairs that it beats its error bar, and
(2) the assumptions that effect depends on are replaced by measurements.

## What the data already forces
- **GPS error is the biggest lever** (escapes about 3x at 6 m against 3 m or better) and the sim's GPS numbers are guesses.
- **The default GPS mode costs 295 mAh/cow/day; the paper estimate for the chosen board is 39-142** (O68). The earlier
  battery pairs used the expensive mode and are not representative. The battery-saving mode gives about 154, close to paper.
- **Cows barely escape at default conditions** (containment 0.999), so a setting can't show a benefit there. Hungry herds,
  short grass and harsh weather are the conditions where fences get tested.

## Decisions
1. **Paired experiments get most of the lab's time** (55% of draws; random sims 20%). They run on the axes that matter,
   chosen by need: each axis's priority over (pairs so far + 1), so the decision axes (`sigma_m`, `gnss_mode`, `batt_mah`)
   are served three times as often as the rest until each has 12+ pairs. An axis is called when its paired difference
   is more than twice its standard error with at least 12 pairs; otherwise it stays "not shown".
2. **Pressure and worst cases in the pairs.** Grass at 30%, 60% or 100%; battery pairs run the made-up harsh weather traces
   (3 overcast days; cold, no charge) and the battery-saving GPS mode, and now record real mAh per cow-day beside the paper figure.
3. **Measure the GPS first, on a phone, now.** `tools/gps_fit.py` turns a 2-hour stationary log beside a fence into the
   sim's `[gps]` block (σ, wander time, white noise, bad spells, dropouts). It was tested on synthetic data (recovered σ 1.98
   against 2.0, τ 138 s against 120). Owner action: Q15. After it, the sigma pairs get rerun with the measured values.
4. **Then the board** (when one exists), in the order of what the lab says moves results most: collar currents (T3/T4 in
   the bench plan: sets battery size), a radio range walk (sets bases), and last the cows' response to the cue (needs animals:
   a few audio-only collars). Each measurement goes into a ranch override file; the lab reruns the pairs by itself.
5. **Not doing**: more random mixed-setting sims for effect sizes (they confound); calibration of cows from public data
   until the GPS and battery numbers are anchored (cows are the least measurable, so last).

## When is the sim "finished" for a decision?
A decision is made on sim data when: the settings it depends on have a measured or datasheet source (tagged in the ranch
file, not "INF"), at least 12 paired runs show the effect beyond twice its standard error, across both easy and harsh
conditions, and the result agrees in direction with the paper estimate where one exists. Today none of the six decisions
(GPS grade, battery size, GPS mode, warning zone, bases, pulse level) meets all four; GPS mode and the track-mode problem are
closest.
