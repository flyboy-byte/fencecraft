# Cow behaviour expansion plan (2026-11-27)

**2026-11-30:** the current cow-development work packet is [cow-development.md](cow-development.md), for the
independent simulator (#96) and natural movement (#97). ROADMAP.md holds the order (#102). The earlier plan below
is retained as history and a list of dataset/feature leads; its firmware-first order is superseded where it conflicts.

Status: **PROPOSED** (Claude), written at the owner's request: "a cow behavior expansion plan. And how to get there."
Plan only. Nothing here is coded, no target is changed, and no rule is touched. The owner can come back to it later.
Builds on #57 (take cow behaviour to an over-engineered level), #58 (full ranch sim, public demo), #60 (all cattle
classes) and #62 (breeding states, PROPOSED). Design and targets so far: [cow-model.md](../../../sim/docs/cow-model.md); how the fit was done:
[cow-fitting.md](../../../sim/docs/cow-fitting.md). No new web research was done for this plan; every number comes from those docs and
`docs/history/audits/cow-audit-2026-11-27.md`.

## 1. Where the cows are now (checked in the repo, 2026-11-27)
| Area | State | Evidence |
|---|---|---|
| Yearling steers vs real CPER collars | 6 of 9 on held-out steers (was about 4, grazing all night) | cow-fitting.md |
| Dry cows, New Mexico summer (target set A) | 15 of 20 after the fit, was 20 of 20 before it | cow-model.md §9 |
| Fence learning (B1-B7, G1) | Fitted cows (2026-11-27): 5 of 8, 0 violations, 100 % inside; misses B2 2.29, B4 1.46, G1 0.11 | cow-model.md §9 |
| Cattle classes (C, D) | code exists (`classes.py`, `calves.py`); **not scored**; C3 expected to miss | cow-model.md §9 |
| Breeding states (F) | targets written; only a minimal heat-day walking bump in code; no alerts | cow-model.md §4F, #62 |
| Terrain, slope, bulls, predators, weaning, sheep | not modelled; flies are only head-shake bursts | cow-model.md §5, `params.py` |
| Real data used | one source: Colorado yearling steers (CPER, 5-min fixes) | cow-audit §3 |

Two facts shape the plan. The cows were fitted on one kind of animal in one place, while the ranch is cows and calves
in Texas and New Mexico. And the fence result that matters most (B2) has not been re-tested since the fit.

## 2. Principles (from what already worked)
1. **Targets before code**, written down with their source, and changed only with outside evidence and a dated line in
   cow-model.md §10.
2. **Fit on one group, score once on another** (TRM then CARM). A new dataset gets the same split.
3. **Check step size** (1 s vs 5 s) after any model change; all timers on seconds.
4. **Pool seeds and weeks** before judging a daily pattern.
5. **Do not tune the model to make the fence look good.** A fence result is only worth reading if the cows behind it
   passed their own gate first.
6. **Owner's own cattle beat any study** (cow-fitting.md "When to redo it"). Every phase below has a slot for his data.

## 3. The expansion, in order
Each item says what is added, why it matters for the project, the evidence that would pin it, and how to know it is done.
Effort is a rough size only (S: a day or less, M: a few days, L: a week or more).

### Phase 0: close what is open (before anything new)
| # | Item | Why | Done when | Effort |
|---|---|---|---|---|
| 0.1 | Find out why the fit dropped dry cows to 15 of 20 (misses A2, A4, A8, A11, A14) | The fit changed every cow, not only Colorado yearlings; the ranch is dry cows and pairs | Either 20 of 20 again, or each miss is explained and the target changed with a dated reason | M |
| 0.2 | Score classes C and D with the fitted settings | Pairs are most of a real herd; they have never been scored | Table in cow-model.md §9C/D, misses listed | S |
| 0.3 | ~~Run fence B1-B7 and G1 on the fitted cows~~ DONE 2026-11-27 (5 of 8); still to do: explain B2 | The fence is the product; B2 missing means the sim may teach the wrong lessons | Results in §9B; B2 either passes or its cause is found | M |
| 0.4 | Decide the E5 row: move the band or fix the sim GPS model | The sim GPS wanders about 4 m on a still cow; CPER collars about 2 m | Owner's call, recorded in decisions.md | S |
| 0.5 | Midday taper, dusk peak, long walking days (E2, E8) | The three known misses | E rows pass on CARM, with 0.1 not worse | M |

### Phase 1: the fence-relevant behaviours
These change what the fence has to cope with. Highest value for the firmware work.
| # | Item | Why | Evidence to pin it | Effort |
|---|---|---|---|---|
| 1.1 | **Outside-grass pull** (the B2 guess: paddock grazes down while the far side stays tall, so the pull outward grows faster than the cows' memory) | Likely cause of warnings doubling over a week; real studies report them flat | Wilms 2024 pooled review (already in repo); test by switching the pull off and seeing whether B2 moves | M |
| 1.2 | **Hot-wire-wise trait** (starting sound-pulse link) | Cattle that know an electric fence learn a virtual one faster (cow-model §4G) | Review in §4G; check day-3 rates reached by day 2 | S |
| 1.3 | **Physical-fence baseline** from CPER pastures (strip use near a real fence: 1.37 in G1) | Gives the virtual fence something to match or beat | `realdata fence` (already built) | S |
| 1.4 | **Terrain and slope**: cost of climbing, cows keep to flats, shade and water on high or low ground | Real ranches are not flat; fence lines on slopes change how cows meet them; moves the map from toy to ranch | A Texas/NM ranch's real elevation grid (owner site); published slope-use for cattle (not yet gathered) | L |
| 1.5 | **Startle events**, only with the owner's OK (his rule: sim cows are trained, don't bolt or trot) (a vehicle, a dog, thunder): rare, herd-wide, quick | The owner says cows do not bolt or trot, but real herds do get spooked; a fence has to survive it, and it is the usual cause of breakouts | Owner's saddle knowledge first; then literature (not gathered) | M |

### Phase 2: classes and breeding
| # | Item | Why | Evidence to pin it | Effort |
|---|---|---|---|---|
| 2.1 | Make C1-C7 and D1-D2 pass or explain the misses | Pairs behave differently (more water, stay near calves, cross a line for a calf); fence rules must work for them | Targets already written; ask USDA ARS for the cow-calf GPS study (cow-audit §3 leads) | M |
| 2.2 | Breeding states, heat, close-to-calving, calving, fresh (#62) | These are what a rancher wants from collars: heat and calving alerts; also the times a cow wanders | F1-F5 from papers now; real data if an author shares it | L |
| 2.3 | Engine alerts "may be in heat" and "may be calving", scored against sim truth | Turns the sim into a test bed for a feature people pay for | F6-F7 (share flagged, false alerts per 100 cow-days) | M |
| 2.4 | Weaning (calves removed, cows walk and call) | A real ranch event; large behaviour change for a week | Not gathered | M |

### Phase 3: environment and herd structure
| # | Item | Why | Evidence | Effort |
|---|---|---|---|---|
| 3.1 | Weather extremes: heat waves, cold snaps, mud, drought-thin grass | Texas/NM summers; behaviour shifts a lot with temperature-humidity index | Current weather module; REP-s THI above about 68 | M |
| 3.2 | Real forage layout: patches, brush, water points, shade | Where cows go is mostly where the grass and water are | Owner's own pasture maps | M |
| 3.3 | Bulls: separate rank, roam more, break fences | A real fence-failure case | Not gathered | M |
| 3.4 | Predators (coyotes at calving), flies as a herd driver | Real, but second-order for the fence | Not gathered | S-M |
| 3.5 | Herd splitting and rejoining; subgroups with leaders | Groups of 5-10 dominate real grazing; matters for who gets the collar | Movebank herd data (cow-audit §3) | M |

### Phase 4: other animals
Sheep come later (owner, 2026-11-28, #73: more data to hand on cows).

| # | Item | Why | Evidence | Effort |
|---|---|---|---|---|
| 4.1 | **Sheep as a real species** (smaller flock distances, tighter bunching, flee response, different learning) | The product is for sheep and cattle; today the species switch only changes collar limits, so any sheep claim is unsupported | Essex upland sheep set (about 100 Nofence collars, cow-audit §3); the 2025 sheep trial in `pulse-stage-evidence-scope.md` | L |
| 4.2 | Goats and others | Only if asked | none | - |

## 4. How to get there

### Data to get (cheapest first)
1. **Owner's own cattle.** Even a few collars on his own animals for a week, or his own pasture map and water layout,
   would beat every study below. Record what he sees from the saddle ("how does the herd go to water?"), which
   cow-model.md §6 already asks.
2. **Open datasets listed in the audit** (not yet downloaded): Moonitor steers (cross-check), Essex sheep, Movebank
   Cameroon zebu herds (herd synchrony), Norway Nofence set (GPS error and escapes, needs a browser download).
3. **Datasets to ask for**: USDA ARS cow-calf GPS study (best match for 2.1), Las Cruces Raramuri Criollo pairs
   (New Mexico), GNSS calving study authors (2.2), CSIRO ear-tag heat study (2.2). Ask only after the owner agrees.
4. **Terrain**: a public elevation grid for the first ranch's site (not yet looked up).

### The loop for each item
1. Write the targets and their sources in cow-model.md before touching code.
2. Add a loader beside `load_cper` if there is a dataset; keep a small public-domain sample in `tests/fixtures/`.
3. Make the change in `behaviour.py`, `movement.py` or `herd.py`.
4. Re-run: cow tests, behaviour targets A, class targets C/D, E on both groups; fence B/G only when the cows pass.
5. If E rows move, refit (cow-fitting.md recipe), score once on the held-out set, record a dated line.
6. Write the result in §9 and the date and commit in the attempt log, even for a miss.

### Gates
| Gate | Rule | Owner decides |
|---|---|---|
| Cows good enough for **alert and engine work** | E and A rows mostly pass; known misses listed | Already reached, with caveats |
| Cows good enough for **fence tuning** | Phase 0 complete and B2 explained | Yes |
| Cows good enough to **quote numbers outside the project** (alert rates, battery, fence performance) | Phases 0 and 1 done, classes scored, at least one dataset that is not Colorado steers | Yes |
| Cows good enough for **sheep claims** | Phase 4.1 done | Yes |

## 5. Suggested order (PROPOSED)
Phase 0 as a whole first (0.1, 0.3 and 0.2 before the cosmetic fixes), then 1.1 and 1.2 (they may explain B2 cheaply),
then 2.1, then 1.4, then 2.2 and 2.3. Terrain (1.4) is the largest item but also the one that makes the demo and a real
ranch look different from a flat toy. Phase 3 and 4 wait for the owner's pick or for data.

## 6. Unknowns and risks
| Unknown | Why it matters | Where to get it |
|---|---|---|
| Whether the dry-cow drop (0.1) is the fit overreaching or the old targets being easy | Decides whether to refit with dry-cow data in the mix | Re-run A with fit settings turned back one at a time |
| Whether B2 is a cow problem or a fence-firmware problem | Chooses between work on the cows and work on the firmware | Item 1.1 switch test |
| No real data for cows with calves, TX/NM, or sheep | Everything outside yearling steers rests on paper numbers marked REP-s (seen in summaries only) | Section 4 data list; owner's own animals |
| Several targets rest on numbers seen only in summaries (REP-s) | The same 20 of 20 can hide targets that are wrong | Read the papers before relying on them |
| Overfitting to CPER | Six of nine on held-out steers is the same range and breed | A second dataset, then score once |
| Time and cost of the fast runs | A 40-cow week at 1 s is about 13 min; multi-seed fits are hours | `fit.py` runs in parallel on the VPS |
| Over-engineering the cows past what the firmware needs | The sim exists to test firmware and decide things (cow-model §1) | Each item names the decision it supports; stop when none does |

## Out of scope here
Any coding, any change to targets, collar firmware, pulse limits, and the fence rules themselves.

## In the repo
`sim/docs/cow-model.md`, `sim/docs/cow-fitting.md`, `docs/history/audits/cow-audit-2026-11-27.md`, `sim/opsim/cattle/`
(`behaviour.py`, `movement.py`, `herd.py`, `classes.py`, `calves.py`, `params.py`, `realdata.py`, `fit.py`, `calibrate.py`),
`HANDOFF.md` (next steps), `docs/decisions.md` (#54, #57, #58, #60, #62).
