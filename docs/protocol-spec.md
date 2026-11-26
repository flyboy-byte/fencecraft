# Radio protocol spec v0.1 (2026-11-26)

Own protocol over LoRa (replaces Meshtastic). Goals: tiny packets, predictable airtime, authenticated commands (a neighbor must never be able to move a fence or fire a pulse), simple topology.

## 1. Topology [default]
- **Star** around the base station, with optional **repeaters** (one hop, max two). No general mesh flooding.
- Repeaters are fixed solar nodes running the same firmware in repeater mode; they forward by rule (collar -> base, base -> collar) instead of rebroadcasting everything.
- Each ranch = one network ID. Multiple base stations later.

## 2. Radio parameters [default; tune in Phase 1]
- US 902-928 MHz, SX1262.
- Start: SF8, BW 250 kHz, CR 4/5, preamble 8, sync word private.
- Range fallback profile: SF10 BW 250 kHz.
- Note: US Part 15.247 rules depend on bandwidth/hopping. Plan for either 500 kHz-wide channels (digital modulation) or channel hopping before any sale (regs parked; see docs/regulations.md).

## 3. Medium access [default]
- Time-slotted uplinks: each collar transmits at `slot = hash(collar_id) mod N_SLOTS` within the reporting interval, synced to GPS time. Cuts collisions without coordination.
- Jitter ±200 ms inside the slot.
- Alerts (escape, pulse fired, fault) send immediately with random backoff and up to 3 retries until acked.
- Base sends downlinks right after receiving a collar's uplink (receive window opens 1 s after each uplink, open 500 ms). Collars don't listen continuously.

## 4. Frame format
All little-endian. Max frame 64 bytes for routine traffic.
```
byte 0      : version (4 bits) | flags (4 bits: ack_req, is_ack, repeated, more)
byte 1      : message type
bytes 2-3   : network ID
bytes 4-7   : source ID (collar / base / repeater)
bytes 8-11  : destination ID (0xFFFFFFFF = broadcast)
bytes 12-13 : sequence number
bytes 14..  : payload (encrypted)
last 4      : auth tag (truncated MAC)
```
Header is 14 bytes + 4-byte tag = 18 bytes overhead.

## 5. Security [default]
- Per-ranch 128-bit key set at provisioning.
- AES-128-CCM (hardware AES on nRF52840 and ESP32-S3): payload encrypted, header authenticated, 4-byte tag.
- Nonce = source ID + sequence + timestamp minute.
- Replay protection: base and collars reject sequence numbers not newer than the last seen per source (with a window).
- Pulse is never commanded over the air. The collar only fires based on its own fence. The air interface can only change fences and settings within hard limits.

## 6. Message types (payload sizes)
| Type | Name | Dir | Payload | Notes |
|---|---|---|---|---|
| 0x01 | STATUS | up | 24 B | lat/lon (int32 1e-7), HDOP, sats, battery %, solar mV, temp, state, fence version, cue counters (today), uptime flags |
| 0x02 | ACTIVITY | up | 8 B | rest/graze/walk minutes in last window, steps/motion index |
| 0x03 | EVENT | up | 12 B | event code (ESCAPE, RETURN, PULSE, WARN, FAULT, LOW_BATT, COLLAR_OFF, GPS_LOST), position, value |
| 0x04 | ACK | both | 4 B | acked sequence |
| 0x10 | FENCE_CHUNK | down | up to 44 B | fence version, chunk index/total, vertex data (delta-encoded int16) |
| 0x11 | FENCE_COMMIT | down | 8 B | version + CRC32; collar switches and acks |
| 0x12 | CONFIG | down | up to 32 B | profile values within hard limits |
| 0x13 | TIME_BEACON | down | 8 B | network time, base status (also used when GPS is weak) |
| 0x14 | LOG_REQUEST | down | 8 B | ask collar to send a log range (only when link is strong) |
| 0x15 | LOG_CHUNK | up | up to 44 B | bulk log records |

STATUS frame = 18 + 24 = 42 bytes.

## 7. Airtime check (STATUS, 42 B)
SF8 / BW250 is about 77 ms per frame (computed, preamble 8). 100 collars every 10 min = 600 frames/hour ≈ 46 s/hour ≈ 1.3% channel use, ~2.6% with one repeater hop. Plenty of room for events and fence downloads.

## 8. Fence download
- Server splits a fence into chunks; base sends them in the downlink windows after a collar's uplinks.
- Collar collects chunks into the pending slot, verifies CRC on FENCE_COMMIT, swaps, acks.
- Until the new fence is committed the old fence stays active. Server tracks every collar's fence version.

## 9. Base station side
- Base radio = a LoRa board running the same firmware in **base mode**, connected to the Pi over USB serial (simple, no SPI HAT driver work). [default]
- Serial link to the Pi: framed messages (COBS + CRC16), the Pi does decrypt/encrypt and all logic.
- A SPI HAT on the Pi is an alternative later.

## 10. Versioning
- Protocol version in every frame. Base supports current and previous version so collars can be updated gradually.
