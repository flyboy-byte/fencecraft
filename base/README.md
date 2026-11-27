# Base station (Raspberry Pi 4/5)

`agent/`: the base agent. Reads the base-radio board over USB (the radio itself decrypts and ACKs), stores every uplink
on disk before confirming it, restores the radio's counters after a restart, and syncs to the engine over outbound
HTTPS and a WebSocket only. **Built**, tried against the simulator and a pseudo-terminal, never a real radio.

`op-base-agent --radio /dev/ttyACM0 --engine https://…` with `OP_AGENT_TOKEN` set. On a Pi:
[../deploy/compose.pi.yml](../deploy/compose.pi.yml). How it behaves: [../docs/engine.md](../docs/design/engine.md).
USB protocol: `firmware/common/include/op/base_radio.hpp`.
