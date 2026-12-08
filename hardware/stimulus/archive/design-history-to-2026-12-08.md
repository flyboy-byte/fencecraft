> **History, not the current design.** Everything here up to 2026-12-08: v0 (2026-11-26), the rev A bench board, the
> split ±300 V charger, and the sweeps and corrections that led to the current design. Current: `../DESIGN.md`.

# Collar pulse stage v1 (2026-12-08)
> **Current (owner, 2026-12-08, #116):** ~300 V single rail, one TDK ATB charger, ground-referenced SCR, 1:40 output
> transformer, 1 J per shock as 3-4 pulses of ~0.33 J stored. The split ±300 V text below is superseded (see the
> correction and evidence ledger further down).
Owner choices (#116): the collar's own pulse stage; output transformer to kV; ~600 V storage. Everything else here is
PROPOSED (Claude) and open to audit. Sections further down (v0, "Charger for rev A") are history.

```
VBAT ─┬─ TDK ATB322524 #1 primary ─┐                 #1 secondary ─ US1M ─► +300 V ─ C+ 10 µF 450 V ─┐
      └─ TDK ATB322524 #2 primary ─┴─ one NMOS       #2 secondary (reversed) ─ US1M ◄─ -300 V ─ C- 10 µF ─┤ midpoint = collar GND
ARM (MCU PWM) ─ AC coupling + DC restore ─ Schmitt buffer ─ gate;  source sense → NPN peak-current cut (as v0 charger)
+300 V ─ output transformer primary ─ SCR (800 V) ─ -300 V;  secondary (kV, floating) ─► 2 electrodes
SCR gate: floats at -300 V. Local gate supply = zener + cap fed from the midpoint (only alive while charged);
          FIRE one-shot (logic side) ─ PC817 LED;  PC817 transistor switches the local supply into the gate.
Sense: VCAP+ and VCAP- dividers to ADC (the - side through a divider to +3.3 V); per-side OV cut kills the gate drive.
```
**Why split rails:** catalog charger transformers stop at ~300 V (TDK ATB: xenon flash; Coilcraft DA2032 family: "charge a
capacitor to 300 V", Document 510-1, 1500 Vrms; GA3459 500 V, 27.5 g). With ±300 V each $0.96 ATB stays in its rating
and the windings never carry more than ~300 V to ground. A plain doubler after one flyback mostly adds the on-time swing
(~40 V), not a doubling (INF). The cost: the SCR's gate floats at -300 V (PC817 trigger above). The other way, stacking
0→300→600 V, puts 300 V DC across one transformer's insulation: 2 × Coilcraft DA2032 (~$14, 11.8 g) instead. A
two-stage Marx (one 300 V charger, caps switched into series at fire) was considered, not simulated: extra SCR in the
pulse path, same floating-gate problem.

**Simulated (`sim/charger_split.py`, a check; same pass marks as `sim/charger.py`):**
| Case | 3.5 V | 3.7 V | 4.2 V |
|---|---|---|---|
| matched parts, 2 × 12 µF to ±300 V (1.08 J) | 1.55 s | 1.34 s | 1.05 s |
| worst (L -20/+20 %, C -20/+20 %, opposite) | 2.23 s, 300 + 292 V, 1.05 J | 2.05 s | 1.55 s |
Peak current ≤ 1.01 A per transformer (TDK curve: ≥ 4.7 µH to 1.2 A), drain ≤ 33 V. Battery draw up to ~2.6 W while
charging (0.6 A at 4.2 V): the collar needs a bulk cap and the cell must take it. The halves stay within ~10 V without a
balancer. With the stocked 10 µF caps: 0.9 J at ±300 V, 1.0 J at ±316 V (inside the 450 V caps and, by INF, the ATB's
~330 V flash use; check).

**Parts so far (JLC live/snapshot 2026-12-08):** ATB322524 C249001 ×2 (641, $0.96, NRND at Mouser; DA2032 is the
active fallback); AISHI EGD2WM100G16OT 10 µF 450 V Ø10 × 16 mm -40..105 °C C106328 ×2 (59,553, $0.11); US1M 1 kV C412437
(basic, 1.5 M); SCR JieJie JCT151K-800R TO-252 C191693 (9,881, $0.23; 800 V on a 600 V stack is 75 %: look for 1 kV);
switch HL2310A C7420347 (60 V, drain sees ≤ 33 V); PC817 for the trigger.

**Output stage sweep (`sim/output_stage.py`, 2026-12-08; linear transformer, Lm 2 mH, leakage 1 µH, secondary DCR
2.5 Ω per unit of ratio, all guessed; sizing, not a check):** 1.0 J stored at ±316 V.
| n | L series | 400 Ω: delivered, peak, width | SCR peak, di/dt | core N1·Ae (ΔB 0.3 T) |
|---|---|---|---|---|
| 1:10 | 10 µH | 0.90 J, 4.7 kV, 21 µs | 120 A, 57 A/µs | 406 cm²·turn |
| 1:15 | 10 µH | 0.85 J, 5.2 kV, 17 µs | 197 A, 57 A/µs | 212 |
| 1:20 | 10 µH | 0.76 J, 5.0 kV, 16 µs | 253 A, 57 A/µs | 146 |
| 1:20 | 30 µH | 0.64 J, 3.6 kV, 26 µs | 181 A, 20 A/µs | 170 |
| 1:30 | 10 µH | 0.52 J, 4.2 kV, 16 µs | 316 A, 57 A/µs | 84 |
Open circuit (no contact), any ratio: ~62 mV·s, N1·Ae ≈ 2,000 cm²·turn: **no core stays out of saturation when the collar
fires into air**, so saturation (and where its energy goes: series L, SCR, a clamp) must be designed for, whatever the
patents say. At 1 J per pulse the SCR carries 120-320 A (JCT151K-800R: 132 A surge at 10 ms; di/dt rating to check)
and the core is E55-class (INF). Delivered energy here is optimistic: no core loss, guessed winding resistance. Per-pulse
energy drives both the core and the SCR current (width and volt-seconds scale with C at fixed voltage).


**Per pulse, after the owner's choice (2026-12-08, #116): 1 J per shock as 3-4 pulses.** Sweep at 0.33 and 0.25 J stored
per pulse (`python3 sim/output_stage.py --e 0.33`). Peak SCR current is set by the voltage and the impedance
(series/leakage L, reflected load), not by the energy, so the series L carries the design:
| 0.33 J/pulse, 400 Ω | delivered | loaded peak | width | SCR peak, di/dt | N1·Ae |
|---|---|---|---|---|---|
| 1:15, 10 µH | 0.27 J | 3.9 kV | 9 µs | 148 A, 57 A/µs | 85 |
| **1:20, 30 µH (PROPOSED)** | **0.16 J** | **2.4 kV** | **15 µs** | **119 A, 20 A/µs** | **64** |
| 1:30, 10 µH | 0.12 J | 2.7 kV | 9 µs | 204 A, 57 A/µs | 32 |
**Proposed output stage:** 1:20, ~30 µH primary-referred series inductance **built into the transformer as leakage**
(windings on separate bobbin sections; no extra part), N1 ≈ 40-60 on an E32-E42-class ferrite core (INF), N2 ≈ 800-1200.
0.33 J stored per pulse = 3.3 µF per rail at 316 V; 3 pulses ≈ 0.5 J delivered per shock into 400 Ω (sim, optimistic),
Halter's patent: 0.1-0.15 J per stimulus. With 30 µH, saturation into air limits at ~150 A (Z0 = √(30 µH / 1.65 µF)
≈ 4.3 Ω). SCR: 119 A for 15 µs is far inside a 132 A / 10 ms surge rating (I²t ≈ 0.1 A²s, INF); di/dt 20 A/µs.
Open-circuit voltage in the linear model is 25 kV: in a real core saturation limits it; a secondary spark gap or clamp
(~10-12 kV) still needed so an off-skin pulse can't overstress the winding (open).
**Firmware consequence (not done yet):** limits.hpp ceilings become per shock (1000 mJ) with a per-pulse hardware cap
(~330 mJ nominal; ~430 mJ worst case at +20 % C and the 330 V OV cut, INF) and a pulses-per-shock cap (4).


**Correction (2026-12-08, Claude): 600 V does not make the output transformer smaller.** The option shown to the owner for
#116 (c) said "smaller cap and an easier output transformer"; the second half was Claude's inference, and the same model
now says otherwise. Same 0.33 J per pulse, same reflected load ratio (`sim/output_stage.py --v 316 --grid 40:7.5`):
| | 632 V stack, 1:20, 30 µH | 316 V single rail, 1:40, 7.5 µH |
|---|---|---|
| delivered into 400 Ω, peak | 0.157 J, 2.4 kV | 0.135 J, 2.1 kV |
| core N1·Ae | 64 cm²·turn | 35 (volt-seconds halve) |
| SCR peak, di/dt | 119 A, 20 A/µs | 214 A, 37 A/µs |
What 600 V buys: about half the SCR current. What it costs: a second charger transformer, a floating SCR trigger
(PC817 + local supply, and false-trigger risk on a switching rail), an inverted second sense and OV channel, 600 V
spacing on the board. **Owner, 2026-12-08: 300 V single rail.** The split-rail design above is superseded; the current design is one ATB to ~316 V, a ground-referenced SCR, a 1:40 output transformer.

**Evidence ledger (what supports the current design, what is superseded):**
| Result | Status |
|---|---|
| `sim/charger.py`: 1 J on 33 µF to 246 V, one ATB, 2.2 s at 3.5 V (`acf04cd`) | **Superseded as a design** (250 V, one pulse). Still valid for: the current-cut, DC-restore and AC-coupled drive, and the ATB's behaviour; it stays as a check |
| `sim/charger_split.py`: ±300 V, two ATBs, worst case 2.23 s at 3.5 V (`db23d62`) | Supports the charger *if* 600 V stays; sized for 1 J per charge (12 µF/side), now 0.33 J per pulse (3.3 µF/side): rerun |
| `sim/output_stage.py` 1 J sweep (`3db72ad`) | Superseded by 3-4 pulses; the open-circuit saturation finding stands |
| `sim/output_stage.py` 0.33 J sweep (`4c6f844`) | Current; all transformer values guessed; sizes INF |
| 600 V vs 300 V (this note) | Current; weakens the reason for 600 V |
| Halter patent | What a patent says; not used as a reason (#116 d) |
| kV needed through hair | Patents (Halter, dog collars), not measured on our electrodes |

**Open:** the output transformer (sweep above; patents not an input,
#116); one pulse or a train (#116, hardware allows both); dump and bleed at ±300 V; OV-cut thresholds; the SCR's
dv/dt immunity on a floating rail next to a switching flyback (gate R + C).

# Pulse board: proposed design v0 (2026-11-26) (history)

> **Provenance.** The owner leans hard toward an **SCR + storage cap stage with the trigger rules in
> `../docs/stimulus-scope.md` §8** ("lean hard scr and cap with the discussed trigger", 2026-11-26), and asked Claude to
> "keep deciding best design for all of that". So the choices below are **Claude's, delegated, PROPOSED**. They are not
> owner choices and can be changed freely. Tags: **DOC** datasheet/catalogue, **REP** reported, **INF** Claude's estimate
> or arithmetic. Part numbers are JLC/LCSC snapshot 2026-11-26 (pcbparts): re-check stock and datasheets at the parts stage.

## 1. Block diagram
```
                      ┌──────────── ARM charge pump ───────────┐
ARM (square wave) ──C─┤ 2×Schottky doubler → CHG node (1 µF ∥ 100k)│──► LT3750 CHARGE   (no wave → CHG low in ~0.1 s)
                      └───────┬───────────────────────────────────┘
                              │ powers OV comparator + interlock
VBAT 3.0-4.2 V ──► LT3750 + logic-level NMOS + 1:10 flyback ──► D ──► C_STORE (variant) ──┬── divider A → LT3750 RVOUT/FB (sets V_MAX)
                                                                                          ├── divider B → OV comparator (kills CHG at V_OV)
                                                                                          │             └► VCAP_SENSE to collar ADC
                                                                                          ├── active dump (on whenever CHG low)
                                                                                          ├── reverse clamp diode (electrolytic)
                                                                                          └── TVS (last backup, above ceiling)
C_STORE+ ──► L_series ──► pulse transformer primary ──► SCR anode;  SCR cathode → GND (low side)
FIRE (edge) ──C──► one-shot gate drive (≥ 50 mA, ~20-50 µs) ──► SCR gate   [blocked while CHG high: interlock]
pulse transformer secondary (floating, HV wire) ──► 2 electrodes
```

## 2. Decisions (Claude, delegated) with the reasoning
| # | Choice | Why | Alternatives kept |
|---|---|---|---|
| D1 | **V_MAX = 250 V nominal, independent OV cut at 265 V** | Low enough for 400 V-rated parts at ~62% derating and modest creepage; high enough that a 1:10-1:20 pulse transformer gives kV out | 300 V (flash-standard, needs smaller C, tighter derating) |
| D2 | **Energy set by C per variant, worst case inside the ceiling** | The ceiling must hold at +20% cap tolerance *and* the OV voltage, not just nominal (§3) | Film caps (±5-10%, bigger) |
| D3 | **Storage cap: SMD aluminium electrolytic, 400 V, -40 °C, JLC-placed** | 10 × 12.5 mm vs ~32 × 13 × 22 mm for film: big weight and size win on a collar. 20 pulses/day is a very light duty for an electrolytic (INF) | Film PP 500 V (C47279143 6.8 µF / C55250713 10 µF, P=27.5 mm) if electrolytics show trouble |
| D4 | **Charger: LT3750 capacitor-charger controller** (ADI, MSOP-10, 3-24 V in, -40..85 °C) | Purpose-built: target set by the transformer ratio + 2 resistors with no HV on the control side, DONE flag, CHARGE pin as the enable, runs from one Li-ion (**DOC**: ADI article, JLC listing). "Control has to be perfect" favours the part made for this job | **TPS61170** (TI, 40 V switch, $0.80, 44k stock) as a flyback: cheaper, but no reference design for this and the switch margin is thin. Evaluate on the bench only |
| D5 | **SCR: BT151 family, DPAK, standard gate** (pick: FUXINSEMI BT151D C967628: 600 V, 12 A, I_TSM 95 A, I_GT 10 mA, I_H 40 mA, -40..125 °C, $0.20, 23k stock) | Standard gate = noise immunity (§9.2). 600 V is 2.4× the working voltage. High I_H makes turn-off easy: charger output current (mA) is far below 40 mA | WeEn BT151S-500R C909686 (genuine WeEn, I_GT 15 mA, $1) |
| D6 | **SCR low side** (cathode to GND) | Gate drive referenced to logic ground; no isolated gate transformer needed | High side with gate transformer (no benefit here) |
| D7 | **Hardware interlock: FIRE path blocked while CHG is high** | Enforces Rule 4 (charger off before fire) in hardware, not only firmware | Firmware-only ordering (kept as well) |
| D8 | **Active dump** (NMOS + pulse-rated resistor, self-biased from C, held off by CHG) | Rule 1: energy exists only while armed. Dump time 250→50 V ≈ 0.35 s (§3). Works with the cell disconnected | Passive bleed only (τ ≈ 40 s: too slow) |
| D9 | **Two independent dividers**: A for LT3750 regulation, B for OV cut + VCAP sense | One failed resistor can't defeat both the regulation and the OV cut | One shared divider |
| D10 | **OV comparator powered from the CHG node** | Zero idle current. It's alive whenever the charger can run, because both hang off the same pump | Always-on comparator (~60 µA idle: too much) |
| D11 | **Reverse clamp diode across the electrolytic** | The SCR discharge rings. An electrolytic can't take reverse voltage | Not needed if film |
| D12 | **Series L on the primary** (value from sim/bench, 10-50 µH INF) | Limits dI/dt for the SCR and slows the edge (less RFI, §9.3), as fence chargers do | Rely on the transformer's leakage only |
| D13 | **Pulse transformer: bench = small-engine CDI ignition coil; collar = custom small ferrite part sized from bench data** | A CDI coil is made exactly for "a few hundred volts on a cap dumped by an SCR" and is cheap (INF ~$8). It's far too heavy for a collar, but it gives real numbers to spec the small one | Teardown of a 0.04-0.15 J solar fence charger (real but $170-200 each, REP); hand-wound EE core |


## Charger for rev A (2026-12-08, PROPOSED (Claude); replaces D4's LT3750)
> **Superseded the same day for 600 V (#116):** the ATB322524 is a ~300 V xenon-flash part (500 V rms insulation); at 600 V
> it would see ~640 V. The sim and its lessons stand; the part choice is reopened (LT3751-family catalog transformer,
> or a multiplier after the ATB, to be simulated). Everything below describes the 250-300 V design.
**Why the change:** live JLC stock 2026-12-08: LT3750 3, LT3751 2,438 but needs VCC ≥ 4.75 V (a boost beside it),
and every one-cell photoflash charger is gone (LT3468 0, LT3484 14, LT3585 8, LT3485 0). So a discrete flyback.

```
ARM (MCU PWM 3.3 V) ─ 1 nF ─┬─ 2.2 kΩ ─ GND          (AC coupling: DC, low or floating ARM = no switching)
                            ├─ Schottky to GND        (DC restore, every edge starts from 0 V)
                            ├─ NPN collector          (peak-current cut: pulls the input low at I_LIM)
                            └─ Schmitt buffer (VBAT) ─ 4.7 Ω ─ NMOS gate
VBAT ─ ATB322524 primary ─ NMOS drain;  NMOS source ─ 0.82 Ω ─ GND;  0.82 Ω → 22 Ω → NPN base (I_LIM ≈ 0.75 A)
drain ─ RCD clamp (fast diode, 22 nF ∥ 4.7 kΩ to VBAT)
secondary ─ HV diode ─ C_STORE (33 µF 450 V, through-hole, swappable)
```
- **Transformer: TDK ATB322524-0110** (xenon-flash step-up, 1:10.2, 7 µH, 500 V rms, -40..85 °C, 0.7 A rms; LCSC C249001,
  641 in stock, $0.96; **DOC** TDK datasheet). Chosen over the ATB322515 because its DC-bias curve holds ≥ 4.7 µH to
  1.2 A (the 322515 is 3 µH at 1 A). Mouser lists it NRND: fine for a bench board, find a successor before collars.
  Fallback footprint not fitted: none on rev A (Würth 750032052, 1:10, 77 in stock, $12.68, 29 × 22 mm, too big to carry).
- **Switch: HL2310A** (60 V, 3 A, 125 mΩ at 4.5 V, Vgs(th) 2 V, SOT-23, JLC preferred, C7420347). Risk: at a 3.0 V
  cell the gate sees ~3 V; check its Rds at 2.5-3 V in the datasheet before the schematic.
- **Firmware drives the frequency** from VCAP_SENSE (boundary mode with 30% margin: `f_sched` in `sim/charger.py`), 47 kHz
  at 0 V rising to ~450-590 kHz near 250 V. Getting it wrong costs efficiency, never a bigger pulse: the cut bounds the
  current, the cap and OV cut bound the energy.

**Simulated (ngspice, `sim/charger.py`, a check in `checks/checks.json`; model values DOC where marked, rest guessed):**
| VBAT | 0 → 1 J (246 V on 33 µF) | peak primary | peak Vds |
|---|---|---|---|
| 3.0 V | 3.32 s (over the 3 s firmware timeout: pulse skipped, safe) | ≤ 0.76 A | ≤ 27 V |
| 3.5 V | 2.23 s | ≤ 0.84 A | ≤ 28 V |
| 3.7 V | 2.00 s | ≤ 0.91 A | ≤ 28 V |
| 4.2 V | 1.70 s | ≤ 1.06 A | ≤ 29 V |
| fault: ARM at 300 kHz from 0 V | (core never resets) | 0.94 A, 0.49 W in | 16 V |
| fault: ARM held high | no switching | 0 | 3.8 V |
Efficiency 30-72% (low at 0 V and near 250 V; the secondary's 60 Ω max DCR). Battery draw ≤ 1.3 W while charging
(~0.35 A at 3.7 V): the collar side needs its bulk cap. Lessons from the runs: a model without winding resistance rang
and made energy from nothing; the AC coupling needed a DC restore or its baseline drifted at high frequency.

## 3. Numbers (INF, arithmetic; to be confirmed by sim and bench)
**Energy ceiling.** E = ½CV². Worst case = C at +20% and V at the 265 V OV cut.

| Variant | C_STORE (±20%) | E nominal @ 250 V | E worst (+20% C, 265 V) | Ceiling | Candidate (LCSC, -40 °C, 400 V) |
|---|---|---|---|---|---|
| Cattle | 10 µF | 0.313 J | 0.421 J | 0.45 J | C88686 Honor UV2G100M1012 (10×12.5 mm, -45..105 °C) or C487596 Ymin VKME 500 V (10×16.5 mm, 10k h) |
| Sheep | 6.8 µF | 0.213 J | 0.287 J | 0.34 J | C88687 Honor UD2G6R8M1012 (10×12.5 mm, -45..105 °C, 6k h) |

**Levels** (firmware stops ARM when VCAP reaches the target; the LT3750 can't go past V_MAX, and the OV cut past 265 V):

| Level | Cattle (10 µF) | Sheep (6.8 µF) |
|---|---|---|
| 1 (default, ~0.1 J) | 141 V | 171 V |
| 2 (~0.2 J) | 200 V | 242 V |
| max | 250 V (0.31 J) | 250 V (0.21 J) |

Level accuracy follows the ±20% cap tolerance. Better: measure each board's C at provisioning (meter capacitance
mode) and store it, so firmware computes V for the energy asked for.

**Charge time.** ADI's reference design charges 400 µF to 300 V from 12 V in ~1.04 s (**DOC**, ADI article): ~17 W.
From one Li-ion at a lower current limit, even ~1 W charges 0.31 J in ~0.3 s (INF). So the ~2 s ARM window in the
firmware sequence is plenty. Bench-measure it.

**Dump and bleed.** Dividers A + B ≈ 20 MΩ ∥ 5 MΩ = 4 MΩ → passive τ ≈ 40 s (cattle). Active dump through ~22 kΩ:
τ = 0.22 s, 250 → 50 V in ~0.35 s; the dump resistor takes the whole 0.31 J in a 2.8 W initial pulse, so use a
pulse/anti-surge 2512 (or two in series for voltage). INF; check the part's pulse curve.

**HV resistors.** 1206 parts are ~200 V working each (INF, check the series). Make every divider top leg 4 resistors in
series (e.g. 4 × 5.1 MΩ).

**Gate drive.** BT151D I_GT 10 mA max (**DOC**, JLC listing). Drive ≥ 50 mA for ~20-50 µs from VBAT through a
transistor (e.g. 47 Ω from 3.0 V gives ~30 mA after V_GT; size for the 3.0 V cell minimum). One-shot from an AC-coupled
FIRE edge: FIRE held high = one pulse. Gate-cathode 1 kΩ. A 10-100 nF gate cap only if bench noise tests need it
(standard gate gains little from it, §9.2).

**ARM charge pump.** ARM 10 kHz → 100 nF → BAT54S doubler → CHG node 1 µF ∥ 100 kΩ (τ 0.1 s). DC (high, low,
floating) → no output. Watch the LT3750 CHARGE threshold and its rising-edge-to-start behaviour (verify in the
datasheet).

**Spacing.** 250-265 V nodes: ≥ 2 mm copper-to-copper, then conformal coat or pot (IPC-2221B external figures are about
1.25 mm uncoated for 151-300 V: from memory, INF, check). The kV secondary never touches this PCB: transformer leads go
straight to HV wire.

## 4. How each safety rule is enforced (map to §8 of stimulus-scope.md)
| Rule | Hardware | Firmware |
|---|---|---|
| 1 Energy only before a pulse | Charger runs only with the ARM wave; active dump whenever CHG is low; passive bleed backup | ARM starts in the last ~2 s of audio, only while heading out |
| 2 ARM is dynamic | AC-coupled charge pump: DC/float → CHG low in ~0.1 s | Hardware timer PWM, stopped on any fault |
| 3 One pulse per FIRE | AC-coupled one-shot; standard-gate SCR, gate R; snubber | One edge per event |
| 4 SCR turns off | Interlock blocks FIRE while CHG is high; charger output current ≪ I_H (40 mA) | Stop ARM, confirm VCAP stable, then FIRE |
| 5 Ceiling in hardware | C per variant + LT3750 V_MAX + independent OV cut (divider B) + TVS last backup | Levels only below V_MAX |
| 6 MCU checks | VCAP_SENSE from divider B | Before/after checks; uncommanded drop → FAULT latch |

## 5. Bench (perfboard) version: iron-only parts
The owner solders through-hole and 0805+ only (owner profile), so the LT3750 (MSOP) isn't on the perfboard.

| Function | Bench part | Note |
|---|---|---|
| Charger | Flyback board from a disposable camera's flash (storage cap **removed**), switched by our ARM pump through a small NMOS | Free/cheap, 1.5 V input. Stock flash caps hold several joules: take it out first. Bench only |
| Storage cap | 10 µF / 6.8 µF 400 V radial electrolytic, -40 °C | Same values as the PCB |
| SCR | BT151-500R TO-220 | Same family as the PCB |
| Pulse transformer | 50 cc scooter CDI ignition coil | HV lead to the load, not to a plug |
| Trigger / pump / OV / dump | Through-hole BJTs/MOSFETs, BAT85 diodes, LM2903 (DIP), TL431 (TO-92) | Same circuit as §1 |
| Load | 500 Ω from 5 × 100 Ω 2 W metal-film in series | Non-inductive; ~250 V per resistor at ~1.2 kV peak (INF) |
| Power | 18650 + holder, 10 Ω series resistor or USB meter for first power | Skill's first-power-up routine |
| Measure | CAT-rated meter (600 V+ DC), capacitance mode | Energy bound E = ½CV² from measured C and V |

Bench tests: `SCOPE.md` §6 (T1-T9). The CDI coil's measured output into 500 Ω (T10, needs a scope) is what sizes the
collar transformer.

## 6. Open items and risks (with the default Claude would take)
1. **Collar pulse transformer**: the biggest unknown. Default: bench the CDI coil, then spec turns ratio, volt-seconds
   (~250 V × 50-100 µs) and insulation (≥ 6 kV) for a small ferrite part (custom from a winding house, or hand-wound EE
   core).
2. **LT3750 stock at JLC is thin** (15-18 units, $8-11, snapshot). Default: check JLC global sourcing at the order; else
   buy from DigiKey/Mouser and consign it. Flyback transformer: Würth lists 1:10, 10 µH, 300 V parts for the LT375x
   family (**REP**); pick at the parts stage.
3. **Electrolytic in a ringing discharge**: reverse clamp diode (D11), and the peak current through it. Default: size
   after an ngspice run of the discharge with the CDI coil's measured inductance.
4. **Scope access for T10**: owner's call (buy cheap, borrow or lab).
5. **Sim before layout** (skill rule): charge, discharge ring, SCR turn-off and interlock timing in ngspice, with each
   run proving it finished.

## Sources
- LT3750 and the ADI capacitor-charger article: https://www.analog.com/en/resources/technical-articles/tiny-controller-makes-it-easy-to-charge-large-capacitors.html ; datasheet https://www.mouser.com/datasheet/2/609/lt3750a-2489181.pdf ; Würth LT3750A flyback: https://www.we-online.com/en/components/icref/analog-devices/LT3750A-Flyback
- TPS61170: https://www.ti.com/product/TPS61170
- Small solar fence chargers (0.04-0.15 J, $170-200): https://www.tractorsupply.com/tsc/product/power-wizard-pw50s-electric-fence-controller-1059144 ; https://www.tractorsupply.com/tsc/product/obriens-015-joule-solar-fence-energizer-electric-fence-charger-for-up-to-10-miles-or-30-ac-6086245
- SCR gate/snubber notes and HV/EMI research: `../docs/stimulus-scope.md` §9
- Part data: JLC/LCSC catalogue via pcbparts, snapshot 2026-11-26 (LCSC numbers in the tables)

## Findings from the simulator (2026-11-26; model values are guesses, not measurements)
- **Overshoot.** The charger keeps running while the CHG node holds up after ARM stops (about 70 ms with the modelled
  values, ~70 mJ at 1 W). At the lowest level that took 141 V to about 185 V. Firmware now waits for the dump to bring it
  into band (600 ms limit, else FAULT). Better on the board: switch the charger off fast, separately from the interlock.
- **No holding.** Dump and FIRE interlock both key off CHG, so a charged cap can't be held: firmware tops it up and fires
  in a narrow window. Proposed fix (Claude): give the dump its own, slower delay.

