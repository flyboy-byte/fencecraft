# Realism required of the cattle simulator (proposal, 2026-11-30)

Requested by the owner after discussing the kind of realism this simulator needs and how to attain it.
**PROPOSED (Codex):** acceptance framework, not a claim of achieved realism or a change to biological target bands.
Owner decisions #96 (independent simulator) and #97 (natural cow movement) remain the governing requirements.

This answers **what credible means and how to demonstrate it**. [cow-development.md](cow-development.md), PR #47,
contains the individual implementation experiments. ROADMAP.md (then PLAN.md §3) holds the order (#102).

## The standard

The simulator should produce credible individual animals whose daily lives, herd patterns and responses to changed
conditions agree with observations in the situations it claims to represent. The required fidelity is tied to use:
watching a plausible herd, testing a collar and making a quantitative ranch prediction require different evidence.

A cow's behaviour must arise from its own state, experience, environment and relationships. The operator's intended
paddock, route or desired completion time must not enter its movement decisions. The same model should account for
several observed patterns at once; reproducing a daily average is insufficient.

This follows the pattern-oriented approach to ecological agent-based modelling: use multiple observed patterns to
constrain model structure and competing explanations, rather than accepting one convenient aggregate match.
[Grimm et al., 2005](https://pubmed.ncbi.nlm.nih.gov/16284171/).

## Five dimensions of realism

| Dimension | What must be credible | How to demonstrate it |
|---|---|---|
| **Body needs and consequences** | Feeding, gut fill, rumination, thirst, rest and heat influence choices coherently; an activity changes the need that motivates it | Follow individual need/activity traces; inspect intake/resource accounting and unmet needs; compare relevant activity budgets and bouts |
| **Daily routines** | Timing, duration and sequence of grazing, chewing, resting, drinking and travel, with variation between days | Compare hourly curves, bout-length distributions, transitions and daily budgets together; check multiple seeds and contexts |
| **Space and resources** | Forage, water, shade and physical boundaries affect choices; the world exposed to the user matches the world animals experience | Controlled resource-layout/depletion scenes, spatial use and trip measurements; verify the physical scene before evaluating the animals |
| **Individuals and relationships** | Persistent individual differences, spacing, following, subgroup patterns and mother-calf relationships | Per-animal distributions/repeatability, spacing/synchrony, trip initiation/following and calf separation/nursing observations |
| **Adaptation and memory** | Experience affects later choices within what an animal can perceive or learn; behaviour can respond to changed circumstances | Familiar/unfamiliar-resource scenes and repeated experiences; inspect how knowledge is acquired; compare against observations before claiming that memory model is realistic |

Physiology can remain an approximation while its consequences are supported. More internal compartments, traits or
rules do not establish realism by themselves. Add detail when a measured failure requires it and the additional
mechanism can be tested.

## Responses matter as much as ordinary days

Use the same parameterized model across controlled changes, with comparison conditions fixed in advance.
Examples of useful questions:

- When forage availability changes, do grazing time, patch use and travel change in a defensible way?
- Under matched hot/mild conditions, do activity timing, water/shade use and feeding shortfall respond coherently?
- If a physical resource is added, removed or inaccessible, does the cow's behaviour reflect the actual world?
- Do a mother and calf maintain a credible relationship while satisfying their other needs?
- Do differences between individuals and herd structure persist across days without every animal following one script?

These are evaluation questions, not universal rules that every environmental change must always produce the same
response. Match cattle class, resource conditions, management and observation method to the reference evidence.
For example, a 15-day field study of 20 beef cows found changes in grazing time and movement as forage declined;
that provides a contextual relationship to test, not a universal numerical rule for all herds.
[Manning et al., 2017](https://www.mdpi.com/2077-0472/7/5/45).

A resource-response example also needs the resource to exist. The inspected sandbox distinguishes map water marks
from the troughs in the cow model. If the interface presents a mark as an actual simulated trough, those must agree;
otherwise it must be clearly an annotation. Correct this scene/interface mismatch before interpreting an animal's
failure to use the apparent water as evidence against its behavioural model.

## Evidence appropriate to each use

| Use | Evidence required | What it does not establish |
|---|---|---|
| **Believable demonstration** | A rancher recognizes routines and spatial behaviour in reproducible scenes; specific oddities are recorded; broad budgets/distributions are checked | Accurate quantitative outcomes for an arbitrary real ranch |
| **Behavioural research/test bed** | Multiple patterns and controlled responses match observations for declared classes/environments; mechanisms and uncertainty are documented; independent validation follows calibration | Transfer to cattle classes, weather, management or terrain not evaluated |
| **Collar/firmware testing** | Engineering invariants pass, observation/error models are appropriate, and animal encounter/cue responses are supported for the test context | Hardware pulse performance, welfare or field containment from software results alone |
| **Quantitative ranch predictions** | Independent data for the intended context, declared held-out evaluation, sensitivity/uncertainty analysis, and evidence for the intervention being predicted | General validity outside the tested conditions |

These are separate evidence claims, not one progress percentage. A simulator can be useful for a demo and software
integration while remaining unvalidated for a specific real-world prediction.

## How to attain and assess the standard

### Freeze a baseline before improving behaviour

Record source/configuration, versions, initial conditions, cattle classes, environment, seeds, warm-up, sampling and
reference-data identity. Finish the existing behavioural/class evaluations and retain every miss. Preserve continuous
measurements and per-animal/per-seed distributions alongside pass counts. Existing target bands stay fixed unless
new evidence supports a dated correction made before the next fitting exercise.

### Establish trustworthy observations

Check metrics against simple traces with known answers. Distinguish true animal activity from sensor observations.
Log the needs and choice probabilities already used at decision points, the chosen action, bout endings, arrivals,
timeouts and resource access. Diagnostics must leave trajectories and random draws unchanged.

Match the simulation's observation layer to the reference dataset. The USDA CPER data contains five-minute location,
distance and grazing-activity observations for steers under two grazing-management treatments. It is useful for those
movement/activity patterns; that sampling alone cannot validate a one-second hesitation or turn at a narrow opening.
[USDA CPER dataset](https://catalog.data.gov/dataset/foraging-behavior-and-spatial-grazing-distribution-of-free-ranging-cattle-2014-2018-on-the).

### Test one causal explanation at a time

For each shortfall, pre-register the hypothesis, controlled scenes, parameters allowed to vary and measures that
would support or disprove it. Begin with an ablation or the smallest change that distinguishes explanations. Check
both the desired improvement and regressions in other patterns. Save negative/null results so the next iteration
does not repeat them. Better agreement in one average cannot compensate for an unexplained collapse elsewhere.

### Validate beyond the fitting conditions

Keep calibration and evaluation separate. Reusing previously inspected CARM results is regression checking, not a
new blind test. Choose unused data/splits before tuning, then assess declared claims on them. Include different
animals/classes and relevant environments as evidence becomes available. Multiple simulation seeds measure model
variability; they do not replace independent animal data.

### Add rancher observation and uncertainty

Have a rancher inspect reproducible scenes and identify the cow, time and specific implausible action. Treat that as
a testable finding alongside the data, not as a substitute for measurements. Report the range across animals/days,
known misses, uncertain mechanisms and where reference evidence is weak or absent. The intended result is a
supported range of plausible behaviour, not the exact path a particular future cow will take.

## Acceptance checklist for a realism claim

A claim names all of the following:

1. The behaviour/outcome and the cattle/environment/management conditions it covers.
2. The observation method and patterns being compared, including distributions and controlled responses.
3. The fixed acceptance criteria, calibration material and genuinely separate validation material.
4. Results across declared cases, including misses, regressions and uncertainty.
5. The limits of the claim and how the test can be reproduced.

Current implementation status remains in PLAN.md. PR #46's software/engineering checks support the independent
simulation foundation; historical A 15/20 and E 6/9 do not complete this framework, and no new realism score is
claimed here. The immediate work is to make the current model measurable and test its relationships, then add
complexity where evidence demonstrates the need.
