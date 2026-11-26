# Firmware

Own firmware (not Meshtastic). Spec: ../docs/firmware-spec.md, protocol: ../docs/protocol-spec.md.

- `common/`  shared, host-testable logic: protocol codecs, crypto wrapper, geofence engine, cue state machine, log records
- `boards/`  HAL implementations per board (heltec_tracker_v11, wio_tracker_l1, ...)
- `collar/`  PlatformIO project: collar, repeater and base-radio modes from one codebase

Toolchain: PlatformIO + Arduino framework + RadioLib. Not started yet.
