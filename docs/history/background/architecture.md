# Architecture (draft)

> **Note (2026-11-26):** Written before decision #22 (own firmware and protocol, not Meshtastic). Meshtastic content here is background only. Current specs: SPEC.md, firmware/docs/firmware-spec.md, firmware/docs/protocol-spec.md.


## Block diagram
```
[Sun] -> [Solar panel] -> [Charger IC w/ NTC] -> [Cell: LiFePO4 ~2000 mAh]
                                                    |
                                             [Power rail / boost]
 +---------+---------+----------+---------+---------+
 |         |         |          |         |         |
[GNSS]   [MCU]    [LoRa]    [IMU/Temp] [Audio]  [Stimulus module]
           |        |                      |        (HW current/time limit)
           +--------+--- Meshtastic mesh ---+
                         |
                  [Gateway node] -> [Self-hosted server + map UI] -> Phone
```

## Design rules
1. **Fence logic runs on the collar.** The mesh must never be required for a cue to fire.
2. **Stimulus has a hardware limit** (current and pulse width) that firmware cannot exceed.
3. **Fail safe:** low battery, GPS loss, or fault disables stimulus first. Telemetry and audio last.
4. **Escalation:** audio (rising pitch) then pulse only if the animal keeps heading outward. Cue stops when the animal turns back. Per-animal daily caps and lockouts.
5. **Training mode:** audio only, with logging, inside a physical fence.

## Power
- Duty-cycle GPS (1-5 min fixes, adaptive near boundary)
- Estimated average 50-150 mWh/day (to be measured)
- LiFePO4 or Li-ion with NTC charge cutoff below freezing
- Top-mounted panel; expect rotation and wool shading
- Supercap or capacitor bank for stimulus pulses

## Candidate parts (to evaluate)
- MCU/radio: nRF52840 + SX1262, or ESP32-S3 + SX1262
- GNSS: u-blox low-power module
- IMU: LSM6DSO or similar
- Solar charger: bq25570 or CN3791 class

## Mesh notes
- 915 MHz in the US. Part 15 limits apply.
- Use mesh for telemetry, config and alerts. Measure airtime with a full herd.
- Gateway on high ground with a good antenna.

## Firmware state machine (sketch)
`IDLE -> NEAR_BOUNDARY -> AUDIO_WARN -> (still outward?) -> PULSE -> LOCKOUT -> IDLE`
Returns to IDLE when the animal turns back inside. Each transition is logged.
