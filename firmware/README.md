# Collar room (firmware)

The collar's own firmware: it decides alone when to warn and when to pulse (fence logic on the collar, pulse never sent over the air, hard limits at compile time). Own firmware, not Meshtastic (#22). Board: Seeed Wio Tracker L1 (#101).

## Run it
```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 42 C++ tests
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
| (not built) `boards/wio_tracker_l1/` | the real board layer, Phase 2 |

## Talks to
- **Sim room:** `libopsim` runs this core on every simulated cow.
- **Base room:** frames over LoRa to the base radio, which is this firmware in base-radio mode.
- **Hardware room:** drives the pulse board.

## State (2026-12-01)
Core built and tested on the host; runs in the sim. No board layer yet (needs #51, Zephyr vs Arduino). Nothing measured on hardware. Next on the road: Phase 2 ([ROADMAP](../ROADMAP.md)).

## Docs in this room
| Doc | What |
|---|---|
| [firmware-spec.md](docs/firmware-spec.md) | what the firmware must do |
| [protocol-spec.md](docs/protocol-spec.md) | radio frames, fence download, base link |
| [hardware-options.md](docs/hardware-options.md) | boards, cells, panels (Wio L1 chosen, #101) |
| [battery-estimate.md](docs/battery-estimate.md) | battery life from specs (`tools/battery_budget.py`) |
| [electrical-architecture.md](docs/electrical-architecture.md), [hardware-architecture.md](docs/hardware-architecture.md) | power tree, energy budget, pod layout |
| [phase1-bench-plan.md](docs/phase1-bench-plan.md) | bench and field tests T1-T9 |
| [lora-network-scope.md](docs/lora-network-scope.md), [slot-timing-scope.md](docs/slot-timing-scope.md), [firmware-update-scope.md](docs/firmware-update-scope.md), [collar-fit-scope.md](docs/collar-fit-scope.md) | what is still unknown |
