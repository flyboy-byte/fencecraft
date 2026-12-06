# Lab data dictionary

Files in `runs/lab/` (the lab's `--out`; gitignored):
- `jobs.jsonl`: the whole record, one JSON line per finished job. Append-only; the source of truth.
- `dataset.csv`: the same, flattened, rewritten every 10 minutes. One row per job; columns `factor.*` (what was set) and
  `metric.*` (what came out). Load this for analysis.
- `report.md`: the tables, rewritten every 10 minutes. `notes/`: the night-watch's hourly notes.

Columns (all kinds): `id`, `seq`, `kind`, `status` (`ok`, `invalid`: finished but untrustworthy, kept out of every table;
`failed`: killed or crashed; `poison`), `commit` (the code tested), `canary_ok_at_start` (false = started while the canary
disagreed: treat as suspect), `flag_count`/`flags` (findings), `why` (reason for invalid or failed).

**Always filter**: `status == "ok"` and `canary_ok_at_start == True`. Group by `commit` when comparing across time.

Metrics of `sim` and `pair` jobs (simulated cows, real firmware): `containment` (share of cow-time inside the fence),
`escapes_per_cow_day`, `pulses_per_cow_day`, `audio_cues_per_cow_day`, `soc_min`/`soc_mean` (battery charge, 0-1),
`violations_n` (breaks of the firmware's safety rules), `events_dropped`, `stim_faults`, `safe` (collars in safe state).
`pair` jobs name every level in the metric: `containment@0`, `containment@1` ... the baseline is the first level;
paired differences are in `report.md`. `compare` jobs: `fencecraft_*` and `opencollar_*` (inside fraction, escape events,
audio cow-seconds, pulses) in one world.

What this data is: **simulated cattle and collars**. The cow model is fitted to little real data and the collar currents,
GPS error and radio loss are assumptions, not measurements. Trust directions and ratios between settings; don't quote an
absolute number (battery days, escapes per day) as a real-world prediction until the setting has been measured on a board.
