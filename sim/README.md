# Simulator (tier A)

The real firmware core (`firmware/common`) built for the host, with a simulated radio, GPS receiver, battery and pulse
board (`firmware/sim`), driven by Python models of cows, GPS error, sun, pasture and a fake owner who moves fences
(`sim/opsim`). Plan: [docs/sim/simulator.md](../docs/sim/simulator.md). Every model number is a guess until bench data replaces it.

```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'      # once
.venv/bin/python -m opsim.run --cows 10 --days 7 --out runs/week
```

**Knobs: describe any ranch in a file.** 150 settings (pasture, troughs, trees, grass, herd and cattle kinds,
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

### Local ranch sandbox

Open the simulator web page and choose **Start sandbox**. Each run starts with 30 simulated cattle at 10× speed.
Choose normal conditions, poor GPS, hilly radio coverage, or a base radio outage for the first 30 pasture minutes.
Use the fence controls to set a move and choose when it should take effect. The target fence panel shows confirmed
active collars, stored fences, missing confirmations, and missed activation deadlines. The outside count uses the
simulator's true positions. In the field the operator would only have collar reports.

Each sandbox is a separate local run. The simulator page lists all runs on the machine and anyone who can reach this
local server can control them. Browser-owned sandboxes on the shared ranch app are planned separately.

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
agent, and `--engine URL` makes the fake owner move fences through the engine's API (password in `OP_PASSWORD`). It
starts from the current time at speed 1, waits `--wait-base` seconds for the agent, and `--resume` carries on from
`<out>/state.npz` after a restart. This page (`opsim.ui`) shows where the cows really are; the ranch app shows only what
the radio told it. Full commands: [docs/design/engine.md](../docs/design/engine.md).

`--origin LAT,LON` puts the pasture's south-west corner somewhere else (default: empty rangeland in eastern New
Mexico). A saved run can't be resumed somewhere else.

Fence experiments: `--plan static` (one paddock; change it yourself from the page), `shift` (one edge in/out every
`--move-days`), `shapes` (rectangle, L, circle, triangle, keep-out around shade), `strip` (strip grazing). `--size`
scales the paddock, `--zone-w` sets the warning zone. On the page: grow/shrink/move the fence, pick a shape, add a
keep-out square, or draw a fence by tapping corners; the warnings-per-hour chart shows the herd relearning.
`summary.json` → `relearn` gives, for each change, the warning rate before, the peak and hours to settle.

The cows only need to be believable enough to push the firmware into awkward situations; the runs test the firmware
and collect data, they don't predict real cattle. `--cow-response poor` runs a herd that responds worse, and
`--outage 20:6` turns the base radio off at hour 20 for 6 hours.

Output in the run folder: raw data in `track.csv`, `pulses.csv` and `events.csv` (columns in `sim/opsim/datalog.py`),
plus `metrics.jsonl` (hourly and daily lines), `status.json`, `summary.json`. A broken safety rule
stops the run (exit code 2; `--keep-going` to carry on). `--help` lists the options; `--set name=value` changes a model
parameter (names in `firmware/sim/sim.cpp`, `opsim_set_param`).

**The cows** ([docs/sim/cow-model.md](../docs/sim/cow-model.md)): each is an individual with a gut, thirst, heat, a need to lie,
friends, rank, memory of where she was warned and her own habits. `--weather summer|hot|mild|wet|winter` sets the
days, `--cow name=value` changes a model setting (`sim/opsim/cattle/params.py`), `summary.json` →
`warnings_by_purpose` says what cows were doing when they met the fence, and
`python -m opsim.cattle.calibrate [--fence]` scores the model against its targets. Each run loads its own copy of the firmware library, so rebuilding is safe.

Without `--base-port` a small stand-in (`sim/opsim/backend.py`) plays the Pi, so runs need no database.

Not built yet: sim speed control per collar, pulse-board fault injection from the command line, and the Renode tier.

## Data from the live demo (VPS)
`tools/vps-pull.sh` copies the demo ranch's data from the VPS into `runs/vps/<UTC stamp>/` and prints a report
(`python -m opsim.vpsreport DIR` re-reads an earlier pull; it also writes `report.md` there). What it holds:
the engine's tables as CSV (reports, events, fences, deliveries, alerts: what the collars sent over the radio) and the
sim's own files as `sim-*` (true cow positions every 5 min in `sim-track.csv`, events, live stats). The visitor table
(IP addresses) is never copied. The report gives, per day: reports received, warnings and pulses per cow-day, escapes,
time outside and in safe mode; per fence: minutes to reach the herd and warnings per cow-hour the day before and the
two days after (learning); and the B1/B2/B7 fence targets once there are 5 full days. Needs sudo on the box.
