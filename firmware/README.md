# Collar room (firmware)

The collar's own firmware: it decides alone when to warn and when to pulse (fence logic on the collar, pulse never sent over the air, hard limits at compile time). Own firmware, not Meshtastic (#22). Board: Seeed Wio Tracker L1 (#101).

## Run it
```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests
```
The simulator loads `firmware/build/sim/libopsim.so` (built by the same command).

## Pieces
| Piece | What |
|---|---|
| `common/src/geofence.cpp` | inside/outside, distance to the line, keep-outs |
| `common/src/cue.cpp` | sound, then pulse, escape state, daily caps |
| `common/src/stim.cpp` | pulse board control and interlocks |
| `common/src/collar.cpp` | the collar's main loop: GPS, fence, cues, reports |
| `common/src/proto.cpp`, `crypto.cpp`, `bytes.cpp` | radio frames, encryption |
| `common/src/base_radio.cpp` | base-radio mode: USB link to the Pi |
| `common/include/op/limits.hpp` | the hard limits (pulses a day, intervals, levels) |
| `sim/` | the simulated board under the core (GPS, radio, battery, solar, pulse board) |
| `base_l1/` | the base radio on a second Wio Tracker L1, on USB to the agent: the cheapest base ([README](base_l1/README.md)) |
| `gateway/` | the base radio's logic for a Linux host, so an off-the-shelf LoRa gateway can be the base ([gateway/README.md](gateway/README.md)) |
| `base_agent/` | the base agent for a microcontroller base (no Pi): outbox in flash, engine over HTTP, host harness `fcbase` ([base_agent/README.md](base_agent/README.md)) |
| `boards/` | Zephyr board files we keep ourselves: the Heltec T096 |
| `base_host/` | the second chip of a two-chip base (Zephyr): runs `base_agent` beside a `base_l1` radio board on a UART ([base_host/README.md](base_host/README.md)) |
| `base_esp32/` | the base agent on a LILYGO ESP32-S3 with LTE and Wi-Fi, beside a T096 radio (ESP-IDF, PlatformIO); bench target, never run on a board ([README](base_esp32/README.md)) |
| `web/` | the core as WebAssembly for the phone page "Walk the fence" ([web/README.md](web/README.md)) |
| `collar/` | the core on the real board (Wio Tracker L1, Zephyr): `tools/build_collar.sh` ([README](collar/README.md)); GPS and radio run on a Wio and a T096 (2026-12-25), the fence rules not yet |

## Talks to
- **Sim room:** `libopsim` runs this core on every simulated cow.
- **Base room:** frames over LoRa to the base radio, which is this firmware in base-radio mode.
- **Hardware room:** drives the pulse board.

## State (2026-12-04)
Core built and tested on the host; runs in the sim. Board layer built for the Wio Tracker L1 under Zephyr (#51 chosen 2026-12-04): the image builds (140 KB of 788 KB flash, 57 KB of 256 KB RAM, no heap; Zephyr SDK 1.0 GCC 14 + picolibc, 2026-12-13) with no warnings in our code; GPS and radio run on hardware since 2026-12-25, the fence rules not yet; not run in Renode. Nothing measured on hardware. Phase 2 ([ROADMAP](../ROADMAP.md)).

## Docs in this room
| Doc | What |
|---|---|
| [firmware-spec.md](docs/firmware-spec.md) | what the firmware must do |
| [cue-behaviour-open.md](docs/cue-behaviour-open.md) | when to sound and pulse beyond the basic rule: OPEN until hardware (#135); evidence and models |
| [protocol-spec.md](docs/protocol-spec.md) | radio frames, fence download, base link |
| [hardware-options.md](docs/hardware-options.md) | boards, cells, panels (Wio L1 chosen, #101) |
| [battery-estimate.md](docs/battery-estimate.md) | battery life from specs (`tools/battery_budget.py`) |
| [electrical-architecture.md](docs/electrical-architecture.md), [hardware-architecture.md](docs/hardware-architecture.md) | power tree, energy budget, pod layout |
| [phase1-bench-plan.md](docs/phase1-bench-plan.md) | bench and field tests T1-T9 |
| [lora-network-scope.md](docs/lora-network-scope.md), [slot-timing-scope.md](docs/slot-timing-scope.md), [firmware-update-scope.md](docs/firmware-update-scope.md), [collar-fit-scope.md](docs/collar-fit-scope.md) | what is still unknown |
