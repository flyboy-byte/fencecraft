# Cow behaviour model, version 2

Status: design and targets written 2026-11-27, before the code. Results against the targets are in §9.

Owner (2026-11-27, #57): "take it to the extreme. First we dial cow behavior to a over engineered level". Everything
below is Claude's design (**PROPOSED**) except what is tagged **OWN**. Version 1 (three activities, one herd mood, one
"trained" number per cow) is in git history before this date; earlier comparison tables (#54) were made with it.

Evidence tags: **OWN** the owner's knowledge · **REP** reported in a study, read in full here · **REP-s** a number seen
only in a search or machine summary (check the paper before relying on it) · **INF** Claude's guess.

## 1. What the owner has said (these override studies)
- Cows arrive trained (a week in a pen). On the sound a trained cow stops; on a pulse it just turns. Cows don't bolt or
  trot.
- A cow knows nothing about the fence, only the sound and the pulse.
- A cow that is out finds her way back to the herd, unless she is far out.
- The sim exists to test the firmware and gather data to make decisions with.

## 2. How the model is built
Each cow is an individual with fixed **traits**, a changing **body**, a **memory** and the **herd around her**. Nothing
tells the herd what to do: shared rhythm comes from the sun, the weather and cows copying their neighbours.

| Layer | What it holds | Rate |
|---|---|---|
| Weather | air temperature, humidity, sun, cloud, wind, rain; season presets | 1 s |
| Forage | standing grass and quality per 10 m cell, regrowth | graze 1 s |
| Traits | mass, age, rank, boldness, sociability, ranging, heat tolerance, thirst, walking pace, friends, learning | fixed |
| Body | gut fill, appetite owed today, food still to chew, water owed, heat load, need to lie | 1 s |
| Behaviour | lie (resting or chewing), stand (idle or chewing), graze, walk, drink; bout lengths | 1 s |
| Movement | feeding stations and steps, trips to water, shade, patches, herd and bed ground | 1 s |
| Social | spacing by activity, friends, rank at water and shade, copying, following a departure | 2 s |
| Virtual fence | strength of the sound-pulse link, attention, motivation to cross, memory of places | 1 s |
| Health (optional) | a few lame cows (slow, lie more); heat (oestrus) days with extra walking | hours |
| What the collar feels | motion sensor, head movement shaking the GPS antenna, worse GPS lying down or under trees | 1 s |

### Body to behaviour (INF in form; targets below pin the totals)
- **Eating:** appetite builds all day; intake per hour depends on the grass where she stands, so thin grass means longer
  grazing. A full gut stops her. Grazing peaks after sunrise and before sunset (REP-s), measured from the actual sunrise.
- **Chewing:** eaten grass queues for rumination, mostly lying, mostly night and midday.
- **Lying:** a need that builds while upright; rain and wind cut lying (REP-s, dairy).
- **Water:** debt rises with heat and walking; mostly daytime visits (REP-s); a trough has limited places, rank decides
  who waits.
- **Heat:** temperature-humidity index and sun against her own tolerance; hot cows seek shade, stand more, graze less at
  midday and more at night (REP-s, THI above ~68).

### Copying and following
A cow weighs what cows near her are doing when she picks her next activity. A cow that sets off for water or shade can
draw others after her; older, higher-ranked and bolder cows start more moves (REP-s, graded leadership). Grazing herds
spread wider than resting ones (REP-s).

### Virtual fence
- On the sound she notices after a delay (longer head down), then stops or turns with a chance set by her learned link,
  how much she wants to cross (hunger, better grass, herd mates, water on the far side) and what neighbours just did
  (REP: most cues in group events were socially helped, Keshavarzi 2020). A later part of the rising sound gives her
  another chance.
- A pulse strengthens the link, turns her around at a walk (OWN) and leaves her wary for a while.
- She remembers places where she was cued. Memories fade, and faster when she passes one in silence, so a moved line is
  learned again.
- Individuals differ widely (REP: from fewer than 10 to over 45 cues a day in one trial; Campbell 2019).

## 3. What the collar feels (why this matters for the firmware)
| Real effect | In the sim |
|---|---|
| Grazing is stop and step, not a steady walk | feeding stations of seconds, then a few steps |
| The neck moves when the body doesn't | motion sensor and Doppler speed see head movement |
| Chewing, head shakes, flies | bursts of motion on a cow that isn't going anywhere |
| Lying covers the antenna; trees block sky | more GPS error and dropouts |

## 4. Targets, fixed before tuning
`python -m opsim.cattle.calibrate` checks A; `--fence` also checks B from full runs. A miss is reported as a miss. Changing
a target needs a dated line in §10 saying why.

### A. Behaviour (60 cows, 7 summer days, no virtual fence)
| # | Measure | Pass | Based on |
|---|---|---|---|
| A1 | Grazing, h/day | 8.3-12.5 | REP Davis 2020 (12.2-12.9, winter); REP-s Sprinkle 2021 (10.2-11.6); 8.3 USDA steers |
| A2 | Not grazing or walking (lying + standing), h/day | 9-13 | REP Davis 2020 (9.1-9.4); REP-s Sprinkle 2021 (10.3-11.4) |
| A3 | Lying, h/day | 8.5-12 | REP Wilms 2024 review (9.2); REP-s fattening bulls (11.4) |
| A4 | Lying bouts per day | 7-15 | REP Wilms 2024 (10); REP-s (9.5) |
| A5 | Median lying bout, min | 35-100 | REP-s (71) |
| A6 | Rumination, h/day | 5-9 | REP-s USDA steers (6.5) |
| A7 | Walking, h/day | 0.7-3.3 | REP-s Sprinkle 2021 (2.2-3.3) |
| A8 | Distance, km/day | 3.5-7.5 | REP Davis 2020 (5.2-6.9); REP-s Sprinkle (4.9-7.2) |
| A9 | Grazing 5-min windows moving 2.3-25 m/min, % | 80-100 | REP-s speed bands (Jornada) |
| A10 | Median 10-min step, lying / grazing / walking, m | <8 / 10-45 / >60 | REP-s Hendler 2026 (3.4 / 17 / 124) |
| A11 | Drinking visits per cow per day | 1-3.5 | INF |
| A12 | Visits between 06 and 19 h, % | 70-100 | REP-s northern Australia |
| A13 | Grazing share, dawn and dusk over midday | ≥1.5 | REP-s |
| A14 | Hot week vs mild: share of grazing done at night | higher | REP-s |
| A15 | Wet windy day vs dry: lying hours | lower | REP-s (dairy) |
| A16 | Nearest neighbour, grazing over resting | >1.1 | REP-s |
| A17 | Share of herd in the same activity class (mean) | ≥0.55 | INF (cattle synchronise) |
| A18 | Same cows walk far week after week (rank correlation) | ≥0.4 | REP-s consistent individuals |

### B. Virtual fence (full firmware, 40 cows, 7 days, 3 seeds)
| # | Measure | Pass | Based on |
|---|---|---|---|
| B1 | Pulses per warning, days 3-7, fixed fence | 0.025-0.09 | REP-s trained, grazing 0.052 |
| B2 | Warnings per cow per day, days 5-7 over days 1-2 | 0.5-1.3 (was <0.9; §10) | REP Wilms 2024: no change with days |
| B3 | Time inside the fence | ≥0.99 | REP-s (99.8 %) |
| B4 | Warnings, top tenth of cows over the median cow | ≥1.8 | REP Campbell 2019 spread |
| B5 | After a fence edge moves, warnings return to within 1.5x of before, hours | ≤96 | REP-s adapts in days |
| B7 | Pulses per warning, days 5-7 over days 1-2 (added 2026-11-27, §10) | <1.0 | REP Wilms 2024 review |
| B6 | Safety rule violations by the firmware | 0 (else a finding about the firmware, not a tuning knob) | spec |

### C. Cattle classes (written 2026-11-27, before the code; #60: all are to be supported)
Three kinds of collared animal, plus calves. `--cattle dry`, `pairs`, `yearlings`, `mixed` or counts.

| Kind | How it differs (PROPOSED) |
|---|---|
| Dry cow | ~560 kg, eats ~2 % of body mass |
| Cow with calf | ~540 kg, eats ~2.6 %, drinks much more, goes to her calf, will cross a line for it |
| Yearling | ~330 kg, bolder, bunches tighter, learns faster and forgets faster, tests the line more |
| Calf | **no collar, ever** (OWN, #61), nurses, lies in a group of calves, wanders with age, ignores the fence |

| # | Measure (summer, one class per herd) | Pass | Based on |
|---|---|---|---|
| C1 | Grazing hours, cows with calves minus dry cows | ≥0.5 | REP-s lactating cows graze longer |
| C2 | Water drunk, cows with calves over dry cows | ≥1.25 | REP-s 38-80 vs 20-60 L a day |
| C3 | Distance, cows with calves over dry cows | <1.0 | REP-s dry cows travelled further (7.3 vs 4.3 km) |
| C4 | Yearlings: grazing h/day | 7-12.5 | as A1 |
| C5 | Calf suckling bouts per day | 3-9 | REP-s 4 (older) to 9-11 (newborn) |
| C6 | Calf lying hours over cow lying hours | ≥1.0 | INF |
| C7 | Calf's median distance from her dam when not nursing, m | 2-60 | INF |
| D1 | Time inside, pairs' cows over dry cows (calves uncollared) | <1.0 | REP-s 80.6 % vs 98.5 % (Oregon fuel-break trial) |
| D2 | Time inside, pairs' cows | ≥0.80 | same trial |

### E. Real cattle (PROPOSED by Claude, 2026-11-27, written before any fitting; the "good enough" gate)
Real: USDA CPER steers, `opsim.cattle.realdata` (5-min fixes, steps over 450 m dropped). Fit on TRM (11,695
animal-days), then score once on CARM (5,858), which the fit never saw. Sim: yearlings, 40 head, 7 days, 3 seeds, sampled
like the collars. **The cow is good enough when every row passes on CARM for all 3 seeds.** Failing on CARM after passing
on TRM means overfit: change the model, not the target.

| # | Measure | Real TRM / CARM | Pass band |
|---|---|---|---|
| E1 | Distance km/day, median | 6.28 / 6.45 | within ±15 % of real |
| E2 | Distance, 10th-90th percentile | (see real_*.json) | sim p10 and p90 each within ±25 % |
| E3 | Grazing h/day, median | 9.42 / 9.38 | within ±1.0 h |
| E4 | 5-min step while grazing, m, median | 28.1 / 25.2 | within ±25 % |
| E5 | 5-min step while resting, m, median | 2.0 / 2.2 | 1-4 m (mostly GPS error) |
| E6 | Spread between animals (CV of km/day) | 0.19 / 0.20 | 0.12-0.30 |
| E7 | Same animals walk far (rank corr.) | 0.82 / 0.58 | ≥0.4 (the two halves disagree, so loose) |
| E8 | Grazing share by hour vs real | — | correlation ≥0.8, after shifting sim solar hours to MDT |

Caveat: CPER pastures are far larger than the sim's 24 ha, which can cap distance. If E1 fails low only because the cows
hit the edge, run the sim on a CPER-sized pasture rather than tuning walking up.

### F. Breeding states (PROPOSED by Claude, 2026-11-27, #62; from paper figures, no open data yet)
Each cow a yearling or older gets a breeding state: open -> in heat (about 18 h every 21 days until bred) -> pregnant
-> close to calving (last 2 weeks) -> calving day -> fresh (calf hidden for 1-3 days) -> pair. Why it matters: these
are what a rancher wants from collars (heat and calving alerts), they are the times a cow is most likely to cross a
fence or wander, and the demo gets events worth watching. The engine gets two new alerts to test against sim truth:
"may be in heat" and "may be calving".

| # | Measure | Pass band | Source |
|---|---|---|---|
| F1 | Heat: walking over her own usual, same hours | 2-4x | REP (pedometer heat studies; ear-tag study, CSIRO) |
| F2 | Heat: lying hours that day over her usual | 0.6-0.9 | REP |
| F3 | Calving day: distance to nearest herdmate over her usual | ≥2x | REP-s (GNSS calving study, 57 cows) |
| F4 | Calving day: grazing hours over her usual | 0.4-0.8 | REP (calving indicator review) |
| F5 | Fresh cow: hours a day within 50 m of the hidden calf, days 1-2 | ≥16 | INF |
| F6 | Engine "may be calving" alert: share of calvings flagged within 24 h | ≥0.7, false alerts ≤1 per 100 cow-days | INF (what a rancher would put up with) |
| F7 | Engine "may be in heat" alert: share of heats flagged | ≥0.6, false ≤1 per 100 cow-days | INF |

Real data to replace F1-F5 if an author shares it: docs/history/audits/cow-audit-2026-11-27.md §3.
How the engine should flag them (same idea as Halter's): each cow against her own last 7-14 days, her herd today, and
the time of day. ~~From the ACTIVITY frame the collar already sends; no new firmware~~ Corrected 2026-11-28: the ACTIVITY
frame (rest/graze/walk minutes, motion index) is in the protocol but nothing builds or reads it, so this needs new
firmware and engine work, or alerts that work from positions. Halter and Monil also use rumination; our collar does not report chewing yet. Makers' feature list:
docs/research/ref/virtual-fence-collars.md (breeding section).

### G. Fence learning against outside numbers (PROPOSED by Claude, 2026-11-27)
- **Norway Nofence set** (DataverseNO doi:10.18710/TUCMOJ; 125 cattle, 4 herds, raw GPS + code, open). Site refuses
  scripts (403), so download in a browser into `runs/data/nofence-no/`. Use: GPS error under trees (our GpsModel) and
  how often collared cattle end up outside.
- **Warnings per cow per day over time**: the virtual-fence review (PMC11088281) pooled per-day audio and pulse counts
  across studies. Read its figures into a curve and score B2 (warnings fall over a week) against it.
- **Hot-wire baseline**: naive cattle on a new electric fence take most shocks on day 1, none more than 3 (review,
  agriculture.gov.au). Cattle that know a hot wire learn a virtual fence faster. Add a "knows hot wire" trait
  (starting sound-pulse link) and check: hot-wire-wise cows reach day-3 warning rates by day 2.
- **G1 (PROPOSED by Claude, 2026-11-27, before fence tuning):** in the static B runs, use of the 25 m strip inside the
  virtual east edge over that strip's share of the paddock: 0.3-1.5. Real steers by a physical fence: 1.37 (CPER, 34
  pastures, `realdata fence`); virtual fences are reported to leave the strip nearest the line under-used (Lomax 2019,
  qualitative, via Wilms 2024), so the band runs lower than the physical fence but not to an empty strip.
- **Regular hot wire / physical fences** (searched 2026-11-27): no open contact logs for plain electric fences found.
  Leads: German heifers, virtual vs electric wire, zone-by-zone use near the line, 0.5 ha paddocks
  ([ScienceDirect S1751731126000674](https://www.sciencedirect.com/science/article/pii/S1751731126000674)); virtual vs
  electric tape, paddock use ([PMC6927273](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6927273/)). Paper numbers only.
  **Data already on disk:** the CPER steers are in fenced pastures (`Pasture` column). Pasture edges can be traced from
  all fixes in a pasture, giving how real cattle use a real fence line (time within 10/25/50 m of the edge, how long they
  walk along it). That is the physical-fence baseline the virtual fence should match or beat.

## 5. Not modelled
Bulls, slope and terrain, flies as a herd driver, predators and startles, weight gain and
reproduction beyond oestrus days, calving, weaning, sheep (the species switch changes only collar limits). Each is a candidate for later.

## 6. For the owner to correct
Anything in §2 that looks wrong from the saddle. Questions that would change the model: how the real water looks (one tank, several)? how a herd actually goes to water?

## 7. What a run must report for decisions
Per setting: warnings and pulses per cow per day (and how fast they fall), cows at the daily cap, escapes and how long
out, time to settle after a strip move, cows that never learn. Battery and radio numbers stay in the summary for the
firmware.

## 8. Changes to the safety checker
- 2026-11-26: "pulse on a standing cow" was mean speed under 0.1 m/s over 10 s, which counted stop-go grazing as
  standing. Now: no body movement at all for 10 s.

## 9. Results
**Latest (2026-12-02, after the audit fixes: walls C2, missed-beep learning C3), seed 1, `calibrate --fence`:**
23 of 28 pass. Misses: A2 lying + standing 13.8 h (9-13), A4 lying bouts 6.44 (7-15), B2 warnings late/early 1.82
(0.5-1.3; was 2.29), B4 top tenth over median 1.43 (≥ 1.8), G1 use of the 25 m strip 0.153 (0.3-1.5). Passes include
B1 pulses per warning 0.0465, B3 time inside 1.0, B6 no safety violations. Output: `runs/rescore-2026-12-02/` (not in
git). The older tables below are history, kept for comparison.

**Seeds 2 and 3 (2026-12-02, after the radio sim's downlink interference, F28 R2):** 23 of 28 pass on each, the same
five misses.

| Measure | Band | Seed 2 | Seed 3 |
|---|---|---|---|
| A2 lying + standing h/day | 9-13 | 13.5 | 13.8 |
| A4 lying bouts/day | 7-15 | 6.01 | 6.61 |
| B2 warnings, days 5-7 over days 1-2 | 0.5-1.3 | 2.08 | 2.08 |
| B4 top tenth of cows over the median | ≥ 1.8 | 1.38 | 1.38 |
| G1 use of the 25 m strip | 0.3-1.5 | 0.151 | 0.151 |

`--seed` changes only the behaviour runs (A). The fence runs (B, G) always use their own seeds 1-3, so they read the
same under seeds 2 and 3; seed 1's older B2 of 1.82 was on code before F28 R2.

### A. Behaviour, 2026-11-27, commit 50c87e8 (before the cattle classes), 60 cows, seed 1: 20 of 20 pass
| # | Measure | Result | Pass if | |
|---|---|---|---|---|
| A1 | Grazing h/day | 10.2 | 8.3-12.5 | pass |
| A2 | Lying + standing h/day | 12.7 | 9-13 | pass |
| A3 | Lying h/day | 10.4 | 8.5-12 | pass |
| A4 | Lying bouts/day | 9.09 | 7-15 | pass |
| A5 | Median lying bout, min | 53.9 | 35-100 | pass |
| A6 | Rumination h/day | 6.75 | 5-9 | pass |
| A7 | Walking h/day | 0.955 | 0.7-3.3 | pass |
| A8 | Distance km/day | 5.58 | 3.5-7.5 | pass |
| A9 | Grazing windows at 2.3-25 m/min, % | 83.1 | 80-100 | pass |
| A10a | 10-min step lying, m | 0 | 0-8 | pass |
| A10b | 10-min step grazing, m | 28.3 | 10-45 | pass |
| A10c | 10-min step walking, m | 235 | ≥ 60 | pass |
| A11 | Drinking visits/day | 2.58 | 1-3.5 | pass |
| A12 | Visits 06-19 h, % | 100 | 70-100 | pass |
| A13 | Grazing, dawn+dusk over midday | 1.98 | ≥ 1.5 | pass |
| A14 | Night share of grazing, hot (mild: 0.43) | 0.502 | 0.434-1 | pass |
| A15 | Lying h, wet and windy (mild: 10.4) | 7.97 | 0-10.4 | pass |
| A16 | Nearest neighbour, grazing / resting | 1.48 | ≥ 1.1 | pass |
| A17 | Herd in the same activity | 0.658 | 0.55-1 | pass |
| A18 | Distance rank repeats | 0.683 | 0.4-1 | pass |

Read with care: the model's guessed numbers were tuned against these targets using short runs of **the same seed**, so
this shows the model can meet them, not that it predicts cattle. Other seeds are not run yet. Several targets rest on
numbers seen only in summaries (REP-s). A10a is 0 because a resting cow in the sim doesn't move at all.

### B. Virtual fence, 2026-11-27, commit 50c87e8, 40 dry cows, 7 days, 3 seeds: 4 of 6 pass
| # | Measure | Result | Pass if | |
|---|---|---|---|---|
| B1 | Pulses per warning, days 3-7 | 0.0524 | 0.025-0.09 | pass |
| B2 | Warnings, days 5-7 over days 1-2 | 2.01 | 0-0.9 | **MISS** |
| B3 | Time inside the fence | 1 | 0.99-1 | pass |
| B4 | Top tenth of cows over the median | 1.58 | ≥ 1.8 | **MISS** |
| B5 | Hours to settle after a move, median (2 of 9 not settled) | 23 | 0-96 | pass |
| B6 | Safety rule violations | 0 | 0-0 | pass |

- **B2 misses badly:** on a fence that never moves, warnings about doubled over the week (1.6x to 2.5x by seed) where
  studies report fewer approaches. Most warnings came from grazing and walks to a better patch. Guess, not tested: the
  paddock grazes down while the grass outside stays tall, so the pull outward grows faster than the cows' memory.
- **B4 misses:** cows differ less than in the one trial it is based on.

### A after the fit (2026-11-27, fitted defaults, seed 1): 15 of 20
Misses A2, A4, A8, A11, A14; see [cow-fitting.md](cow-fitting.md) "Side effects". The 20 of 20 below is for the
cows before the fit.

### B and G1 after the fit (2026-11-27, fitted cows, 40 dry cows, 7 days, 3 seeds): 5 of 8
B1 0.055 pass; **B2 2.29 miss** (warnings still roughly double over a week; band now 0.5-1.3); B3 1.0 pass; **B4 1.46
miss**; B5 11 h pass (1 of 9 moves not settled); B6 0 pass; B7 0.99 pass (only just); **G1 0.11 miss**: the fitted
cows almost never use the 25 m strip inside the virtual line, where real steers by a real fence use it 1.37x its area.
Safe to show (no violations, everyone inside); the fence fit is the next modelling job.

### E. Real cattle, 2026-11-27, fitted on TRM, scored once on CARM: 6 of 9 pass
Full table, the attempt log and how to redo it: [cow-fitting.md](cow-fitting.md). Misses: E2 (long walking days too
short), E5 (resting step 4.06 m vs band 1-4; GPS error), E8 (hour pattern 0.78 vs 0.8).

### C and D (cattle classes)
Not scored yet. One-day trials suggest C3 (cows with calves walk less than dry cows) will miss.

## 10. Changes to targets
- **2026-11-27, B2 and new B7 (PROPOSED by Claude, before any fence tuning).** B2 said warnings on a fixed fence should
  fall (days 5-7 over days 1-2 < 0.9), from single studies. The pooled review (Wilms 2024, J Anim Sci skae108, 13
  studies, mean 20.8 d) found audio counts did **not** change with days in training (F14,52 = 0.6, P = 0.83); what
  falls is pulses per warning (F14,52 = 2.8, P = 0.0014). So: B2 becomes "roughly flat": 0.5-1.3 (the sim's 2.0
  still fails it). New B7: pulses per warning, days 5-7 over days 1-2, < 1.0. Why the change is not retuning past a
  gate: it was made on outside evidence before any fence setting was changed, and the old miss still fails the new band.

## Sources
- REP: [Davis et al. 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7754230/) ·
  [Keshavarzi et al. 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7554306/) ·
  [Campbell et al. 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6356224/) ·
  [Wilms et al. 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11088281/)
- REP-s: [Sprinkle et al. 2021](https://academic.oup.com/tas/article/5/2/txab063/6213910) ·
  [Hendler et al. 2026](https://link.springer.com/article/10.1186/s13717-026-00674-9) ·
  [Jornada GPS speed bands](https://jornada.nmsu.edu/files/bibliography/21-053.pdf) ·
  [virtual fence over years](https://pubmed.ncbi.nlm.nih.gov/40185024/) ·
  [Campbell 2018](https://www.sciencedirect.com/science/article/abs/pii/S0168159117303295) ·
  [graded leadership](https://www.sciencedirect.com/science/article/abs/pii/S0003347210000412) ·
  [water points, RFID](https://www.sciencedirect.com/science/article/abs/pii/S0168169918306707) ·
  [simulated wind and rain](https://www.researchgate.net/publication/263077739) ·
  [consistent grazing individuals](https://sciencedirect.com/science/article/pii/S0168159124000248) ·
  [calf behaviour review](https://doi.org/10.3390/ani11082446) ·
  [suckling frequency](https://www.frontiersin.org/journals/veterinary-science/articles/10.3389/fvets.2025.1617158/full) ·
  [fuel-break trial with uncollared calves](https://www.sciencedaily.com/releases/2022/09/220927102342.htm) ·
  [dry vs lactating travel](https://www.researchgate.net/publication/11877644)
- **2026-12-04, F8 fit rule (PROPOSED by Claude, written before any F8 run).** Targets unchanged (B2 0.5-1.3, B4 ≥ 1.8,
  G1 0.3-1.5, and every other B row must still pass). Settings tried: only the fence-learning ones (`memory_avoid`,
  `memory_half_life_d`, `memory_radius_m`, `assoc_sd`, `weak_share`). Fit on fence seeds 4-6
  (`calibrate --fence --skip-behaviour --fence-seeds 4 5 6 --cow ...`), pick one winner, then score it **once** on
  seeds 1-3. If it fails there, that result is reported as is; no second pick on 1-3. A winner also needs the
  behaviour rows (A) no worse than today's.
