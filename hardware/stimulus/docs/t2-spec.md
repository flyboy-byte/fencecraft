# Output pulse transformer: specification for quotation

**Fencecraft T2, spec issue 1, 2026-12-12.** Fencecraft is an open-source (GPL) GPS livestock collar for cattle.
This part is the output transformer of its electric-fence-style pulse stage: the same circuit as a battery fence
energiser, at a lower energy. Nothing in this document is confidential.

This sheet is written for the maker. Where a value is a **REQUIREMENT**, the part must meet it. Where it says
**TARGET**, it is our preference and we want your view. Where it says **REPORT**, please measure it and tell us.
We welcome your own design choices (core, ratio, construction) if they meet the requirements better.

## 1. What the part does

```
 +312 V ──┬───────────┬────────── P1 •┐  ┌─── hot end ───────► electrode 1 (on the animal)
          │           │               ║  ║
     store 15 µF  freewheel diode     ║  ║   primary : secondary ~1:40
       (film)     (anode to ground)   ║  ║
          │           │          P2 ──┤  └•── S2 cold end ── 0.1 Ω sense ── ground ── electrode 2
          │           │              SCR
 ground ──┴───────────┴───────────────┘
      • = same polarity: P1 and S2 swing positive together
```

A 15 µF polypropylene film capacitor charged to 312 V is discharged through the primary by an SCR. A diode across
the capacitor (anode to ground) stops it reversing: once the capacitor reaches 0 V, the primary current keeps flowing
the same way through that diode and the SCR until it dies away, so **the core sees unidirectional flux** (one pulse
direction only, every time). The secondary's hot end goes straight to an electrode on the animal. The cold end returns to circuit ground
through a 0.1 Ω current-sense resistor, so it sits within a few volts of the primary circuit. The pulse is a
half-sine of about 40 µs, with a quarter-period (store from full to 0 V) of about 20 µs.

## 2. Drive (what our circuit puts into the primary)

| Item | Value | Type |
|---|---|---|
| Store capacitor | 15 µF film (10 + 5 µF), low ESR | fixed |
| Charge voltage, normal | 312 V | fixed |
| Charge voltage, worst case with protection working | 345 V | fixed |
| Charge voltage, fault (two failures) | 442 V, clamped by a TVS | survive, no damage required |
| Stored energy | 0.73 J at 312 V; 0.98 J max with protection working | fixed |
| Switch | SCR (BT151 class), rated 50 A/µs | fixed |
| Peak primary current | 190-260 A with a load; up to ~350 A into open circuit | from our simulation |
| Primary volt-seconds per pulse (first quarter) | 4.2 mV·s at 312 V; 4.6 mV·s at 345 V | calculated |
| Pulse repetition | at most one pulse per ~2 s: the charger needs ~1.6-2 s to refill the store. Design for that rate for 1 minute; normal use is far below it | hardware limit |
| Life | 5 years; design for ≥ 200,000 pulses | TARGET |

## 3. Electrical requirements

| # | Item | Value | Type | Why |
|---|---|---|---|---|
| E1 | Turns ratio (primary : secondary) | 1:40 preferred; 1:30-1:50 acceptable, tell us yours | TARGET | gives 2-9 kV across 400-3,200 Ω, enough to cross a hair coat |
| E2 | **Series (leakage) inductance**, primary side, secondary shorted | **≥ 7 µH; 10-30 µH preferred** | **REQUIREMENT** (minimum) | our SCR is rated 50 A/µs; 345 V ÷ 50 A/µs = 6.9 µH. If your design has less, tell us: we can add an air coil in series |
| E3 | Core not saturating during the first quarter-period | ≥ 4.6 mV·s at the primary (e.g. N·Ae ≥ ~45 turn·cm² on silicon steel at ~1 T usable, ≥ ~190 on ferrite at ~0.22 T) | TARGET | full energy into a 500 Ω load. Some saturation into open circuit is acceptable and normal in energisers; tell us where it starts |
| E4 | Magnetising inductance, primary | REPORT; ≥ 20 × the leakage | TARGET | so most energy transfers instead of circulating |
| E5 | Primary DC resistance | ≤ 0.1 Ω | TARGET | each 0.1 Ω costs ~6 % of output (simulation) |
| E6 | Secondary DC resistance | ≤ 150 Ω | TARGET | 300 Ω costs ~15 % |
| E7 | Secondary self-capacitance | REPORT; ≤ 100 pF preferred | TARGET | sets open-circuit peak and ringing |
| E8 | Energy delivered into 500 Ω, 15 µF at 312 V | ≥ 0.30 J; ≥ 0.35 J preferred | TARGET | our model gives ~0.39 J into 400 Ω with an ideal-ish part; real energisers deliver ~50 % of stored |
| E9 | Open-circuit secondary peak | expected 20-25 kV | REPORT | defines the insulation below |
| E10 | **Phasing and marks** | the cold end (S2) is the secondary end **in phase with P1**: when P1 is positive with respect to P2, S2 is positive with respect to the hot end. Mark P1 and S2 (dot or colour) | REQUIREMENT | our delivery sensor reads the cold-end current in that direction only; wound the other way it reads zero |

## 4. Insulation

| # | Item | Value | Type |
|---|---|---|---|
| I1 | Secondary hot end to primary and to core | withstand 30 kV peak pulses (1.2 × the 25 kV open-circuit peak), no breakdown or tracking | REQUIREMENT |
| I2 | Hipot test | tell us your standard test (AC, DC or impulse, level, time). Proposed: 15 kV DC for 60 s secondary to primary + core, leakage < 50 µA, on every unit | TARGET |
| I3 | Secondary layer-to-layer | layer insulation or sectioned bobbin, so no layer sees more than its rating | REQUIREMENT |
| I4 | Primary to core | ≥ 1 kV | REQUIREMENT |
| I5 | Partial discharge / voids | vacuum potted, no voids | REQUIREMENT |
| I6 | Why it matters | a breakdown from secondary to primary would put the 312 V store on the animal. This is the safety-critical property of the part | — |

## 5. Mechanical

| # | Item | Value | Type |
|---|---|---|---|
| M1 | Size, potted, without leads | ≤ 45 × 45 × 40 mm (1.8 × 1.8 × 1.6 in); 40 × 40 × 30 mm (1.6 × 1.6 × 1.2 in) wished for | TARGET |
| M2 | Mass, potted | ≤ 100 g; less is much better (it hangs on an animal's neck). Our own rough estimate for E3 and I1 is 150-300 g; if E3, I1 and M1-M2 can't all be met, tell us the size and mass of the smallest part that meets E3 and I1 | TARGET |
| M3 | Construction | fully potted (epoxy or polyurethane), sealed against water | REQUIREMENT |
| M4 | Mounting | two M3 inserts or a flange with two M3 holes; or tell us your standard | TARGET |
| M5 | Primary leads (2) | stranded, ≥ 1.0 mm² (17 AWG), ≥ 600 V insulation, 100 mm (4 in), tinned ends | TARGET |
| M6 | Secondary cold lead (S2) | stranded, ≥ 0.5 mm², ≥ 600 V, 100 mm (4 in), tinned | TARGET |
| M7 | Secondary hot lead | silicone HV wire rated ≥ 30 kV DC, 150 mm (6 in), tinned; exit on the face opposite the primary leads | TARGET |
| M8 | Core | your choice. Our preference: silicon-steel EI laminations or a nanocrystalline cut core; ferrite accepted if you can meet I1-I3 and the mass | TARGET |

## 6. Environment

| Item | Value |
|---|---|
| Operating temperature | -40 to +85 °C (inside a sealed enclosure in the sun) |
| Storage | -40 to +85 °C |
| Humidity | condensing; outdoor, rain, dust, manure |
| Vibration and shock | constant movement on a cow's neck; survive a 1 m drop onto concrete |
| Thermal cycling | daily -20 to +60 °C swings for 5 years without cracking the potting |

## 7. Samples, tests and quotation

**Samples:** 5 pieces now. **Volume forecast:** 50-100 (no commitment).

With the samples, please send for each unit (a simple table is fine):
turns ratio; primary inductance; **leakage inductance (primary, secondary shorted) and the test frequency**;
primary and secondary DC resistance; secondary capacitance if you can; hipot result; mass; dimensions; a photo.
If you can fire a charged capacitor into it (a fence-energiser tester), a scope picture into 500 Ω is very welcome.

Please quote: sample price and lead time; unit price at 50 and 100; any tooling or setup cost; MOQ;
production lead time; shipping to the USA.

**If you already make a fence-energiser output transformer close to this** (battery or solar energisers of 0.3-1 J
stored), please send its datasheet first: an existing part is better for us than a new design.

## 8. Questions we have for you
1. What core and ratio would you use for this, and what size and mass does it come to?
2. What leakage inductance does your design give, and can you control it to ± 20 %?
3. What is the smallest part that meets the insulation (section 4)?
4. Anything in this spec that is expensive or unusual, which you would change?
