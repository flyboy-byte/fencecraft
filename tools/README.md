# Tools

- `opcodec/`: Python codecs for STATUS/EVENT/ACK/CONFIG payloads, fence blobs and downlink frames, and the base radio's USB link (COBS + CRC16). Mirrors `firmware/common`; the simulator cross-checks the two.

- `twa-assetlinks.py`: generate a Digital Asset Links document from an Android package and public certificate.
- `local-ranch.sh`: database, engine, agent and a simulated ranch on this computer, in the background.
- `runs_archive.py` + `runs_catalog.toml`: every run folder in `runs/` turned into one archive (`runs/archive/`: a SQLite database of campaigns, simulator runs, trial results, lab jobs and paired levels, searchable reports; a bundle of the small result files; a data card). The catalog says what each folder was for and whether its numbers still count; edit it and rebuild (`python tools/runs_archive.py`, about a minute). Publish a new copy as a GitHub release `runs-archive-<date>` (owner chose public releases, 2026-12-07); scan the bundle for secrets, IPs, emails and home paths first.
- `lab/`: the long-running test lab (2026-12-06): a supervisor that runs sim, OpenCollar-comparison, engine and regression jobs for days, on a pinned commit, with a canary, validation, resource guards, a localhost UI and an hourly Haiku night-watch. Kinds: sim, compare, engine, herdmove, fw, fwasan, native, pytest, fuzz, peer, ocunit, ocpower. Start: `tools/lab/lab.sh setup` then `install-service`; `tools/lab/lab.sh status`; recipes and boundaries in `tools/lab/RUNBOOK.md`.
- `overnight.py`: unattended experiments with no AI tokens: `bench` (speed on this machine), `ablation` (which layer breaks containment, many seeds), `sensitivity` (which cow settings matter), `stepcheck`; resumable, keeps a folder per failed job, `report` writes tables. Why and how: [docs/research/overnight-compute-2026-12-10.md](../docs/research/overnight-compute-2026-12-10.md).
- `overnight_night.sh`: the whole night in one command (bench, stepcheck, ablation 12 seeds, sensitivity 4 seeds), laptop kept awake, resumable by date.
- `soak.py`: leaves a whole simulated ranch running, injects restarts and outages if asked, then reports crashes,
  lost events, memory and disk growth, and every alert checked against where the cows really were.
- `build_collar.sh` + `image_label.py`: board builds; each variant (pulse board, UART base, other LoRa settings) in its own
  folder, and a labelled image in `runs/images/` whose settings are read back from the build (a mismatch is refused).
- `vps-pull.sh`: copies the live demo's and every sandbox ranch's data from the VPS into `runs/vps/<stamp>/` and reports on the live one
  (sim/README.md). Visitor addresses stay on the box. A sandbox is deleted about two weeks after it was last opened: pull before then.
- `ranch_moves.py runs/vps/<stamp>`: every herd move in a pull as tuning data: `moves.csv` (time, cows in, warnings, pulses, escapes),
  `steps.csv` (one row per shrink step) and `moves.jsonl` (the engine's whole plan, to rebuild a case).
- `fleet.py`: one digest of every ranch on the server (live and each sandbox): fence, collars, move, alerts and the
  last 24 sim hours of what the herd did and why. Saves to `runs/fleet/`. Runs `engine.fleet` there over ssh (#99).
- `research-export.py`: archive authorized demo observations and daily totals in SQLite ([runbook](../deploy/docs/demo-operations.md#data-collection)).
- `research-coverage.py`: check a private demo archive and summarize observed and missing ranch hours.
- `gps_sweep.py`: G1, the same herd and fence at several GPS errors; warnings deep inside the line, pulses, escapes, and the error each run actually produced (radial p50/p95, across the line, wrong side). Writes `manifest.json` and `summary.md`; output under `runs/`.
- `ranch_year.py`: a ranch-year report (Phase 3, first cut): four season samples with the real firmware (own date,
  own weather; first day not counted), weighted into a year: cues and pulses per head, containment, battery by season
  (days on battery for the worst collar), uplink loss split into range and collisions, the bases the land needs.
  `--faults` also runs each season with a bad week (`FAULT_PLAN`: GPS spell, muddy panel, failing cell, broken pulse
  board, a night's base outage, a base restart, random collar resets) in its own table. Resumable.
- `bases_needed.py`: bases a ranch needs, from the simulator's radio model (path loss, shadowing, sensitivity read
  from `firmware/sim/sim.cpp`): enough reach for every point of the land (layout searched: greedy, square and hex)
  and enough slots and move airtime for every collar. Flat-land floor: terrain needs a site walk.
- `trial_jobs.py`: how both trials run their jobs: each run saved to `<out>/done/` as it finishes, failures to
  `<out>/failed/` with the error; run again with the same `--out` to carry on (`--fresh` starts over).
  `opsim.cattle.calibrate` keeps its finished runs the same way.
- `live_ranch_trial.py`: the public ranch's layout (static owner, 4 paddocks, troughs, looping rotation) on this
  computer; says whether the rotation's moves finish and where the herd waits.
- `ranch_diag.py` (`--scenario start|money|send`, `--gnss-mode`): one reproducible sandbox ranch (50 head by default), every time a cow truly crosses the active fence logged with what each layer was doing (her own reason, the collar's state and margin, the fence version it held, the sound). Truth and the collar's belief are kept apart, so a cow outside can be told from a collar that thinks she is. Same needs as `herd_move_trial.py`; makes its own database.
- `herd_move_trial.py` (`--water back|front`): runs Move herd on simulated cows through the real engine and firmware, and says how long
  crossing took and whether anyone was left outside a fence.
- `rehearse/`: upgrade and rollback rehearsals run before a deploy, on this computer. Build `old/`, `new/` (`git
  archive` of the two releases) and `old-venv/`, `new-venv/` in a folder on a disk with over 1 GiB free; start the
  database with `docker run -d --rm --name fc-pg --network host -e POSTGRES_PASSWORD=test --tmpfs
  /var/lib/postgresql/data openpasture-db -p 55439 -c listen_addresses=127.0.0.1`; then, with absolute paths, `python
  tools/rehearse/rehearse_stepN.py <that folder> <repo>`. One script per step; `rehearse.py` is the first one and holds
  the shared helpers. A later release may break an older script: they record what was checked at the time.
  **Keep the next one to about 10 minutes** (owner agreed 2026-11-30): in its own `sim()`, run the live sim with
  `--speed=600 --move-days=0.1` (a fence move every 2.4 ranch hours, 15 s apart) instead of 120x and daily moves,
  which made `rehearse_paddocks.py` take 40 minutes waiting for strip moves. A sped-up live sim that restarts moves its
  clock back to the real time, so check collars by their reports, not the engine's collar table (HANDOFF §4).
  `rehearse/box_check.py` is different: it runs on the server after a deploy.
- `loadgen.py`: loads the engine with a synthetic herd and times the speed targets (server/docs/engine.md).

- `relay_timing.py`: does a fence fit the collar's receive window through one or two fixed relays ([study](../base/docs/repeater-scope.md)).
- `bridge_path.py`: clearance and path loss for a point-to-point link from a terrain profile.
- `base_wan_meter.py`: counts the bytes a base agent sends and receives through a local proxy, TLS included.
- `ina219_log.py`: battery current to CSV from an INA219 on a Pi ([bench plan](../docs/research/collar-energy/bench-and-range-plan.md)).
- `ranch_quote.py`: a managed ranch's price, cost and support margin, beside competitors' published prices.
- `airtime.py`: offered airtime for reports and fence moves.

[USB bench pairing](bench-pair.md) covers a fresh Wio collar and T096 base. Log decoders remain open.

- The simulated ranch manager moved to `sim/opsim/manager.py` (`python -m opsim.manager`, F29).
