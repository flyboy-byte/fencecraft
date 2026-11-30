# Tools

- `opcodec/`: Python codecs for STATUS/EVENT/ACK/CONFIG payloads, fence blobs and downlink frames, and the base radio's USB link (COBS + CRC16). Mirrors `firmware/common`; the simulator cross-checks the two.

- `twa-assetlinks.py`: generate a Digital Asset Links document from an Android package and public certificate.
- `local-ranch.sh`: database, engine, agent and a simulated ranch on this computer, in the background.
- `soak.py`: leaves a whole simulated ranch running, injects restarts and outages if asked, then reports crashes,
  lost events, memory and disk growth, and every alert checked against where the cows really were.
- `vps-pull.sh`: copies the live demo's data from the VPS and reports on it (sim/README.md).
- `research-export.py`: archive authorized demo observations and daily totals in SQLite ([runbook](../docs/scope/demo-operations.md#data-collection)).
- `research-coverage.py`: check a private demo archive and summarize observed and missing ranch hours.
- `loadgen.py`: loads the engine with a synthetic herd and times the speed targets (docs/design/engine.md).

Not built yet: airtime calculator, provisioning, log decoders.
