# Base host: the second chip of a two-chip base

The standalone base without a Pi, as two chips. The base radio board (`firmware/base_l1`, a Wio Tracker L1) keeps
the radio, the keys and the collars' 1 s ACK window. A second chip with a modem runs this app: the base agent
(`firmware/base_agent`), with the outbox in flash and the engine over HTTP. They talk over a UART using the radio's
own byte stream. Zephyr, so the same app builds for any board with a UART, a flash partition and a network.

```
 collars ))) Wio L1 radio board ==UART== host chip + modem ))) internet ))) engine
             (base_l1, FC_AGENT_UART=y)  (this app)
```

The [LILYGO ESP32-S3 bench port](../base_esp32/README.md) runs the same portable agent with Wi-Fi or LTE.

## Build and run
```sh
FC_AGENT_UART=y tools/build_collar.sh base   # the radio board, agent link on its Grove pins
tools/build_base_host.sh                     # this app for native_sim: runs on this computer
tools/build_base_host.sh rak5010             # this app for an nRF52840 + BG95 LTE-M board (build check)
.venv/bin/pytest -q tests/test_embedded_base.py   # native_sim build against the real engine
```
On native_sim, `runs/zephyr/build-base_host-ns/zephyr/zephyr.exe --flash=base.bin` starts it. The console is on
stdin/stdout. Provision it once there:
`fc provision http://HOST:PORT TOKEN` and `fc radio HOST:PORT` (for the simulator's `--base-port`). `fc apn NAME` sets the SIM's
network name (saved, used from the next restart). `fc status` shows its state. On a board the same commands go over the USB console. Periodic status also logs cumulative HTTP
request and response bytes since boot. Partial exchanges count. Compare those deltas with IP interface and SIM usage
before choosing a data plan. The host harness emits the same counters with `--status-every 60`.

## Pieces
| Piece | What |
|---|---|
| `src/main.cpp` | flash partition, radio UART (or TCP on native_sim), HTTP on its own thread, clock from the engine's `Date` header, `fc` shell commands, settings |
| `boards/native_sim_native_64.*` | flash in a file, the host's sockets, console on stdin |
| `boards/rak5010_nrf52840.*` | modem over PPP (Zephyr's `modem_cellular`), radio on UARTE1, console on USB, sized for 128 collars |
| `Kconfig` | buffer and table sizes (`FC_MAX_COLLARS` sets most of the RAM) |

## State (2026-12-21)
- **Runs on native_sim** against the real engine: lost reply, kill -9 and restart from its flash file, outage,
  fence down and delivery back, clock from the engine (`tests/test_embedded_base.py`).
- **Builds for the RAK5010** (nRF52840, 256 KB RAM, BG95 modem): RAM 184,404 B (70%), flash 230,376 B (Zephyr SDK GCC + picolibc). Linker numbers,
  with the cellular stack, USB console and shell. Sized for up to 128 collars; with the default 512-collar tables and
  buffers it overflows RAM (by 29,652 B, measured with the distro GCC and newlib). A build check only: it is not a chosen board, and nothing here has run on hardware.
- **Restarts itself on a hang** (2026-12-21): 60 s without the main loop, or one engine request over 5 min. The RAK5010's own watchdog chip
  backs it for a frozen kernel (built, never run on a board). No engine or radio contact alone never restarts it. Test: `test_a_hung_base_restarts_itself`.
- **Not done:** HTTPS (Zephyr's TLS sockets), power saving, a pin-checked
  UART between the boards.
- **Board-specific checks:** the outbox writes each 4-byte word once between erases (records and checkpoint chunks
  are word-aligned). Flash timing and wear on a real chip are still unmeasured. native_sim's entropy is fixed unless
  `--seed` is given; a board needs its hardware RNG for the store id.
