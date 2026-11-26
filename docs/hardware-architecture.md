# Hardware architecture: collar, base, repeater, test rig (2026-11-26)

> **Status: PROPOSED (Claude, 2026-11-26).** Owner asked to keep working the architecture, "especially applying to
> hardware". Nothing here is an owner choice. Parts menu: `hardware-options.md`. Pulse board: `../hardware/stimulus/`.
> System joins: `system-integration.md`. Tags: **DOC** / **REP** / **INF**.

## 1. Collar layout: one sealed pod plus chain electrodes (recommended)
What commercial collars do: a housing with the electronics and battery, a strap or chains, and a **breakaway** link for
safety. Nofence uses **metal chains attached to each side of the housing as the electrodes**; Halter uses a belt-type
strap with electrodes (**REP**, Univ. of Arizona extension AZ2124; review in encyclopedia.pub). A patent application
describes a counterweight opposite the electronics to self-right the collar (**DOC**, US 2022/0272948).

| Option | What | For | Against |
|---|---|---|---|
| **A. One top pod + chain electrodes** (recommended) | Everything in one pod on top of the neck (solar up). Two short HV leads from the pod's sides to the two chain halves, which hang under the neck and make skin contact. The chain is also the counterweight | One seal to get right, no cable flexing through a strap, HV path a few cm long, proven layout (Nofence) | The cell sits under the solar panel (heat: see §5); the chain adds weight |
| C. One top pod + strap electrodes at the sides of the neck (Monil-style) | Electrode contacts on the strap at both sides of the neck, HV leads run inside the strap from the pod | Matches what the owner's family sees on Monil collars they use (**REP**, firsthand, 2026-11-26: "monil uses 2 electrodes on each side of the neck"; confirmed: **one electrode on each side, pulse goes across the neck** between them). Contact on the sides of the neck instead of under it | HV wire inside a flexing strap (insulation, fatigue); strap must hold the contacts in place |
| B. Split pods | Top: brain, solar, antennas. Bottom: cell, pulse board, electrodes. 6-wire low-voltage cable in the strap | Cell shaded and cooler, the cell's weight is the counterweight | Two seals, a cable that flexes every time the animal moves (fatigue), more assembly |

**Owner (2026-11-26): "We don't need to lock in the collar design until we designed the box."** Layout stays OPEN until
the enclosure is designed; don't ask again before then. The box itself is "a long ways from now" (owner, 2026-11-26): don't scope it yet.

**Recommendation (revised 2026-11-26 after the Monil report): A or C is open.** C is what a system the family already
uses does, so it's a real candidate, especially for cattle. Settle it after confirming the Monil layout and bench-testing
skin contact. Earlier recommendation, kept: **A** for both species, with a **breakaway link** in the strap (not optional: an animal caught on a
fence or branch must be able to pull free). Sheep: a lighter chain or a strap with through-wool pin electrodes on the
same two HV leads. The weight budget (hardware-options) decides which.

## 2. Inside the pod
```
        solar panel (top face, small air gap under it)
 ┌───────────────────────────────────────────────────────────┐
 │ GPS antenna (sky-facing, under the lid)    LoRa antenna   │   <- top: RF, away from HV
 │ brain board (Wio / RAK)  buzzer port + membrane    vent   │
 │ ─────────────── grounded partition / shield ───────────── │
 │ 18650 + NTC (bottom of pod, furthest from the panel)      │
 │ pulse board (potted compartment) ──HV lead──► side gland  │   <- bottom/end: HV, away from RF
 └───────┬───────────────────────────────────────────┬───────┘
     chain half A                                 chain half B   (electrodes + counterweight)
```
- **RF up, HV down and to one end.** GPS and LoRa antennas on the top face. The pulse board and its HV leads at the
  far end, behind a grounded partition (research §9.3).
- **Pulse board potted** in its own compartment. HV leads leave through sealed glands, straight to the chain anchors.
- **Vent membrane** (ePTFE-type) so temperature swings don't pump water in past the seals (INF, standard practice for
  sealed outdoor boxes).
- **Buzzer port** with a waterproof acoustic membrane. Target ~82 dB at 1 m like the commercial units (welfare doc).
- **USB access** behind a gasketed screw cap, for provisioning and firmware. BLE later can retire it.

## 3. Wiring inside the pod
| From | To | Wires |
|---|---|---|
| 18650 | Brain board battery input | 2 |
| Brain board VBAT tap | Pulse board VBAT/GND | 2 |
| Brain board | Pulse board ARM, FIRE, VCAP | 3 |
| Cell NTC | Brain board ADC | 1 (+GND) |
| Solar panel | Brain board solar input | 2 |
| Brain board | Buzzer | 1 (+GND) |
| Brain board | Accelerometer (if the board has none) | I²C 2 + INT 1 |

**Pin budget: 8 brain-board pins** (ARM on a timer PWM, FIRE, VCAP ADC, NTC ADC, buzzer PWM, I²C SDA/SCL, accel INT).
The pulse board's `pinmap.csv` covers the first three.

## 4. Brain board: the pin map is now a deciding factor
- **Wio Tracker L1 Lite:** expansion is Grove (UART/I²C/GPIO), PTH pads (UART/I²C/GPIO/analog) and SWD (**REP**,
  retailer listing). But **no public schematic or full pinout** was found, and a Seeed forum user reported the same
  (**REP**). Zephyr/nRF Connect document the *non-Lite* L1 board's pins (Grove I²C on P1.11/P1.12) (**DOC**). An IMU on
  the Lite is not confirmed.
- **RAK WisBlock (RAK4631):** fully documented pinouts and schematics (INF from RAK's documentation practice; verify),
  and an accelerometer module exists. Costs more.
- **Proposed rule:** don't buy a batch of any brain board until its 8 pins are confirmed against a schematic or measured
  on one board in hand. Default: buy **one** Wio Lite (~$33) and map it. If the pins aren't there, the non-Lite L1
  (documented) or RAK is next.

## 5. Heat (TX/NM sun on a sealed pod)
- The cell is the part that cares (charging cutoff 45 °C, SAFE above 60 °C, gap audit G11).
- Mitigations: light-coloured pod, an air gap under the panel, the cell at the bottom of the pod, and the partition
  between them.
- **Test (add to T4):** pod internal and cell temperature logged for a week of summer sun. If the cell passes ~45 °C
  for long, switch to option B (cell in a shaded bottom pod) rather than fight it.

## 6. Species variants
| | Sheep | Cattle |
|---|---|---|
| Brain board, firmware, pod | Same | Same |
| Pulse board | 6.8 µF storage cap variant | 10 µF variant |
| Electrodes | Through-wool pins on a light chain or strap | Chain halves |
| Strap / chain | Smaller, lighter | Larger, heavier (counterweight) |
| Weight target | ≤ 500 g | ≤ 1.0 kg |

## 7. Base station hardware
| Part | Proposal | Why |
|---|---|---|
| Enclosure at the antenna | Weatherproof box on the mast holding the Pi 4 + base radio board | Radio next to the antenna = short coax, no loss |
| Link to the house | One Ethernet cable with **PoE** (a PoE splitter or HAT for the Pi), or Pi Wi-Fi to the router plus a power cable | One cable for power and data. Starlink's own router has no port forwarding anyway (outbound-only design, #45); check whether the owner's Starlink router has an Ethernet port (INF: newer ones do, older need an adapter) |
| Antenna | 915 MHz fibreglass omni, 5-6 dBi, as high as practical | Height beats gain |
| Lightning | Ground the mast; coax surge arrester at the box entry | Tall metal on a ranch |
| Storage | USB SSD for the Pi | backend-engine.md |

## 8. Repeater
SenseCAP Solar Node P1 (nRF52840 + SX1262, 5 W panel, 4 × 18650) flashed with our firmware in repeater mode. Only
where the range test shows a dead spot (hardware-options §8).

## 9. Hardware-in-the-loop test rig (bench, before animals)
```
PC (replay tool) --UART (fake NMEA from recorded/synthetic tracks)--> brain board GPS input
brain board (real firmware) --ARM/FIRE--> pulse board --> 500 Ω load
                                 VCAP, buzzer, LoRa --> logged by the PC (USB serial + a base radio)
```
- Runs the real firmware against walked tracks (T1/T2 logs) and synthetic herds, with the real pulse board firing into
  the load. It's the bench version of the native replay harness (Phase 1 "test zero").
- Abuse cases: GPS dropouts, fence swaps mid-cue, brown-outs, resets during ARM, radio storms.
- Needs a way to feed the GPS UART: a jumper or analogue switch on the brain board's GPS RX. That's another reason to
  confirm the pin map (§4).

## 10. Questions for the owner (only ones that change the build)
1. ~~Collar layout now~~: deferred by the owner until the box (enclosure) is designed (2026-11-26).
2. ~~Monil detail~~: one electrode each side, pulse across the neck (owner's family, 2026-11-26). Fits the pulse board as is: one floating secondary, two electrodes.

## Sources
- Collar deployment basics: https://extension.arizona.edu/sites/default/files/2025-06/az2124_Foundations-of-Virtual-Fencing_Collar-Deployment-Basics.pdf ; https://extension.arizona.edu/publication/foundations-virtual-fencing-specifics-collar-deployment-company
- Nofence chain electrodes (review): https://encyclopedia.pub/entry/41598
- Counterweight patent application: https://uspto.report/patent/app/20220272948
- Wio Tracker L1 Lite expansion: https://www.robotshop.com/products/seeedstudio-wio-tracker-l1-lite ; https://core-electronics.com.au/seeed-wio-tracker-l1-lite-for-meshtastic.html ; L1 pins: https://docs.zephyrproject.org/latest/boards/seeed/wio_tracker_l1/doc/index.html ; Seeed wiki: https://wiki.seeedstudio.com/wio_tracker_l1_node/
