# Radio protocol spec v0.1 (2026-11-26)

Own protocol over LoRa (replaces Meshtastic). Goals: tiny packets, predictable airtime, authenticated commands (a neighbor must never be able to move a fence or fire a pulse), simple topology.

## 1. Topology [default]
- **Star** around the base station, with optional **repeaters** (one hop, max two). No general mesh flooding.
- Repeaters are fixed solar nodes running the same firmware in repeater mode; they forward by rule (collar -> base, base -> collar) instead of rebroadcasting everything.
- Each ranch = one network ID. Multiple base stations later.

## 2. Radio parameters [default; tune in Phase 1]
- US 902-928 MHz, SX1262.
- ~~Start: SF8, BW 250 kHz~~ (needs hopping to be legal). Now BW 500 kHz, the 15.247(a)(2) single-channel case: SF9 default (about the same airtime and link budget), SF8 (OpenCollar's plan, half the airtime) tried at the range test (owner, 2026-12-08). CR 4/5, preamble 8, sync word private. Build settings `FC_LORA_SF`, `FC_LORA_BW_KHZ`.
- Range fallback profile: SF10 BW 250 kHz.
- Note: US Part 15.247 rules depend on bandwidth/hopping. Plan for either 500 kHz-wide channels (digital modulation) or channel hopping before any sale (regs parked; see docs/research/regulations.md).

## 3. Medium access [default]
- Time-slotted uplinks: each collar transmits at `slot = hash(collar_id) mod N_SLOTS` within the reporting interval, synced to GPS time. Cuts collisions without coordination.
- Jitter ±200 ms inside the slot.
- Alerts (escape, pulse fired, fault) send immediately with random backoff and up to 3 retries until acked.
- Base sends downlinks right after receiving a collar's uplink (receive window opens 1 s after each uplink, open 500 ms). Collars don't listen continuously.
- A downlink with the `more` flag set keeps the collar's receive window open for the next frame (burst), so a whole fence goes in one window (#40).

## 4. Frame format
All little-endian. Max frame 64 bytes for routine traffic.
```
byte 0      : version (4 bits) | flags (4 bits: ack_req, is_ack, repeated, more)
byte 1      : message type
bytes 2-3   : network ID
bytes 4-7   : source ID (collar / base / repeater)
bytes 8-11  : destination ID (0xFFFFFFFF = broadcast)
bytes 12-13 : low 16 bits of the sender's 32-bit frame counter (receiver reconstructs the high bits)
bytes 14..  : payload (encrypted)
last 4      : auth tag (truncated MAC)
```
Header is 14 bytes + 4-byte tag = 18 bytes overhead.

## 5. Security [default]
- Per-ranch 128-bit master key, held only by the server and the base radio. Each collar gets `K_collar = AES-128(K_ranch, collar_id padded)` at provisioning, so a lost collar exposes only itself (#38). TIME_BEACON uses a separate beacon key and carries nothing that affects cues.
- AES-128-CCM (hardware AES on nRF52840 and ESP32-S3): payload encrypted, header authenticated, 4-byte tag.
- Nonce (13 B) = network ID (2) + source ID (4) + 32-bit frame counter (4) + direction (1) + 2 zero bytes. The counter never repeats: persisted in flash every 16 frames, +16 jump at boot (#38).
- Replay protection: reject counters not newer than the last seen per source (with a window).
- Pulse is never commanded over the air. The collar only fires based on its own fence. The air interface can only change fences and settings within hard limits.

## 6. Message types (payload sizes)
| Type | Name | Dir | Payload | Notes |
|---|---|---|---|---|
| 0x01 | STATUS | up | 28 B | fix time (uint32 GPS s), lat/lon (int32 1e-7), HDOP, sats, battery %, solar mV, temp, state, fence version, cue counters (today), uptime flags |
| 0x02 | ACTIVITY | up | 8 B | rest/graze/walk minutes in last window, steps/motion index |
| 0x03 | EVENT | up | 16 B | time (uint32 GPS s), event code (ESCAPE, RETURN, PULSE, WARN, FAULT, LOW_BATT, COLLAR_OFF, GPS_LOST, OUTSIDE_ON_ACTIVATION, OVERTEMP), position, value. Queued in flash until acked (#39) |
| 0x04 | ACK | both | 4 B | acked sequence |
| 0x10 | FENCE_CHUNK | down | up to 44 B | fence version, active_from (first chunk), chunk index/total, vertex data (delta-encoded int16) |
| 0x11 | FENCE_COMMIT | down | 8 B | version + CRC32; collar switches and acks |
| 0x12 | CONFIG | down | up to 32 B | config version + values within hard limits (no species; rejected whole if out of limits) |
| 0x13 | TIME_BEACON | down | 8 B | network time, base status (also used when GPS is weak) |
| 0x14 | LOG_REQUEST | down | 8 B | ask collar to send a log range (only when link is strong) |
| 0x15 | LOG_CHUNK | up | up to 44 B | bulk log records |
| 0x16 | FENCE_OFF | down | 2 B | tag (0). Off fence (#106): drop the active and pending fence (flash too), go to the no-fence safe state (no cues, keeps reporting), queue FENCE_ACTIVE 0, ack with type 0x16. Sent in the fence downlink group with tag 0; the next fence puts it back on |

PULSE's value byte (2026-12-11, Codex #100 B-I2): low 4 bits the level, high 4 bits what the board's HIT delivery sense saw: 0 no sense on this board, 1 current came back, 2 the store emptied but no current came back. The pulse counts either way (safety accounting stays conservative).

STATUS frame = 18 + 28 = 46 bytes.

## 7. Airtime check (STATUS, 46 B)
SF8 / BW250 is about 82 ms per frame (computed, preamble 8, explicit header, CR 4/5; was 77 ms at 42 B). 100 collars every 10 min = 600 frames/hour ≈ 49 s/hour ≈ 1.4% channel use, ~2.8% with one repeater hop. SF9 / BW500 has the same symbol time and airtime; test both in T5 (it is also the cleaner FCC Part 15 path). Plenty of room for events and fence downloads.

## 8. Fence download
- Server splits a fence into chunks; base sends them as a burst (`more` flag) in the downlink window after a collar's uplink. A 64-vertex fence is ~7 chunks, ~0.6 s.
- Fences carry `active_from`; scheduled moves are preloaded and switched by the collar's own clock, not by the radio.
- Collar collects chunks into the pending slot, verifies CRC on FENCE_COMMIT, swaps, acks.
- Until the new fence is committed the old fence stays active. Server tracks every collar's fence version.

## 9. Base station side
- Base radio = a LoRa board running the same firmware in **base mode**, connected to the Pi over USB serial (simple, no SPI HAT driver work). [default]
- Serial link to the Pi: framed messages (COBS + CRC16). The base radio holds the ranch key, derives collar keys, does encrypt/decrypt, sends ACKs and holds per-collar downlink queues, so it can answer inside the 1 s window without a USB round trip. The Pi queues plaintext payloads and does all logic (#41).
- A SPI HAT on the Pi is an alternative later.

- As built: the radio ACKs an event only after the Pi confirms it stored it; a confirmation that misses the collar's
  window goes out after its next uplink. On every (re)connect the Pi sends the time, `USB_RESTORE` with the counters it
  kept, and every download the collar hasn't answered.

## 10. Versioning
- Protocol version in every frame. Base supports current and previous version so collars can be updated gradually.

## Added 2026-12-03
- **STATUS flag 128, pulse budget spent:** the rolling 24 h pulse cap is used up (F11). Report only; the cap itself is a
  compile-time constant.
- **CONFIG byte 7, `ttl_q`:** 0 = lasting. Otherwise the setting lasts that many quarter hours, is not written to
  flash, and the collar goes back to its stored setting when it ends or on reboot. Used for move-mode report rates.
- **USB_RESTORE ends with `ceiling` (u32):** the radio sends no downlink with a counter at or past it; it emits
  BASE_STATUS once to ask for more. The Pi reserves 4096 at a time, on disk first, with 1024 to spare (F22).
