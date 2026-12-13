# Standalone base: the base agent for a microcontroller

The Pi's base agent (`base/agent/`) rewritten in portable C++17 for a small low-power base with no Linux: an MCU,
a flash chip, a LoRa radio and a modem. Same contract both ways:
- **To the radio:** the base radio's USB byte stream (`firmware/common/include/op/base_radio.hpp`). So it runs beside
  `op::BaseRadio` on one chip, over a UART to an unchanged `base_l1` radio board, or over TCP to the simulator.
- **To the engine:** the same `POST /api/agent/ingest` batches. Downlinks are polled from `GET /api/agent/downlinks`
  (the WebSocket's JSON, with an ETag), because a modem's HTTP client can't hold a socket open.

Fence logic stays on the collar; the base only carries reports up and fences down. No heap, no exceptions, no OS calls.

## Run it
```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build fcbase base_agent_tests
firmware/build/base_agent/base_agent_tests                 # store, agent and engine link (fakes)
.venv/bin/pytest -q tests/test_embedded_base.py            # fcbase against the real engine
OP_AGENT_TOKEN=... firmware/build/base_agent/fcbase --flash runs/base.img \
  --radio tcp://127.0.0.1:7700 --engine http://127.0.0.1:8800       # beside opsim.run --base-port 7700
firmware/build/base_agent/fcbase --sizes                   # RAM the parts take
```

## Pieces
| Piece | What |
|---|---|
| `store.cpp` | the outbox in NOR flash: two checkpoint slots, a ring for events and acks (never dropped; full = no ACK, the collar keeps the event), a ring for reports (oldest dropped and counted when full) |
| `agent.cpp` | `base/agent/core.py` ported: store, then confirm events; counters and reserved downlink range back to a restarted radio; downlink diff |
| `engine.cpp` | batches up, acks, the downlink poll; non-blocking (start a request, poll it) so events keep being confirmed during a slow upload |
| `flash.hpp`, `ram_flash.cpp` | the flash interface; `RamFlash`, a NOR model for the tests that can cut power mid-write |
| `host/fcbase.cpp` | the host harness: flash in a file, radio over TCP, HTTP on a thread |

## State (2026-12-13)
Host only; never built for a board. Shown on the host:
- **Durability:** an event is confirmed to the radio only after it's in flash; a power cut at any write keeps every
  synced record (random cuts, `store_survives_power_cuts_*`).
- **Engine link:** a lost reply, a kill -9 mid-backlog and an outage lose and repeat nothing (C++ fakes and
  `tests/test_embedded_base.py` against the real engine); a fence goes down and its delivery comes back.
- **With the simulator** (2026-12-13, 12 min, 10 collars through `op::BaseRadio`, `fcbase` killed for 40 s once): every
  collar's reports and 20 events in the engine, no duplicates; the fence reached all 10 and came back from flash after
  the kill. Simulated radio, not a measurement.
- **RAM** (`--sizes`, 64-bit host): store ~108 KB with the default 512-collar tables, agent ~8 KB, plus HTTP buffers.
  On an nRF52840 with a cellular stack it fits only with smaller tables: `firmware/base_host`.

The board side is `firmware/base_host` (two chips, PROPOSED (Claude); owner 2026-12-13: "build what u lean to"). Needs measuring:
flash timing and wear, modem current and latency, power through a day.
