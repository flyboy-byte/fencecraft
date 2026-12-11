# One ranch engine: from a patchwork sim to a world the collars run in

Status: **E1-E4 built 2026-12-01/02** (scoped down, see below; designed PROPOSED, Claude, 2026-12-01), after the owner asked for the sim to be "less a patchy thing, and a whole
gamy engine that we run collars etc on", and for the collars to move forward with it. Built as: E1 one world and clock;
E2 collars that come off and go back on (a fixed collar array plus `dropped`; adding collars or bases while running is
not built); E3 a fault timeline (`faults.py`); E4 the collar inspector and simulator overlay in the sandbox app (the
sandbox is the viewer; `opsim-cows --view` shows no collars). Audit: `docs/history/audits/claude-full-audit-2026-12-02.md`. Decision
#96 (independent simulator) and #97 (cows choose their own movement) stand; this is how to get there.

## 1. What we have (as built, 2026-12-01)
Two simulators share the cow code but not the world:
| | `opsim.run.Runner` | `opsim.simulation.Simulation` |
|---|---|---|
| Used by | the live ranch, every sandbox (`server/engine/sandbox_runner.py`), move trials | the viewer (`opsim-cows --view`), the scoreboard (`score.py`), the native-collar example |
| Collars | the real C++ firmware per cow (`libopsim`), GPS model, LoRa radio, base, battery and solar | none in the core; cues come in as `audio()` / `pulse()` calls |
| World | land boundary, troughs from the map, fake owner, drills, its own checkpoint (`state.py`) | rectangle + margin, internal fences and gates, editable troughs and shade, exact `.npz` checkpoints |
| Clock | its own loop with speed, pause and fast-forward | `step(seconds)` |

So a fix to the world (gates, shade, editing) lands in one and not the other; the sandbox checkpoint and the database
clock can drift (PLAN §4b); faults are bolted onto the runner; and the viewer can't show collars.

## 2. The target: one world, many parts, one clock
A game-engine shape: **one world object** holding every thing on the ranch, **systems** that update them in a fixed
order each tick, and **adapters** at the edges. The collar is a part fitted to a cow, not a separate program.

```
World (one clock, one seed, one checkpoint)
 ├─ land: boundary, wire fences, gates, troughs, shade, grass grid, weather
 ├─ cows (and calves): body, brain, position          <- cows choose their own way (#97)
 ├─ collars, fitted to cows: GNSS, accelerometer, battery+panel, buzzer, pulse board, firmware
 ├─ radio: airtime, collisions, range
 └─ bases: store-and-forward, uplink to the engine

Each tick, in order:
 weather -> grass -> cow brains -> movement and physics (fences, gates) -> sensors (GNSS, accel)
 -> collar firmware (fence check, cues) -> cues back to cows -> radio -> base -> engine
```

Every part has three interchangeable implementations behind one interface:
| Part | Simulated (today) | Emulated (later) | Real (hardware in the loop) |
|---|---|---|---|
| Collar firmware | C++ core in `libopsim` | the real nRF52840 binary in Renode (ROADMAP 1.7) | **a Wio Tracker L1 on the bench (#101)** running the same core, fed simulated GPS over USB, its cues sent back to the simulated cow |
| GNSS | GPS model | | the board's L76K on a post (T1/T2) |
| Radio | LoRa model | | two real boards, real airtime |
| Base | simulated base | | the Pi base agent (already real in the live chain) |

That last column is the point: **the same scenario runs with one simulated collar swapped for a real board**, so the
collar is tested against cows, fences and moves long before it goes near a cow, and the battery numbers come from the
board's own current meter while the sim drives it through a busy day.

**Prior art (2026-12-01):** [engines that run real software in a simulated world](../../docs/research/engine-prior-art-2026-12-01.md):
the radio as its own medium that owns time (BabbleSim), one bridge message set for simulated and real boards (PX4
HITL), ordered systems over components (Gazebo Sim), seed + input log for replay and what-ifs (Factorio).

## 3. Steps (each ends with something to watch, #98)
| # | Step | Done when | Size |
|---|---|---|---|
| E1 | `Runner` keeps no world of its own: it holds a `Simulation` and adds collars, radio and base as parts | live ranch and sandboxes run on `Simulation`; the viewer and the sandbox show the same world; one checkpoint | M-L; **done 2026-12-01** |
| E2 | A part registry: collars, bases, troughs, gates are things in the world with ids, added and removed while it runs | a sandbox can add a collar to a cow, or take one off ("Off fence", audit #4) | M |
| E3 | Faults as parts with a timeline (GPS spell, base outage, muddy panel, slowly failing battery) | drills survive a restart (F5); a fault timeline is part of a scenario file | S-M |
| E4 | Viewer = a renderer of `observe()` with collars: rings, cues, battery, radio links | tap a cow in the viewer and see her collar's state | M |
| E5 | **Hardware-in-the-loop adapter:** one simulated collar replaced by a Wio Tracker L1 on USB | the board runs a fence in a sandbox herd and its cues move the simulated cow | M, needs the board, the board HAL (ROADMAP C3) and a framework pick (#51) |
| E6 | Renode adapter: the real nRF52840 binary on an emulated chip | the same scenario passes on host, Renode and the board | L |

E1 is the cleanup that turns two sims into one. E5 is what moves the collar forward. E2-E4 can go in any order.

## 4. Collars forward, in step with the sim
1. **Buy 2-3 Wio Tracker L1 boards** (#101; Amazon kit $50.99 each, Seeed direct cheaper). Owner's call: money.
2. **Board HAL** for the L1: GNSS, LoRa, buzzer pin, sleep, battery ADC. Zephyr (#51); the core already builds for the L1.
3. **T3 on the bench while the sim drives it** (E5): measure the real current through a simulated busy day; replace
   the guesses in `tools/battery_budget.py` and `firmware/sim/sim.cpp`.
4. **Range (T5)** with two boards and the Pi base.
5. **Pulse board** stays the project's go/no-go (#50) and is unchanged by any of this.

## 4b. Three faces of the same engine (#102)
| Face | What it is | Built from |
|---|---|---|
| Test harness | Scenarios with pass/fail: a collar firmware change, a move rule, a radio profile, a fault, each run on fixed seeds and scored (containment, cues, battery, delivery) | `score.py`, `herd_move_trial.py`, the C++ and Python tests |
| Business simulator | A ranch-year: one scenario (land, herd, season, faults) → a report: containment and pulses a head, battery margin by month, bases needed for the land, collar faults and alerts a week, cost a head a year | Phase 3: a `ranch-year` command over the same world; `tools/battery_budget.py` checks it |
| Demo and portfolio | The public live ranch and the visitor sandboxes, plus the viewer | today's site, on the one world after E1 |

## 4c. With openpasture (#103)
A peer, not a gate ([comparison](../../docs/research/competitor-openpasture-2026-12-01.md)): their collar
protocol (`/collar/v1`, signed versioned boundaries, acks; Apache-2.0), their simulated-data hygiene and their reports
are ahead of ours. A natural contribution the other way: an adapter that lets our world's cows wear *their* protocol, so
their `collar-sim` gets a realistic herd. Proposal; their maintainer's call.

## 5. Not doing
No game engine framework (Godot, Unity, Bevy): the world is small, the sim is Python + C++ and runs on a VPS without a
GPU; the "engine" is the shape above, not a dependency. No cow steering toward destinations (#97).
