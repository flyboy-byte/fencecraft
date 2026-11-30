# Tools

- `opcodec/`: Python codecs for STATUS/EVENT/ACK/CONFIG payloads, fence blobs and downlink frames, and the base radio's USB link (COBS + CRC16). Mirrors `firmware/common`; the simulator cross-checks the two.

- `twa-assetlinks.py`: generate a Digital Asset Links document from an Android package and public certificate.
- `local-ranch.sh`: database, engine, agent and a simulated ranch on this computer, in the background.
- `soak.py`: leaves a whole simulated ranch running, injects restarts and outages if asked, then reports crashes,
  lost events, memory and disk growth, and every alert checked against where the cows really were.
- `vps-pull.sh`: copies the live demo's data from the VPS and reports on it (sim/README.md).
- `research-export.py`: archive authorized demo observations and daily totals in SQLite ([runbook](../docs/scope/demo-operations.md#data-collection)).
- `research-coverage.py`: check a private demo archive and summarize observed and missing ranch hours.
- `herd_move_trial.py`: runs Move herd on simulated cows through the real engine and firmware, and says how long
  crossing took and whether anyone was left outside a fence.
- `rehearse/`: upgrade and rollback rehearsals run before a deploy, on this computer. Build `old/`, `new/` (`git
  archive` of the two releases) and `old-venv/`, `new-venv/` in a folder on a disk with over 1 GiB free; start the
  database with `docker run -d --rm --name fc-pg --network host -e POSTGRES_PASSWORD=test --tmpfs
  /var/lib/postgresql/data openpasture-db -p 55439 -c listen_addresses=127.0.0.1`; then, with absolute paths, `python
  tools/rehearse/rehearse_stepN.py <that folder> <repo>`. One script per step; `rehearse.py` is the first one and holds
  the shared helpers. A later release may break an older script: they record what was checked at the time.
  `rehearse/box_check.py` is different: it runs on the server after a deploy.
- `loadgen.py`: loads the engine with a synthetic herd and times the speed targets (docs/design/engine.md).

Not built yet: airtime calculator, provisioning, log decoders.
