# Board A: block diagram, wiring and voltage map

Rev A bench board, 95 × 83 mm (3.74 × 3.27 in). Written 2026-12-09 for round 1 of the audit (the documentation set).
Circuit source: `gen/gen_sch.py` (the reason for every value). Drawn schematic: `board/sch_a/schematic_a.pdf`, one sheet
per block below. Parts on the board: `docs/assembly-a.pdf`. Handling first: `docs/handling-a.md`.

## Block diagram

A picture of this diagram is `block-a.png` (for viewers without mermaid).

```mermaid
flowchart LR
  MCU["collar MCU<br/>(J1 cable, or J2 header)"] -- "ARM square wave" --> B4["B4 ARM detect<br/>charge pump"]
  MCU -- "FIRE edge" --> B7["B7 FIRE one-shot<br/>+ interlock"]
  BAT["battery J3<br/>3.0-4.2 V"] -- "through F1 1 A" --> B2["B2 flyback charger<br/>Q1, T1 1:10.2, D3"]
  MCU -- "ARM edges (C4)" --> B2
  B4 -- "CHGF (blocks FIRE while charging)" --> B7
  B4 -- "CHGS (holds the dump off)" --> B5["B5 dump Q4<br/>+ charged lamp D20"]
  B2 -- "HV up to 312 V" --> B3["B3 store C6+C6B 16.8 µF<br/>OV cut U2, TVS D5 D6"]
  B3 -- "OV cut" --> B2
  B3 --> B6["B6 VCAP divider"] -- "VCAP 0-3.3 V" --> MCU
  B3 --> B5
  B3 -- "HV" --> T2["T2 off board<br/>P1 P2 primary"]
  B7 -- "gate" --> B8["B8 SCR Q8"]
  T2 -- "P2" --> B8
  T2 -- "secondary,<br/>return S2" --> B11["B11 shunt R36<br/>peak hold"] -- "HIT" --> MCU
```

The charger runs only while ARM toggles (a held ARM, high or low, stops it and opens the dump). FIRE gives one gate
pulse per edge. The pulse is never commanded over the air; firmware limits live in the collar (`../../firmware/`).

## Wiring (terminals as printed on the silkscreen)

| Terminal on the board | Connect | Notes |
| --- | --- | --- |
| J3 "1+" | battery + (3.0-4.2 V) | 2-pin JST PH |
| J3 "2-" | battery - | |
| J2 "1 VBAT" | (out) battery, for the MCU board if wanted | same net as J3 1+ |
| J2 "2 GND" | MCU ground, scope ground | the only ground to clip the scope to |
| J2 "3 ARM" | MCU output, 3.3 V square wave | a held level disarms |
| J2 "4 FIRE" | MCU output, 3.3 V edge | one edge, one pulse |
| J2 "5 VCAP" | MCU ADC input, 0-3.3 V | store volts ≈ 133.8 × this (R27 82.5 kΩ since 2026-12-09) |
| J2 "6 HIT" | MCU ADC input, 0-3.0 V | peak of the delivered current |
| J1 | the collar cable, pins as J2 | GH-compatible 6-pin (CJT A1257WR-S-6P, -40 °C); J1 and J2 are the same nets, use one. Pin 1 is the end marked on the silkscreen; CJT's own drawing numbers that end 6, so count from the silkscreen mark, not the part's moulding |
| P1 | T2 primary, start | **HV, 312 V whenever charged** |
| P2 | T2 primary, end | switched to ground by the SCR |
| S2 | T2 secondary, low end (return) | through the shunt to ground |
| E2 | electrode 2 (or the far end of a bench load) | tied to ground through R40 (0 Ω) |
| T2 secondary high end | electrode 1 (or a bench load) | off the board, never near J1/J2 |
| J4 "GND" | bleed resistor to P1; a swap-in SCR's cathode; a swap-in diode's anode | bench only |
| J5 "SCR G" | a swap-in SCR's gate (SCRs only, not an IGBT) | lift R35 first; fit 1 kΩ + 10 nF G-K at the new part |

Bench load: secondary high end → load resistor → E2. The current returns through ground, the shunt R36 and S2.

## Net voltage map (worst case in normal running)

Store at 312 V (the firmware target) and 330 V (just above the OV cut, the worst case used for the dividers). Divider values are computed from the part values in
`gen/gen_sch.py`; marked INF where they depend on the transformers.

| Net (class) | Volts to GND | How it is known |
| --- | --- | --- |
| VBAT_T1 (PWR) | VBAT less F1's drop (≤ 75 mV at the 1 A peak) | F1 feeds only the charger (T1, C1, C2, C5/R5): audit E4-1, 2026-12-09 |
| HV (HV) | 312 V target; OV cut 333 V nominal, 322-345 V worst case; TVS pair (2 × SMBJ180A, 400-442 V) above that | design; OV cut by the U2 comparator (bringup-a.md) |
| SW = P2 (HV) | ≈ HV at rest (through T2's primary); low while the SCR conducts; ring-back above HV not simulated | INF |
| SA, SB, SEC (HV) | up to HV + one diode drop at the end of charge; about -43 V while Q1 is on (4.2 V × 10.2) | calculated from the T1 ratio |
| DMPD, DM1 (HV, MV2) | HV while Q4 is off; falling to 0 while it dumps (DM1 about half way) | calculated |
| OV1 / OV2 / OV3 (MV) | 248 / 166 / 83 V at 330 V | divider 4 × 2.74 MΩ + 41.2 kΩ |
| OVD | 1.248 V at the cut (333 V): U2's internal reference, where it trips | divider |
| VS1 / VS2 / VS3 (MV) | 235 / 157 / 80 V at 312 V | divider 4 × 2.74 MΩ + 82.5 kΩ (R27, P13) |
| VCAP_ADC | 2.33 V at 312 V (store / 133.8); 3.30 V at the 442 V TVS ceiling | same divider; was 2.82 V with the old 100 kΩ, corrected 2026-12-09 |
| GF1 / GF2 / GF3 (MV) | 238 / 164 / 89 V at 312 V | 4 × 2.49 MΩ, 30 µA into the 15 V clamp |
| DG | 15 V (D9 clamp) or about 0 V while Q5 holds the dump off | design |
| LC1 / LC2 / LC3 (MV) | 234 / 157 / 79 V at 312 V | 4 × 1 MΩ, 78 µA through the lamp |
| TVM (MV2) | about half of HV (between the two TVS) | INF |
| DRAIN (PWR) | about 35 V while charging (4.2 + 312/10.2) plus the leakage spike, clamped by D2/C5/R5; Q1 is rated 60 V | calculated + INF |
| VBAT, CLP | 3.0-4.2 V; CLP is VBAT plus the clamp | DESIGN.md |
| CHGF | about 1.6-1.7 V while ARM toggles (40 kHz), 0 otherwise; feeds only the interlock Q6 and CHGS | sim/interlock_fix.cir, sim/pump_thevenin.cir |
| RET | up to about 4.8 V at 48 A (wet load, sim) | 0.1 Ω shunt |
| everything else (LV) | 0-4.2 V (VBAT) | logic |
| T2 secondary high end (off board) | 21-24 kV with no load (review CL5) | sim |

The clearance classes on the board follow this map: HV 2.5 mm to logic, MV1 and MV2 1.25 mm, MV3 0.6 mm
(IPC-2221B B2), enforced by `board/stimulus_a.kicad_dru`. `checks/rules_fire.py` proves that those rules fire.
