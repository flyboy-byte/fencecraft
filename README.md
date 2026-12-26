# Fencecraft

**An open-source virtual-fence GPS collar for cattle that you buy once and own.** Draw a fence on a map. The collar
keeps the cow inside it with a rising tone, and only if she keeps walking out, a small capped pulse.

![stage](https://img.shields.io/badge/stage-pre--hardware%2C%20pulse%20board%20v1%20in%20production-orange)
![species](https://img.shields.io/badge/species-cattle-6a994e)
![radio](https://img.shields.io/badge/radio-LoRa%20915%20MHz-blue)
![license](https://img.shields.io/badge/license-GPL--3.0--or--later-blue)

**[Live demo](https://demo.fencecraft.flyboybyte.com)** · [Website](https://fencecraft.flyboybyte.com) · [Manual](https://fencecraft.flyboybyte.com/manual.html) ·
[Status](#status) · [How it works](#how-it-works) · [Try it](#try-it) · [Contribute](#contribute) ·
[Roadmap](ROADMAP.md) · [Plan](PLAN.md)

> [!IMPORTANT]
> **Pre-hardware.** Everything below runs in software: the real collar firmware drives simulated cows. No collar has
> been built, no animal has worn one, and no rancher has used it yet.

---

## The short version

Commercial virtual fencing (Nofence, Halter, Vence, eShepherd, Monil) works, but it is a subscription on hardware you
never own. Fencecraft aims for the same job with a collar you buy once, a LoRa base on a Raspberry Pi, and a backend
you can run yourself for free. A paid managed service is optional, never required.

Two ideas set it apart:

- **The fence lives on the collar.** Each collar holds its fence and checks every GPS fix itself. The radio is never
  between "cow heading out" and "tone". LoRa only carries status, alerts and new fences.
- **Welfare limits are in the hardware and the compiled firmware, not in settings.** Sound always comes first. A
  pulse follows only a full warning, only while she is still heading out, and stops after a few tries. The pulse
  circuit's parts cap the energy. Nothing sent over the air can fire a pulse or raise a limit.

<p align="center">
  <img src="docs/images/ranch-demo.png" alt="The ranch app on the live demo: a satellite map with two paddocks, 30 cows shown as green dots, a move card at the top left" width="78%">
  <br><sub>The live demo: 30 simulated cows running the real collar firmware, seen through the ranch app.</sub>
</p>

---

## Status

What actually runs, versus what is only designed. Feature by feature: [app/docs/features.md](app/docs/features.md).

| | Part | State |
|---|---|---|
| ✅ | **Live demo** | [demo.fencecraft.flyboybyte.com](https://demo.fencecraft.flyboybyte.com): 30 simulated cows on the real collar firmware, history playback, feedback form. Your own private ranch at [/mine](https://demo.fencecraft.flyboybyte.com/mine) |
| ✅ | **Website** | [fencecraft.flyboybyte.com](https://fencecraft.flyboybyte.com): the pitch for ranchers, a builders page and the manual. Source in [site/](site/) |
| ✅ | **Ranch app and engine** | Map, paddocks (import from KML/KMZ/GeoJSON), rotations with lanes, herd moves, strip grazing, groups, training week, spare-collar swap, herd and chute-day records, alerts (ntfy or web push), grazing planner, setup checklist, history, grazing heat map, exports |
| 🚧 | **Collar firmware** | Geofence, warning state machine, hard limits, radio protocol: host-tested (`firmware/build/op_tests`), and it runs unchanged in the simulator. Runs on the Seeed Wio Tracker L1 and Heltec T096 (Zephyr): **GPS and radio passed a first field test 2026-12-25; the fence rules have not run on a board yet** |
| 🚧 | **Base agent** | Tested against the simulator, including kills and restarts. Never met a real radio or a Pi. A Pi-free version for a small board with a cell modem runs in Zephyr's simulator against the real engine (`firmware/base_host/`), and an ESP32 version with LTE builds (`firmware/base_esp32/`). [Where a base can go and what can take it down](base/docs/base-options.md) |
| 🚧 | **Herd simulator** | Cattle fitted to 17,553 days of real USDA collar data. Fence behaviour is still off target ([cow-model](sim/docs/cow-model.md)) |
| 🚧 | **Pulse board v1** | 68 × 60 mm: a ~300 V store fired by an SCR into an output transformer. Schematic and layout generated from code, every part checked against its ratings, checks passing; **ordered 2026-12-15, never built**. This board is the project's go/no-go ([what it must do](hardware/stimulus/REQUIREMENTS.md), [readiness](hardware/stimulus/docs/readiness-v1.md)) |
| ❌ | **Output transformer (T2)** | Not chosen. The owner's own fence energiser is the reference to measure; a maker spec is written, nothing sent ([t2-spec](hardware/stimulus/docs/t2-spec.md)) |
| 🚧 | **Hybrid pulse stage** | A research prototype, separate from v1: a kV trigger coil breaks the hair and the store delivers, no output transformer. Both boards routed clean; not ordered ([hardware/hybrid](hardware/hybrid/README.md)) |
| 🚧 | **Whole-collar design** | Drawn in CAD and rendered (picture below): top unit with a solar lid and two cells, strap loop, electrodes, counterweight. Sizes are estimates; **nothing is built** |
| 🚧 | **Phone collar app** | An Android app that runs the collar firmware or logs GPS on a phone ([app/android](app/android/)); released, not yet installed on a phone |
| ❌ | **Collar hardware** | Board chosen (Seeed Wio Tracker L1). A Wio and a Heltec T096 are in hand (2026-12-23), not tested yet: GPS current and radio range come first; the firmware builds for both |
| ❌ | **Bench, field or animal tests** | None |

<p align="center">
  <img src="docs/images/collar-concept.jpg" alt="Computer render of the Fencecraft collar: a dark top box with a solar panel on a tan strap loop" width="48%">
  <br><sub>A render, not a photo: the collar as drawn so far. Nothing here has been built or worn by a cow.</sub>
</p>

How each part behaves, in truth tables: [the manual](https://fencecraft.flyboybyte.com/manual.html).

---

## How it works

```
Collar: GPS + accelerometer + buzzer + pulse stage + solar/cell + LoRa
   |  fence decision made here, logs kept here
   v  LoRa 915 MHz, own protocol (star + 1-2 repeaters, time slots, AES-CCM)
[solar repeater, only where coverage needs it]
   v
Base: Raspberry Pi + LoRa radio on USB, store-and-forward
   v  home internet / Starlink / LTE
Server (Pi or cloud): engine -> PostgreSQL/PostGIS -> API -> phone app, alerts
   ^  downlink: versioned fences and settings, acknowledged by each collar
```

<details>
<summary><b>What is chosen, and what is still open</b></summary>

<br>

The owner's decisions, who made each and why: [docs/decisions.md](docs/decisions.md) (only the ones that steer work now;
small things live with the work). Nothing is locked: owner choices are marked CHOSEN, his ideas LEANING, an agent's
suggestions PROPOSED.

| Chosen by the owner | Still open |
|---|---|
| Real collars to sell; the pulse board first | Pulse transformer (core and winding; a fence energiser's is the reference to measure) |
| Cattle; own firmware and radio protocol, not Meshtastic | Radio spreading factor (SF9 or SF8, at a range test) |
| Collar board: Seeed Wio Tracker L1; Zephyr | Base power at the antenna site |
| LoRa, US 915 MHz, 500 kHz channel | Enclosure, strap and electrodes (wait for real hardware) |
| Pulse: ~300 V store into an output transformer, ~0.73 J stored (1 J is the ceiling) | Whether LoRa range and LTE signal hold at collar height on real pastures (decides the comms design) |
| The hybrid pulse stage stays separate research | How the collar cues beyond the basic boundary rule, and how many pulses: open until hardware |
| Comms: LoRa collars, one cellular-connected base per ranch | |
| Top unit: one 0.6 W solar panel and two cells, no bigger | |
| Reuse open projects before building | |

</details>

---

## Try it

No hardware needed. The quickest look is the [live demo](https://demo.fencecraft.flyboybyte.com). To run it yourself:

```sh
git clone https://github.com/flyboy-byte/fencecraft && cd fencecraft
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m opsim.ui        # the herd simulator: http://127.0.0.1:8787
tools/local-ranch.sh up 10          # whole ranch + app: http://127.0.0.1:8800
```

> [!NOTE]
> Setting up a real one, from boxes to a fenced herd: **[docs/first-ranch.md](docs/first-ranch.md)**.
> The whole-ranch command needs Docker (for Postgres). Simulator modes and experiments:
> [sim/README.md](sim/README.md). Containers only: [deploy/README.md](deploy/README.md).

---

## Contribute

Welcome, from people and from AI agents.

| You want to | Start at |
|---|---|
| Pick a job someone has already scoped | [docs/outside-work.md](docs/outside-work.md): for people and for AI models |
| Change code or docs | [CONTRIBUTING.md](CONTRIBUTING.md): set-up, the rules that don't bend, what "done" means |
| Review or audit (any model, any person) | [docs/audits/README.md](docs/audits/README.md): what kind of review helps, the report template, a paste-ready prompt |
| Report one problem | Open an issue with the **Finding** template |
| Change the website | [site/README.md](site/README.md): build, rules, publish |
| Work on the pulse board | [hardware/stimulus/README.md](hardware/stimulus/README.md): read order, checks, the state file |
| Work as a coding agent | [AGENTS.md](AGENTS.md) |

> [!WARNING]
> The pulse stage stores lethal-adjacent energy (~300 V). Don't build the pulse board from these files: it is released
> as an experimental bench design. The first five are in production; none has been powered or tested, and its full voltage is unproven.

---

## Where it's going

Phase by phase in [ROADMAP.md](ROADMAP.md); where we are on it in [PLAN.md](PLAN.md). In short: the software works
end to end in simulation; next is the pulse board on a bench, then a collar on real hardware, then a rancher.

<details>
<summary><b>Repo layout</b></summary>

<br>

Each room has its code, its own `docs/` and a README. Index of everything: [docs/README.md](docs/README.md).

```
firmware/   common/ collar core + tests; sim/ simulated board; collar/ Wio L1;
            base_l1/ and gateway/ base radios; base_host/ Pi-free base; boards/ T096
base/       Raspberry Pi base agent
server/     engine: ingest, database, API, fences, alerts
app/        ranch app (PWA); android/ phone collar app
sim/        herd simulator, cow model fitted to real collar data
hardware/   stimulus/ pulse board v1 (KiCad from code); hybrid/ pulse research;
            collar/ top-unit CAD and BOM
deploy/     VPS install (the live demo) and Docker Compose
site/       the website (fencecraft.flyboybyte.com)
tools/      codecs, release, local ranch, build helpers
tests/      Python tests
docs/       cross-room docs: decisions, research, business, audits, history
```

</details>

---

## License

GPL-3.0-or-later ([LICENSE](LICENSE)), chosen by the owner. Third-party code keeps its own licence.
Formerly called Open Pasture, which is another project's name: code paths still use `open-pasture`.

Owner: [flyboy-byte](https://github.com/flyboy-byte). Collaborator: sidewinderzz.
