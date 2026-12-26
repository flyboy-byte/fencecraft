# Base radio on a Wio Tracker L1 (the cheapest base)

**What it is.** A second Wio Tracker L1 ($28.90) as the ranch base radio, on USB to a Pi or any computer running the
base agent. The logic is `op::BaseRadio` (`firmware/common/src/base_radio.cpp`), the same code the simulator and the
gateway base run; `src/main.cpp` only moves bytes between the radio, that logic and the USB port. Board code (radio,
flash) is the collar's own `firmware/collar/src/board_hal.cpp`.

**Why (owner, 2026-12-07).** A $239 certified gateway is expensive for a first ranch. Two L1s ($58) are a whole
over-the-air test: one collar, one base. The gateway base (`firmware/gateway/`) stays as the upgrade for big ranches.

## Run it
```sh
tools/build_collar.sh base     # -> runs/zephyr/build-base_l1/zephyr/zephyr.uf2 (double-tap reset, copy to the USB drive)
# once, on the board's USB serial port (115200, any terminal):
provision 4f50 1 <ranch key, 32 hex>
# then
op-base-agent --radio /dev/ttyACM0 --engine https://ranch.example.com
```

| Piece | State |
|---|---|
| `src/main.cpp` | radio always listening; answers in the collar's window; USB is the agent's binary link; text provisioning once |
| Board build | `tools/build_collar.sh base`; `FC_BOARD=heltec_mesh_node_t096` builds it for a Heltec T096 (board file in `firmware/boards/heltec`, pins checked against Heltec's datasheet and schematic, not on a board; its amplifier adds ~14 dB, so the SX1262 is set to 6 for ~20 dBm out; rated -20 to 70 C, so a winter post needs a check); `FC_AGENT_UART=y` puts the agent link on a UART (Wio: Grove pins; T096: header P1.03 TX, P1.05 RX) for a two-chip base ([../base_host](../base_host/README.md)) |
| On a board | Starts on a T096 and answers `identify` with no failed parts (2026-12-25). Not paired, no fence traffic yet |

**Known limits.** One channel, like any single-radio base. USB has no wake signal, so the loop polls it every 5 ms
(a base is mains or solar-powered; fine). No log on USB (it would corrupt the agent's stream).
