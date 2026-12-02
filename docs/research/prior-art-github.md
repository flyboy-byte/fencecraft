# Overlapping open-source projects (GitHub, Codeberg, etc.) — 2026-11-26

Goal: reuse, learn from, integrate with, or contribute to existing open work instead of rebuilding it. Check each project's license before copying code (repo is public and unlicensed for now, #83; compatible licenses matter once we pick ours).

**Rating:** ★★★ use directly / very close; ★★ study or borrow ideas; ★ background.

## 1. Closest overlap: livestock virtual fencing
| Project | Link | License | What it is | How we use it |
|---|---|---|---|---|
| ★★★ AgOpenCollar | codeberg.org/agopencollar/agopencollar-core | AGPL-3.0 | Open hardware + firmware for GPS livestock collars (virtual fencing, health). FastAPI + TimescaleDB/PostGIS backend, Flutter web dashboard (draw/activate geofences), collar emulator TUI, Heltec LoRa v4 prototype, RTK collar design. Early stage: ~34 commits Jan-Feb 2026, 0 stars | Almost the same backend stack we picked. Study their API, geofence lifecycle (draft -> active), emulator. Possible collaboration or merge of efforts. AGPL: code reuse forces AGPL on us |
| ★★ OpenFence (Hackaday 10725) | hackaday.io/project/10725 | GPL-3 | 2016 university GPS virtual fence: collar boards, base station, web UI, shock + alert counts | Ideas on base/collar messages; old |
| ★★ LoRa GPS virtual fence (Hackster) | hackster.io/saimanpokhrel700/lora-gps-tracker-e90c35 | ? | Polygon geofence + buzzer/vibration on exit over LoRa | Simple reference |
| ★ MUUU! smart collar | hackster.io/JuanVi/muuu-livestock-smart-collar-70614e | CC BY-NC-SA | LoRa + GPS + vitals collar, KiCad | Non-commercial: reference only |

## 2. Grazing / farm management (backend, planning, features)
| Project | Link | License | What it is | How we use it |
|---|---|---|---|---|
| ★★★ openpasture (open-pasture; was codybmenefee/openPasture, archived) | github.com/open-pasture/openpasture, github.com/open-pasture/opencollar | Apache-2.0 | "Open-source intelligence layer for adaptive grazing": farm digital twin, Sentinel-2 NDVI/EVI forage, daily graze recommendations, **outputs fence geometry for third-party virtual fencing tools** | **Peer (#103): check their code before building; borrow if better; contribute back.** Their collar-sim, protocol (/collar/v1, Apache-2.0) and reports: [comparison](competitor-openpasture-2026-12-01.md). **Name collision with our working name** (see decisions) |
| ★★ openpasture.dev / OpenCollar | openpasture.dev/opencollar | AGPL-3.0 software; hardware license undecided (REPORTED by Codex audit, not checked) | Self-hostable grazing software with a collar initiative: local geofence logic, documented device protocol (REPORTED) | Closest overlap and a second name collision; compare what has actually shipped |
| ★★★ farmOS | github.com/farmOS/farmOS | GPL-2+ (Drupal) | Mature open-source farm records/planning; self-hosted | Integration target: push herd moves, grazing records, animal assets into farmOS via its API |
| ★★ farmOS grazing plan | drupal.org/project/farm_grazing_plan (v1: github.com/farmOS/farm_grazing, archived) | GPL | Rotational grazing planning; grazing-day recommendations from paddock and herd intake | Borrow planning logic; sync our fences/paddocks |
| ★★ holistic-herd-management | github.com/woodbri/holistic-herd-management | LGPL-3.0 | Web client + PostgreSQL server for herd rotations (last push 2019) | Data model ideas for rotations |
| ★ livestockapp | github.com/d3rrick/livestockapp | ? | GeoDjango/PostGIS livestock spatial decision support | Background |

## 3. Tracking platforms and LoRa infrastructure
| Project | Link | License | What it is | How we use it |
|---|---|---|---|---|
| ★★ Traccar | github.com/traccar/traccar | Apache-2.0 | Mature GPS tracking server: 200+ protocols, geofences, alerts, REST API, PostgreSQL/TimescaleDB, web + mobile apps | Option: write a Traccar protocol decoder for our collars and get maps/alerts/reports for free in early phases; or borrow its geofence/alert design |
| ★★ OpenCollar (Smart Parks / IRNAS) | wiki.smartparks.org/devices/opencollar ; irnas.gitbook.io/opencollar | open (check per repo) | Wildlife collars (Zephyr on nRF52/nRF91, LoRaWAN, BLE, solar, uBlox M8B, LR1110) | Low-power collar firmware patterns, BLE config app, field-proven hardware lessons |
| ★★ ChirpStack | chirpstack.io | MIT | Open LoRaWAN network server, runs on a Pi | Only if we ever switch to LoRaWAN |
| ★★ Pure LoRa Tracking | github.com/COS301-SE-2022/Pure-LoRa-Tracking | ? | Wildlife tracking over LoRaWAN, full stack | Stack reference |
| ★ TerrapinTracker | github.com/nedhorning/TerrapinTracker | ? | Turtle tracker; ChirpStack on a Pi | Pi gateway notes |
| ★ Squeak pet tracker | hackaday.io/project/188224 | open | Very low power LoRaWAN GPS tracker firmware | Power tricks |

## 4. Radio / protocol building blocks
| Project | Link | License | Use |
|---|---|---|---|
| ★★★ RadioLib | github.com/jgromes/RadioLib | MIT | Our SX1262 driver (ESP32 + nRF52), also has LoRaWAN if ever needed |
| ★★★ LilyGO LoRa series examples | github.com/Xinyuan-LilyGO/LilyGo-LoRa-Series (mirror jry485/lilygo-lora-series) | MIT | Board pinouts, power chips (AXP2101), GPS bring-up, RadioLib examples |
| ★★ TS-LoRa (time-slotted LoRa) | github.com/deltazita/ts-lora | ? | Reference implementation of time-slotted LoRa; matches our slotted uplink design |
| ★★ LoRaMesher | (Hackster article; GitHub LoRaMesher) | ? | ESP32 + RadioLib + FreeRTOS distance-vector mesh; for repeater ideas |
| ★ SX126x-Arduino (beegee-tokyo) | github.com/beegee-tokyo/SX126x-Arduino | MIT | Alternative SX126x driver used by RAK boards |
| ★ QMesh (synchronized flooding) | TAPR 2020 paper | | Synchronized flooding idea if repeaters ever need it |
| ★ Meshtastic firmware | github.com/meshtastic/firmware | GPL-3 | Board support files and power management for many LoRa boards; read, don't copy (GPL) |

## 5. Geofence on microcontrollers
| Project | Link | Use |
|---|---|---|
| ★★ geofencing_esp32 | github.com/italocjs/geofencing_esp32 | ESP32 polygon geofence + Python helper to build polygons |
| ★ ESP32/XIAO GPS geofence tutorials | various (CircuitDigest, Hackster) | Mostly circle/haversine; our int32 local-meter polygon method is better |
| ★ RIOT OS low-power geofencing | hackster.io/paat/... | Low-power geofence on Heltec with RIOT |

## 6. Animal behavior from collar IMU (activity, rumination, heat)
| Resource | Link | Use |
|---|---|---|
| ★★★ Japanese Black Beef Cow behavior dataset | huggingface.co/datasets/Competetor/cattle_accelerometer_data | 13 labeled behaviors, neck accelerometer: train/validate our rest/graze/walk classifier |
| ★★★ Free-grazing cattle IMU dataset (2025) | doi 10.3389/fvets.2025.1630083 | Walking, grazing, resting labels from IoT collars |
| ★★ Precision Beef behavior dataset | zenodo.org/records/4064802 | 10 Hz collar accel with eating/rumination labels (18 animals) |
| ★★ CSIRO embedded behavior classification papers | arXiv 2111.12295, 2206.12078 | On-device classifiers sized for collar MCUs; accel + GNSS fusion |
| ★★ Sheep inertial sensor research tool | dos Reis et al., Transl. Anim. Sci. 2020 | Open-source sheep IMU tool |
| ★★ LoRa pastured livestock network | Transl. Anim. Sci. 2021 (txab010) | Arduino + RFM95 + GPS + IMU, open source |
| ★ Explainable animal health AI | github.com/CSIO-FPIL/Animal-Health-Paper | Code reference |

## 7. Movement analysis (server-side jobs)
| Package | Link | Use |
|---|---|---|
| ★★ amt (R) | github.com/jmsigner/amt | Track stats, home ranges, utilization distributions -> grazing heat maps |
| ★★ moveHMM (R) | github.com/TheoMichelot/moveHMM | Behavior states from tracks (resting vs travelling) |
| ★★ move2 / Movebank | movebank.org | Standard movement data formats; MoveApps |
| ★ ctmm (R) | Movebank software list | Continuous-time movement models |
Python equivalents to look for when building: MovingPandas, scikit-mobility.

## 8. Virtual fencing simulation and research code
| Resource | Use |
|---|---|
| ★★ Frontiers Anim. Sci. 2025 cattle VF behavior simulation (doi 10.3389/fanim.2025.1708415) | Boid/herd simulations of virtual fencing; useful for testing fence logic before animals |
| ★★ Dartmouth/Butler virtual fence papers | Early algorithms for moving fences and herding |
| ★ LJMU audio-only sheep virtual fence paper | Evidence that audio alone can work for sheep |

## 9. Electric fence / stimulus references
| Resource | Use |
|---|---|
| ★★ Silicon Chip electric fence controller designs (1993-1999) | Classic energizer topologies (with free PCB patterns) for understanding pulse stages |
| ★ MQTT-Nemtek (github.com/GeneralMasterCylinder/MQTT-Nemtek) | Fence energizer monitoring over MQTT |
| ★ Hackaday electric fence graphical monitor | Fence monitoring ideas |
No open-source livestock collar stimulus design was found. This is a real gap, and a chance for this project to publish the first one.

## Top picks to act on
1. **AgOpenCollar**: read the code first; consider contacting the author about collaborating.
2. **OpenPasture (Sentinel-2 grazing recommendations)**: integration partner; also forces a name change for us.
3. **Traccar**: possible shortcut for map/alerts in early phases via a custom protocol decoder.
4. **RadioLib + LilyGO examples**: firmware foundation.
5. **Cattle IMU datasets**: train the activity classifier before collecting our own data.
6. **farmOS**: export grazing records.
7. **TS-LoRa**: compare with our slotted uplink plan.

## Search method note
GitHub CLI auth was unavailable in this session, so this list comes from web search. Next pass: run GitHub code/topic searches locally (topics: livestock, virtual-fence, cattle, sheep, lora-tracker, geofence, rumination) and add repos with stars, last commit and license.
