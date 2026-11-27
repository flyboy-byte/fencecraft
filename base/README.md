# Base station (Raspberry Pi 4/5)

The base agent: reads the base-radio board over USB (the radio itself decrypts and ACKs), stores every uplink durably before confirming it, restores the radio's counters after a restart, and syncs to the engine over outbound HTTPS/WebSocket only. **Not built.** Scope: [../docs/app-backend-scope.md](../docs/app-backend-scope.md) (piece 2); USB protocol: `firmware/common/include/op/base_radio.hpp`; Python codec: `tools/opcodec`.
