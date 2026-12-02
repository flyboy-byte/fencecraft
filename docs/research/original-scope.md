# Scope

> **Note (2026-11-26):** Written before decision #22 (own firmware and protocol, not Meshtastic). Meshtastic content here is background only. Current specs: SPEC.md, firmware/docs/firmware-spec.md, firmware/docs/protocol-spec.md.


_Last updated: 2026-11-26. Status: draft for discussion._

## 1. Problem
Physical fencing for sheep and cattle is expensive to build, move and repair. Commercial virtual fencing (Halter, Nofence, Vence, eShepherd/Gallagher, Monil) solves this but is closed, subscription-based and mostly cattle-focused. Only Nofence and Monil advertise sheep collars. Hardware and software from different vendors are not interchangeable.

## 2. Vision
An open, repairable, vendor-neutral virtual-fence system that small and mid-size sheep and cattle operators can run on their own infrastructure, with optional paid support and hardware.

## 3. Target users
1. Small and mid-size sheep and cattle producers (rotational grazing, leased or non-contiguous land, remote pasture).
2. Land managers: conservation grazing, vegetation and fire-risk management.
3. Tinkerers and researchers who want an open platform.

## 4. Product scope
### 4.1 Collar (hardware)
- MCU with LoRa radio running Meshtastic-compatible firmware or a fork
- GPS/GNSS, duty-cycled
- Audio cue (directional or rising-pitch tones)
- Sensor package: IMU (activity, rumination and heat proxies), temperature, battery and solar telemetry
- Stimulus module: capped, escalating pulse, with a hardware-level limit independent of firmware
- Solar panel plus small cell (see docs/history/background/architecture.md)
- Mechanical: top-mounted housing, separate sheep (light, wool) and cattle variants

### 4.2 Firmware
- On-device geofence evaluation (polygon, with hysteresis and GPS-error buffer)
- Cue state machine: audio escalation, then pulse, with lockouts, per-day caps and a no-stimulus safe mode
- Mesh telemetry and config sync
- OTA updates

### 4.3 Gateway and software
- Gateway node(s) with solar power
- Self-hostable server and map UI to draw and edit fences, view animals, receive alerts
- Mobile-friendly web app
- Open data formats and API

## 5. Out of scope (for now)
- Cellular-only variants
- Predator deterrence
- Dairy and indoor use

## 6. Phases
| Phase | Goal | Exit criteria |
|---|---|---|
| 0 | Scoping, validation interviews, FTO and FCC review | Written risk list, 5+ producer interviews |
| 1 | Bench prototype: GPS, mesh, buzzer, on-device fence, no stimulus | Logged battery, GPS accuracy and mesh results |
| 2 | Field test on a person walking a boundary, then on animals with audio cue only | Cue-response data, welfare protocol |
| 3 | Add stimulus module under veterinary and ethics oversight | Safety limits validated |
| 4 | Small pilot with friendly producers | Containment rate, maintenance burden |
| 5 | Open release and first commercial offering | Certified hardware, docs |

## 7. Business model options
- Sell certified hardware (collars, gateways) at a lower price than subscriptions
- Paid support, installation, training
- Hosted service for those who do not want to self-host
- Grants and research partnerships (land-grant universities, NRCS programs)
- Keep software under a permissive or copyleft license that allows commercial use

## 8. Key risks
1. **FCC/regulatory:** Part 15 certification needed to sell. Meshtastic default configs may not comply. See docs/research/research.md.
2. **Patents:** geofenced collars are litigated in the pet space. A freedom-to-operate review is required before selling.
3. **Animal welfare and rules:** sheep data is weaker than cattle data. Needs a welfare protocol and likely ethics oversight for trials.
4. **Mesh limits:** LoRa mesh is low bandwidth. Do not use it for real-time command loops.
5. **Power:** winter solar yield, panel shading by wool and rotation, no charging of Li-ion below freezing.
6. **Liability:** a failed or misbehaving collar can harm animals. Insurance and disclaimers needed.
7. **Market:** established vendors with funding and field data. Differentiation must be openness, price and sheep support.
8. **FOSS monetization:** software alone will not pay. Hardware and services must.

## 9. Open questions
- Which MCU and radio platform (nRF52840 or ESP32-S3 with SX1262)?
- Fork Meshtastic or build a purpose-built protocol that is Meshtastic-compatible?
- What fence precision is acceptable (commercial systems describe a boundary zone of roughly 15 ft)?
- Who owns the animal-welfare review?
- Which license (hardware: CERN-OHL; firmware: GPL/Apache; app: AGPL)?
