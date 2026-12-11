# State reassessment: weather and the feature-validation loop

**2026-12-02 · Codex · PROPOSALS ONLY.** Source snapshot `799f991`; live runtime `5b1b0fb`.
Owner request: reassess the expanding plan, audit further and suggest additions; **do not edit or implement the plan**. Follow-up focus: weather and making the entire feature/update/test flow faster and more effective.

This report and its docs-index row are the only repository changes. PLAN, ROADMAP, decisions, product code, deployment and live scene were not changed. Candidate IDs below are report-local suggestions, not new F-items or adopted decisions.

## Overall assessment

The software prototype is running and substantially integrated. The plan has advanced further than the code: runtime code/tests under firmware, sim, base, server and app are unchanged since `5b1b0fb`; later work added the website/manual, audits and the W1–W8 plan. All audit PRs #56–64 were merged; their later findings being merged/scoped is **not** evidence those fixes shipped.

The highest-value additions are a reproducible environment/weather input and a clear validation ladder. Both can serve the existing engine rather than create another simulator or a heavy CI platform. Weather is already active in the model; it needs a stronger time-series/data contract and explicit limits. Testing already has useful pieces; it needs consistent prerequisites, feature scenarios and evidence tied to the exact release.

### Current reality, rechecked

| Area | Built / evidence now | Still incomplete or unproven |
|---|---|---|
| Live chain | `5b1b0fb`; engine, sim, agent and sandbox services active; health OK; 30 collars, fence 6 on 30/30, base online/backlog 0 | Known F-items remain; healthy services do not prove feature correctness |
| Public demonstration | Read-only API works; state read about 411 ms in one internet request | Still 0 named paddocks and no rotation; F13 already covers this, not a new finding |
| Firmware | Real host-testable C++ core; fresh suite: 42 tests, 0 failed checks | Board/HAL image, measured current/energy and hardware behavior not built/verified |
| Base and engine | Native radio, durable agent, real Postgres/API and sandbox integration | Counter windows, current-state reconciliation and replay findings already scoped in W1/W2/W6 |
| One world | Runner uses Simulation; physical world and battery continuity exist | Exact native RAM/radio/capacitor replay and full DB/checkpoint reconciliation are incomplete |
| Cows | Stateful behavior, cues, physical fences, classes and fitting tools | Current seed-1 re-score is 23/28, with misses; old 72/81 is a different evaluation, not today's new 3-seed pass |
| Weather | Seeded weather affects cows and device power already | No real dated weather import, annual climate progression, rainfall amounts or soil/water balance |
| Validation | 248 Python tests collected; C++/Python/Node, native/world/DB and some process/browser checks exist | Coverage/precondition gaps below; neither the test count nor a green subset proves all rooms end to end |
| OpenCollar | Actual C-core feasibility and adapter scopes exist | Not integrated; keep owner's W8 position and actual firmware target, not the Rust simulator |
| Product/business | App workflows, exports, website and manual exist | No field hardware, rancher interviews, measured business outcomes or validated ranch-year economics |

The internet timing is a single observation, not a latency benchmark. No new interactive phone walkthrough was performed. Existing owner choices remain: cows choose movement, pulse policy stays, v7 improves the guided move, rate is picked by numbers, and hardware remains paused.

## Fresh validation and timing evidence

| Check | Result | Scope / machine |
|---|---|---|
| Python collection | 248 tests in 0.44 s | Local Python 3.14 development environment; discovery only |
| Fast example selection | 22 passed in 0.69 s | Local: agent, guide geometry, ranch files, JS wrapper; intentionally a subset |
| Fresh firmware build/tests | 42 tests, 0 failed checks | Independent VPS build from `799f991` |
| Full Python suite | 239 passed, 9 skipped, 1 warning in 457.79 s | VPS Python 3.12.3; isolated Postgres/PostGIS, out-of-tree native library |
| Follow-up separate-process test | 1 passed in 186.51 s (186.22 s test call) | Same source/library; scratch-path alias satisfies its hardcoded lookup; original skip retained above |

Eight skipped checks required unavailable Playwright; the ninth was `test_e2e.py` despite the valid `OPSIM_LIB`. The warning was a dependency deprecation, not a failing assertion. This does not amount to a phone/browser pass or a clean no-skip release qualification.

The slowest calls were the summer cattle-day test (167.99 s), calf/mother behavior (48.60 s), native herd move (21.08 s), walking round a physical fence/gate (19.09 s), and cancelled native move (16.05 s). The first two calls alone account for about **47% of total suite wall time**. Preserve their behavioral coverage, but do not make every small UI/config edit wait for them. Short native/move checks are still important for affected features; this is a tiering proposal, not a claim the 22-test selection has full-suite coverage.

Timing artifacts: pytest JUnit XML and full console log retained in the audit scratch; full-run console SHA256 `d5fd0bcfa950e6ccd74f26b89697913e79fe7ccfb7aed4861f2afa95e553a6b6`.

The follow-up supplies the expected library path only in the disposable exported test tree; no maintained source was patched. It exercises separate sim/agent/engine programs across restarts. Together the runs cover 240 unique Python tests, with 8 browser checks still unverified; this was **not** a new single 240-pass full-suite run.

The audit's test environment is isolated from the production database. No Docker was used. The native library was freshly built from the pinned source. Any skips and failures are retained in the result rather than counted as passes. Performance figures apply to their stated machine/profile only.

## Weather: what already works and what is worth adding

### Current path and its limits

**DOCUMENTED in source:** `sim/opsim/cattle/weather.py:9–17,42–90` provides temperature, humidity, clouds, wind, rain/no-rain and date/location-derived sun/daylight. A fixed seed and time reconstruct the same weather; a direct sample/reconstruction probe confirmed equality. This is worth preserving.

- `cattle/herd.py:221–233`: temperature affects water demand; humidity/sun/wind/shade affect modeled heat; rain affects lying need.
- `cattle/behaviour.py:20–36` and `movement.py:207–209`: day rhythm, wet/cold/wind choices and wind/rain heading response.
- `sim/opsim/run.py:387–390`: sun/cloud feed modeled panel current; ambient temperature feeds the simulated device.
- `Simulation.observe()` already exposes basic weather to its viewer (`simulation.py:314–320`). This is not merely a missing weather icon.

**Limit:** the named temperature/rain/wind profile is fixed for the run; the calendar changes sun/daylight, not the selected climate distribution. At the public ranch coordinates, one seeded `summer` profile sampled at 19:00 UTC gave January/June/December temperatures 26.3/32.9/22.8°C while daylight changed 9.94/14.28/9.72 h. This is a valid **summer stress profile**, not an automatically realistic year. It is not by itself a bug in an explicitly selected preset.

Rain is currently a boolean, not precipitation depth. `world.py:164–165` regrows grass without weather input; troughs have no capacity/refill/drying model. A weather feed alone would not make drought, pasture growth or water security real. `run.py` uses a rough cloud-to-panel formula and ambient temperature directly; those remain assumptions rather than measured panel/cell physics.

### Candidate A — a shared, replayable weather input (high value)

Retain the deterministic generator for fast tests and add an optional **frozen time-series provider** for realistic sequences. One provider supplies the world/cows/power model and viewer. Tests read local cached data, not a live API every simulated tick.

Minimum contract to agree before implementation:

- Weather source = generated / historical reconstruction / station observation / forecast; source/model/version, location, time range, interval, units, retrieval date and content hash recorded.
- UTC is the stored time axis. The world clock selects samples; pausing, fast-forwarding and restart never fetch “today's weather” as if it were the simulated date. Preserve local-solar/daylight semantics separately from civil display time.
- Temperature °C, humidity %, wind m/s, explicit from/to direction convention, precipitation **amount per interval**, and radiation units. Missing rain is unknown, not zero. Wind direction interpolation must handle circular angles; rain accumulation must be conserved on resampling.
- Freeze each test's weather trace. Refreshing a provider cache must not rewrite old benchmark inputs. Missing coverage/provider outages have explicit behavior, not silent sunny fallback.
- Use a small state card/plot to explain the current weather, source and age, and why cows seek shade or batteries stop charging. Distinguish simulated conditions from real current weather.

**Useful first weather scenes:** hot clear afternoon; several overcast days; cold charging limits; wet/windy spell; seasonal daylight; a missing-data/restart case. These have immediate collar/engine value without adding every possible climate effect.

**Acceptance evidence:** same trace + seed gives the same samples after restart; pause does not advance weather; resampling preserves rainfall totals; night solar is zero in the chosen model; controlled clear/cloud/cold inputs produce the declared power response. Effect checks validate the wiring, not field animal realism or measured battery life.

### Candidate B — pasture/water responses, as a separate scope

If the intended question is “does this grazing plan survive a dry season?”, add a bounded soil-moisture/forage-growth model and trough capacity/refill later, with explicit units and calibration needs. That serves ranch-year decisions. Do not present the existing 1%-per-day regrowth or infinite troughs as weather-driven outputs.

A display-only forecast, a replayable simulation input and a water/forage model are different deliverables. They can share data, but one should not be used as proof the others are complete. Weather need not block the current W1 bug fixes; freeze relevant weather inputs before interpreting new move/battery comparisons.

### Data sources worth considering, not adopted

| Source | Good fit | Important distinction |
|---|---|---|
| [NASA POWER hourly](https://power.larc.nasa.gov/docs/services/api/temporal/hourly/) | Historical meteorological/solar time series for cached power/weather scenarios | Source-resolution data, not a sensor on the cow; defaults to local solar time, so request UTC explicitly |
| [Open-Meteo historical API](https://open-meteo.com/en/docs/historical-weather-api) | Convenient historical reanalysis variables, including temperature, humidity, precipitation and radiation | Reanalysis is not a ranch station observation; do not assume its [free API terms](https://open-meteo.com/en/terms) cover a future commercial product |
| [NWS API](https://www.weather.gov/documentation/services-web-api) | Current US forecasts/observations and a rancher's weather view | A cached current forecast is not a historical weather fixture or the known future of a simulation |

No provider account, download integration or production dependency was added. These are source options, not a decision to adopt a service.

## Feature/update/testing flow: concrete gaps

### C1 — A valid firmware build can still skip the most complete flow test

**DOCUMENTED/observed in the profile:** `tests/test_e2e.py:22–38` hardcodes `firmware/build/sim/libopsim.so` and uses that path for its skip and subprocess environment. The rest of the native integration can use `OPSIM_LIB`/`find_lib()`. Building out of tree and supplying a valid `OPSIM_LIB` therefore does not make this separate-process test run.

**Proposal:** consistent library discovery and a release-profile prerequisite check. Developer runs may intentionally omit optional layers; a release claiming native end-to-end coverage should fail visibly if that required layer cannot run. A skipped test is not a successful end-to-end check. Preserve the valid out-of-tree build workflow rather than rebuilding the same library just to satisfy a hardcoded path.

### C2 — Trials need a fully explicit experiment recipe

**DOCUMENTED:** `tools/herd_move_trial.py:204–210` defaults to seeds 1–4, grass multipliers `[0.25, 1.0]`, and only the open mode. Omitting `--grazed` does **not** mean “no artificial grazing.” The new v7 study calls for undepleted grass and same cows/seeds; that needs an explicit recipe, not reliance on CLI defaults or prose.

For the current v6/open comparison, the existing tool's explicit selection is:

```sh
python tools/herd_move_trial.py --modes open guide --grazed 1 --seeds 1 2 3 --out runs/COMPARISON-ID
```

This command was not run by this audit; it is an experiment recipe, not a passing gate. v7 needs its eventual version/setting recorded too. Record the source/native/data/weather hashes, initial condition, comparison horizon, seed list, stop rules and gate version. Common seeds help comparison but do not establish real animal validity.

### C3 — Existing airtime work should be reused in W4

There is no standalone airtime CLI yet, as `tools/README.md` says. But the calculation already exists: `firmware/common/src/proto.cpp:140–148`, `lora_airtime_ms()`, used by `firmware/sim/sim.cpp:189` and checked by `firmware/common/tests/test_core.cpp:139–142` (46 B, SF8/BW250 → 83 ms rounded up).

**Proposal:** expose/reuse that implementation, or test any small wrapper against it over a declared parameter grid. The planned small tool still needs workload accounting: chunks, ACKs/retries, unique per-cow recovery fences, reporting schedules and radio capacity. It does not need an independently invented second LoRa formula.

Also name outputs correctly: `run.py:693` sums uplink/downlink airtimes, so its `channel_busy_fraction` is offered airtime load, not a measured union of occupied time when transmissions overlap. Loss rate, offered load and actual occupied fraction are different quantities; do not “prefer” one as a replacement for another.

### C4 — A clean committed release is not necessarily the tested candidate

**DOCUMENTED:** `deploy/vps/push.sh` checks clean source; `ship.sh:10–21` exports/deploys the current commit and checks the live commit. It does not consume test evidence or assert that required layers ran. The runbook's human pytest-summary check is the current gate, not an automated one. Only Pages is configured in `.github/workflows/`.

**Proposal:** a small validation receipt tying the exact candidate to profile/results, skips, dependencies, native build and relevant scenario/data hashes. Deployment should consume the applicable receipt when that workflow is adopted. A receipt for yesterday's commit or a subset must not imply today's full validation. This can be local-first; the parked CI growth proposal (#105) need not be imposed wholesale.

### C5 — Use a ladder of evidence, not the full suite for every edit

| Stage | Purpose | Expected scope |
|---|---|---|
| Edit loop | Catch local mistakes quickly | Relevant unit/contract tests, JS checks, incremental C++ build; rerun failing cases first |
| Feature case | Prove the actual feature path | One short deterministic scenario: request → radio/firmware → observed application → API/UI state; plus its important fault/cancel/retry case |
| Batch candidate | Check interactions before one release | One full suite with declared prerequisite/skip policy; affected migrations and compatibility |
| Evidence run | Support cow/move/power claims | Fixed weather/seed/model matrix, relevant longer horizons and paired baselines, kept separately from ordinary feature feedback |
| Release follow-up | Verify the candidate actually runs | Deployed identity, new observations, feature availability and known-good rollback/recovery evidence |

[pytest already supports selection, timing](https://docs.pytest.org/en/stable/how-to/usage.html), [failed-first reruns](https://docs.pytest.org/en/stable/how-to/cache.html), and [registered markers](https://docs.pytest.org/en/stable/how-to/mark.html). A small repo-native entry point/profile manifest can compose existing tests; no new test platform or agent swarm is required.

**Efficiency principles:** cache compiled binaries/downloaded data, not mutable test state; preserve fresh DB isolation until profiling proves setup is a bottleneck; reuse deterministic fixtures only with their declared continuation semantics. Do not turn 1 s cow physics into 5 s steps to make tests faster (F6 already records the model's timestep sensitivity). Accelerate wall-clock orchestration, remove unnecessary sleeps and select the right cases; preserve simulated time and causal ordering. Parallelize bounded independent cases only after measuring CPU/DB/RAM impact.

A short feature case does not replace long behavior evidence. A hand-played API fixture does not prove cattle movement; a native-only test does not prove the app's pending/confirmed wording; a phone screenshot does not prove persisted command delivery. State the layer each result covers.

## Additional v7/engine checks worth considering for the plan

These supplement the current queue without rewriting it:

1. **Observation boundary for forecasts.** Current `guide.py` estimates trends from reports. Any new cow-behavior forecast should consume only inputs a real engine could have at that time. Keep true position, hidden thirst/goals, future realized weather and simulator RNG out of the control input. Compare across withheld weather/herd cases, not only the same model used as the predictor.
2. **Recovery handover contract.** The owner's old-paddock recovery case needs “requested/received/applied” handling before an enclosure is considered restored. Define what happens if a lagger is in a connecting lane, if her fix is stale, or if recovery delivery fails. Validate the actual encoded enclosure; do not claim a cow cannot be OUTSIDE_ON_ACTIVATION merely because an old fence was requested.
3. **Many simultaneous recovery cows.** `BaseRadio::kBlobs` is 8, `kMaxBurst` 16, `kMaxGroupFrames` 64 (`base_radio.hpp:50–53`). Distinct per-cow moving fences/configurations can exhaust cached contents before RF airtime is exhausted. Queuing/retry already exists; test its latency and effect on recovery deadlines, rather than treating “same per-collar path as groups” as unlimited capacity.
4. **Local expiry evidence for move mode.** The current 8-byte Config has no deadline (`proto.hpp:117–125`). W6 already schedules a firmware deadline. A W5 simulator-only timer must be labelled an assumption until the actual firmware survives server loss/reboot and reverts by itself. No need to change the owner's queue to make that distinction explicit.
5. **Feature traces and compatibility.** For each cross-room feature, retain enough command/event identity to explain acceptance, delivery, application and recovery. Check old/new firmware/server/app combinations for protocol changes. Convert adopted audit probes from “assert the defect” into desired-behavior regressions; do not count the audit probes' passing defect assertions as a repaired feature.
6. **Finite evidence for business claims.** Compare hot/cold/cloudy/dry periods, sensor/radio uncertainty and different cow classes. Report ranges and assumptions. Weather replay improves environmental evidence, but does not measure collar current, validate calf behavior or prove pasture/labor savings.

## What I would add first, for the owner to choose

- **First:** a fast check profile, required-layer preflight and exact-candidate result receipt, using existing tooling. This improves feedback for every batch.
- **Alongside it:** a shared seeded/frozen weather input contract and a handful of weather stress scenes. That makes power/move comparisons repeatable.
- **Before v7 comparison claims:** the explicit experiment recipe, observation-only predictor input, recovery handover and high-lagger downlink-capacity case.
- **Then:** historical weather replay and bounded pasture/water responses when those decisions are actually being evaluated. A current-weather display can be a smaller independent product feature.

These are additions to consider, not changes made to the owner's plan. No W-item was reordered or implemented.

## Audit commands and reproducibility limits

- Snapshot exported from `git archive 799f991`; native CMake build/tests from that snapshot.
- Full Python run: `python -m pytest -q -rs --durations=25 --junitxml=results.xml`, with explicit `OPSIM_LIB`, isolated `OP_TEST_DB`, and source-room paths on `PYTHONPATH`.
- Follow-up: `python -m pytest tests/test_e2e.py -q -rs --durations=3`, after a scratch-only library-path alias.
- Fast selection: `python -m pytest tests/test_agent.py tests/test_guide_geometry.py tests/test_ranchfile.py tests/test_web_js.py -q --durations=10`.
- Weather probe: three samples reconstructed from fresh `Weather(7, 34.30, -104.95, "summer")` instances matched the same cached instance exactly; no external weather data was downloaded.
- Read-only live checks: deployed commit/services, `/healthz`, `/api/state`; no ranch mutations.
- PLAN, ROADMAP, SPEC and decisions compared byte-for-byte with the audited commit and remain unchanged.

Results describe the stated hosts/environment and tested cases. No timing-based promise of future speedup, no completed v7 trial, no new weather implementation and no hardware or field-performance claim follows from them.
