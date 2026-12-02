# Fitting the cows to real cattle (as built, 2026-11-27)

The owner, 2026-11-27: "It's data and we need to train and make our cows actually follow data." This doc says how
the sim cows were fitted to real GPS collars, how good they are now, how to do it again, and when it is worth redoing.
The targets themselves are in [cow-model.md](cow-model.md) §4E (written before fitting); the cows' design is in the
rest of that doc.

## How good the cows are now
Scored once, after fitting, on steers the fitting never saw (CARM). Yearlings, 40 head, 7 days, 3 seeds pooled, on a
CPER-sized pasture (1160 × 1160 m, 135 ha) at CPER's latitude in "plains" weather. Commit: the one that adds this doc.

| # | Measure | Real CARM | Sim | Band | |
|---|---|---|---|---|---|
| E1 | Distance, km/day, median | 6.45 | 5.57 | ±15 % | pass |
| E2 | Distance, 10th-90th percentile, km/day | 4.3-9.3 | 4.5-6.8 | each ±25 % | **miss** (long days too short) |
| E3 | Grazing, h/day, median | 9.38 | 9.75 | ±1 h | pass |
| E4 | 5-min step while grazing, m | 25.2 | 28.3 | ±25 % | pass |
| E5 | 5-min step while resting, m | 2.2 | 4.06 | 1-4 | **miss** (by 0.06; GPS error, see below) |
| E6 | Spread between animals (CV of km/day) | 0.20 | 0.12 | 0.12-0.30 | pass, at the edge |
| E7 | Same animals walk far (rank correlation) | 0.58 | 0.66 | ≥0.4 | pass |
| E8 | Grazing by hour, correlation with real | – | 0.78 | ≥0.8 | **miss** (by 0.02) |

**6 of 9: the gate in §4E is not passed.** On TRM (the fitting set) it was 7 of 9. Before fitting, the default cows
passed about 4 of 9 and grazed through the night.

Grazing share by local clock hour, 00 to 23 (real CARM / sim):
```
real 13 15  9  3  2 28 70 79 67 52 39 34 39 46 47 42 39 53 71 77 63 27  7  8
sim   2  7 10 12 12 35 94 74 94 92 83 49 18 15 26 55 60 58 58 58 46 12  4  2
```
What is still wrong, in order of size:
1. **Late morning and midday:** sim cows keep grazing hard to about 10:00 then nearly stop 12:00-14:00; real steers
   taper to ~40 % and hold it through the afternoon.
2. **Dusk peak too low** (58 % vs 77 %).
3. **Long walking days missing:** real steers have days of 9+ km; the sim's longest are ~7. Real "not grazing"
   distance is 2.2-2.9 km/day against the sim's 1.75: real steers travel more between grazing bouts.
4. **E5 is the GPS, not the cows:** a still sim cow's fixes wander ~4 m between fixes; CPER collars ~2 m. Our GPS
   model is meant to be our collar, so this row may need its band changed rather than the cows (owner's call).

Is this good enough? That is the owner's call, not this doc's. The fence and alert work can use these cows; the three
misses above are small next to where the cows started.

## What was done, in order (attempt log)
| # | Attempt | Result |
|---|---|---|
| 1 | Measured the real steers (`realdata summary`) | 17,553 animal-days, 461 steers. Bug: 40-58 km "days" from herd moves and GPS jumps. Fix: drop 5-min steps over 450 m. After: TRM and CARM agree on everything but E7 |
| 2 | First sim comparison, defaults | 4.1 km/day vs 6.4; animals too alike (0.08 vs 0.20); **grazing ~45 % every hour, day and night** |
| 3 | Fit tool (`opsim.cattle.fit`): many settings in parallel, 5 s steps, 3-day runs | Rounds of ~2 min. Found: pasture too small and water too close cap walking; no slow vs fast grazers; night grazing too strong; dawn bout before sunrise |
| 4 | Sim moved to CPER's latitude, a 135 ha pasture, Colorado weather | Fair comparison of sunrise, sunset and distances |
| 5 | Best short-run fit: 7 of 8 | **Fell apart at full detail** (1 s steps, full week): E8 0.81 → 0.35 |
| 6 | Tested step size against run length | **Bug: the cows' timers counted steps, not seconds**, so at 5 s steps they checked for water, following and getting up 5× less often; grazing steps also overshot. Fixed (`Herd.due`). 1 s and 5 s now agree closely |
| 7 | Measured how noisy the hour pattern is in real data | One real herd-week matches the overall pattern at 0.85 median (10th percentile 0.69). One sim herd over 3 days is far noisier, so fitting moved to **full weeks, 3 seeds pooled** |
| 8 | Refit with week-long pooled runs | 8 of 9 except hours: sim grazed 02-05 and stopped mid-afternoon |
| 9 | Afternoon bout; hunger no longer wakes cows at night | Night fixed (2-12 % vs real 4-20 %); E8 0.74 on TRM |
| 10 | Two finalists scored on TRM, then once on CARM | Chose the first (better on both). CARM: 6 of 9 (table above) |
| 11 | Made the winner the defaults (`params.py`, each line says `fit 2026-11-27 (was ...)`) | Behaviour targets A re-checked: see "Side effects" |

Settings changed by the 2026-11-27 fit (old → new; two were changed again later: `thirst_trip_l` is now 19 and
`night_makeup` 0.3, see below and `params.py`): `step_mps` 0.3 → 0.4, `station_s` 12 → 9, `station_sd` 0 → 0.4 (new: slow
and fast grazers), `copy_drive` 1.6 → 2.2, `thirst_trip_l` 20 → 12, `water_range_m` 280 → 500 (was fixed in code),
`patch_try` 0.06 → 0.15, `graze_dawn` 1.0 → 1.5, `graze_dusk` 1.15 → 1.6, `graze_noon` 0.35 → 0.7,
`graze_afternoon` 0 → 0.5 (new), `graze_midnight` 0.18 → 0, `dawn_after_h` 1.5 → 2.5, `dusk_before_h` 1.3 → 0.5,
`night_graze` 0.6 → 0.2, `night_makeup` 0.3 → 0, `starve_owed` 3.5 → 5.

## Side effects
The fit changes every cow, not only yearlings in Colorado. Re-run after making it the default:
- **Cow tests: 5 of 5** after two fixes the fit exposed. A far-out cow walked or grazed back to the herd from any
  distance (the owner's rule: she doesn't find her own way back); walks and grazing no longer steer to a herd more than
  `far_from_herd_m` away. The far-out test now runs on a mild day (on a hot one she can walk to a shade tree that sits
  near the herd).
- **Behaviour targets A (dry cows, New Mexico summer, seed 1): 15 of 20, was 20 of 20.** Misses: A2 resting 13.5 h
  (band 9-13), A4 lying bouts 5.3 (7-15), A8 distance 7.6 km (3.5-7.5), A11 drinking visits 4.6 (1-3.5, a guess),
  A14 night share of grazing in heat 0.06 (should rise above the mild day's 0.23).
  Reading: the steers pulled night grazing, drink size and walking toward Colorado yearlings; A is dry cows in New
  Mexico heat. A14 is the real loss: hot cattle do shift grazing into the night, and the fit removed the path for it
  (`night_makeup`). The fix is probably to tie night grazing to heat rather than set it flat, then re-check E and A
  together; not done.
- **Fence targets B and G1 not re-run yet**; next step.

## Also measured: how real cattle use a real fence
`realdata fence` traces each CPER pasture's fence from the steers' own fixes (34 clean pasture-years, median 135 ha)
and measures time near it. Steers spend 3 % of fixes within 10 m, 11 % within 25 m, 20 % within 50 m; within 25 m
that is 1.37× what an even spread over the pasture would give (cattle walk fence lines). Target G1 in
[cow-model.md](cow-model.md) compares the virtual fence with this.

## How to do it again
Data (public domain, git-ignored) in `runs/data/cper/`: `CARM.csv` (ndownloader.figshare.com/files/44532044) and
`TRM.csv` (files/44532056); dictionary files/44532071.
```sh
P=".venv/bin/python -m"
# 1. Real measures, per group (about 2 min each)
$P opsim.cattle.realdata summary runs/data/cper/TRM.csv --out runs/data/cper/real_trm.json
$P opsim.cattle.realdata summary runs/data/cper/CARM.csv --out runs/data/cper/real_carm.json
$P opsim.cattle.realdata fence runs/data/cper/CARM.csv runs/data/cper/TRM.csv
# 2. Fit on TRM: each --try is a set of cow settings; runs go in parallel (3 seeds x 7 days, 5 s steps; ~10 min
#    for 4 tries on 12 cores). Prints each E row with ! on a miss, km split, and grazing by hour against real.
$P opsim.cattle.fit --real runs/data/cper/real_trm.json --try "" --try "step_mps=0.45"
# 3. Score the winner ONCE on CARM. Don't tune on CARM; if it fails there, change the model, not the target.
$P opsim.cattle.fit --real runs/data/cper/real_carm.json --try "<winner>"
# 4. Make it the default in sim/opsim/cattle/params.py, then re-check:
$P opsim.cattle.calibrate                 # behaviour targets A
$P opsim.cattle.calibrate --fence --skip-behaviour   # fence targets B, G1 (full firmware, ~15 min)
.venv/bin/python -m pytest -q tests/test_world.py
```
Rules that kept this honest: targets written before fitting (§4E); fit on one group, score once on the other;
changes to a target only with outside evidence and a dated note in [cow-model.md](cow-model.md) §10.

Lessons:
- **Check the step size can't change behaviour** before trusting fast runs (attempt 6). Any timer or chance must run
  on seconds (`Herd.due`), never on step counts.
- **Pool enough herd-weeks** before judging a daily pattern (attempt 7); one herd for 3 days is mostly noise.
- **Clean the real data first** (attempt 1): herd moves and GPS jumps look like 50 km days.

## When to redo it
Re-run steps 2-4 when any of these happens:
- The cow model changes in `behaviour.py`, `movement.py` or `herd.py` (not just a setting): rerun 4 at least; if
  E rows move, refit.
- A new real dataset arrives (Norway Nofence set, cow-calf data, the owner's own collars): add a loader beside
  `load_cper` and fit to the closest match; the owner's own cattle beat any study.
- The demo or the fence work shows cows doing something no real cow does.
- Before claiming numbers from the sim (alert rates, battery, fence performance) to anyone outside.

Not needed when only the firmware, engine or app change; the cows don't depend on them.

## What's next
1. Re-run the fence targets (B1-B7, G1) on the fitted cows; fit the fence the same way (owner, 2026-11-27: "dial the
   whole fencing gambit in the same way").
2. Optional, owner's call: one more round on the three misses above.
3. Breeding states (#62, §4F), then the demo.

## 2026-11-30: night make-up tied to heat (R, A14)
Night make-up grazing now scales with the day's remembered heat (`heat_load`, ~8 h memory; full at
`makeup_heat_load` 0.5) and `night_makeup` is back to 0.3. Experiment, 30 dry cows, seed 1, 2 scored days
(`calibrate.observe`):

| Setting | Hot: night share / graze h | Mild: night share / graze h |
|---|---|---|
| before (makeup 0) | 0.065 / 6.3 | 0.126 / 8.8 |
| flat makeup 0.3 | 0.463 / 8.7 | 0.348 / 8.8 |
| **heat-gated 0.3 (adopted)** | **0.469 / 8.6** | **0.188 / 8.2** |

A14 (hot share above mild) now passes in this run; hot cows no longer underfeed.

**Full A/C re-score (2026-12-01, seeds 1-3, 60 adults, 7 days): 68/81, baseline 65/81.** A14 passes on every seed
(0.40-0.44); C3 fixed on seed 1; one regression: A8 daily distance on seed 2, 7.31 -> 7.84 km (band 3.5-7.5), the
extra night grazing adds walking. Results: `runs/score/nightmakeup-d8e6d9d/score.md`. E (CPER) not re-run yet.

## 2026-12-01: fewer, bigger water trips (R, A8 + A11)
Hypothesis: cows walked too far (A8 7.2-7.8 km/day, band 3.5-7.5) partly because they went to water too often (A11
4.6-4.9 visits/day, band 1-3.5); the 2026-11-27 fit had cut `thirst_trip_l` from 20 to 12 L. Pre-set test: adopt a
value only if A8 and A11 improve and nothing that passed turns into a real regression.

| `thirst_trip_l` | Passes (A/C, seeds 1-3) | A8 km/day | A11 visits/day | New misses |
|---|---|---|---|---|
| 12 (before) | 68/81 | 7.66 / 7.84 / 7.22 | 4.56 / 4.92 / 4.77 | — |
| 16 | 70/81 | 7.44 / 7.53 / 6.85 | 3.07 / 3.45 / 3.37 | A3 seed 3 (12.44 h lying), C3 seed 1 |
| **19 (adopted)** | **72/81** | 6.95 / 7.25 / 6.65 | 2.80 / 2.91 / 3.02 | C3 seed 1: 0.98 -> 1.13 |

C3 (cows with calves walk less than dry ones, ratio < 1.0) was 0.98 / 1.07 / 1.07 before: a coin-flip pass on seed
1, not a working behaviour; calves don't slow their mothers yet (next C item). Results: `runs/score/thirst16/`,
`runs/score/thirst19/` (run with `--cow thirst_trip_l=…` before the default changed). E (CPER) not re-run.
Still missing every seed: A2 rest 13+ h, A4 lying bouts 5-6/day, C3.
