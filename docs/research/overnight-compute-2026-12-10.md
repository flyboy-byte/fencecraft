# Overnight computation: what is worth running, and what it can't tell us (2026-12-10)

Claude's assessment for the owner (PROPOSED). Tags: SEEN (in code or records), MEASURED (run on 2026-12-10, a 4-core
cloud container, **not** the owner's laptop), INFERRED. Runner: `tools/overnight.py`.

## Verdict
Overnight runs are worth it for three narrow jobs and not for the rest. They find where the software creates a problem
and which settings matter. They do not tell us whether the cows are realistic.

## Why not "more runs"
- SEEN: the lab ran 1,068 jobs on 2026-12-06/07 ([audit](../audits/opus-lab-2026-12-07.md)). Its findings were one firmware
  flaw (track mode) and many harness mistakes (herds starting outside the fence, a "pressure" test that lowered pressure).
  None were about cow realism.
- SEEN: the cow model is fitted to one Colorado steer dataset; the held-out half is spent; A passed 20/20 only by tuning
  on the same seed ([cow-model §9](../../sim/docs/cow-model.md)). Repeating a model thousands of times measures the model.
- SEEN: until 2026-12-10 `calibrate --seed 2` and `--seed 3` re-ran the same fence runs (B, G1) as seed 1, because fence
  seeds defaulted to 1 2 3 whatever `--seed` said. Fixed: the default is now seed, seed+1, seed+2.

## What the server ranch can't do that a laptop can
One trajectory, one seed, fixed settings, wall-clock or fast-forward. A laptop can vary one thing at a time with the same
herd (common random numbers) and repeat over many seeds. That is all it adds. Reasoning and the live ranch stay better for
finding *what* is wrong; compute is for *how systematic* and *which setting*.

## The three jobs (all in `tools/overnight.py`)
| Job | Question | Result changes |
|---|---|---|
| `ablation` | Same herd and grazed-down paddock, five arms: cows alone, clean collars, real GPS only, real radio only, both. Which layer first costs containment or adds pulses and warnings? | Where to look: cows, firmware, GPS or radio. Does not cover the engine, database or app layer. Those need the ranch stack (`tools/live_ranch_trial.py`) |
| `sensitivity` | Move every positive float in `cattle/params.py` by +-40 %, same seeds. Which settings are dead, which few drive distance, grazing and spread? | Where cow realism work can pay off, and which dials to delete or fix. Measures the model, not reality |
| `stepcheck` | Do cows act the same at 1 s and 5 s steps? The sandbox fast-forwards; I did not confirm what step it uses | Whether the demo's cows at speed differ from real time |

Not worth running: calibration against more data (overfits one dataset; the useful data is a real GPS walk and real
collars), long-duration stability (the server ranch and `ranch_year.py` cover it; one checkpointed 90-day run is enough),
broad random-seed failure hunting (the lab did it).

## Cost (MEASURED here, scale for the laptop with `bench`)
- Standalone cow world: about 0.45 cow-days per second per core at 1 s steps; 4 processes in parallel scaled almost
  linearly (30 cows x 2 days, 138 s each).
- Full ranch with firmware: 20 cows for 6 sim hours took 28 s on one core, about 0.18 cow-days per second.
- Estimates for the 5500U (6 cores, 12 threads; INFERRED, unmeasured): sensitivity at 4 seeds is 410 runs of about 80 s,
  so roughly 9 CPU hours, 2-3 h wall on 5 workers. Ablation at 24 seeds x 5 arms x 50 cows x 3 days is about 18 CPU hours
  for the integrated arms, so use `--seeds 12` first. Run `bench` before choosing.

## How to run
```
python -m venv .venv && .venv/bin/pip install -e '.[dev]'          # once, if not done
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build
tools/overnight.py bench                           # 10 min: workers vs speed and memory; pick workers
tools/overnight.py stepcheck --seeds 4             # first: cheap, may explain the demo
tools/overnight.py ablation --seeds 12 --snapshot  # then
tools/overnight.py sensitivity --seeds 4 --snapshot
tools/overnight.py report runs/overnight/<folder>  # any time; also run at the end automatically
```
`--snapshot` freezes HEAD under the output folder so you can keep editing. Rerunning the same command resumes. Output
(in git-ignored `runs/overnight/`): `manifest.json` (commit, dirty flag, versions, workers), `results.jsonl` (one line per
job), `report.md`, and for every failed, invalid or flagged job a `jobs/<id>/` folder with the exact command and log.
Close heavy programs, and keep `--workers` at physical cores minus one.

## How to read the results
- A job that crashed or produced no summary is `invalid`, listed by name, and excluded from the tables.
- Ablation: compare arms within the same seed set. The first arm that moves containment is the layer. With 12 or more
  seeds, a difference over twice its standard error is a systematic effect; below that, it is luck.
- Sensitivity: `z` is the change in units of baseline seed-to-seed spread; under 1 on every metric is "dead on these
  metrics". With fewer than 4 seeds the spread is a rough guess.
- Any finding is about simulated cattle. Nothing here changes a decision on real cows until measured on a real herd.
