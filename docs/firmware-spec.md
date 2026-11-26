# Collar firmware spec v0.1 (2026-11-26)

Own firmware, not Meshtastic (decision #22). Items marked **[default]** are proposed baselines to build on; change them in the decision log if needed.

## 1. Toolchain [default]
- **PlatformIO** with the **Arduino** framework: one codebase for ESP32-S3 (Heltec, LilyGO) and nRF52840 (Seeed Wio Tracker L1, RAK4631).
- **RadioLib** for the SX1262 (supports both platforms).
- Own NMEA/UBX parser (small) or TinyGPSPlus for a start.
- C++17, no dynamic allocation after boot, no exceptions.
- Unit tests for pure logic (geofence, state machine, codecs) run on the host (`pio test -e native`).

## 2. Hardware abstraction (HAL)
One interface per peripheral so boards are swappable:
```
hal/gnss      : power on/off, get fix (lat, lon, alt, hdop, sats, time, speed, course)
hal/radio     : init(params), send(buf), receive window, rssi/snr, sleep
hal/audio     : tone(freq, ms), sequence
hal/stim      : arm(), fire(level, width), disarm(), status()   <- hardware cap enforced on the board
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
- Coordinates stored as int32 meters (local East/North) relative to a fence origin (lat/lon in int32 1e-7 deg). Avoids float trig on every fix.
- Per fix compute: inside/outside, signed distance to nearest edge (m), bearing to nearest edge.
- Heading outward = projected movement over last 2-3 fixes points toward the boundary (dot product of velocity and outward normal).
- Boundary zone width: per fence, default 10 m sheep / 15 m cattle, set from measured GPS error.
- Fence stored with a version number and CRC; collar keeps current + pending, switches atomically, acks the version.
- No valid fence or fence CRC bad -> no cues at all.

## 5. Cue state machine
```
IDLE --enter boundary zone & heading out--> WARN_AUDIO (rising pitch, 5-20 s scale)
WARN_AUDIO --turns back / moves inside--> IDLE
WARN_AUDIO --scale complete & still heading out--> PULSE (one pulse)
PULSE --> WARN_AUDIO (next zone)          ; count zones
after ZONES_MAX (3) zones --> ESCAPED (all cues off, alert sent)
ESCAPED --back inside inclusion area by RETURN_MARGIN--> IDLE (alert cleared)
any state --fault / low battery / GPS bad / no fence--> SAFE (no pulse; audio optional; alert)
```
Hard limits (compile-time constants, not settable over the air):
- PULSE_MAX_PER_EVENT = 2 [default]
- PULSE_MAX_PER_DAY = 20 [default]
- PULSE_MIN_INTERVAL_S = 5 [default]
- Pulse level ceiling per species (also capped in hardware)
Settable over the air (within the hard limits): audio scale length, zone width, training mode (audio only), species profile.

## 6. Safety rules in firmware
- Pulse requires: valid fix (HDOP under threshold, fix age under 5 s), valid fence, not ESCAPED, not SAFE, battery above cutoff, stim self-test OK.
- Watchdog resets go to SAFE until a good fix and fence are confirmed.
- Training mode = audio only, no pulse, everything still logged.
- Every pulse is logged with time, position, level and reason before firing.

## 7. Power policy [default]
- Normal: fix every 5 min, uplink every 10 min.
- Near boundary (within 2x zone width): fix every 10-30 s until clear.
- In WARN/PULSE: continuous fix.
- Stationary (IMU quiet 30 min): fix every 15 min.
- Low battery (<20%): fix every 15 min, uplink every 30 min. Critical (<10%): SAFE, minimal beacons.
- Li-ion/LiFePO4 charge disabled below 0 °C.

## 8. Logging
Flash ring buffer, fixed 16-byte records (types: FIX, CUE, PULSE, STATE, POWER, ACTIVITY, FAULT). Oldest overwritten. Summaries go over the radio; full logs are pulled in bulk later (near base or over BLE at the barn).

## 9. Activity (IMU)
On-collar classification into rest / graze / walk minutes per 15-min window, using simple thresholds on accel variance and head-down angle at first. Raw samples never transmitted.

## 10. Identity and provisioning
- Collar ID: 32-bit, derived from the chip unique ID.
- Provisioning over USB serial (or BLE later): ranch key, collar ID registration, species, base station ID.
- Firmware update: USB first; over-the-air later (BLE at the barn, not over LoRa).

## 11. Repo location
`firmware/collar/` (PlatformIO project), shared code in `firmware/common/` (protocol codecs, geofence, state machine).
