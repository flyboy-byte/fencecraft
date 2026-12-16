# Base room (Pi base station)

The ranch's base station: a Raspberry Pi with a base-radio board on USB. It keeps every collar report on disk before confirming it and syncs to the engine over outbound HTTPS and a WebSocket only, so it works behind Starlink, LTE or home internet.

## Run it
`op-base-agent --radio /dev/ttyACM0 --engine https://…` with `OP_AGENT_TOKEN` set. On a Pi: [../deploy/compose.pi.yml](../deploy/compose.pi.yml). Tests: `pytest tests/test_agent.py tests/test_base_upload_recovery.py` (the latter exercises disk-backed retry and restart against the engine database, including a lost reply after commit).

## Pieces
| Piece | What |
|---|---|
| `agent/radio.py` | the USB link to the base radio (COBS + CRC16; `firmware/common/include/op/base_radio.hpp`) |
| `agent/store.py` | store-and-forward on disk |
| `agent/core.py`, `main.py` | sync to the engine, restore radio counters after a restart |
| `../firmware/base_agent/` | the same agent in C++ for a microcontroller base with no Pi ([README](../firmware/base_agent/README.md)); hosts: `base_host/` (Zephyr), `base_esp32/` (ESP32-S3 with LTE) |

## Talks to
- **Collar room:** the base radio runs the collar firmware in base-radio mode.
- **Engine room:** uploads reports, downloads fences.
- **Sim room:** the live ranch runs this agent for real against the simulated radio.

## State (2026-12-05)
Built; runs live on the demo against the simulated radio. Outbox capped at 200,000 rows, oldest routine reports dropped
first, and the engine is told (O9). Never run with a real radio or on a Pi (arm64 never built).

## Docs in this room
| Doc | What |
|---|---|
| **[base-options.md](docs/base-options.md)** | **start here:** sites, boards, what can take a base down, what would settle it |
| [two-mile-ranch-backhaul.md](docs/two-mile-ranch-backhaul.md) | powered bridge, direct LoRa and cellular choices for a first install |
| [mast-installation-tradeoff.md](docs/mast-installation-tradeoff.md) | feeder loss, equipment placement and physical commissioning |
| [base-station-scope.md](docs/base-station-scope.md) | mast, antenna, power, what is unknown |
| [remote-base-solar-recovery.md](docs/remote-base-solar-recovery.md) | regional solar sensitivity, power delivery and restart commissioning |
| [managed-cellular-base.md](docs/managed-cellular-base.md) | powered pilot hardware, SIM costs and commissioning |
| [pi-cellular-pilot.md](docs/pi-cellular-pilot.md) | measured agent traffic, LTE shortlist and fleet data costs |
| [shared-cellular-backhaul.md](docs/shared-cellular-backhaul.md) | backhaul options, pilot workload and site comparison |
| [repeater-scope.md](docs/repeater-scope.md) | repeaters for big or hilly ranches |
How the agent behaves inside the system: [../server/docs/engine.md](../server/docs/engine.md).
