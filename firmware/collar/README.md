# The collar on a real board

The collar core (`firmware/common`, the same code the host tests and the simulator run) built for the Seeed Wio Tracker
L1 under Zephyr (#51, #101; ROADMAP Phase 2). Built 2026-12-04; **GPS and radio run on a Wio and a T096 since 2026-12-25; the fence rules have not run on a board** and
not yet run in Renode.

## Build it
```sh
tools/build_collar.sh     # first time: Zephyr v4.5.0 + modules into runs/zephyr (~2 GB, git-ignored); then builds
```
Output: `runs/zephyr/build-collar/zephyr/zephyr.uf2`, and a labelled copy with its build facts in `runs/images/` (`tools/bench-pair.md`). To flash: double-tap reset on the board, copy the `.uf2` onto
the USB drive it shows. `tools/check.sh` rebuilds it on any machine where Zephyr is set up and fails on a build error
or a warning in our code.

`FC_BOARD=heltec_mesh_node_t096 tools/build_collar.sh` builds it for a Heltec T096 (board file `firmware/boards/heltec`),
for bench and range tests only: the T096 has no buzzer (the audio cue lights its LED) and no pulse board pads, so it
never goes on a cow. Its amplifier adds ~14 dB, so the radio is set to 6 for ~20 dBm out (13 for ~27).

## Run it
On the USB serial console (the board shows up as a USB serial port):
```
provision <collar id> <net, hex> <base id> <collar key, 32 hex>   # once; kept in flash, the collar restarts
status                                                             # fence, state, GPS, cues, failed parts
```
Until it is provisioned it stays off the air.

**Radio walk (two blank boards, LoRa antenna on both: this transmits):** `ping on` starts the GPS and its log, sends the
board's position about every 5 s and logs what it hears from the other board; `ping wait`
(kept through a power loss) stays silent until it hears the other board, then does the same; `ping off` stops; `ping log` and `gps log`
read it back. Positions go out unencrypted. `tools/walk_dashboard.py <port>` shows it live;
`tools/bench_walk.py <port> pull` saves a board's own logs. Both write to `runs/`.

**GPS looks dead?** `gps wire` counts activity on the module's data pin. The Wio logs no rows at all until its GPS has the
time from a satellite (Zephyr's driver drops lines with a blank time); the T096 logs empty rows meanwhile.

**GPS walk (before provisioning, no LoRa antenna needed):** battery in, then USB. `gps on`, unplug USB, walk, plug USB back in **with the battery still in**, `gps log`. It keeps one row
every 5 s for the newest 2 h 50 min, in RAM: losing power loses it. The rows are real positions: keep them out of the repo.

## Measure its power first (2026-12-12)
The battery budget rests on the GPS receiver's current, and the only figures are Seeed's ~41 mA for the L76K and a
25 mA assumption (`docs/research/collar-energy/`). On the first Wio, before provisioning:
1. Fluke 87 on **mA**, in series with the battery's + lead (a JST jumper with one lead cut and two clips).
2. USB unplugged (it powers the board and hides the battery current). Console over USB first to type, then unplug and read.
   If unplugging loses the console, type `gps on`, unplug, wait 2 minutes outdoors, read; plug in, `gps off`, unplug, read.
3. Read: `gps off` (the board idle), `gps on` in the first 30 s (acquiring) and after 2 minutes under open sky (tracking).
4. Write the three numbers and the date in `docs/research/collar-energy/README.md`; `options.py` takes the tracking one.
5. Hot start after a rest: once tracking, `gps off`, wait 15 min, `gps on`, then read `gps` when reconnected. It
   reports milliseconds from power-on to the first valid driver callback, with that fix’s satellites and HDOP. `gps off` cuts the module's supply (P1.09); if that also drops its backup supply the
   receiver forgets its ephemeris and every periodic fix is a 30 s+ cold start instead of ~1-2 s. Write the time down
   too: a cold start on every fix changes the battery budget more than the tracking current does.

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
  ARM on pad 09 (pwm1; ~45 kHz empty, rising with the store, `op::arm_schedule`), FIRE 1 ms on pad 10, VCAP on pad 02 (AIN0, × 133.8), HIT on pad 29 (AIN5).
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

## What the first boards taught us (2026-12-25)
- **USB text gets dropped** once its buffer is full (128 bytes by default): `gps log` lost 6 of 9 rows. Now 2048 bytes, and long logs are paced.
- **A "dead" GPS may only be waiting:** Zephyr's driver drops lines with a blank time, so the Wio shows nothing until it hears a satellite. `gps wire` tells the two apart.
- **`sys_reboot(0x57)` does not reach the UF2 loader** on Nordic parts: the flag has to be written to `GPREGRET`. `loader` does, so only the first load needs the reset button.
- **Check the image, not only its label:** builds through a linked `runs/zephyr` used another checkout's source. `tools/build_collar.sh` now passes its own path.
- **GPS drifts, it doesn't jump,** and gets better in its first minutes outside; a short still test flatters it. Numbers: `docs/research/collar-energy/bench-and-range-plan.md` B.
- **Signal strength reads 0 dBm on the T096 with the boards side by side** and normal further away *(inferred: overload up close)*.
