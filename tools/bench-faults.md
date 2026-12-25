# First power-up fault finder · Wio Tracker L1 and Heltec T096

**Bench only, 2026-12-24.** Source checked at `8bd40a9`. Physical checks still pending.
Use the [pairing guide](bench-pair.md) setup, Wio collar and T096 USB base, with the pulse board disconnected.
Keep the board label, image hash, exact symptom and time since boot. Keep keys and console transcripts private.

## Start with one board

1. **No USB port.** Run `python -m serial.tools.list_ports -v` before and after connecting one board.
   A UF2 drive is the bootloader. Let the matching app image boot and list ports again. Try a known data cable
   and a direct USB port. If the drive appears but the app has no port, check the image target and USB versus
   UART base build before reflashing. If neither appears, record the host USB events and stop.
   See `firmware/collar/README.md:11`, `firmware/base_l1/src/main.cpp:39`, `tools/build_collar.sh:22`.
2. **Port exists, no text.** Close other serial clients. Only on a fresh board, substitute its port in
   `python tools/bench_pair.py /dev/serial/by-id/the-name-you-saw` (115200, no role argument). Check role and target against the label.
   A paired base speaks binary. Go to the radio check below. A running collar answers `status` but reports
   `busy` to `identify`. If a previously paired board shows `ready`, stop and check storage before writing anything.
   See `tools/bench_pair.py` (`main`), `firmware/collar/src/main.cpp:263` and `:377`, `firmware/base_l1/src/main.cpp:155`.

## Decode every set bit

The tool prints decimal `failed`. The console uses hex. For example, 130 = 0x82 means GNSS **and** storage.
Each bit records a fault since boot. Zero does not prove reception, an antenna connection or a valid sensor reading.
Pairing blocks any bit in 0x87 on a collar and 0x81 on a base. Inspect the rest before continuing.
See `tools/bench_pair.py` (`inspect_board`, `provision`), `firmware/collar/src/board_hal.hpp:77`.
Line numbers in the table refer to [board_hal.cpp](../firmware/collar/src/board_hal.cpp).

| Decimal / hex | Fault | What to check next | Source |
|---|---|---|---|
| 1 / 0x01 | P_LORA | Radio device or configuration failed. Verify the board target and radio settings before testing range. | board_hal.cpp:107 |
| 2 / 0x02 | P_GNSS | Receiver driver unavailable. Check the GNSS device in the target build before waiting for satellites. | board_hal.cpp:109 |
| 4 / 0x04 | P_GNSS_PM | Check enable and optional rail GPIOs. A suspend/resume error can leave power on. Discard on/off current comparisons until fixed. | board_hal.cpp:110, board_hal.cpp:173 |
| 8 / 0x08 | P_BUZZER | Check PWM and board overlay. The T096 collar build drives a white LED and cannot provide an audible cue. | board_hal.cpp:114, firmware/collar/boards/heltec_mesh_node_t096.overlay:3 |
| 16 / 0x10 | P_VBATT | Battery sense unavailable. Check the voltage-sensor device. Treat the battery estimate as unknown. | board_hal.cpp:115, board_hal.cpp:220 |
| 32 / 0x20 | P_CHARGER | Check the optional charger input. A false reading also occurs with no status pin. The Wio uses active-low P1.13. | board_hal.cpp:116, board_hal.cpp:237, firmware/collar/boards/wio_tracker_l1.overlay:11 |
| 64 / 0x40 | P_TEMP | Check the die-temperature device. Mark temperature unknown and omit it from comparisons. | board_hal.cpp:118, board_hal.cpp:244 |
| 128 / 0x80 | P_NVS | Stop pairing. Check flash readiness, partition and mount error. Preserve identity and counters. Never erase to retry. | board_hal.cpp:128, board_hal.cpp:252 |
| 256 / 0x100 | P_PULSE | Unexpected on the no-pulse image. Stop, verify the image and return to the no-pulse build. ARM, FIRE or ADC setup failed. | board_hal.cpp:119, tools/build_collar.sh:22 |

## After boot

- **No GPS fix.** A base turns GPS off (`firmware/base_l1/src/main.cpp:149`). On a blank collar check bits 2 and 4,
  issue `gps on`, wait two minutes under open sky and query `gps`. Record elapsed time if still searching.
  Two minutes is a checkpoint. The first fix stays recorded even if lock is later lost. Use `status` after pairing.
  See `firmware/collar/README.md:33`, `firmware/collar/src/main.cpp:267`, `firmware/collar/src/fix_window.hpp:20`.
- **No radio reply.** A blank collar stays silent. On a paired base run `op-base-agent --check` with the configured
  radio and engine. Resolve its USB or engine errors first. If connected, compare both image labels for frequency,
  SF and bandwidth, check the pairing records for network and base IDs, and check the collar's uplink count.
  Verify fresh contact from that collar in the engine. Never reset counters or print keys to troubleshoot.
  See `base/README.md:6`, `tools/image_label.py:68`, `firmware/collar/src/main.cpp:114` and `:378`, `tools/bench-pair.md:36`.
- **Boot loop.** One restart after successful provisioning is expected. Time repeated disconnects on a known-good
  cable and power source. A roughly 60-second cycle on a paired board is consistent with a watchdog reset.
  Both apps wait for identity before starting that watchdog. For a blank board, check USB and power first.
  Save the timing and last non-secret status. Stop repeated provisioning attempts.
  See `firmware/collar/src/main.cpp:29`, `:312` and `:396`, `firmware/base_l1/src/main.cpp:29`, `:132` and `:161`.
