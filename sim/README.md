# Sim room (the ranch engine)

The simulated ranch that runs every other room at once: cows in a physical world, the real collar firmware on each, a simulated radio and base, the real engine and app on top. One engine, three faces (#102): test harness, business simulator, demo. Since E1 (2026-12-01) the collar runner holds the one world rather than its own; E2-E4 built 2026-12-02, scoped down ([ranch-engine.md](docs/ranch-engine.md)).

## Run it
Commands are below, unchanged.

## Pieces
| Piece | What |
|---|---|
| `opsim/simulation.py` | **the one world**: clock, land, grass, weather, cows, fences, gates, checkpoints. Used alone by the viewer and scoreboard |
| `opsim/run.py` | collars around that world (`Runner.world`): firmware per cow, radio, base, fake owner, drills (live ranch, sandboxes, trials) |
| `opsim/cattle/` | the cows: behaviour, herd, calves, classes, learning, fitting to real collars |
| `opsim/world.py` | land, grass, water, shade, sun, GPS error |
| `opsim/cows.py`, `ui.py` | the viewer and the old web page |
| `opsim/score.py`, `cattle/calibrate.py` | the scoreboard (72/81) |
| `ranches/` | ranch files: every setting |
| `opsim/manager.py` | a simulated ranch manager (F29 A-C): sees what the app sees, runs a rotation through the engine, steps back when a person takes over, field visits that take ranch time. `python -m opsim.manager --ranch mine --sandbox-cookie ...` (or `--ranch live`, shadow unless `--act`) |
| `opsim/cattle/stepcheck.py` | F6: the cows at 1 s against 5 s steps, pooled over seeds |
| `opsim/devices.py` | F14: the collar boundary. Any collar firmware in the same world (`drive()`); the cows get only its sounds and pulses. `python -m opsim.devices --collar opencollar` |
| `opsim/opencollar.py`, `opencollar/oc_bank.c` | F14: OpenCollar's unchanged C core (pinned checkout in `runs/`, never committed; `python -m opsim.opencollar --clone`), one core and flash per collar. Not their board, radio or buzzer; ours can't talk to it. Tests: `tests/test_opencollar.py` |
| `opsim/openpasture_link.py` | our cattle wearing OpenCollar's core, reporting to a running openpasture server over their collar protocol ([opencollar.md](docs/opencollar.md)) |
| `opsim/peer_replay.py` | F3 first slice. Run `python -m opsim.peer_replay` from the repo with the native library and pinned OpenCollar checkout. Both cores receive the same fixes from the licensed OpenPasture fixture, including a position gap and a restart. Output distinguishes core state from simulated base reports. Cue feedback is disabled while comparing delivery. |
| `weather/` | weather traces a run can replay (F27); four synthetic scenes so far |

## Talks to
- **Collar room:** loads `libopsim` (the firmware core on a simulated board).
- **Base room:** feeds the real base agent over a simulated radio.
- **Engine room:** sandboxes run this per visitor.

## State (2026-12-02; drills 2026-12-05)
Since 2026-12-05 a collar can die and a spare (new id) be fitted on the same cow mid-run (`opsim_collar_kill`, `Runner.fit_spare`, [faults.md](docs/faults.md)); engine tuning paused (owner, 2026-12-04).
E1 done (2026-12-01): `Runner` holds a `Simulation`; one clock; the runner's `state.npz` carries the world's settings, so `opsim-cows --view --from-ranch <run dir>` opens the same world without collars. E2-E4 built (2026-12-02). Cows: good enough for relative comparisons (#102); fence-behaviour scores B2/B4/G1 are off-band, see [cow-model §9](docs/cow-model.md) (23 of 28 on seeds 1-3, 2026-12-02). Downlinks now meet interference like uplinks (F28 R2); about 23 % faster (`opsim/fast.py`).

## Docs in this room
| Doc | What |
|---|---|
| [ranch-engine.md](docs/ranch-engine.md) | **start here**: one engine, steps E1-E6 |
| [simulator.md](docs/simulator.md), [standalone.md](docs/standalone.md) | how the two sims work |
| [opencollar.md](docs/opencollar.md) | their collar in our world, our herd on their server, and what the comparison found |
| [gap.md](docs/gap.md) | what the sim doesn't model yet |
| [faults.md](docs/faults.md) | faults and drills |
| [guided-move.md](docs/guided-move.md) | guided moves, trials, the merged trend idea |
| [docs/move-evidence.md](docs/move-evidence.md) | What published trials say about moving cattle with a virtual fence (F24a) |
| [field-move-validation.md](docs/field-move-validation.md) | Cattle realism, first field capture and repeatable move audits |
| [cow-model.md](docs/cow-model.md), [cow-fitting.md](docs/cow-fitting.md) | the cows and their scoreboard |
| [realism-framework.md](../docs/history/sim/realism-framework.md), [cow-development.md](../docs/history/sim/cow-development.md), [cow-expansion-plan.md](../docs/history/sim/cow-expansion-plan.md), [movement-strategies.md](../docs/history/sim/movement-strategies.md) | older cow plans (Codex/Claude proposals), on hold under #102 |
Scopes written before the build (sandbox, land, demo rotation): [docs/history/scopes/](../docs/history/scopes/).

---

# Cattle simulator and optional Fencecraft integration

## Standalone cows and world (#96)

The independent simulator runs cattle inside a physical enclosure, with grass, water, shade and weather.
It needs Python 3.11+ and **NumPy only**. No firmware build, database, backend or Docker is needed.

```sh
python3 -m venv .venv-cows
.venv-cows/bin/pip install ./sim
.venv-cows/bin/opsim-cows --view --cows 30 --cattle mixed --out runs/my-cows
# Open http://127.0.0.1:8788 (phone and desktop). Ctrl-C saves and stops.
.venv-cows/bin/opsim-cows --view --resume --out runs/my-cows
# The world a collar run saved (live ranch, sandbox, trial), cows only, from where it was (E1):
.venv/bin/python -m opsim.cows --view --from-ranch runs/ranch --out runs/ranch-view
```

For an existing full-repo installation use `.venv/bin/python -m opsim.cows` with the same options.
Use a separate environment for the simulation-only distribution: both distributions provide the `opsim` namespace.
The standalone distribution includes the GPL license; old Fencecraft-specific modules are optional and require the
full repository installation if called directly. Its supported standalone entry points are `opsim-cows` and `opsim-score`.

```sh
# Batch run; duration is additional simulated time when resuming.
.venv-cows/bin/opsim-cows --days 1 --cows 30 --cattle pairs --out runs/pairs
.venv-cows/bin/opsim-cows --resume --days 1 --out runs/pairs
# Fast engineering checks: not an animal realism score.
.venv-cows/bin/opsim-score --smoke --out runs/score/smoke
# Full existing A/C targets, fixed seed list, no parameter fitting:
.venv-cows/bin/opsim-score --sets A C --seeds 1 2 3 --out runs/score/baseline
```

The viewer shows true modeled positions, activities, self-selected destinations, calves, resources and grass.
It supports pause/resume, 1–1000× pacing, inspecting animals and saving. It never supplies movement targets (#97).
The world steps at one second; changing display speed changes only pacing. The displayed hour is local solar time;
Day N counts simulated 24-hour periods from the start. Closing the browser does not stop its local process.
Binding `--host 0.0.0.0` permits other machines on that network to view/control it; the default is localhost.

Runs keep `observations.jsonl` (default every 60 simulated seconds), `status.json` and `world.npz`.
Checkpoints contain resolved settings, grass, all animal state, adult/calf random-generator state, elapsed time,
scheduling and cached social geometry. Exact continuation requires the same cow/world source and NumPy version;
a mismatch is rejected explicitly. A collar run's `state.npz` holds the same grass and cow arrays plus each collar's flash
and the fences; `--from-ranch` opens its world (not exact: a resumed run restarts its clock).
They do not make the entire legacy firmware/radio process exactly resumable.

Library API, scenario format, evidence and adapter example: [standalone simulator](docs/standalone.md).
Cow-quality scores remain separate from software correctness; the full scoreboard reports misses unchanged.

## Fencecraft integration (tier A)

The real firmware core (`firmware/common`) built for the host, with a simulated radio, GPS receiver, battery and pulse
board (`firmware/sim`), driven by Python models of cows, GPS error, sun, pasture and a fake owner who moves fences
(`sim/opsim`). Plan: [sim/docs/simulator.md](docs/simulator.md). Every model number is a guess until bench data replaces it.

```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'      # once
.venv/bin/python -m opsim.run --cows 10 --days 7 --out runs/week
```

**Knobs: describe any ranch in a file.** 154 settings (pasture, troughs, trees, grass, herd and cattle kinds,
the cow model, weather, GPS quality, radio, power, battery, solar, pulse board, collar settings, fence plan, faults)
live in one TOML ranch file. Stack files to combine a ranch with a hardware option; flags on the command line win.

```sh
.venv/bin/python -m opsim.run --ranch sim/ranches/big-rangeland.toml --ranch sim/ranches/gps-poor.toml --days 3
.venv/bin/python -m opsim.ranchfile knobs              # every knob, default, meaning
.venv/bin/python -m opsim.ranchfile check my.toml      # catches typos and bad values
```
Presets and how to write your own: [ranches/README.md](ranches/README.md). Every knob at its default:
[ranches/ALL-KNOBS.toml](ranches/ALL-KNOBS.toml).

Two modes (also a choice in the web page's "New run"):

| Mode | Command | What it does |
|---|---|---|
| Fast | `opsim.run --cows 100 --days 14` | As quick as the machine allows: 40 cows, 1 week in about 10 minutes on the laptop |
| Live | `opsim.run --live --cows 20` | Real time from the current time, 2 days by default, cows moving at normal pace |

A live run keeps going if the page or terminal closes. After a reboot, `--resume` carries on from the last saved minute; it pauses while the
computer sleeps.

Web page: live map, pause/speed/stop, start a run, daily results.

```sh
.venv/bin/python -m opsim.ui          # then open http://127.0.0.1:8787
```

`--host 0.0.0.0` makes it reachable from a phone on the same network; anyone on that network can then control runs.

Long run in the background (survives closing the terminal):

```sh
mkdir -p runs/long
setsid nohup .venv/bin/python -m opsim.run --live --cows 100 --days 2 --out runs/long > runs/long/log.txt 2>&1 &
cat runs/long/status.json     # latest hour
pkill -TERM -f opsim.run      # stop early; the summary is still written
```

**A ranch for the real app:** `--base-port 7700` puts the simulated base radio's USB stream on a TCP port for the base
agent, and `--engine URL` makes the fake owner mark the pasture's troughs on the engine's map (once) and move fences
through its API (password in `OP_PASSWORD`). It
starts from the current time at speed 1, waits `--wait-base` seconds for the agent, and `--resume` carries on from
`<out>/state.npz` after a restart. This page (`opsim.ui`) shows where the cows really are; the ranch app shows only what
the radio told it. Full commands: [server/docs/engine.md](../server/docs/engine.md).

`--origin LAT,LON` puts the pasture's south-west corner somewhere else (default: empty rangeland in eastern New
Mexico). A saved run can't be resumed somewhere else.

Fence experiments: `--plan static` (one paddock; change it yourself from the page), `shift` (one edge in/out every
`--move-days`), `shapes` (rectangle, L, circle, triangle, keep-out around shade), `strip` (strip grazing). `--size`
scales the paddock, `--zone-w` sets the warning zone. On the page: grow/shrink/move the fence, pick a shape, add a
keep-out square, or draw a fence by tapping corners; the warnings-per-hour chart shows the herd relearning.
`summary.json` → `relearn` gives, for each change, the warning rate before, the peak and hours to settle.

These integrated runs test firmware against the cow model and collect data. The independent simulator has its own
behavioural validation targets; neither a firmware pass nor a plausible animation establishes real-herd prediction. `--cow-response poor` runs a herd that responds worse, and
`--outage 20:6` turns the base radio off at hour 20 for 6 hours.

Output in the run folder: raw data in `track.csv`, `pulses.csv` and `events.csv` (columns in `sim/opsim/datalog.py`),
plus `metrics.jsonl` (hourly and daily lines), `status.json`, `summary.json`. A broken safety rule
stops the run (exit code 2; `--keep-going` to carry on). `--help` lists the options; `--set name=value` changes a model
parameter (names in `firmware/sim/sim.cpp`, `opsim_set_param`).

**The cows** ([sim/docs/cow-model.md](docs/cow-model.md)): each is an individual with a gut, thirst, heat, a need to lie,
friends, rank, memory of where she was warned and her own habits. `--weather summer|hot|mild|wet|winter` sets the
days, `--cow name=value` changes a model setting (`sim/opsim/cattle/params.py`), `summary.json` →
`warnings_by_purpose` says what cows were doing when they met the fence, and
`python -m opsim.cattle.calibrate [--fence]` scores the model against its targets. Each run loads its own copy of the firmware library, so rebuilding is safe.

Without `--base-port` a small stand-in (`sim/opsim/backend.py`) plays the Pi, so runs need no database.

Not built yet: sim speed control per collar and the Renode tier. Pulse-board faults: `--fault pulse_fault:START_H[:HOURS[:COLLAR]]`.

## Data from the live demo (VPS)
`tools/vps-pull.sh` copies the demo ranch's data from the VPS into `runs/vps/<UTC stamp>/` and prints a report
(`python -m opsim.vpsreport DIR` re-reads an earlier pull; it also writes `report.md` there). What it holds:
the engine's tables as CSV (reports, events, fences, deliveries, alerts: what the collars sent over the radio) and the
sim's own files as `sim-*` (true cow positions every 5 min in `sim-track.csv`, events, live stats). The visitor table
(IP addresses) is never copied. The report gives, per day: reports received, warnings and pulses per cow-day, escapes,
time outside and in safe mode; per fence: minutes to reach the herd and warnings per cow-hour the day before and the
two days after (learning); and the B1/B2/B7 fence targets once there are 5 full days. Needs sudo on the box.
