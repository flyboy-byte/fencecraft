# Simulated faults: what, how often, and how much to trust it (F2, 2026-12-01)

Why the sim has faults at all (owner, 2026-12-01: "i still need realism and faults"): the app must show and survive a
real ranch's problems (no GPS, a quiet collar, a dead base station), and later the real firmware must too. Seeing the
screens handle them is the point; the **rates are estimates** until real collars are measured.

Evidence labels: **MEASURED** (from real hardware or data), **DATASHEET** (a part's published figure), **INF** (an
informed guess), **PHYSICS** (a standard model with guessed constants).

## Every fault

| Fault | Default (Realistic) | Knob | Source | What the app shows |
|---|---|---|---|---|
| GPS bad-geometry spell (error x3) | starts ~every 6 h per collar | `gps.bad_every_h`, `bad_factor` | INF | wider track scatter |
| GPS dropout (no fix) | ~every 12 h per collar in open sky, more lying down or under trees | `gps.drop_every_h`; `cows.lying_gps_penalty` 1.5, `shade_gps_penalty` 1.4 | INF | "No GPS" alert after ~1.5 report intervals; "Waiting for GPS" |
| GPS wander | 1.5 m slow wander, 0.5 m fix noise | `gps.sigma_m`, `white_m`, `tau_s` | DATASHEET-ish (u-blox class open sky) | position jitter |
| GPS start-up | 32 s cold, 3 s hot (within 4 h) | `firmware.ttff_cold_ms`, `ttff_hot_ms` | DATASHEET | "Waiting for GPS" after a reboot |
| Radio frames lost | log-distance path loss, exp 2.9, 6 dB shadowing, -124 dBm sensitivity, 6 dB capture | `firmware.pl_exp`, `shadow_db`, `sens_dbm`, `capture_db` | PHYSICS (SX1262 sensitivity: DATASHEET) | late reports; "Not heard" |
| Collar reset | off (0 per collar per day) | `faults.reboots_per_day` | INF | BOOT events; brief "Waiting for GPS" |
| Base radio outage | none | `faults.outage` [[start h, hours]] | scenario | "Base radio unplugged" / "No collar heard" |
| Base radio reboot (loses its memory) | none | `faults.base_reboot` [hour] | scenario | delivery catches up |
| Battery and solar | 3000 mAh, starts 85 %, solar by sun angle and cloud, no charge below 0 / above 45 C | `firmware.batt_mah`, `soc0` | INF (power numbers "replace with T3/T4 measurements") | battery %, "Low battery" |
| Pulse board misfire / fault | only if injected (`opsim_inject`); the sandbox drill and `--fault pulse_fault` inject a stuck charger switch, which latches a fault at once (pulse off until reset) | test API, drill, `--fault` | INF | "Pulse misfire", "Pulse board fault" |
| Sim restart | collars reboot; base held deaf until they have a fix (F3) | — | sim artefact, not a real fault | nothing (by design) |

## Fault levels in a sandbox (F1)
Advanced settings → **Faults: Off / Realistic / Harsh**.
- **Off**: no GPS spells or dropouts, no resets or outages. Radio losses stay (they are physics).
- **Realistic**: the preset's own values above.
- **Harsh**: poor antenna (`sim/ranches/gps-poor.toml` values), 0.5 resets per collar per day, base radio off 2 h once,
  from sim hour 20 of the run; base radio reboot once at sim hour 12.

## Break something now (F4, 2026-12-01)
Sandbox More tab → **Break something**: unplug the base radio for 30 min, block one collar's GPS for 1 h, reset one
collar, break one pulse board for 2 h (firmware `opsim_inject` kind 1), cover one solar panel in mud for 3 days (a tenth of the charge, INF), **start one battery failing** (E3: a leak
growing 1 mA a day to 30 mA, INF), or **break one collar strap** (E2: the collar lies where
it fell, still, its cues reach no one; the engine's "Hasn't moved" alert fires after 8 ranch hours) and **put it back
on**. On a cow's page (2026-12-05, O59): **Collar dies** (`opsim_collar_kill`: it never wakes, sends or sounds
again) and **Fit a spare collar** (only for a dead one: `opsim_collar_init` on the same slot with the next free id,
blank flash, full battery, no fence; its faults go with the old collar; the engine sees a new blank collar, which the
rancher moves her onto with Put a spare collar on her). Ids and dead collars are in `state.npz` (`ids`, `dead`).
`POST /api/sandbox/drill {kind, collar_id?}`
queues it in the ranch's meta; the worker applies it at its next sync (`Runner.drill`) and lists what it did in meta
`drills_done`.

## The fault timeline (E3, 2026-12-01)
Every timed fault is a part with a start and an end in ranch time (`sim/opsim/faults.py`): base off, GPS off, pulse
board broken, muddy panel, failing battery. Drills put one on it from now; `--fault KIND:START_H[:HOURS[:COLLAR]]` or a
ranch file's `[faults] fault = [...]` schedule them (a sandbox's settings validate the same strings); `--outage` becomes
base-off faults. The runner reads the timeline each second; `state.npz` keeps it (`faults`), with dropped collars
(`collars_off`), so **a restart no longer ends a drill** (was F5). A resumed run uses the saved timeline, not the
command line's. Not on it yet: base reboots (`--base-reboot`, still by step) and random collar resets.

## Physical batteries across restarts (2026-12-01)
`state.npz` now keeps a float64 `batteries` row per collar: state of charge, consumed mAh, credited solar mAh and
stimulus-board energy use, and the charge reference used by the energy balance (including at empty/full limits).
This is simulated physical state, separate from firmware nonvolatile memory. A worker
resume restores it as well as the fault timeline; a CPU reset still reboots the firmware, without replacing its cell.
The native ABI exposes this separately (`OpSimBattery`), so physical persistence need not depend on a firmware flash
layout. Firmware pulse limits and the radio protocol are unchanged.

Checkpoints made before this addition still load, but their missing battery history cannot be reconstructed: cells
start at configured `soc0` on that first upgrade, with a console message. Later saves preserve the physical state.
This is battery continuity, not exact native replay: radio/firmware RAM and pulse-capacitor charge still restart.
The sandbox's "Inside the collar right now" card shows cell totals (used/solar mAh) and the current fault leak in mA;
these come from the physical battery part, alongside what the radio last reported. Tests include a leaking cell,
an almost empty cell retaining the firmware low-battery safe reason, and an old checkpoint.

## When real collars exist
Replace each INF row with a measured rate (bench and field logs), keep the old value in this table struck through
with the date, and re-run the scoreboard and a sandbox week. Until then, nothing here is a claim about real hardware.
