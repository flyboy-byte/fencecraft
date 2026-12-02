# Backend data model v0.1 (2026-11-26)

PostgreSQL + PostGIS (geometry); time series in monthly native partitions with BRIN indexes [default, revised 2026-11-26: TimescaleDB dropped, see server/docs/backend-engine.md]. "Hypertables" below = partitioned tables.

> **As built (2026-11-27, `server/engine/schema.sql`):** only what is used. One ranch and one herd, so no ranch, user,
> group, paddock, repeater, activity, cue or raw_log tables yet. `position` and `status` are one table, `report` (one row
> per STATUS, monthly partitions). `mark` (2026-11-30) holds water, gates and other places on the map. `collar_fence` (2026-11-30) gives a collar a fence of its own; `fence.herd` tells the two apart. A herd move is kept in `meta` (`herd_move`, `herd_move_log`). The animal's name is on `collar`. `collar_fence_state`/`collar_config_state` are one
> `delivery` table. The tables below remain the target.

## Core entities
| Table | Key fields |
|---|---|
| ranch | id, name, timezone, network_id, key (encrypted at rest) |
| user | id, email, name |
| ranch_user | ranch_id, user_id, role (owner, manager, viewer) |
| base_station | id, ranch_id, name, location (point), last_seen, software version |
| repeater | id, ranch_id, location, last_seen, battery |
| animal | id, ranch_id, species (sheep/cattle), tag/name, sex, birth year, group_id, notes |
| collar | id (32-bit), ranch_id, hardware board, firmware version, species profile, animal_id (nullable), fence_version, last_seen |
| group | id, ranch_id, name (herd, weaning, sick...) |
| paddock | id, ranch_id, name, geometry (polygon) |
| fence | id, ranch_id, group_id, version, inclusion (polygon), exclusions (multipolygon), zone_width_m, active_from, active_to, created_by |
| fence_schedule | id, fence sequence for scheduled moves, times |
| collar_fence_state | collar_id, fence_version_target, fence_version_acked, updated_at |
| collar_config_state | collar_id, config_version_target, config_version_acked, updated_at |
| alert | id, ranch_id, collar_id, type, raised_at, acked_by, acked_at, sent_via (ntfy/email) |

## Time series (Timescale hypertables)
> Superseded proposal: [backend-engine.md](backend-engine.md) proposes plain Postgres with monthly partitions instead of TimescaleDB. The tables stay.

| Table | Fields |
|---|---|
| position | time, collar_id, geom (point), hdop, sats, speed, inside_fence |
| status | time, collar_id, battery_pct, solar_mv, temp_c, state |
| activity | time, collar_id, rest_min, graze_min, walk_min, motion_index |
| event | time, collar_id, type, geom, value |
| cue | time, collar_id, kind (audio/pulse), level, zone_index, geom |
| base_health | time, base_id, uptime, queue depth, backhaul status |
| uplink | time, collar_id, base_id, via_repeater, rssi, snr, msg_type, frame_counter (coverage maps, T5) |
| raw_log | time, collar_id, record type, 16-byte record (from LOG_CHUNK bulk pulls) |

## Derived (jobs)
| Output | How |
|---|---|
| Grazing heat map | positions binned to a grid (e.g. 10 m) per paddock per day, weighted by graze minutes |
| Days since grazed | per paddock / grid cell, last day with grazing above a threshold |
| Rest periods | gaps between grazing periods per paddock |
| Distance per day | sum of filtered track segments per animal |
| Welfare flags | pulses per animal per day over threshold, repeated boundary hits, isolation from group centroid |
| Battery trends | per collar charge balance per day |

Time columns hold the collar's GPS time from the frame (STATUS/EVENT), not the receive time.

## Alerts [default, #42]
Alerts are pushed through ntfy (FOSS, self-hostable, phone app). Email optional.

## Fence validation [default, #34]
Before commit: simple polygon, <= 64 vertices, exclusions inside the inclusion and not overlapping, min width >= 2 x zone width + 5 m, audio scale_s x 1 m/s <= zone width, warning when within ~30 m (100 ft) of water or gates, and a warning if any last-known animal position falls outside the new fence.

## Retention [default]
- Raw positions: keep 2 years, then downsample.
- Events, cues, pulses: keep forever (welfare record).
- Export: CSV and GeoJSON per ranch at any time.
