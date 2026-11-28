# Simulator: firmware, herd, GPS, radio and backend, with no hardware (2026-11-26)

> **Status:** the plan is the owner's (decision #49): firmware core + a simulator harness first, fake cows and GPS, the
> backend in the loop, long runs on the VPS with ~100 cows and a fake owner moving fences. "Code is cheap and easy."
> The design below is **PROPOSED (Claude)**. Tags: **DOC** / **REP** / **INF**.

## 1. Two tiers of simulation
| Tier | What runs | Used for | Scale |
|---|---|---|---|
| **A. Native herd sim** (main) | The firmware core compiled for the host (Linux), with a simulated HAL: clock, GPS, radio, buzzer, pulse board, power | Herd runs, backend testing, week-long VPS runs, power estimates | 100+ collars in one process, faster than real time |
| **B. Renode** (fidelity check) | The **real nRF52840 binary**, unchanged, in Antmicro's open-source emulator | Catching what only shows on the real chip: ISR timing, flash/RTC behaviour, compiler/arch bugs (the wideband project's Cortex-M0 assembly bug was this kind) | 1-3 collars |

Renode emulates the nRF52840 (UART, SPI, BLE radio, a multi-node wireless medium) and runs Zephyr samples on it
(**DOC**: Antmicro/Nordic). It does **not** model the SX1262 LoRa chip, so Tier B uses a small LoRa peripheral model
or a HAL-level radio shim (INF). GPS goes in over the emulated UART as NMEA.

**Toolchain consequence (PROPOSED, revises #23):** Zephyr fits this plan better than Arduino. Zephyr has its own host
build (`native_sim`) for Tier A, first-class Renode support for Tier B, an SX126x LoRa driver, and a board file for the
Seeed Wio Tracker L1 (**DOC**, Zephyr board docs). Arduino + RadioLib would need our own host shims and has no Renode
story. Owner's call; the firmware core is plain C/C++ either way, so this mainly changes the HAL layer.

## 2. What's in the harness
```
          ┌─────────────── sim world (accelerated clock) ───────────────┐
          │ pasture map, water point, fences, sun position (for solar)  │
          │                                                             │
cow model ├─► true position ─► GPS model (noise, dropouts) ─► collar HAL ─► FIRMWARE CORE (real code)
  ▲       │                                                     │            │ cues, pulses, frames
  │       │   buzzer/pulse events ◄──────────────────────────────┘            ▼
  └───────┤ (the cow reacts)                     radio model (range, collisions, repeater) ─► sim base radio
          └─────────────────────────────────────────────────────────────┘            │ same USB frame format
                                                               base agent (real) ─► engine (real) ─► app / API
                                                                                         ▲
                                                                       fake owner (scripted fence moves, via the API)
```
Everything right of the firmware core is the **real** code: real frames, real crypto, the real base agent and engine.
Only the physics (cow, GPS, radio, sun) is simulated.

## 3. The cow model (kept simple on purpose)
- **States:** rest, graze, walk, a hidden-Markov-style switch. Starting time budget from a GPS-collar HMM study of cattle
  herds: **rest ~47%, foraging ~37%, travelling ~16%** (**REP**, INRAE/HAL 2024 Sahel herds; their data and code are
  open). Tune it to TX/NM later with real data.
- **Movement per state:** a correlated random walk (step length and turning angle drawn per state), plus a pull toward
  the herd centre (cohesion), a pull toward water at intervals, and a mild pull toward ungrazed cells.
- **Response to cues** (the part that matters):
  - each animal has a compliance level that starts low and rises with each audio→pulse pairing
  - sheep evidence: ~8 pairings to learn, all animals responding to audio alone by day 3, ~19% of audio cues followed
    by a pulse in the study (**REP**, Marini et al. 2018)
  - individual variation is large (in the UTAS study the animal explained ~46% of response variation, **REP**), so draw
    each cow's parameters from a spread, with a few stubborn ones
  - social pull: a cow near the herd follows the herd (partial-collar flocks failed to contain, **REP**)
- **Not modelled at first:** terrain, weather, calving, predators. Add only if a question needs them.

## 4. The other models
| Model | First version | Replaced later by |
|---|---|---|
| GPS | Position error as a slow random walk plus white noise (~2-3 m, INF), occasional dropouts and bad-HDOP fixes, fix-time cost | T1/T2 measured error |
| Radio | Delivery probability vs distance from the link budget (electrical-architecture §6), slot collisions, repeater hop | T5 range data |
| Power | Energy per firmware action (GPS on, TX, RX, MCU awake, buzzer, pulse charge) × the INF currents; solar from sun angle; battery state of charge | T3/T4 measurements |
| Pulse board | Charge time, VCAP readback, fault injection (misfire, uncommanded discharge, OV) | Bench data from the ordered board |

Because the power model counts what the real firmware actually does, the sim gives an early mAh/day per cow, with
busy-fence days included.

## 5. The fake owner
A script that uses the engine's real API like a person would:
- strip-grazing: move the front fence forward every N days
- occasional random edits: add an exclusion zone, shrink a paddock, move a fence onto some animals (tests
  OUTSIDE_ON_ACTIVATION)
- checks every collar acked each fence before `active_from`, and logs how long acks took

## 6. What a run reports (watch it live, read it after)
| Metric | What it tells us |
|---|---|
| Containment % per day | Does the fence work at all with these settings |
| Audio cues and pulses per cow per day, over the run | Does learning bring pulses down (it should) |
| Escapes and returns; time outside | Escape-state behaviour |
| **Safety invariant violations** (pulse without a full audio cycle, over a cap, on a standing cow, in SAFE/ESCAPED) | Must be **0**. Any violation stops the run and dumps state |
| Fence ack latency, missed `active_from` | Fence delivery under real airtime |
| Alert latency (escape → ntfy) | The 2 am path |
| Channel use, collisions, lost frames | Radio headroom at 100 cows |
| mAh/day per cow, battery over the week | Early power picture |
| Engine load on the VPS / Pi (CPU, RAM, query times) | Backend-engine P1-P7 targets |

## 7. Running it on the VPS
- One Docker Compose file: sim + engine (+ the app to look at it). Headless, runs for days.
- Speed: real time for "watch it like a ranch" runs, or faster (e.g. 10-60×) to cover weeks in a day.
- 100 cows is tiny for the engine (backend-engine §1). The sim itself is the main CPU user, which is fine on a VPS.
- Note for deploying: the owner's VPS needs `vps-sudo` for root work (owner's environment notes). Docker installs or
  system changes wait for that.

## 8. Build order inside this (suggested, not a gate; status 2026-11-27)
1. ~~Firmware core + host unit tests~~ DONE.
2. ~~Sim HAL~~ DONE (whole herds rather than one scripted cow).
3. ~~Cow model + GPS model~~ DONE; herd behaviour and evidence in docs/sim/cow-model.md.
4. ~~Radio model + sim base radio → base agent → engine → ranch app~~ DONE 2026-11-27 (docs/design/engine.md).
5. ~~Fake owner; 100 cows; long local runs~~ DONE with the stand-in backend; fence plans and live edits (sim/README.md).
   The fake owner also works through the engine's API (`--engine`).
6. Long run on the VPS (days to a week). Started: the 30-cow live demo, 2026-11-27.
7. Renode: the real nRF52840 binary on one emulated collar, same scenarios, same invariants.

## Sources
- Renode on nRF52840 (Nordic DevZone / Antmicro): https://devzone.nordicsemi.com/nordic/nordic-blog/b/blog/posts/developing-and-testing-ble-products-on-nrf52840-in-renode-and-zephyr ; https://opensource.antmicro.com/projects/renode-zephyr-nrf52840 ; https://antmicro.com/platforms/renode
- Zephyr board for the Wio Tracker L1: https://docs.zephyrproject.org/latest/boards/seeed/wio_tracker_l1/doc/index.html
- Cattle HMM states from GPS collars (rest/forage/travel): https://hal.inrae.fr/hal-04791436v1/document
- Biased/correlated random walk HMMs: https://arxiv.org/pdf/1611.02690
- HMM state validation caveat: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12924397/
- Learning and individual variation: docs/research/welfare-and-stimulus.md (Marini et al. 2018; UTAS project summary)
