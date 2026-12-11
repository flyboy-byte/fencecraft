# The collar on a real board

The collar core (`firmware/common`, the same code the host tests and the simulator run) built for the Seeed Wio Tracker
L1 under Zephyr (#51, #101; ROADMAP Phase 2). Built 2026-12-04; **never run on hardware** (no board bought, #104) and
not yet run in Renode.

## Build it
```sh
tools/build_collar.sh     # first time: Zephyr v4.5.0 + modules into runs/zephyr (~2 GB, git-ignored); then builds
```
Output: `runs/zephyr/build-collar/zephyr/zephyr.uf2`. To flash: double-tap reset on the board, copy the `.uf2` onto
the USB drive it shows. `tools/check.sh` rebuilds it on any machine where Zephyr is set up and fails on a build error
or a warning in our code.

## Run it
On the USB serial console (the board shows up as a USB serial port):
```
provision <collar id> <net, hex> <base id> <collar key, 32 hex>   # once; kept in flash, the collar restarts
status                                                             # fence, state, GPS, cues, failed parts
```
Until it is provisioned it stays off the air.

## Pieces
| File | What |
|---|---|
| `src/board_hal.cpp` | the core's HAL on this board: SX1262 radio (receive windows after each send), NMEA GPS with its power switch, PWM buzzer, battery divider, charger pin, die temperature, flash (NVS) |
| `src/main.cpp` | identity from flash, provisioning and status on the USB console, the wake loop, a 60 s watchdog (fed at least every 15 s, counts in sleep) |
| `boards/wio_tracker_l1.overlay` | pins v4.5.0's drivers don't cover (GPS supply, charger status), from Zephyr's newer board file |
| `prj.conf`, `Kconfig` | drivers on; radio frequency (bench default 915.0 MHz) and power |

## What this board doesn't have (stated in `board_hal.hpp`)
- **No pulse stage** (it is separate hardware, `hardware/stimulus`): by default the sequencer latches a fault on the
  first try and the collar runs audio-only. `FC_PULSE_BOARD=y tools/build_collar.sh` drives pulse board v1 on J1:
  ARM 40 kHz / 1.71 µs on pad 09 (pwm1), FIRE 1 ms on pad 10, VCAP on pad 02 (AIN0, × 133.8), HIT on pad 29 (AIN5).
  Pads INFERRED from Seeed's drawing (`boards/wio_tracker_l1.overlay`); check on a Wio before wiring a board, and
  bench only until bring-up passes. An ADC that can't read reads as 1000 V, so the sequencer latches over-voltage.
  Built 2026-12-11 both ways, never run on a board.
- **No IMU:** movement comes from the GPS track (motion mode 1, #54), checked against the GPS Doppler velocity so drift alone never reads as walking (O64, 2026-12-07); `imu_moved()` always says yes, so the GPS is never
  left off for want of motion.
- **No solar voltage sense:** 5000 mV while charging, 0 otherwise (as the simulator does).
- Battery percent is linear 3.30-4.15 V until the cell is measured (bench T3).

## Not done yet
Renode (the real binary on a simulated nRF52840, E6), the radio channel plan and hopping, power
measurements, and anything on real hardware.
