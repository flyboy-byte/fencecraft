# Developing the cows themselves (proposal, 2026-11-30)

**PROPOSED (Codex)** at the owner's request, after PR #46. Decisions #96 and #97 are chosen; the experiments and
priorities here are proposals. This is the detailed work packet for ROADMAP.md, which orders the work (#102); cow work only when a collar or business test needs it.
No model parameter, target band, firmware rule or deployed ranch changes in this PR.

The companion [realism framework](realism-framework.md) defines the fidelity and evidence needed for each use;
this document supplies concrete work packages for attaining it.

## The outcome

Cows should have credible daily lives in an ordinary physical enclosure: feeding, chewing, resting, drinking,
seeking shade, keeping company and caring for calves. Their positions should follow those decisions. A successful
virtual-fence move is not a behavioural target: the cow must never receive the app's intended destination (#97).

Use the existing agent-based model as the foundation. Extra traits, physiology or learned policies earn a place only
when they explain a measured shortfall. A more elaborate model with the same unexplained misses is not progress.

## What we actually know

| Evidence | Finding | Limit |
|---|---|---|
| RECORDED, 2026-11-27: [A](../../../sim/docs/cow-fitting.md#side-effects) | 15/20; inactivity, lying bouts, distance, drinking visits and hot-night grazing miss | Historical dry-cow result, not a score of PR #46 |
| RECORDED, 2026-11-27: [E](../../../sim/docs/cow-fitting.md#how-good-the-cows-are-now) | 6/9 against CPER steers; long-distance days, hourly pattern and observation/GPS row miss | One site/study; CARM has already been inspected |
| READ: `behaviour.py`, `herd.py` | Hunger, gut fill, chewing, thirst, heat and lying need influence choices | Mechanisms are largely heuristic; totals cannot validate every mechanism |
| READ: `behaviour.py` | Neighbour copying, rank/friendship-weighted following and trough access already exist | Adding a named leader is not automatically a realism improvement |
| READ: `classes.py`, `calves.py` | Dry cows, pairs, yearlings and uncollared calves are implemented | Full class target set C is still unscored |
| VERIFIED on PR #46 | Independent world, exact world continuation, viewer and evaluation tooling work | Engineering passes do not establish animal realism |

No new animal research was performed for this proposal. Biological comparisons below refer to existing documented
targets; their REP/REP-s/INF source-strength labels in cow-model.md still apply. Hypotheses remain hypotheses.

## Work packages

Identifiers are references, not a second priority list. Each behavioural package requires a frozen baseline and
observation audit; otherwise the packages can be investigated independently.

### B — freeze an honest baseline

Run on a clean, named commit and retain every configuration/result. Default seeds 1,2,3 remain fixed for paired
regression work. Additional seeds are sensitivity checks, not independent biological validation.

```sh
# Existing A and C conditions: 60 adults, seven summer days, three days in short/class runs, warm-up excluded.
python -m opsim.score --sets A C --cows 60 --days 7 --short-days 3 --seeds 1 2 3 --out runs/cow-baseline/ac
# Historical E comparison uses 40 yearlings on 1160 x 1160 m CPER land, seven days, one-second steps.
python -m opsim.score --sets E --cows 40 --days 7 --seeds 1 2 3 \
  --real runs/data/cper/real_trm.json --out runs/cow-baseline/e-trm
```

Both commands require the PR #46 tooling. Keep E separate here because its historical herd size differs from A/C.
Record current source fingerprint, Python/NumPy versions, conditions, warm-up, duration and reference-data hash.
Preserve per-seed rows and continuous measurements, not only pass counts. Historical E results were pooled, while
the written E gate calls for each seed to pass: report that protocol difference rather than calling it improvement.

**Exit:** all requested runs finish, every miss/missing measure is visible, the exact commands can reproduce the
result, and a current A/C/E table replaces the unknown current baseline. A smoke run cannot satisfy this gate.

### M — audit measurements and expose decisions

**Code:** `calibrate.py`, `realdata.py`, `score.py`, `simulation.py`; diagnostics at existing decision points in
`behaviour.py`/`movement.py`.

- Separate true body activity/movement from GPS observations. `realdata.measures` currently puts every non-grazing
  sample into the "rest" step bucket, including walking. E5 therefore does not identify stationary GPS noise alone.
- Check bout boundaries, warm-up exclusion, day boundaries, distance sampling, drinking-visit merging and calf
  denominators against a small hand-calculated trace before changing animal parameters.
- Record activity transitions, bout duration/ending condition, body needs, the utilities/probabilities already
  computed and the selected action. Record walking distance/time by purpose, arrivals/timeouts, trough waits and
  mother-calf separation. A stochastic choice is not a deterministic explanation of a cow's intent.
- Diagnostics must not draw random numbers, call stateful timers, or change the decisions they inspect. With logging
  enabled/disabled, the same initial world must produce identical animal state and checkpoint continuation.

**Exit:** fixture traces give the expected measures; observers leave trajectories identical; a missed daily total
can be broken down into individual bouts, resource trips and decisions. Measurement corrections get a new baseline
and a dated explanation before any behavioural comparison.

### R — daily rhythm and heat-related feeding debt

**Evidence:** A14 and E8 historical misses. **Read:** daytime heat reduces grazing utility; at night `night_graze`
scales the clock and `night_makeup` is currently zero (`params.py`, `behaviour.utilities`). This suggests an experiment,
not a proven cause.

Use matched mild/hot worlds with the same herd, geometry and seeds. First ablate the existing night/heat terms one
at a time. Inspect daytime intake shortfall, evening hunger, lying need and grazing by hour. Only then test whether
carried feeding debt and heat relief explain the intended shift better than a global night multiplier.

**Exit:** A14 satisfies its existing hot-versus-mild rule, E8 improves on the fitting reference under the declared
protocol, and existing grazing/rest/rumination and class checks gain no new misses. Preserve the dawn/dusk/midday
curves and per-animal distributions; a correct total with an implausible schedule is not a fix.

### D — drinking, rest and rumination as coherent bouts

**Evidence:** A2/A4/A11 historical misses. **Read:** drinking thresholds, trough places, rank, drinking rate and
visit-count merging all affect A11; body lying need and bout utilities affect A2/A4.

Investigate one discrepancy at a time. Measure litres/trip, queue time, trip duration and failed/repeated trips before
changing thirst. Measure why lying bouts start/end before changing their mean. Check chewing work, intake and rest
budgets together; do not independently force every daily total.

**Exit:** the targeted existing row improves without new failures elsewhere, and the bout/resource diagnostics explain
why. A11's 1–3.5 visits band is INF in the current spec: verify its evidence before treating it as a biological truth.
Do not silently loosen it or force all cattle classes into the same drinking pattern.

### V — persistent individual differences and long walking days

**Evidence:** E2 long-day tail and E6 spread; A8 is already slightly high in the historical dry-cow result.
**Read:** individual pace/station-time variation exists; walking goals and timeouts affect trip length.

Decompose distance into grazing steps and trips to resources, herd and calf. Test resource separation and patch
layout on correctly sized land before changing gait speed. Distinguish stable individual preferences from daily
conditions and random wandering. Increase heterogeneity only in the mechanism the diagnostics implicate.

**Exit:** improve the missing distance tail under the fixed E bands without simply increasing every cow's distance,
losing E7 rank repeatability, breaking A8 or violating the owner's walking-only premise. Report the full distribution.

### C — mothers, calves and yearlings

**Evidence:** existing C1–C7, not yet fully scored. D1/D2 are downstream virtual-fence targets, not prerequisites for
improving collar-free animals. **Code:** `classes.py`, `calves.py`, `herd.calf_apart`, mother-fetch choices.

Score the existing class model before adding traits. Attribute any differences to actual class mechanisms: intake,
water demand, body/gut scale, pace, nursing, calf rest/separation and maternal response. Inspect the distribution of
calf distance and nursing intervals; a matching median can hide calves that are permanently detached.

**Exit:** C is fully reported and each miss has either a supported mechanism fix or an explicit unresolved explanation.
Use the original C bands while their evidence is audited. Blanket gait/body changes to make one class pass must also
be checked on the other two. Calves remain uncollared (#61).

### S — social choices and resource knowledge

**Read:** cohesion, nearby activity copying, group membership, rank-weighted following and water/shade choices already
exist. Some decisions use herd-wide centres or nearest resources; a more local knowledge model is an experiment,
not a claim that every cow has complete spatial knowledge.

Measure spacing, synchrony, subgroup stability, trip initiation/following, stragglers and resource-return behaviour.
Use scenes with different resource layouts and temporary herd separation. A candidate memory must be acquired from
what the animal can experience; it cannot be populated with the app's selected paddock or proposed lane.

**Exit:** retain A16–A18 and class checks; establish evidence-backed targets before claiming stronger social/navigation
realism. Resource memory can make a cow return to water she knows. It cannot tell her where an operator wants her.

### W — believable responses to the world

Use controlled scenes: uniform forage; one depleted patch; separated water/shade; hot versus mild conditions;
physical boundaries; pairs with calves at different separations. Change one environmental cause per comparison.
Record unmet needs and inaccessible resources explicitly rather than repairing the outcome by moving animals.

Physical gates/barriers, forage seasonality, finite water and terrain are separate world features. Add one when it
answers a measured question, then test the same cows across both the simple and richer scene. The ordinary pasture
baseline must remain useful without those features. Apparent success at moving to a visitor's paddock is never a gate.

## Adoption rules for each behavioural change

1. Before coding, name the miss, hypothesis, scene/seeds, controlled variables, diagnostics and existing target rows.
   New quantitative bands require a source/evidence label and a dated entry in cow-model.md before fitting starts.
2. Run the smallest ablation that can disprove the hypothesis. Save null and negative results as well as improvements.
3. Compare candidate/baseline under identical configurations at the supported one-second step. Faster five-second
   fitting results need their own timestep check before supporting a claim about the independent world.
4. Keep all existing passes visible per seed, and report continuous deterioration even inside a passing band. An
   unrelated new miss blocks adoption unless a documented measurement/target correction explains it beforehand.
5. Commit the experiment record with configuration/source/result identifiers, including what remains untested.
   Then rerun the broader reference/class matrix and the independent restart/observer invariants.

CARM has already been examined during earlier model selection; preserve it as a declared regression/evaluation
reference, not a newly blind holdout. A genuinely new validation claim needs a previously unused split or independent
dataset chosen before tuning. The historical 6/9 must never be presented as general validation of TX/NM pairs.

## Data and evidence needed

| Question | Existing evidence | Missing evidence |
|---|---|---|
| Daily movement and grazing timing | CPER steer tracks and existing loaders | Independent site/season and class coverage |
| Drinking/rest/rumination budgets | Existing A targets with REP/REP-s/INF labels | Verified primary sources and activity observations matching class/environment |
| Maternal and calf behaviour | Existing C hypotheses and basic model | Matched cow-calf observations or usable data with nursing/separation information |
| Social following and resource knowledge | Current code and broad A checks | Simultaneous multi-animal trajectories and resource geometry |
| Rancher-visible credibility | Independent viewer and repeatable scenarios | Recorded observations of specific implausible behaviour, with the scenario/time/cow |

Existing dataset leads live in [cow-expansion-plan.md](cow-expansion-plan.md). Recheck availability, schema and reuse
terms before ingestion. Requesting private data or contacting authors is a separate owner-authorized action.

## Completion means evidence

The first deliverable is a reproducible current baseline and decision diagnostics. Each subsequent change needs a
causal improvement and a regression report. Broader credibility requires class coverage, an independent dataset and
rancher observations; passing this project's inferred bands alone cannot supply it. Breeding/health alerts, sheep,
startles, bulls and a new learning framework are not prerequisites for these cow improvements.
