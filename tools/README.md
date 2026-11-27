# Tools

- `opcodec/`: Python codecs for STATUS/EVENT/ACK/CONFIG payloads, fence blobs and downlink frames, and the base radio's USB link (COBS + CRC16). Mirrors `firmware/common`; the simulator cross-checks the two.

- `local-ranch.sh`: database, engine, agent and a simulated ranch on this computer, in the background.
- `loadgen.py`: loads the engine with a synthetic herd and times the speed targets (docs/engine.md).

Not built yet: airtime calculator, provisioning, log decoders.
