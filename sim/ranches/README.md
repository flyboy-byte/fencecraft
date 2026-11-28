# Ranch files

One TOML file describes a whole simulated ranch, so whatever setup we end up with (a real ranch, a chosen board, a
radio, a herd) can be tried without code changes. Code: `sim/opsim/ranchfile.py`.

```sh
.venv/bin/python -m opsim.run --ranch sim/ranches/demo.toml --days 2
.venv/bin/python -m opsim.run --ranch sim/ranches/big-rangeland.toml --ranch sim/ranches/collar-heltec-bench.toml
.venv/bin/python -m opsim.ranchfile knobs        # list every knob with default and meaning
.venv/bin/python -m opsim.ranchfile template     # a file with every knob (same as ALL-KNOBS.toml)
.venv/bin/python -m opsim.ranchfile check sim/ranches/*.toml
```

**Order:** built-in defaults, then each `--ranch` file in turn (a later file wins key by key), then command-line flags.
A key you leave out keeps its default. A misspelt key or a word where a number belongs stops the run with a message.

## Presets
| File | What | Kind |
|---|---|---|
| [ALL-KNOBS.toml](ALL-KNOBS.toml) | Every knob at its default, with a note on each. Generated; a test fails if it goes stale | reference |
| [demo.toml](demo.toml) | The public demo: 30 mixed cattle (dry, pairs with calves, yearlings), NM summer, strip-grazed daily; visitors can edit the fence | ranch |
| [nm-dry-cows.toml](nm-dry-cows.toml) | The cow model's home case: 40 dry cows, 600 × 400 m, one trough | ranch |
| [cper-yearlings.toml](cper-yearlings.toml) | What the cows were fitted to: yearlings on a 135 ha Colorado pasture | ranch |
| [big-rangeland.toml](big-rangeland.toml) | 300 ha, three troughs, five tree clumps, 80 mixed cattle | ranch |
| [collar-heltec-bench.toml](collar-heltec-bench.toml) | ESP32-S3 + SX1262 bench board power (rough; a Claude option, not the owner's pick) | collar layer |
| [radio-hilly.toml](radio-hilly.toml) | More path loss and shadowing | radio layer |
| [gps-poor.toml](gps-poor.toml) | Worse fixes, more dropouts | GPS layer |

## Sections
| Section | What it sets | Where it goes |
|---|---|---|
| `[run]` | cows, days, seed, species, start time, speed, track interval | run flags |
| `[pasture]` | size, origin (lat, lon), troughs (`water`, `more_water`), trees (`shade`), base station, grass | `world.Pasture` |
| `[herd]` | cattle kinds or counts, poor responders, where the herd starts | `cattle.Herd` |
| `[cows]` | the cow model: appetite, water, lying, grazing clock, walking, herd, fence learning, memory | `cattle/params.py` |
| `[weather]` | a named season, or `custom = [tmin, tmax, humidity, cloud, wind, showers/day, shower h]` | `cattle/weather.py` |
| `[gps]` | wander, noise, bad spells, dropouts | `world.GpsModel` |
| `[firmware]` | radio (SF, bandwidth, power, antennas, path loss), power draw, GNSS start, battery, solar, pulse board, movement strategy | `firmware/sim/sim.cpp` Params |
| `[collar]` | warning length, pulse level, training, report interval, movement strategy | the CONFIG the app sends |
| `[fence]` | fake owner's plan: static, shift, shapes, strip; zone width, move timing | `scenario.py` |
| `[faults]` | base radio outages and reboots, collar resets | run flags |

The firmware's hard limits (pulse per event and per day, interval, level ceiling) are **not** knobs: they are
compile-time constants and stay that way (AGENTS.md core rules).

## Adding a knob
- A cow setting: add a field to `cattle/params.py` with a `# note`; it appears in `[cows]` by itself.
- A pasture or GPS setting: add a field or keyword argument with a note (GPS notes live in `ranchfile.gps_knobs`).
- A firmware sim setting: add it to `Params` in `firmware/sim/sim.cpp` and to the `opsim_set_param` table.
- Then regenerate: `python -m opsim.ranchfile template > sim/ranches/ALL-KNOBS.toml`.
