# Fencecraft

> [!NOTE]
> Pre-hardware. A firmware core, a herd simulator, a base agent, a backend and a ranch app run together in
> software, and run as a public demo at https://ranch.flyboybyte.com: no hardware yet. The spec is v0.1. Many
> details are **proposals, not decisions**. [docs/decisions.md](docs/decisions.md) marks each one CHOSEN or LEANING (owner), PROPOSED
> (Claude's suggestion) or OPEN, with why. Nothing is locked. Formerly Open Pasture, another project's name (decision #10); code, paths, the demo and most docs still use the old one.

Open-source virtual fencing and herd management for **cattle** first, **sheep** later: solar GPS collars that keep animals inside a
fence drawn on a map, using a rising audio cue and, only if the animal keeps going, a small capped pulse. A cheaper,
repairable, subscription-optional alternative to Nofence, Halter, Vence, eShepherd and Monil.

![stage](https://img.shields.io/badge/stage-live%20software%20demo-lightgrey)
![species](https://img.shields.io/badge/species-cattle%20first-6a994e)
![radio](https://img.shields.io/badge/radio-LoRa%20915%20MHz-blue)
![region](https://img.shields.io/badge/region-TX%20%2F%20NM-orange)

**[Website and manual](https://flyboy-byte.github.io/fencecraft/)** · [Roadmap](ROADMAP.md) · [Plan](PLAN.md) · [Features](app/docs/features.md) · [Spec](SPEC.md) · [Decisions](docs/decisions.md) · [Status](#status) · [How it works](#how-it-works) ·
[Docs](#docs) · [For coding agents](AGENTS.md)

---

**The fence lives on the collar.** Each collar carries its fence polygon and checks every GPS fix itself, so the radio
is never in the loop between "animal heading out" and "cue". LoRa only carries status, alerts and new fences. A
Raspberry Pi base station relays to a self-hostable backend that keeps location history, grazing heat maps, welfare logs
and device health.

**Welfare limits are hardware and compile-time, not settings.** Audio always comes first. A pulse only follows a full
audio cue while the animal is still heading out, and it stops after a few tries (escape state) until the animal comes
back. The energy ceiling is set by the pulse circuit's parts, far below electric-fence limits. Nothing over the air can
fire a pulse or raise a limit.

---

## Status

What exists, versus what is only written down (checked 2026-12-05; live release `0b0297a`). Feature by feature:
[app/docs/features.md](app/docs/features.md). How each part behaves, in truth tables: [the manual](https://flyboy-byte.github.io/fencecraft/manual.html) ([source](docs/manual.md)).

| | Area | State |
|---|---|---|
| ✅ | **Public demo** | Live: 30 simulated cows running the real collar firmware, explainer, feedback form, history playback ([deploy/vps/](deploy/vps/README.md)) |
| ✅ | **Ranch app and engine** | Map, saved paddocks, rotation plans with lanes, herd moves (open or guided; rotations use guided), strip grazing, groups, Off fence per cow, a training week, spare-collar swap, alerts (escapes checked against the fence; phone delivery status), history, grazing heat map, exports including a grazing record; 375 Python tests passed, none skipped, at the last full check (2026-12-05) ([engine.md](server/docs/engine.md)) |
| 🚧 | **Collar firmware core and base radio** | 50 host tests; runs unchanged in the simulator. Builds for the Seeed Wio Tracker L1 under Zephyr (`firmware/collar`, `tools/build_collar.sh`, 2026-12-04). Never run on a board or in Renode |
| 🚧 | **Ranch-year report** | A year on a ranch from four season samples with the real firmware: cues, pulses, containment, battery by season, radio loss (`tools/ranch_year.py`). First run found battery life set by paddock size ([PLAN §4b](PLAN.md)) |
| 🚧 | **Other collars in the same world** | OpenCollar's own C core runs against our cows, one store per collar, 15 acceptance cases (`sim/opsim/devices.py`, `tests/test_opencollar.py`); cow response to its beeps not modelled yet |
| 🚧 | **Herd simulator** | Cattle fitted to 17,553 days of real USDA steer collars: scoreboard 72/81 (2026-12-01), 6 of 9 checks on held-out steers. Fence behaviour still off target: warnings rise over a week (B2 2.08, 2026-12-02) where studies show them flat ([cow-model §9](sim/docs/cow-model.md)). One engine since 2026-12-01: cows, land, collars, faults and drills in one world ([ranch-engine](sim/docs/ranch-engine.md)) |
| 🚧 | **Base agent** | Tested against the simulator, including kills and restarts. Never met a real radio or a Pi |
| 🚧 | **Sandbox** (your own ranch per browser) | Live at [ranch.flyboybyte.com/mine](https://ranch.flyboybyte.com/mine): all settings, fast-forward, moves, fault drills (a collar dying and a spare fitted, too), the collar inspector; 4 ranches run at once; not load tested ([sandbox-scope](docs/history/scopes/sandbox-scope.md)) |
| ❌ | **Hardware** | Paused. Board chosen (Seeed Wio Tracker L1), none bought; no pulse board built |
| ❌ | **Bench or animal tests** | None |

---

## How it works

```
Collar: GPS + accelerometer + buzzer + pulse stage + solar/cell + LoRa
   | fence decision made here, logs kept here
   v  LoRa 915 MHz, own protocol (star + 1-2 repeaters, time slots, AES-CCM)
[solar repeater, only where coverage needs it]
   v
Base: Raspberry Pi 4 + base-radio board on USB, store-and-forward
   v  home internet / Starlink / LTE
Server (Pi 4 or cloud): engine -> PostgreSQL/PostGIS -> API -> web/phone app, alerts
   ^  downlink: versioned fences and settings, acked by each collar
```

| Owner's current choices | Still open or proposed |
|---|---|
| Real collars to sell; software demo first | |
| Cattle first, sheep later; two collar variants, shared electronics; named Fencecraft | Exact collar board (proposal: nRF52840 board with LoRa + GPS on it) |
| Fence logic on the collar; own firmware and radio protocol, not Meshtastic | Pulse circuit and energy targets |
| LoRa, US 915 MHz | Radio parameters, report interval |
| Raspberry Pi base station (a Pi 4 is on hand) | Base power at the antenna site |
| Reuse existing open projects before building | |
| Phase 1 under $500, cheapest viable kit | |

---

## Try the simulator

```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m opsim.ui        # http://127.0.0.1:8787 → New run
```
Details, modes (fast / live real time) and experiments: [sim/README.md](sim/README.md). With the real app on top of it:
`tools/local-ranch.sh up` ([server/docs/engine.md](server/docs/engine.md)), or all in containers: [deploy/README.md](deploy/README.md).

---

## Where it's going

The goal is real collars to sell, with the demo and sim as the proving ground. Next: one ranch engine that runs the
real collar firmware, the radio, the base, the engine and the app together, as a test harness, a what-if business
simulator and a demo at once; then the collar as it will ship (Seeed Wio Tracker L1). Hardware is paused, not cancelled.
The road, phase by phase: [ROADMAP.md](ROADMAP.md). Where we are on it and open items: [PLAN.md](PLAN.md).

---

## Docs

Start with **[SPEC.md](SPEC.md)**, then **[docs/decisions.md](docs/decisions.md)** (every decision, who made it, why).
The road: **[ROADMAP.md](ROADMAP.md)**. Coding agents: **[AGENTS.md](AGENTS.md)**.
**Every doc, sorted by folder with its status: [docs/README.md](docs/README.md).**

| Most used | |
|---|---|
| [ROADMAP.md](ROADMAP.md) | The road: one engine → the collar as it will ship → the business in the engine → show it → hardware |
| [PLAN.md](PLAN.md) | Where we are on the road, next steps, open items |
| [app/docs/features.md](app/docs/features.md) | Every feature and where it stands |
| [docs/manual.md](docs/manual.md) | How it all works, in truth tables (also [on the website](https://flyboy-byte.github.io/fencecraft/manual.html)) |
| [docs/audits/claude-full-audit-2026-12-02.md](docs/audits/claude-full-audit-2026-12-02.md) | Latest full audit, fixed the same day; what's left is PLAN §4b |
| [firmware/docs/firmware-spec.md](firmware/docs/firmware-spec.md) | Collar firmware: geofence, cue state machine, hard limits |
| [firmware/docs/protocol-spec.md](firmware/docs/protocol-spec.md) | Radio protocol |
| [server/docs/engine.md](server/docs/engine.md) | Base agent, engine and ranch app as built |
| [sim/docs/cow-model.md](sim/docs/cow-model.md) | How the sim cows behave, and their targets |
| [sim/docs/cow-fitting.md](sim/docs/cow-fitting.md) | Cows fitted to real collars: scores, how to redo |
| [firmware/docs/hardware-options.md](firmware/docs/hardware-options.md) | Hardware menu (board: Wio Tracker L1, #101) |

---

## Repo layout

```
firmware/   common/ (firmware core + host tests), sim/ (simulated HAL, libopsim)   [built]
            collar/ (the core on the Wio Tracker L1, Zephyr)                       [builds; never run]
sim/        opsim: runner, web page; cattle/ cow model, fitting to real data       [built]
tools/      opcodec (radio, fence and USB codecs), load generator                  [built]
tests/      Python tests: herd vs studies, agent, engine, whole chain              [built]
base/       Raspberry Pi base agent                                                [built]
server/     engine: ingest, database, API, fence pipeline, alerts                  [built]
app/        ranch app (PWA)                                                        [built]
deploy/     VPS install (live) and Docker Compose (laptop only)                    [built]
site/       the GitHub Pages website; tools/build_site.py adds docs/manual.md       [built]
hardware/   stimulus/ pulse board project (pcb-design scaffold); collar, base     [scoping]
docs/       design, sim, hardware, scope, research, background, audits
            (index: docs/README.md)
runs/       run output and downloaded data, git-ignored
```
Board support (`firmware/boards`, `firmware/collar`) doesn't exist yet: the framework is open (#51).

## License

GNU General Public License, version 3 or (at your option) any later version: [LICENSE](LICENSE). Chosen by the owner
2026-11-30 (decision #9), "for now": it may change, and while the owner holds all the copyright that is his to do.
Third-party code keeps its own licence.

Owner: [flyboy-byte](https://github.com/flyboy-byte). Collaborator: sidewinderzz.
