# Firmware

Own firmware (not Meshtastic). Spec: ../docs/design/firmware-spec.md, protocol: ../docs/design/protocol-spec.md.

- `common/`  shared, host-testable logic: protocol codecs, crypto wrapper, geofence engine, cue state machine, log records
- `boards/`  HAL implementations per board (heltec_tracker_v11, wio_tracker_l1, ...)
- `collar/`  PlatformIO project: collar, repeater and base-radio modes from one codebase

`sim/` is the simulated HAL ([../sim/README.md](../sim/README.md)). State: `common/` builds with CMake and has host tests;
`boards/` and `collar/` don't exist yet (Zephyr vs Arduino is open, decision #51).
