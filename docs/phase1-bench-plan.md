# Phase 1: bench and field prototype (draft, 2026-11-26)

Goal: prove GPS accuracy, power budget, mesh behavior and on-collar geofence logic with off-the-shelf parts, under $500. **No high-voltage pulse hardware in Phase 1.** The pulse is simulated (logged event plus LED) so the firmware state machine can be tested safely. A real stimulus module is Phase 3, after the welfare protocol and patent review.

## Parts list (prices checked 2026-11-26, US retail; verify before ordering)
| Qty | Item | Why | Est. each | Est. total |
|---|---|---|---|---|
| 3 | LILYGO T-Beam Supreme (Meshtastic, 915 MHz, L76K or u-blox GPS) | ESP32-S3 + SX1262 + GPS + 6-axis IMU (QMI8658) + 18650 holder + solar input in one board. ~$60 at Rokland | $60 | $180 |
| 1 | Seeed SenseCAP Solar Node P1 (gateway/router) | 5 W panel, weatherproof, Meshtastic preinstalled. ~$70 | $70 | $70 |
| 7 | 18650 cells (quality brand, protected or button-top as required) | 3 collars + 4 for the router | $5 | $35 |
| 3 | Small 5-6 V solar panels (about 1 W) | Collar-sized solar test | $7 | $21 |
| 3 | Piezo buzzer or small speaker + driver | Audio cue | $5 | $15 |
| 3 | LED + resistor | Simulated pulse indicator | $1 | $3 |
| 1 | USB power meter and INA219 current sensor | Measure real draw | $15 | $15 |
| 3 | IP65 junction box + foam | Weather enclosure | $8 | $24 |
| 3 | Adjustable strap / used dog or calf collar | Mounting on animals | $8 | $24 |
| - | Wire, connectors, zip ties, double-sided tape | Misc | - | $20 |
| | **Subtotal** | | | **~$407** |
| | Reserve (shipping, a spare board) | | | ~$90 |

Alternatives:
- RAK WisBlock Meshtastic starter kit (~$25 at RAK, more from US resellers) plus a GNSS module: best sleep current (reported 2 uA), better for long-life collars. Good for Phase 2 power work.
- RAK WisMesh Repeater Mini (~$100 at Rokland) instead of the SenseCAP P1 as the router.

Phase 1 does not include: a custom PCB, a real pulse circuit, an LTE backhaul.

## Firmware approach for Phase 1
1. Flash stock Meshtastic on all nodes. Learn presets, position intervals and airtime.
2. Write a small custom module (or an external companion script first) that:
   - Loads a polygon fence
   - Checks each GPS fix against the polygon with a boundary zone buffer
   - Drives the buzzer with a rising-pitch scale when in the boundary zone and heading outward
   - Lights the "pulse" LED and logs an event if the scale completes and the animal keeps going
   - Enters "escaped" state after 3 zones and goes silent until back inside
   - Sends a priority mesh alert on escape, low battery and long GPS loss
3. Log every fix, cue and battery reading to flash or SD for later analysis.

## Tests and exit criteria
| # | Test | Method | Pass looks like |
|---|---|---|---|
| T1 | Static GPS accuracy | Collar on a post for 24 h, log fixes | Know the 95% error radius (sets the boundary zone width) |
| T2 | Moving GPS accuracy | Walk a known line at walking pace | Track error stays inside the planned boundary zone |
| T3 | Power budget | INA219 logging at 1, 5 and 15 minute fix intervals | Measured mWh/day; days of runtime with no sun |
| T4 | Solar | Small panel outdoors on a collar for 1 week (incl. cloudy days) | Net-positive or known deficit per day |
| T5 | Mesh range and delivery | Router on high ground, collars across the pasture | Alert delivery rate and latency at real distances |
| T6 | Geofence logic | Person walks in and out of a drawn fence | Cue starts, escalates, stops on turn-back, escape state works |
| T7 | Audio-only animal trial (sheep) | Inside a physical fence, a few animals, short sessions | Animals notice the tone; no injuries or fit problems; collar survives |
| T8 | Audio-only animal trial (cattle) | Same as T7 | Same as T7 |

T7 and T8: audio only, inside a physical fence, owner present, stop immediately on any distress or fit issue. Log behavior notes. No electrical stimulus.

## Phase 1 outputs
- Measured numbers for GPS error, power and mesh
- Decision on the firmware base (stock, fork, or custom layer)
- Decision on the MCU platform for the custom PCB (nRF52840 vs ESP32-S3)
- Collar mass and fit notes for sheep and cattle
- Updated architecture.md

## Sources
- LILYGO T-Beam Supreme listing (Rokland): store.rokland.com
- SenseCAP Solar Node P1 review: adrelien.com
- RAK WisBlock Meshtastic starter kit: store.rakwireless.com
- WisMesh Repeater Mini listing (Rokland)
- Board comparison: dev.to "Best Meshtastic Boards 2026"
