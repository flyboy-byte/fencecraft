# Independent cattle simulator (as built, 2026-11-30)

Decisions: #96 defines the independent simulator; #97 requires natural cow movement. Commands and installation:
[sim/README.md](../../sim/README.md). ROADMAP.md (then PLAN.md §3) holds the order (#102).

## Boundary

`opsim.simulation` contains the independent world and its clock. It uses the existing Herd, Pasture and Weather
implementations; cattle behaviour has not been refitted for this change. The standalone distribution in
`sim/pyproject.toml` depends on NumPy only. Firmware, the base agent, backend, Postgres, web frameworks and Docker
are not required. A separate environment avoids sharing the `opsim` namespace with the full Fencecraft installation.

The physical enclosure is a rectangle, optionally enlarged with `pasture.margin`. Grass is consumed and regrows;
water and shade are modeled resources. Terrain, internal physical fences/gates, finite water supply and seasonal
forage growth remain outside this implementation. A virtual-fence move does not become a cow destination.

## Library API

```python
from opsim.simulation import Scenario, Simulation

world = Simulation(Scenario(cows=12, cattle="pairs=6,dry=3,yearlings=3", seed=42))
world.step(3600)                         # one-second steps, independent of wall time
truth = world.observe(grass=True)        # true modeled positions and activities, not collar reports
world.save("runs/example/world.npz")
continued = Simulation.load("runs/example/world.npz")
continued.step(600)
```

`observe()` returns a versioned JSON-compatible object with clock, physical bounds/resources, weather, adult cows
and uncollared calves. Each adult has a stable zero-based id, cattle class, heading/speed, activity, self-selected
purpose/target and modeled body state. Calves identify their mother. These observations are simulation truth;
external sensor models decide what their collar can actually observe. `grass=True` adds a sampled grass grid for
display; the full grass grid is kept in the checkpoint.

The world accepts only elapsed seconds and collar cues as runtime inputs. `audio([cow_ids], scale_s=10)` and
`pulse(cow_id)` apply the existing animal response model. There is no destination/route/attraction command.
Callers decide when their own collar implementation produces a cue; the core never infers one from the app's intent.

## Scenario file

`--scenario ranch.json` reads a JSON object using Scenario fields; command-line cows/cattle/seed override that file.
For example:

```json
{
  "cows": 12,
  "cattle": "mixed",
  "seed": 42,
  "start_unix": 1780318800,
  "pasture": {
    "width": 600,
    "height": 400,
    "margin": 0,
    "water": [40, 200],
    "shade": [[150, 360], [330, 60], [520, 300]]
  },
  "weather": "summer",
  "cow_params": {}
}
```

Pasture fields use the Python Pasture constructor (origin_lat/origin_lon rather than the integrated TOML's origin
pair). `cow_params` uses Params field names. `weather` accepts a named preset or seven custom weather values in the
existing order: minimum/maximum temperature, humidity, cloud, wind, showers/day and shower length. An optional
`start_box` specifies x0/y0/x1/y1 inside the physical enclosure. Scenario files do not contain firmware or paddock plans.
A new run refuses to overwrite an existing run. Resume uses its saved scenario; changed settings require a new run.

## Reproducibility and compatibility

The standalone clock is an integer second count. Grass regrowth uses this clock, not viewer refreshes or wall time.
A checkpoint contains resolved settings, the full grass grid, adult/calf arrays, both random-generator states,
elapsed seconds, behaviour scheduling and cached neighbour geometry/centres. The neighbour caches are necessary:
recomputing them between social ticks changes subsequent choices. Custom weather belongs to each world; scenarios
with the same seed cannot overwrite one another's weather.

Checkpoints record format/model version, NumPy version and a cow/world source fingerprint. A different source or
NumPy version is rejected rather than claiming exact continuation. Partial or mismatched animal state is refused.
NPZ loading disables pickle. Atomic replacement leaves the preceding complete checkpoint until the next is written.
Exact continuation is tested across a fresh interpreter, including a mixed herd with calves and active cue memory.

Herd.save/load still reads earlier Fencecraft cow arrays; older snapshots without continuation metadata retain the
previous best-effort behaviour. This does **not** promise exact continuation of the legacy firmware/radio runner:
its NVS reboot, GPS state and other runtime pieces remain separate work. No live service is changed by this PR.

## Scoreboard

`opsim-score` joins the existing A behaviour, C cattle-class and optional E CPER comparisons without changing their
bands or fitting any parameter. `--sets` selects coverage; absent sets are not passes. The default seed list is 1,2,3.
JSON and Markdown record configuration, seed, commit/dirty status, source fingerprint, Python/NumPy versions,
raw measures, individual misses and (with `--compare`) regressions against an identically configured prior score.
Existing output is never overwritten. Nonfinite measurements are recorded as null/misses.

`--smoke` runs fast enclosure/checkpoint engineering checks and explicitly makes no realism claim. Full A/C
runs use their existing summer/hot/mild/wet/class conditions and warm-up periods. E uses the existing 1160 m CPER
comparison at one-second steps. E requires an explicit reference JSON:

```sh
opsim-score --sets A C E --seeds 1 2 3 --real runs/data/cper/real_trm.json --out runs/score/baseline
opsim-score --sets A C E --seeds 1 2 3 --real runs/data/cper/real_trm.json \
  --compare runs/score/baseline/score.json --out runs/score/candidate
```

Use fitting/reference data for routine work. Preserve held-out CARM for a declared evaluation, not repeated tuning.
B/G/D are fencing-specific evaluations and remain in the integrated calibrator; the independent score does not claim
to run them. E5's existing non-grazing-versus-resting observation caveat is retained in the earlier assessment.
Software correctness and animal realism are separate gates; a smoke pass does not replace behavioural evidence.

## Optional native-collar example

`sim/examples/native_collar.py` runs this same independent world with real host-built Fencecraft collar firmware
and its simulated radio/base stand-in. It supplies ideal-position GPS to the firmware and sends only actual
firmware audio/pulse outputs back to the cows. It downloads a static virtual fence and receives reports, using no
engine/database. It is an integration example, not a hardware or welfare validation. Full GPS-error/power/fault and
engine integration remains in the existing Fencecraft runner.

## Verification and remaining evidence

The tests cover exact mixed-herd continuation, a fresh-process continuation, scenario/weather isolation, invalid
configuration/checkpoints, native collar download/reporting, CLI append/resume and scoreboard comparison guards.
The standalone wheel is checked in an isolated environment with only NumPy, with imports of Fencecraft dependencies
actively blocked. The actual viewer is exercised in Chromium at phone/desktop sizes with real simulation/HTTP state,
not fixture responses. Final focused selection: **33 passed**, including native-collar reporting/fence download. Engineering scoreboard:
**6/6 smoke checks**, three seeds. Wheel metadata/license verified; isolated installed package ran with Fencecraft
imports blocked. Chromium phone/desktop checks passed with no JavaScript errors. Screenshots:
[phone](images/standalone-phone.png), [desktop](images/standalone-desktop.png).

The full A/C evaluation and longer world-test selection were interrupted when the owner requested a prompt PR
wrap-up. They are not counted as completed. No Docker or live deployment was used for this work.

The historical A 15/20 and E 6/9 scores are not proof this version passes them. Current baseline results are recorded
separately when available. Broader behavioural work and independent data/rancher validation remain open; no missing
behaviour is replaced by giving cows the visitor's requested destination.

## Fences, gates and editing the world (2026-11-30, #99)

`pasture.fences` holds real fences inside the land as `[x1, y1, x2, y2, kind]` (0 fence, 1 open gate, 2 shut gate).
A cow cannot cross a fence or shut gate: a step that would cross it is undone and she turns along the wire. Walking
somewhere behind a fence, she heads for the gate on the shortest way through open gates (cows learn their paddocks;
INF, not fitted). Grazing spots and patches on the far side of a fence are out of reach. Calves are not stopped yet.
Live edits: `Simulation.add_fence`, `set_fence`, `add_place("water"|"shade")`, `remove_place`; the viewer's
"Tap to" row does the same. Edits are part of checkpoints. With no fences nothing changes (same paths, same draws).

![Viewer with a fence and a gate](images/viewer-fences-phone.png)
