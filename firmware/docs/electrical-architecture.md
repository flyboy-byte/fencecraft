# Electrical architecture: power, signals, comms and cost, end to end (2026-11-26)

> **Status: PROPOSED (Claude, 2026-11-26).** Owner direction: "we're designing the electrical architecture and how it
> gets priced together, works comms etc". This doc ties the pieces together with numbers. Detail lives in
> `firmware-spec.md`, `protocol-spec.md`, `system-integration.md`, `hardware-architecture.md`, `hardware-options.md`
> and `../hardware/stimulus/archive/DESIGN-2026-12-08.md`. Every number is **INF** (Claude's estimate) unless tagged; the Phase 1 tests
> (T1-T5) replace them with measurements.

## 1. The system's electrical map
```
                 COLLAR                                         BASE (at the mast)                      CLOUD
 solar 5-6 V ─► charger ─► 18650 (NTC) ─┬─► 3.3 V ─► MCU+LoRa+GPS+accel        PoE 48 V ─► splitter 5 V ─► Pi 4 ─► SSD
               (brain board)            │           │ ARM/FIRE/VCAP            Pi USB ─► base radio board        │
                                        └─► VBAT ─► pulse board ─► 2 electrodes        │ coax + surge arrester    │
                                                    buzzer                             └─► 915 MHz omni           │
        LoRa 915 MHz (own protocol) ◄──────────────────────────────────────────────────►                          │
        [solar repeater: SenseCAP P1, own firmware]                         Pi ──outbound HTTPS + WebSocket──► engine ─► app, ntfy
```

## 2. Collar power tree
| Rail / block | From | Feeds | Notes |
|---|---|---|---|
| Solar in | ~0.5 W panel, 5-6 V | Brain board charger | Charge gated by cell temperature: 0-45 °C (firmware) |
| Cell | 1 × 18650 Li-ion, ~3000 mAh, **protected** (protection IC on the cell or the board: confirm on the chosen board) | Everything | NTC on the cell → brain ADC |
| 3.3 V | Brain board regulator | nRF52840, SX1262, GPS, accel | GPS on a switchable supply or backup mode between fixes (confirm on the board) |
| VBAT direct | Cell, through the brain board's battery node | Pulse board (LT3750), buzzer driver | Pulse board: bulk cap + input current limit so a charge can't brown out the 3.3 V rail (system-integration §2) |

## 3. Collar energy budget (per day)
Assumptions (INF; T3 measures them): GPS tracking ~25 mA, 5 s hot fix every 5 min, 1 Hz continuous for 1 h/day near
fences; SX1262 TX ~118 mA at +22 dBm (Semtech datasheet class figure); 144 STATUS frames/day at ~82 ms; system sleep
~50 µA.

| Item | Typical day | Busy day (3 h near fences, 40 cues) |
|---|---|---|
| Sleep floor (50 µA × 24 h) | 1.2 mAh | 1.2 mAh |
| GPS routine fixes (288 × 5 s × 25 mA) | 10 mAh | 10 mAh |
| GPS near fences (1 Hz) | 25 mAh (1 h) | 75 mAh (3 h) |
| MCU awake | 5 mAh | 15 mAh |
| LoRa TX + RX windows | 0.5 mAh | 1 mAh |
| Accelerometer | 0.3 mAh | 0.3 mAh |
| Buzzer (cues × ~10 s × 30 mA) | 1.7 mAh (20) | 3.3 mAh (40) |
| Pulse charges (~0.06 mAh each) | 1.2 mAh (20) | 1.2 mAh (20 = daily cap) |
| **Total** | **~45 mAh/day** | **~107 mAh/day** |

- **With no sun:** 3000 mAh × 80% usable ≈ 2400 mAh → **~53 days typical, ~22 days busy.**
- **Solar:** 0.5 W × ~5 sun-h × ~50% real-world ≈ 1.25 Wh ≈ **~340 mAh/day in**, **3-7× the use**. A smaller panel is
  possible. Size it from T4.
- **The lever is GPS on-time near fences.** Everything else is small. Firmware power policy matters more than any part
  choice.

## 4. Pulse board power, inside that budget
Per pulse at max: ~0.75 J drawn from the cell (0.45 J stored at ~60%) ≈ 0.06 mAh. The LT3750 charges in well under a second
at up to ~1 A peak from VBAT (the 2026-12-08 design, §3). Idle draw target < 5 µA (no ARM wave = charger off, comparator unpowered).

## 5. Signals and buses (collar)
| Bus / signal | Between | Type |
|---|---|---|
| GPS NMEA/UBX | GPS ↔ MCU | UART (switchable to the test rig's PC: hardware-architecture §9) |
| LoRa | SX1262 ↔ MCU | SPI + BUSY/DIO1/RESET (on the brain board) |
| Accelerometer | ↔ MCU | I²C + INT |
| ARM | MCU → pulse board | Timer PWM ~10 kHz |
| FIRE | MCU → pulse board | GPIO edge |
| VCAP, NTC | → MCU | ADC |
| Buzzer | MCU → driver | PWM |
| USB | Pi/laptop ↔ MCU | Provisioning, firmware, logs |

Pin budget: 8 beyond what the board already uses internally (hardware-architecture §3-4). Confirm on one board before a batch.

## 6. Comms, layer by layer
| Hop | Medium | Protocol | Security | Direction / timing |
|---|---|---|---|---|
| Collar ↔ base (± repeater) | LoRa 915 MHz, SF8/BW250 or SF9/BW500 | Own frames (protocol-spec) | AES-128-CCM, per-collar keys, 32-bit counters | Slotted uplinks every 10 min; alerts at once; downlink window after each uplink |
| Base radio ↔ Pi | USB CDC serial | COBS + CRC16 frames | Physical (same box) | Base radio does crypto, ACKs, downlink queues |
| Pi ↔ engine (cloud) | Internet (home/Starlink/LTE) | HTTPS batches up; one outbound WebSocket for downlinks | TLS + per-base token | Outbound only (#45); buffered offline |
| Engine ↔ app | Internet | HTTPS / WebSocket | Login | Live map, fence editor |
| Engine → phones | ntfy | Push | Topic token | Alerts |
| Provisioning / firmware | USB (BLE later) | Tool in `tools/` | Physical access | At the bench |

### 6.1 LoRa link budget (collar → base)
| Term | Value | Note |
|---|---|---|
| TX power | +20 dBm | the firmware default (`firmware/collar/Kconfig` FC_LORA_TX_DBM); the SX1262 tops out at +22 (+2 dB). Regs parked; check before any sale |
| Collar antenna on an animal | −5 dBi | Body and neck losses: a guess, measure |
| Base antenna | +5 dBi | Fibreglass omni |
| Cable + arrester | −1 dB | Short coax at the mast |
| Receiver sensitivity, SF8/BW250 | −124 dBm | −174 + 10·log(250 kHz) + 6 dB NF − 10 dB SNR (INF; SF9/BW500 comes out the same) |
| Fade margin | −15 dB | |
| **Allowed path loss** | **128 dB** | was 130 at +22 dBm (corrected 2026-12-11, Codex #104 F2) |

Flat ground, two-ray model (collar 1.5 m, base 10 m): ~**6.1 km** at 128 dB (6.9 km at +22 dBm). Real terrain and brush: plan on **2-5 km**
from a 10 m mast. A 20 m mast adds ~6 dB, ~1.4× range. T5 replaces all of this.

### 6.2 Airtime (from protocol-spec)
100 head every 10 min ≈ 1.4% channel use (2.8% with one repeater hop). 300 head ≈ 4.2% / 8.4%. Under the 25% ceiling
with room for alerts and fence bursts.

## 7. Base and repeater power
| Node | Draw | Supply |
|---|---|---|
| Base: Pi 4 + base radio + SSD | ~3-5 W continuous (INF) | PoE or mains. Solar would need roughly a 100 W panel and a big battery (not recommended) |
| Repeater: SenseCAP P1 (always listening) | ~6-8 mA continuous ≈ 150-200 mAh/day (INF) | Its 5 W panel + 4 × 18650 (~13 Ah): ~2 months with no sun, panel far ahead |

## 8. How it prices together
**Per collar** (hardware-options §"Per-collar cost"): ~$102 at a batch of 5, **~$74 at ~50**. Owner target ~$100.

**Per ranch, one time:**
| Item | Cost (INF) |
|---|---|
| Pi 4 | $0 (on hand) / ~$55 new |
| Base radio board (same as a collar brain) | $33 |
| 915 MHz fibreglass antenna + coax | $40 |
| Surge arrester + mast grounding bits | $25 |
| Weatherproof box, PoE splitter or HAT | $40 |
| USB SSD | $25 |
| **Base total** | **~$165 (Pi on hand) / ~$220** |
| Repeater, only if needed (SenseCAP P1 + 4 cells) | ~$90 each |
| Cloud server | $0 on an existing VPS / ~$5 a month new |

**All-in example, 50 head at the ~$74 collar price:** 50 × $74 + $165 base + 1 repeater $90 ≈ **$3,955 ≈ $79/head**,
then near-zero running cost. Market prices for comparison: `market-and-funding.md`.

## 9. What turns these estimates into facts
| Estimate | Test |
|---|---|
| GPS current, fix time, sleep floor | T3 (power, INA219) |
| Solar in per day, pod temperature | T4 (+ heat logging) |
| Link budget, range, body loss | T5 (range and delivery), both radio profiles |
| Pulse board draw and charge time | Pulse board bench T2-T5 |
| Base draw | Meter at the PoE splitter |
