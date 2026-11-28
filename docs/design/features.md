# Feature scope (parity target with commercial systems)

_Cattle first, sheep later (owner, 2026-11-28, #73)._

_2026-11-26. Owner wants the full feature set commercial vendors offer, not just fencing._
Tags: **[collar]** runs on the collar, **[server]** runs in the hosted/self-hosted app. Vendor names show where the feature is seen today.

## 1. Fencing and movement control
- Draw, edit and move fences on satellite maps from a phone (all vendors)
- Inclusion and exclusion zones (keep out of creeks, saplings, roads)
- Boundary zone buffer sized from measured GPS error **[collar]**
- Escalating cues: audio, then pulse; vibration for non-aversive prompts (Halter) **[collar]**
- Escape state after N zones, auto re-enable on return (Nofence) **[collar]**
- Remote shifting / moving fences on a schedule to walk the herd to new feed (Halter)
- Herd and group separation: sick, weaning, breeding groups (Halter)
- Training mode: audio only, inside a physical fence

## 2. Location and movement history
- Live position of every animal on a map and list (all vendors)
- Track history per animal and per herd
- Distance travelled per day, speed, time resting vs grazing vs walking **[collar IMU + GPS]**
- Lost / stationary-too-long alerts
- Collar-off / strap-broken detection

## 3. Grazing management
- Grazing heat maps: where the herd has been and how intensely (eShepherd grazing frequency areas, Monil planned)
- Time on each paddock, days since last grazed, rest-time tracking (Monil planned)
- Rotation planning and schedules (Monil planned, Halter)
- Pasture/biomass estimates and forecasting (Halter Pro tools, Vence) — later, may need satellite or drone imagery
- Exportable grazing records for NRCS / EQIP grazing plans

## 4. Animal welfare and health
- Per-animal cue log: audio count, pulse count, per-day caps hit **[collar]**
- Welfare alerts: animal getting repeated pulses, stuck at a boundary, separated from herd
- Activity and rumination proxies from IMU; unusual-behavior alerts (Halter, Monil)
- Heat (estrus) detection from activity and rumination (Monil)
- Body temperature / heat stress indicator (collar temp sensor; limited accuracy)
- Water access check: time since last visit to water point (Vence water monitoring)

## 5. Device and system health
- Battery voltage, state of charge, solar charge rate per collar **[collar]**
- GPS fix quality, last-seen time, radio signal strength
- Mesh health: router status, packet delivery rate
- Firmware version and OTA updates
- Logs kept on the collar when out of range, synced later **[collar]**

## 6. Data and platform
- Self-hostable server + optional paid hosted service (business model)
- Open API and data export (CSV, GeoJSON)
- Multi-species in one account: sheep and cattle together (Nofence, Monil)
- Multiple users per ranch, roles
- Offline-first phone app for areas with no service

## Build order (proposal)
1. Fencing + escape state + cue logging + battery logging (Phase 1)
2. Live map, track history, distance, collar health (Phase 1-2)
3. Grazing heat maps, days-since-grazed, rest tracking (Phase 2)
4. Activity/rumination, welfare alerts, separation alerts (Phase 2-3)
5. Rotation planning, remote shifting, heat detection (Phase 3+)
6. Pasture biomass, water monitoring (later)
