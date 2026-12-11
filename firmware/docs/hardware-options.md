# Hardware options: collar, stimulus, base, repeater (2026-11-26)

> **Status: PROPOSED (Claude, 2026-11-26). Nothing here is an owner decision.** It's a menu with a recommendation per
> subsystem, for the owner to pick from. Evidence tags: **DOC** = vendor/datasheet, **REP** = reported (press, forum),
> **INF** = Claude's estimate. Prices drift: re-check before ordering.

## The shape of it
**Buy everything except the stimulus.** One off-the-shelf board already has the MCU, LoRa and GPS on it, and the same
board serves as collar, base radio and (optionally) repeater. The only custom electronics is a small pulse daughterboard,
because no open livestock stimulus design exists (prior-art doc §9).

```
Collar = [Wio Tracker L1: nRF52840 + SX1262 + L76K GPS + charger]
         + 18650 cell + small solar panel + piezo + accelerometer
         + [custom pulse board: boost -> clamped cap -> pulse transformer -> electrodes]
         in a top box (solar up) with the electrodes/counterweight at the bottom of the strap
Base   = Raspberry Pi + a second Wio Tracker L1 on USB (base mode) + outdoor 915 MHz antenna on a mast
Repeater (only if T5 shows dead spots) = SenseCAP Solar Node P1 flashed with our firmware
```

## Weight budget (the constraint that drives everything)
Commercial reference points:
- Nofence sheep/goat: 0.5 kg (Nofence manual, **DOC**) or 0.7 kg (press, **REP**).
- Cattle: Nofence ~1.3-1.4 kg (**REP**), Halter ~1.4 kg (**REP**), Monil 2.2 lb ≈ 1.0 kg (vendor claim, **REP**).

Targets that would compete: **sheep ≤ 500 g, cattle ≤ 1.0 kg** all-in.

| Part | Est. mass | Tag |
|---|---|---|
| Wio Tracker L1 board | ~15-25 g | INF (no official figure found) |
| 1 × 18650 Li-ion cell | ~45 g | INF (typical cell) |
| Small solar panel (~0.5-1 W epoxy, ~70×70 mm) | ~20-35 g | INF |
| Piezo + accelerometer breakout | ~5 g | INF |
| Pulse board + transformer + cap | ~20-40 g | INF |
| **Electronics subtotal** | **~110-150 g** | INF |
| Enclosure, strap, buckle, electrodes, counterweight | the rest | — |

The electronics aren't the weight problem: they're ~25% of a 500 g sheep collar. The enclosure, strap and counterweight
(which keeps the box on top) are where the grams go. That's mechanical design, not part choice.

## 1. Brain: MCU + LoRa + GPS (one board)
"Good enough for autonomous decisions" is not the constraint. A 64-vertex point-in-polygon check plus the cue state
machine is microseconds on any Cortex-M4. Even a small activity classifier fits in 256 KB RAM. **Battery life is the
constraint, and that comes down to sleep current and GPS on-time.**

| Option | What's on it | Price | Pros | Cons |
|---|---|---|---|---|
| **Seeed Wio Tracker L1 (Lite)** — recommended | nRF52840 (1 MB flash, 256 KB RAM, BLE), Wio-SX1262, L76K GPS, solar input, Li-ion charger (**DOC**) | ~$27-33 (US retail ~$33, **REP**) | Everything on one board, nRF power profile, FCC listed (system-architecture §1), cheap enough to be the dev board too | IMU not confirmed on the Lite (verify; add a LIS3DH-class accel if not) |
| RAK WisBlock (RAK19007 + RAK4631 + RAK12500 GNSS) | nRF52840 + SX1262 module, u-blox ZOE-M8Q GPS (**DOC**) | ~$50-60 (INF) | Modular, certified module, big ecosystem | Real-world sleep 30-100 µA once stacked (forum, **REP**), costs more, more connectors |
| Heltec Wireless Tracker V1.1 (in the bench plan as Claude's earlier pick; never decided) | ESP32-S3, SX1262, UC6580 GPS | ~$33 | Cheapest | ESP32 sleep current is much higher; it's a bench board, not a collar board. Code ports, but power numbers from T3 won't carry over |

**Recommendation:** use the Wio Tracker L1 Lite for Phase 1 too. Same price as the Heltec, and it *is* the real collar
board, so T3/T4 power and solar numbers carry straight into the product. Owner's call.

## 2. GPS
On the board (L76K on the Wio). Commercial collars use similar single-band parts.
- GPS is the biggest power draw: tens of mA while tracking (**INF**; T3 measures it). Fix strategy (5 min normally, 1 Hz
  near the fence) matters more than which chip.
- Upgrade path if T1/T2 shows the L76K error is too big: a u-blox M10 module (lower power) or the Heltec's multi-band
  UC6580 (better accuracy). Don't pre-buy.

## 3. Stimulus (the only custom part)

> **Owner's proposal 2026-11-26 (#43 LEANING):** SCR capacitor-discharge, fence-charger style, dialed back. Control/trigger design: hardware/docs/stimulus-scope.md §8.
| Option | Cost | Verdict |
|---|---|---|
| A. Hacked dog-collar receiver, wired to a GPIO through an optocoupler | ~$30 | Bench proof of the full loop only. Output energy unknown (already in the bench plan) |
| **B. Small custom pulse daughterboard** — recommended | INF: a 2-layer board with ~20 parts runs tens of dollars for 5 assembled at JLCPCB; the transformer may need hand soldering. Get a real quote | The real product path. Small, simple, uses the toolbox `pcb-design` workflow |
| C. Off-the-shelf "high voltage generator" modules (Amazon) | ~$5 | No. Uncontrolled energy, no cap, not designed for repeated pulses. Unsafe |

**Why B isn't the expensive kind of board:** the costly boards are dense ones (MCU, RF, fine-pitch, many parts). This one
has no MCU and no RF: just a boost converter, a storage cap, a switch and a pulse transformer, driven by two GPIOs (ARM,
FIRE) from the Wio. The brain stays off-the-shelf.

**Topology (INF, standard energizer principle scaled down):** boost the cell to a modest voltage → charge a storage
capacitor that a zener/TVS clamp holds at a fixed max voltage → dump it through a small pulse transformer to the
electrodes. **The energy cap is physical:** E = ½CV². For example 100 µF clamped at 80 V ≈ 0.32 J (sheep target ~0.34 J).
Cattle get a bigger cap on a cattle board variant, so species really is a hardware difference. A charge resistor sets
the minimum recharge time, which gives a rate limit firmware can't override. (Superseded: no hardware rate limit, owner 2026-12-08.)

**Electrodes:** cattle, two contact points under the neck at the bottom of the strap (where the counterweight sits).
Sheep, longer pins to reach through wool (prior notes: daily skin checks).

**Measurement before animals:** HV probe + scope across a resistive load standing in for animal skin, every board.

## 4. Battery
| Option | Mass | Capacity | Notes |
|---|---|---|---|
| **1 × 18650 Li-ion** — recommended | ~45 g | ~3000-3500 mAh | Works with the Wio's Li-ion charger as-is. Cheap, easy to source tested cells. Software temp cutoffs (no charge < 0 °C / > 45 °C) |
| LiPo pouch 2000 mAh | ~35 g | 2000 mAh | Lighter, but puncture/swell risk on an animal |
| LiFePO4 18650 | ~40 g | ~1500 mAh | Safer chemistry, but needs a different charger than the Wio has: extra board. Revisit only if heat tests (TX/NM summer) say so |

Power estimate (INF, to be replaced by T3): GPS 5 min fixes ~10 mAh/day + ~1 h/day of 1 Hz near-fence tracking
~25 mAh/day + radio, sleep, IMU, buzzer and pulse charging (small) ≈ **40-70 mAh/day**. A 3000 mAh cell gives **~40-70 days
with no sun at all**.

## 5. Solar
A small 5-6 V panel into the Wio's solar input.
- Need ~0.25 Wh/day (from §4). A 0.5 W panel × ~5 sun-hours in TX/NM × ~50% real-world losses (angle, dirt, hair) ≈
  1.25 Wh/day: **~5× margin** (INF).
- So a small, light panel is enough. Bigger panels just add grams. T4 (one week outdoors) confirms it.

## 6. Audio and IMU
- Piezo buzzer driven by a GPIO/PWM: ~80+ dB at 1 m class (commercial ~82 dB, welfare doc). ~$2.
- Accelerometer (LIS3DH / LIS2DH12 breakout, ~$5) if the board has none: motion wake + rest/graze/walk.

## 7. Base station
| Part | Pick | Notes |
|---|---|---|
| Computer | Raspberry Pi 4: owner has one (2026-11-26) | Plenty for the base |
| Radio | A second Wio Tracker L1 in base mode on USB (#26) | Same board, same firmware, no HAT drivers |
| Antenna | Outdoor 915 MHz fiberglass omni, ~5-6 dBi, on a mast or roofline | Height matters more than gain. Short coax: put the radio near the antenna |
| Enclosure + power | Weatherproof box on the mast; mains/USB, or PoE to the Pi | Solar base only if there's no power at the site |
| Backhaul | Home Wi-Fi/Ethernet, Starlink, or LTE (already decided) | |
| Est. cost | ~$100-150 if buying the Pi (INF) | Much less with a Pi on hand |

## 8. Repeater (only if needed)
**SenseCAP Solar Node P1**: XIAO nRF52840 + Wio-SX1262, built-in 5 W panel, 4 × 18650 holder (**DOC**). ~$70 without
batteries or GPS (launch price $69.90, **REP**). Flash our firmware in repeater mode. Buy one only after T5 shows dead spots.

## 9. Later options (not now)
- Tracking-only animals: SenseCAP T1000-E (~$40, sealed). It uses an LR1110 radio, which RadioLib supports. Our firmware
  would need that driver.
- Custom collar PCB merging the brain and pulse boards: only once volume justifies it (Phase 4+).

## Per-collar cost vs the owner's target
**Owner target: ~$100 per collar** (stated 2026-11-26, as a goal). Estimate (INF; parts prices from earlier sections and
the JLC snapshot, the rest guessed). Base station and repeaters are not included.

| Item | Batch of 5 | Batch of ~50 |
|---|---|---|
| Brain board (Wio Tracker L1 Lite) | $30 | $27 |
| 18650 cell (tested brand) | $5 | $4 |
| Solar panel ~0.5 W | $4 | $3 |
| Piezo + accelerometer | $4 | $3 |
| Pulse board parts (LT3750 ~$9, flyback xfmr ~$4, SCR, cap, rest ~$3) | $16 | $14 |
| Pulse board PCB + assembly fees + shipping, per board | $10 | $1.50 |
| Collar pulse transformer (custom, unknown) | $8 | $4 |
| Enclosure (printed) + gasket + potting | $10 | $7 |
| Strap, buckle, counterweight, electrodes | $15 | $10 |
| **Total** | **~$102** | **~$74** |

Levers if it runs over: (1) the charger. Swapping the LT3750 for a TPS61170 flyback (~$0.80) or a discrete flyback saves
~$8, if the bench proves it. (2) Build pulse boards in batches of 20+, since fixed fees dominate at 5. (3) Cattle collars
cost more than sheep (strap, counterweight). (4) Later, one merged custom board replaces Wio + pulse board.

## Owner decisions this needs
1. Phase 1 board: Wio Tracker L1 Lite, Heltec, RAK, or something else?
2. Stimulus: start the custom pulse board now (pcb-design workflow), or prove the loop with the dog-collar hack first?
3. ~~Pi on hand?~~ Yes, a Pi 4 (owner, 2026-11-26). Still open: is there power where the antenna would go?

## Sources
- Nofence collar overview (manual): https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/s2
- Farm Contractor (Nofence 0.7 / 1.4 kg): https://www.farmcontractormagazine.com/?p=60321
- Halter ~1.4 kg (eDairy News): https://en.edairynews.com/collar-tech-allows-farmers-to-draft-cows-remotely
- Monil 2.2 lb (Drovers): https://www.drovers.com/news/monil-launches-lightweight-solar-powered-virtual-cattle-fencing-u-s
- Wio Tracker L1 (Seeed wiki): https://wiki.seeedstudio.com/wio_tracker_l1_node/ ; Meshtastic page: https://meshtastic.org/docs/hardware/devices/seeed-studio/wio-series/tracker-l1/ ; US price (RobotShop): https://www.robotshop.com/products/seeedstudio-wio-tracker-l1-lite
- RAK sleep current reports: https://forum.rakwireless.com/t/where-is-the-leakage-rak19007/14034 ; https://github.com/beegee-tokyo/RAK4631-Kit-2-RAK12500-RAK1906/blob/main/README.md ; RAK12500 datasheet: https://docs.rakwireless.com/product-categories/wisblock/rak12500/datasheet/
- SenseCAP Solar Node P1: https://wiki.seeedstudio.com/meshtastic_solar_node/ ; https://www.hackster.io/news/seeed-studio-s-sensecap-solar-node-p1-p1-pro-are-sub-90-solar-harvesting-meshtastic-nodes-b4cabffd13f1
