# Standalone cattle simulator assessment (audit, 2026-11-30)

Owner direction: decision #96. Audited code: `61dc3dc` on `main`. This is a code and local-execution
assessment, not new animal research. No implementation or deployment was performed during the audit.
The owner adopted the standalone direction in #96 and requested it be recorded as a decision in a PR.
The system requirements are in SPEC.md; the delivery plan is in PLAN.md §7.

## Verdict

A collar-free cattle simulation already exists as a library and calibration loop. A standalone product does not.
The remaining engineering is extraction, a usable runner/viewer, complete checkpoints and an integration boundary.
The larger uncertainty is whether the cows behave credibly outside the conditions used to fit them.
No percentage or calendar completion estimate is defensible from the current evidence.

## What exists and what is missing

| Area | Evidence in current code | Distance to the intended product |
|---|---|---|
| Independent cows | `cattle.Herd.step(dt, env)` works with `Pasture` and `Weather`; `calibrate.observe` already runs without collars | Existing foundation; promote this loop into the normal simulation API and command |
| Individual animals | Appetite, fill, thirst, chewing, lying need, heat, pace, boldness, social groups, rank and activity bouts | Substantial model, mostly heuristic mechanisms; aggregate scores do not validate each mechanism |
| Social behaviour | Neighbour spacing, copying activities, herd attraction, friends/rank affecting following to water/shade; rank affects trough access | Basic following DOES exist. No general gate/lane navigation or validated leadership model |
| Cattle classes | Dry cows, pairs, yearlings; calves nurse, rest, roam and follow mothers | Implemented; full C class evaluation not recorded. D targets concern virtual fences, not a prerequisite for the independent core |
| Physical enclosure | Adults clipped to a rectangle and headings reflected; calves clipped to rectangle | Sufficient for a simple enclosed prototype. No arbitrary physical perimeter, internal barriers, working gates or routing around obstacles. App gate marks do not supply these mechanics |
| Pasture | Grass quantity and quality grid, consumption, simple regrowth, trough locations, shade locations | Basic world exists. No seasonal/rain-driven plant growth, finite trough supply/refill, terrain or resource-aware route planning |
| Weather | Seed/time-driven temperature, humidity, rain, cloud, wind and daylight; bodily/behavioural effects | Synthetic presets; season and start date can disagree. Adequate initial environment, not a validated location-specific weather model |
| Runner and clock | Normal runner owns speed, pause, stop and periodic snapshots | `Runner` always constructs NativeSim; `now()` uses firmware time. No normal cows-only runner |
| Viewer and output | Existing local simulator viewer, live cow activity and calf positions; control files; CSV and JSON | UI start launches coupled runner; live schema and daily metrics assume collar state, fences, battery and radio. CSV track is collar-centric, without activity/purpose columns |
| Persistence | Cow and calf arrays plus grass and Fencecraft state are saved | RNG states, herd `t_s`, scheduling `_last` and standalone clock/config contract are missing. Array restoration is not exact continuation |
| Integration | `hear_audio` and `feel_pulse` already let external logic affect cows | Useful seam; no general documented adapter lifecycle. Learning state currently lives inside Herd/movement, but has no external firmware import requirement |
| Distribution | Source and GPL-3.0-or-later LICENSE exist; numpy-based cow model | One distribution bundles simulator, codec, engine and base; dependencies include Postgres/FastAPI. No independent install/example/API/release contract |

## Cow quality: evidence, not completeness percentages

Historical results (2026-11-27), NOT rerun as part of this assessment:

- A: 15/20 behavioural targets, recorded in `runs/calibrate-fit/results.md` and `sim/docs/cow-fitting.md`.
  Misses: too much inactivity, too few lying bouts, distance slightly high, too many drinking visits,
  and hot weather failing to shift grazing toward night.
- E: 6/9 held-out checks against CPER steers, reported in `sim/docs/cow-fitting.md`.
  Long-distance days and hourly grazing pattern miss; the third miss is an observation/GPS measure.
  The held-out animals are within the same CPER study, not an independent region or cow-calf dataset.
- C: seven collar-free class checks exist in `calibrate.classes`; no full recorded score found in the documented state.
- Daily totals and five-minute GPS/activity observations do not establish realistic gate finding, physical-fence
  behaviour, individual decisions, calf relationships, or responses to unfamiliar resources and environments.
- `realdata.measures` labels all non-grazing samples as "rest" for step metrics, including walking. Treat E5 as an
  observation-comparison caveat, not direct evidence for true resting displacement. Targets were not changed.
- Several target bands and mechanisms are explicitly inferred. Passing them is consistency with assumptions,
  not independent confirmation. No one-command, commit-labelled scoreboard joins all target sets.

## Checks performed in this assessment

- Local smoke: 12 adults (`pairs=6,dry=3,yearlings=3`), six calves, seed 42, one hour at one-second steps.
  Positions/body fill remained finite; adults and calves stayed inside the rectangular physical bounds.
  Neither `opsim.native` nor engine modules were imported. This confirms the basic independence seam, not long-run realism.
- Local checkpoint experiment: after that hour, `Herd.save/load` into an equivalently constructed herd with copied
  grass restored elapsed time as 0 rather than 3600 seconds. The save lacks RNG state and scheduling timers.
  After 60 more seconds, maximum adult position difference was 31.44965081630826 m against uninterrupted execution.
- `.venv/bin/python -m pytest -q tests/test_world.py -k 'saved_herd or trained_cow'`:
  2 passed, 3 deselected. The saved-herd test compares selected arrays immediately after loading, not continuation.
- No full calibration, full test suite, fresh CPER fit, browser QA, live-server check or deploy was performed.
- `gh pr list` returned no open PRs during the preceding orientation in this conversation.

## Completion criteria supporting decision #96

These define the evidence needed to complete the chosen direction. Execution order lives only in PLAN.md §7.

1. **Independent prototype:** a fresh install with simulation-only dependencies runs a mixed herd in a physical
   enclosure, produces activity/position/resource output, and offers a viewer with pause/speed/save/resume.
   No firmware build, database, Fencecraft service or collar is required. A rectangle is acceptable for this gate.
2. **Reproducible baseline:** same seed/config/version reproduces results; interrupted and uninterrupted runs agree
   at the supported timestep; one command records A/C and real-data comparisons with config, seeds and commit.
   Keep historical failures visible and the held-out dataset protected from repeated tuning.
3. **Credible cows:** investigate A misses and score C; validate daily rhythm, long-distance days, spacing/following,
   calf separation/nursing, resource changes and physical-boundary use. Multiple seeds, relevant environments,
   a second independent dataset and rancher observation support broader claims. Add gates/barriers when testing
   multi-paddock physical enclosures; water/grass improvements should answer observed behavioural failures.
4. **Reusable simulator:** documented state, observation and cue interfaces; external users run an example without
   Fencecraft. Fencecraft is an optional integration using the same core, with its firmware tests still intact.

This can begin in the current repository. A repository split, new name, new license and full agricultural biology
are not required to demonstrate these gates. None was selected by the owner in this conversation.
