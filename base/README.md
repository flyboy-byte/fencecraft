# Base room (Pi base station)

The ranch's base station: a Raspberry Pi with a base-radio board on USB. It keeps every collar report on disk before confirming it and syncs to the engine over outbound HTTPS and a WebSocket only, so it works behind Starlink, LTE or home internet.

## Run it
`op-base-agent --radio /dev/ttyACM0 --engine https://…` with `OP_AGENT_TOKEN` set. On a Pi: [docs/first-ranch.md](../docs/first-ranch.md) part 3. `op-base-agent --check` tests the radio and the way to the engine and says what to fix. Tests: `pytest tests/test_agent.py tests/test_base_upload_recovery.py` (the latter exercises disk-backed retry and restart against the engine database, including a lost reply after commit).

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
first, and the engine is told (O9). Never run with a real radio or on a Pi (arm64 image: built on GitHub, see `ci.yml`).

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

## Fixed coverage areas on one ranch

A single station still uses OP_AGENT_TOKEN. For a second, use the wall clock and set OP_EXTRA_BASES
on the engine only. For example, use this shape with an independent random secret for each station.

```json
[{"id":"north","token":"REPLACE_WITH_RANDOM_SECRET","collars":[1002,1003]}]
```

Set the north agent's OP_AGENT_TOKEN to its own secret. Give it a separate persistent store.
The name is an engine label. Provision that radio and its assigned collars with a matching, distinct
numeric base ID. Unlisted collars belong to base1. Keep agents on HTTPS and never commit the secrets.

Check the base pill on the phone. Confirm each station checks in, then check that a test collar
reports and receives its own fence on the assigned radio. Disconnect one station and confirm the
other keeps reporting while the phone names the missing station.

Keep assignments fixed. A mismatched batch is refused in full (403), including early events. Restore
the correct agent credentials and mapping to drain queued reports. Never discard the store or reset
counters to move a collar. This does not support roaming, automatic failover or live reassignment.

## A Pi agent that stops responding

`deploy/compose.pi.yml` starts `python -m base_agent.watchdog`. Its child runs the normal agent.
Every 10 seconds the asyncio loop writes one byte to a private pipe. After 60 seconds without a
heartbeat the parent kills that worker and exits. Docker's `unless-stopped` policy starts a fresh
container process on the same `/data` volume. A worker crash also exits the parent. A normal
Compose stop forwards the termination signal. The one-off `op-base-agent --check` bypasses the supervisor.

If the engine or radio is unreachable, the local loop can still run and buffer reports. A single
stuck network operation with a responsive loop will not trip this check. Inspect the logs for
`Base event loop stalled` before investigating power, storage delays and CPU starvation. Keep the
data volume. The base needs its saved radio counters and queued reports after a restart.

Run `tools/base_watchdog_check.sh` on a Linux Docker host. It uses an isolated Compose project,
no network and no physical radio. It waits 75 seconds offline, stops just the worker with SIGSTOP
and checks one Docker restart with the same store ID. It removes that project's test data at exit.

### If the Pi itself freezes

The container cannot recover a frozen host. Check `ls -l /dev/watchdog*`,
`systemctl show --property=RuntimeWatchdogUSec` and the boot journal for the hardware watchdog.
A device node alone does not establish that the timer is running. No host settings are changed by Compose.

On a spare Pi with local console access, back up the boot configuration first. Check for an existing
watchdog manager. When using systemd, set `RuntimeWatchdogSec` under `[Manager]` in a
`/etc/systemd/system.conf.d/` drop-in to a timeout the device supports. Reboot on the bench and
verify the effective timeout and boot logs before considering bootloader coverage. A watchdog
that expires during startup can repeatedly reset the Pi. Keep a way to revert the SD card offline.
Follow [systemd's watchdog settings](https://www.freedesktop.org/software/systemd/man/latest/systemd-system.conf.html#RuntimeWatchdogSec=)
and the [Raspberry Pi boot guidance](https://www.raspberrypi.com/documentation/computers/config_txt.html#kernel_watchdog_timeout)
for the actual model and OS. A supervised host reset and recovery on a real Pi are still unverified.
