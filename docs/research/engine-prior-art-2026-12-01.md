# Engines that run real software in a simulated world (2026-12-01)

Status: **research digest** for the ranch engine (#102, [sim/docs/ranch-engine.md](../../sim/docs/ranch-engine.md)).
Gathered by a Sonnet research agent. Only the BabbleSim home page and the PX4 simulation docs were read this session
(**DOCUMENTED**); the rest is the model's knowledge (**REPORTED/INFERRED**). Check links and licences before reusing
code. Not livestock models: those are in [sim-prior-art-2026-12-01.md](sim-prior-art-2026-12-01.md).

## The closest matches
| Project | Why it's like us | What to copy |
|---|---|---|
| **BabbleSim + Zephyr nrf52_bsim** (babblesim.github.io; Apache-2.0, REPORTED) | Real nRF firmware compiled native, many devices as separate processes over one simulated radio medium (the "Phy"), which owns time and blocks devices so results don't depend on speed; 100-1000x real time; channel and modem models, interferers, playback of a past run, pcap output (DOCUMENTED). Zephyr runs its multi-device radio tests this way in CI | A **LoRa Phy**: the radio medium as its own part that owns time; collars and base are clients that hand it TX/RX attempts; airtime, SF/BW collisions, capture, path loss there; record/replay |
| **PX4 SITL/HITL** (docs.px4.io; BSD-3) | The real autopilot runs against a simulator in lockstep with a speed factor; a small fixed message set (sensors in: `HIL_SENSOR`, `HIL_GPS`…; actuators out) is **the same for simulated and real flight controllers**, so a real board swaps in (HITL) (DOCUMENTED) | One tiny bridge message set (GPS fix, battery, solar in; cue, pulse, radio frames out) over USB/TCP: a Wio L1 then replaces one simulated collar (E5) |
| **ArduPilot SITL** (GPL-3.0, REPORTED: code reusable here) | Autopilot as a native binary; failures as `SIM_*` parameters at runtime; Python autotests as scenarios; one process per vehicle | Faults as runtime parameters (E3); scenarios as Python tests |
| **Gazebo Sim** (Apache-2.0, REPORTED) | Entity-component-system core; systems are plugins run in ordered phases; SDF world files; headless and faster-than-real-time; state logging and playback | Cows, land, water, collars as components; behaviour, weather, radio, collar I/O as ordered systems (E1-E2) |
| **Factorio** (proprietary; design in its Friday Facts posts) | Fully deterministic: seeded randomness, inputs logged per tick, checksums catch divergence, replays are input logs | A tick-stamped input log (owner actions, faults, radio packets) + seed = replay, regression test and what-if branch |

Also worth a look: Renode (real binaries, multi-node wireless, Robot tests; MIT), CARLA (synchronous fixed-delta mode,
scenario files, recorder; MIT), Webots (controllers as separate processes; runs exported as web animations: a demo idea;
Apache-2.0), SUMO + TraCI (an outside controller steps the sim and reads/overrides entities; EPL-2.0, check), NASA cFS
OSAL/PSP and Basilisk (flight software over an abstraction layer; Python scenarios wiring C modules), RimWorld's
"storyteller" (a scheduler of events with pacing: storms, drought, broken fences for demos and tests), Cities: Skylines
(systems at different tick rates), ECS libraries Bevy / flecs / EnTT (MIT) and, for Python, esper (check).

## Patterns to adopt (in ranch-engine terms)
1. **Radio as its own medium that owns time** (BabbleSim). → LoRa Phy part.
2. **Lockstep with a speed factor** (PX4, BabbleSim, CARLA): advance only when every collar has finished its step;
   fast for what-ifs, real time for the demo.
3. **One bridge message set for simulated and real boards** (PX4 HIL). → E5, the Wio L1 in the loop.
4. **Firmware compiled native over a HAL, one per cow** (nrf52_bsim, ArduPilot SITL, cFS OSAL): we already have this
   (`firmware/sim`, `libopsim`).
5. **ECS with ordered systems and per-system tick rates** (Gazebo Sim, Bevy, Cities: Skylines). → E1-E2.
6. **Determinism: seed + tick-stamped input log + checksums + snapshots** (Factorio, CARLA recorder): one log is the
   replay, the regression test and the what-if branch point.
7. **Scenarios as data, run by one runner** (SDF, SUMO, ArduPilot autotests, OpenSCENARIO): test, business what-if and
   demo differ only in speed, headless vs visual, and assertions (#102's three faces).
8. **Faults as runtime parameters plus an event scheduler** (ArduPilot `SIM_*`, RimWorld). → E3.

## Study first
1. BabbleSim + nrf52_bsim: the Phy-to-device protocol and how it blocks on time.
2. PX4 SITL/HITL: the simulator MAVLink API, `HIL_*` messages, lockstep.
3. Gazebo Sim: system phases, logging and playback.
4. Factorio Friday Facts on determinism: the cheapest big win.
5. ArduPilot SITL autotests (GPL-3.0: the one place borrowing code is plausible). SUMO TraCI close behind.
