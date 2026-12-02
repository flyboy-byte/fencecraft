# Phase 1: bench and field prototype (draft, 2026-11-26)

> [!WARNING]
> **Superseded in part.** Do not buy or build from this page without checking [SPEC.md](../../SPEC.md) and
> [decisions.md](../../docs/decisions.md): the dog-collar receiver step is ruled out, and the current order is simulator first, then
> the pulse board (ROADMAP.md Scale 0).

Goal: prove GPS accuracy, power, mesh behavior, on-collar geofence logic **and a real pulse cue**, as cheaply as possible.

> **Correction 2026-11-26 (owner):** the owner never chose the Heltec. The kit below is Claude's pick, kept as one option. Board is OPEN: see firmware/docs/hardware-options.md.

Revision 2026-11-26: owner said the first kit (~$407) was too expensive and asked for a real pulse module now. Claude's revised plan used Heltec boards plus an off-the-shelf dog training collar as the stimulus unit.

## Budget kit (~$215; prices checked 2026-11-26, verify before ordering)
| Qty | Item | Why | Est. each | Est. total |
|---|---|---|---|---|
| 3 | Heltec Wireless Tracker V1.1 (915 MHz) | ESP32-S3 + SX1262 LoRa + UC6580 multi-band GNSS, ships with Meshtastic. ~$33 at Rokland. Two collars + one router/base node | $33 | $99 |
| 1 | Petrainer PET998DBB1 (or similar 433 MHz) dog training collar | Real pulse unit with beep, vibrate and 0-100 static levels and a test bulb. ~$30 used/new on eBay | $30 | $30 |
| 2 | Optocoupler (PC817 or similar) + resistors | Isolated GPIO trigger into the hacked receiver's pulse stage | $1 | $2 |
| 3 | 3.7 V LiPo pack (1000-2000 mAh, JST 1.25 to match board) | Collar power | $6 | $18 |
| 2 | Small 5-6 V solar panel (~1 W) + TP4056-class charger if needed | Solar test | $8 | $16 |
| 2 | Piezo buzzer | Audio cue (the Petrainer beep is a backup) | $2 | $4 |
| 2 | Waterproof box or 3D-printed case + strap | Mounting | $12 | $24 |
| - | Wire, zip ties, tape, heat shrink | Misc | - | $15 |
| | **Total** | | | **~$208** |

Cheaper still: drop to 2 trackers (one collar + one base) for ~$180.

## Pulse module approach (Phase 1)
Revision 2026-11-26: owner does not want to trigger a dog collar over its 433 MHz radio, and prefers a control system designed for agriculture and large animals. Step B is the main path; Step A is optional.

**Step A (optional): hardwired proof of concept (hack).**
- Open a cheap dog training collar receiver and trace where its MCU drives the pulse (output) stage.
- Bypass its radio: drive that trigger point from a Heltec GPIO through an optocoupler, so the collar board and the high-voltage side stay electrically isolated.
- Keep the receiver's own battery and output stage, which are proven in a shipped product. Pick the lowest output level it supports and fix it there.
- Goal: prove the full loop on the bench (GPS fix, geofence, audio escalation, pulse, escape state) with no RF trigger.

**Step B (main path): purpose-built large-animal stimulus and control stage.**
- Once Step A works, design an energy-capped stage for our board: low-voltage boost, small storage capacitor, step-up output, plus a hardware limit on energy and pulse width that firmware cannot exceed.
- Target energy below commercial references (Nofence up to 0.7 J cattle, 0.34 J sheep) and confirm with real measurement (HV probe + scope, or a test lab) before any animal use.
- This becomes the Phase 3 custom PCB stimulus design, pulled forward.

### Safety rules for the pulse (non-negotiable)
1. Firmware hard cap on intensity, starting at the lowest levels. The cap lives in a constant, not a setting the app can raise.
2. Pulse only after the full audio escalation, and only while still heading outward. Max pulses per event and per day. Escape state after 3 zones.
3. Bench-verify with the included test bulb before any animal.
4. The Petrainer's real output energy is unknown and dog collars are not calibrated for sheep or cattle. Commercial livestock references: Nofence up to 0.7 J cattle and 0.34 J sheep. Do not assume the dog collar matches; treat its output as uncharacterized until measured (later: HV probe + scope or a lab).
5. Wool blocks electrode contact on sheep. Expect longer contact points or a shorn patch; check skin daily for irritation.
6. Animal trials: inside a physical fence, owner present, short sessions, stop on distress. Audio-only sessions first so animals learn the tone before any pulse.
7. Remove or disable the dog collar's original radio and remote so nothing else can trigger it.
8. Do not test the pulse on people with pacemakers or ICDs (Nofence warning applies here too).

Phase 3 still replaces the dog collar with a purpose-built, energy-capped stimulus stage on the custom PCB.

## Firmware approach for Phase 1
1. Our own firmware (decision #22), built per firmware/docs/firmware-spec.md and firmware/docs/protocol-spec.md. Stock Meshtastic may be flashed once only to sanity-check boards and range.
2. First firmware milestone:
   - Loads a polygon fence
   - Checks each GPS fix against the polygon with a boundary zone buffer
   - Drives the buzzer with a rising-pitch scale when in the boundary zone and heading outward
   - Lights the "pulse" LED and logs an event if the scale completes and the animal keeps going
   - Enters "escaped" state after 3 zones and goes silent until back inside
   - Sends a priority mesh alert on escape, low battery and long GPS loss
   - Fires the pulse through the optocoupler-isolated GPIO, with the per-event and per-day caps applied
3. Log every fix, cue, pulse and battery reading to flash for later analysis.

## Test zero: replay harness (no hardware) [default, audit G22]
Native tests feed recorded NMEA/GPX tracks (from T1/T2) and synthetic herd tracks through the geofence engine + cue state machine. Properties that must always hold: no pulse without a complete audio cycle, never over the per-event/per-day caps, never while stationary, never in SAFE/ESCAPED/OUTSIDE_ON_ACTIVATION, caps survive a simulated reboot.

## Tests and exit criteria
| # | Test | Method | Pass looks like |
|---|---|---|---|
| T1 | Static GPS accuracy | Collar on a post for 24 h, log fixes | Know the 95% error radius (sets the boundary zone width) |
| T2 | Moving GPS accuracy | Walk a known line at walking pace | Track error stays inside the planned boundary zone |
| T3 | Power budget | INA219 logging at 1, 5 and 15 minute fix intervals | Measured mWh/day; days of runtime with no sun |
| T4 | Solar | Small panel outdoors on a collar for 1 week (incl. cloudy days) | Net-positive or known deficit per day |
| T5 | Radio range and delivery | Repeater/base on high ground, collars across the pasture; run SF8/BW250 and SF9/BW500 | Alert delivery rate and latency at real distances |
| T6 | Geofence logic | Person walks in and out of a drawn fence | Cue starts, escalates, stops on turn-back, escape state works |
| T7 | Pulse bench test | Test bulb, scripted boundary crossings | Pulse fires only after full audio scale; caps and escape state hold |
| T8 | Audio-only animal sessions (sheep, then cattle) | Inside a physical fence | Animals notice the tone; no fit problems |
| T9 | Audio + capped pulse sessions (sheep, then cattle) | Inside a physical fence, lowest level first | Animals turn on audio after a few pairings; no injury or skin irritation |

T8 and T9: inside a physical fence, owner present, stop immediately on any distress, injury or fit issue. Log behavior notes and every cue.

## Phase 1 outputs
- Measured numbers for GPS error, power and mesh
- ~~Decision on the firmware base~~ — decided: own firmware (#22)
- Radio profile: SF8/BW250 vs SF9/BW500 from T5
- Decision on the MCU platform for the custom PCB (nRF52840 vs ESP32-S3)
- Collar mass and fit notes for sheep and cattle
- Updated architecture.md

## Sources
- Heltec Wireless Tracker V1.1 listing (Rokland)
- Petrainer PET998DBB1 listing (eBay)
- Nofence safety instructions (pulse energy)
- Earlier option (rejected on cost): LILYGO T-Beam Supreme + SenseCAP Solar Node P1, ~$407
- RAK WisBlock Meshtastic starter kit: store.rakwireless.com
- WisMesh Repeater Mini listing (Rokland)
- Board comparison: dev.to "Best Meshtastic Boards 2026"
