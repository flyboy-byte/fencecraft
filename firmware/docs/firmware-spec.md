# Collar firmware spec v0.1 (2026-11-26)

Own firmware, not Meshtastic (decision #22). Items marked **[default]** are Claude's proposals, not owner decisions; change or drop them freely (see the decisions.md legend).

## 1. Toolchain [default]
- **PlatformIO** with the **Arduino** framework: one codebase for ESP32-S3 (Heltec, LilyGO) and nRF52840 (Seeed Wio Tracker L1, RAK4631).
- **RadioLib** for the SX1262 (supports both platforms).
- Own NMEA/UBX parser (small) or TinyGPSPlus for a start.
- C++17, no dynamic allocation after boot, no exceptions.
- Unit tests for pure logic (geofence, state machine, codecs) run on the host (`pio test -e native`).
  *Today:* the host build is CMake ([sim/README.md](../../sim/README.md)); the board framework is open (#51).

## 2. Hardware abstraction (HAL)
One interface per peripheral so boards are swappable:
```
hal/gnss      : power on/off, get fix (lat, lon, alt, hdop, sats, time, speed, course)
hal/radio     : init(params), send(buf), receive window, rssi/snr, sleep
hal/audio     : tone(freq, ms), sequence
hal/stim      : arm_start(level), arm_stop(), fire(), v_cap(), status()   <- if the SCR CD stage is chosen (#43, OPEN); ARM is a square wave, FIRE an edge; hardware cap on the board; sequence in hardware/docs/stimulus-scope.md §8
hal/imu       : read accel/gyro, motion wake interrupt
hal/power     : battery mV, solar mV/mA, charging state, temperature
hal/storage   : flash ring buffer, config blob, fence blob
hal/clock     : RTC, deep sleep with wake sources (timer, IMU, radio)
```
Board files (`boards/heltec_tracker_v11`, `boards/wio_tracker_l1`, ...) implement the HAL.

## 3. Task / loop model [default]
Cooperative scheduler, one main loop, wake-driven:
1. Wake (timer, IMU motion, radio window).
2. GNSS fix (duty-cycled; continuous while in a boundary zone).
3. Geofence evaluation.
4. Cue state machine step.
5. Log records.
6. Radio slot: send due uplinks; short receive window for downlinks.
7. Sleep.

## 4. Geofence engine
- Fence = 1 inclusion polygon + up to 8 exclusion polygons. Max 64 vertices per polygon [default].
- Coordinates stored as int32 decimeters (local East/North) [default, gap audit] relative to a fence origin (lat/lon in int32 1e-7 deg). Avoids float trig on every fix.
- Per fix compute: inside/outside, signed distance to nearest edge (m), bearing to nearest edge.
- Heading outward [default, #32] = smoothed speed >= 0.3 m/s AND outward component (velocity . outward normal) >= 50% of speed, for 2 consecutive fixes. Turn-back also needs 2 fixes (hysteresis). Speed below threshold for 10 s = stationary: ends any cue cycle; a standing animal is never pulsed.
- For exclusion polygons, "outward" means toward the exclusion.
- Boundary zone width: per fence, default 10 m sheep / 15 m cattle, set from measured GPS error.
- Fence stored with a version number and CRC; collar keeps current + pending, switches atomically, acks the version.
- No valid fence or fence CRC bad -> no cues at all.
- Fences carry `active_from` [default, #40]: the collar preloads the next fence and switches on its own GPS clock.
- Fence activated while the animal is outside it (or inside an exclusion) -> OUTSIDE_ON_ACTIVATION: no cues, alert, normal once inside by RETURN_MARGIN [default, #34].
- Polygon validity (simple, min width, exclusions inside) is checked on the server; the collar checks CRC only.

## 5. Cue state machine
```
IDLE --enter boundary zone & heading out--> WARN_AUDIO (rising pitch, 5-20 s scale)
WARN_AUDIO --turns back / moves inside--> IDLE
WARN_AUDIO --stationary 10 s--> IDLE      ; never pulse a standing animal
WARN_AUDIO --scale complete & still heading out, zone < ZONES_MAX--> PULSE (one pulse)
PULSE --> WARN_AUDIO (next zone)          ; zone = one audio cycle
WARN_AUDIO --zone ZONES_MAX (3) scale complete--> ESCAPED (no pulse; alert sent; since #112 the escaped cow is guided home: interim, #135, docs/cue-behaviour-open.md)
any active state --more than ESCAPE_DIST (3 x zone width) outside--> ESCAPED
fence activated with animal outside --> OUTSIDE_ON_ACTIVATION --inside by RETURN_MARGIN--> IDLE
ESCAPED --back inside inclusion area by RETURN_MARGIN--> IDLE (alert cleared)
any state --fault / low battery / GPS bad / no fence--> SAFE (no pulse; audio optional; alert)
```
Hard limits (compile-time constants, not settable over the air):
- PULSE_MAX_PER_EVENT = 2 [default] (zones 1 and 2 only, #31)
- PULSE_MAX_PER_DAY = 20 [default], rolling 24 h; last 20 pulse timestamps persisted in flash and reloaded at boot (#35). Every FIRE edge counts, whatever V_CAP did after (a partial discharge reads MISFIRE; an abort after the edge reads
  ABORTED): MISFIRE/HIT are diagnostics only. The timestamp is saved to flash **before** the edge; if that save fails there is
  no FIRE, the stimulus faults (STIM_FAULT_NV_SAVE) and the collar goes SAFE (Codex PR #113, 2026-12-11)
- AUDIO_MIN_S = 5, ZONE_MIN_M = 5 [default] (floors for OTA values, #30)
- PULSE_MIN_INTERVAL_S = 5 [default]
- Pulse level ceiling per species (also capped in hardware)
Settable over the air (within the hard limits): audio scale length, zone width, training mode (audio only). A CONFIG with any value outside the limits is rejected whole, not clamped.

## 6. Safety rules in firmware
- Pulse requires: valid fix (HDOP < 2.0, >= 6 sats, fix age under 5 s) [default], valid fence, not ESCAPED, not SAFE, battery above cutoff, stim self-test OK.
- Watchdog resets go to SAFE until a good fix and fence are confirmed.
- Training mode = audio only, no pulse, everything still logged.
- Every pulse is logged with time, position, level and reason before firing.
- Stim self-test = read the storage-cap voltage before firing; abort and FAULT if above the species ceiling.
- Stim pins: not ESP32 strapping pins, pulled low; separate ARM and FIRE lines. Hardware rules for the stage itself are in decision #36.

## 7. Power policy [default]
- Normal: fix every 5 min, uplink every 10 min.
- After a STATUS that said SAFE (often a reboot: no fix or fence yet), the next STATUS goes within 5-60 s of SAFE
  clearing instead of a full interval later; once per safe spell (2026-11-27, PROPOSED; test `collar_reports_soon_after_leaving_safe`).
- Near boundary (within 3x zone width of any edge): 1 Hz fixes until clear (#33; a trotting cow covers 90 m in 30 s).
- In WARN/PULSE: continuous fix.
- Stationary (IMU quiet 30 min): fix every 15 min.
- Low battery (<20%): fix every 15 min, uplink every 30 min. Critical (<10%): SAFE, minimal beacons.
- Charging disabled below 0 °C and above 45 °C. Battery above 60 °C -> SAFE + alert (#37).

## 8. Logging
_Not built (checked 2026-11-28): only the event queue and counters are kept in flash. §9 activity is not built either._

Flash ring buffer, fixed 16-byte records (types: FIX, CUE, PULSE, STATE, POWER, ACTIVITY, FAULT). Oldest overwritten. Summaries go over the radio; full logs are pulled in bulk later (near base or over BLE at the barn).

## 8b. Persistent state
Kept in flash and reloaded at boot: radio frame counter (written every 16 frames, +16 jump at boot, #38), last 20 pulse timestamps, unacked EVENT queue (64 deep, resent at each contact until acked, #39), current + pending fence.

## 9. Activity (IMU)
On-collar classification into rest / graze / walk minutes per 15-min window, using simple thresholds on accel variance and head-down angle at first. Raw samples never transmitted.

## 10. Identity and provisioning
- Collar ID: 32-bit, derived from the chip unique ID.
- Provisioning over USB serial (or BLE later): per-collar key derived from the ranch key (the ranch key never goes on a collar, #38), collar ID registration, species, base station ID.
- Firmware update: USB first; over-the-air later (BLE at the barn, not over LoRa).

## 11. Repo location
`firmware/collar/` (PlatformIO project), shared code in `firmware/common/` (protocol codecs, geofence, state machine).
