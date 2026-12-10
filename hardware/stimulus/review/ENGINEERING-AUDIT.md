# Engineering audit series for pulse board A (before any order)

Started 2026-12-09. **Owner (CHOSEN, 2026-12-09):** "we're not ready to order. We need to do a ton more auditing, not
testing: audits to the theory and engineering of electrical work." Rounds 1-4 reviewed the layout, the files and the
documents. Round 4 itself said that the expensive problems on this project were circuit-level, and a layout review
won't find them (`audit/FINDINGS-A-round4-merged-2026-12-09.md` §4). This series audits the electrical engineering.

**Who (owner, 2026-12-09):** "Do it yourself. You can do reviews. Reviews help direction and intent." Claude does E1-E12 in session, with the datasheets, and writes each result here; outside reviewers get packs for direction and intent, not for engineering checks. The structure below is PROPOSED (Claude). Who reviews, in what order and when the order gate opens are the owner's choices.

## Rules for every audit in the series
- **First principles, shown.** Every conclusion carries its arithmetic, or a datasheet page and figure. A claim
  without one is a NOTE, not a finding.
- **Datasheets in the pack.** Rounds 1-4 had none (the repo stored only URLs). Each pack carries the PDF for every
  part in its scope, and the reviewer checks our numbers against them, not against our summaries.
- **Worst case, not nominal.** Tolerances, a cell from 3.0 to 4.2 V, temperature from -40 °C to +60 °C (INF: an
  outdoor collar in the Texas panhandle; the reviewer should say if the range is wrong), ageing where it matters.
- **Every component can fail.** For each part in scope: open, short and drift. What happens, can anyone get hurt, is
  the board left charged, and does anything notice?
- **Our documents are claims to test, not facts.** `gen/gen_sch.py` gives the reason for every value;
  `parts_research.md` gives each part's facts with a URL; `../archive/rev-a/board-a-guide.md` gives the node voltages.
- **Layout is out of scope** unless the theory says the layout must change. The copper had four rounds.
- **No testing.** Nothing is powered for these audits. Sims may be read and re-run where a reviewer has ngspice.

## The audits
Pick-any-order, each standing alone. Hazard × unknown is the suggested order.

| ID | Topic | The questions (each answered with numbers) |
| --- | --- | --- |
| E1 | Whole circuit, theory pass | Does each block do what its reason in `gen_sch.py` says? Node voltages in normal running and under single faults; the energy budget from cell to store to load; which faults leave the store charged; is every "safe state" really safe? |
| E2 | Fire stage: SCR Q8, gate drive, discharge loop | BT151D surge (I²t, ITSM at the real pulse width), di/dt at turn-on into the transformer primary, dv/dt false triggering (R33, C13), gate current at -40 °C, turn-off and ringing after the pulse, what a shorted or open SCR does |
| E3 | Store, OV cut and the energy ceiling | Film capacitors C6/C6B (voltage, dv/dt, ripple, ageing), the OV cut (U2, U3, divider, hysteresis, response time, what if it fails), TVS ceiling D5/D6 coordinated with the OV cut, and whether the "hardware energy cap firmware cannot exceed" (core rule) holds under every single fault |
| E4 | Charger: Q1, T1, current cut | Flyback theory (boundary mode, T1 saturation at 0.8 A, leakage spike against Q1's 60 V with the D2/C5/R5 clamp), U1 drive, the current cut's delay, cold and low-cell behaviour, what an ARM stuck high or a shorted Q1 does |
| E5 | Dump and bleed | Q4 BSS127 at 312 V (rating, SOA, gate from the GF divider and D9), R16/R17 taking 0.8 J (pulse rating, not just 2 W), the 0.22 s hold-off, the bleed path, Q4 failed short or open |
| E6 | ARM detect and FIRE interlock | The pump (C7, D7, C8, D8, C9) and its timing windows, U5 Schmitt and Q6/Q7, single faults that let FIRE through while charging, or a FIRE that comes too late or twice |
| E7 | Output: transformer interface and return sense | What the board assumes about T2 (ratio, leakage, primary inductance, insulation), the kV secondary and its return through RET, the shunt R36, the HIT peak detector (D10, C14, R38, D11), fault on the electrodes (short, open, arc) |
| E8 | Insulation and spacing theory | The clearance and creepage numbers from first principles (IPC-2221B vs IEC 60664-1, pollution degree, altitude, coating), transient overvoltage on the 312 V node, and what an outdoor collar with condensation does to them |
| E9 | Ground, return currents, interference | The pulse loop's current (tens to hundreds of amps) through shared ground, ground bounce into U1, U2, U5 and the collar MCU, the effect on the LoRa radio and GNSS on the same collar |
| E10 | Parts: ratings, derating, temperature | Every part against its datasheet: voltage, current, power and pulse ratings with margin, -40 °C rating (J1 is -25 °C, known), pinout against the footprint (`../archive/rev-a/pin-check-a.md`), lifecycle |
| E11 | Test plan theory | For each bring-up test: can a good board fail it, can a bad board pass it, and is every pass number derived with its tolerance stack? (Round 2 caught T4, round 3 caught T8) |
| E12 | The board against the project's safety rules | Does the board enforce what `SPEC.md` and AGENTS.md promise? (Pulse never commanded over the air; a hardware energy cap firmware can't exceed; far below IEC 60335-2-76's 5 J / 1 Hz / 10 ms; safe on fault, low battery, bad GPS.) Which of those are hardware, which firmware, and which only paper? |

## Independent-review plan before ordering (PROPOSED, owner decides)
The order waits until every audit E1-E12 has had one independent reviewer with the datasheets, and every BLOCKER or
BUG found is fixed or accepted by the owner. This is in addition to the release check (`checks/release.py`).

## Status
| ID | Pack | Reviewer | Result |
| --- | --- | --- | --- |
| E1 | in session (pack `audit/E1-2026-12-09/` not sent) | Claude, 2026-12-09 | **done: no BLOCKER/BUG; 2 RISK, 2 NOTE** (below) |
| E2 | in session | Claude, 2026-12-09 | **done: 1 BUG (doc, fixed), 1 RISK (di/dt set by T2), 3 NOTE** (below) |
| E3 | in session | Claude, 2026-12-09 | **done: cap holds at 1.11 J under any single fault; 1 RISK (firmware reading vs the cut: calibrate per board), 3 NOTE** |
| E4 | in session | Claude, 2026-12-09 | **done: 2 RISK (no VBAT fuse: F1 added, owner; ARM pin must be high drive), 3 NOTE** |
| E5 | in session | Claude, 2026-12-09 | **done: no BLOCKER/BUG; dump self-powered, every single fault safe-side; 5 NOTE (2 for firmware)** |
| E6 | in session | Claude, 2026-12-09 | **done: no BLOCKER/BUG; 1 RISK (interlock can fail silently; T3 finds it), 4 NOTE** |
| E7 | in session | Claude, 2026-12-09 | **done: 1 BUG fixed (D4 to S5MC, owner); 6 NOTE; corrects E2's after-pulse paragraph** |
| E8 | in session | Claude, 2026-12-09 | **done: no BLOCKER/BUG for rev A; 5 NOTE, all for the collar's coated design (IEC numbers INF)** |
| E9 | in session | Claude, 2026-12-09 | **done: no BLOCKER/BUG; 4 NOTE (D4's freewheel loop crosses the board; HIT not Kelvin)** |
| E10 | in session | Claude, 2026-12-09 | **done: no BLOCKER/BUG; all 85 parts stress-checked to -40 °C; Q8 I²t row corrected (3.9 A²s), F1 and D4 rows added** |
| E11 | in session | Claude, 2026-12-09 | **done: 1 BUG fixed (no bench interlock test: T9 added); 3 doc lines corrected** |
| E12 | in session | Claude, 2026-12-09 | **done: the hardware enforces the energy cap, edge-only firing, the interlock and the battery-loss dump; timing and cue rules are firmware's** |

## E1 result: whole circuit, theory pass (Claude, in session, 2026-12-09, commit after `d414661`)
**Verdict: no BLOCKER or BUG.** Each block (B1-B11) does what its reason in `gen/gen_sch.py` says, and the four safe
states hold from the circuit alone. Four findings, worst first. Arithmetic shown; datasheets in `datasheets/`.
Nothing was powered; the parts-stage findings P1-P17 (STATE.md) are not repeated.

| ID | Sev | Finding | Arithmetic / evidence | Proposal |
|---|---|---|---|---|
| E1-1 | RISK | **The OV cut can fail silently.** One open resistor in R6-R9 (or R10 shorted) leaves OVD at ~0 V and the cut never trips; nothing reports it. The firmware still stops at 312 V (its own VCAP divider, B6, independent: one failed resistor can't defeat both), so a *second* fault (firmware or VCAP sense) is needed to go higher; then the TVS pair holds the store at 400-442 V. | 0.5 × 18.5 µF (16.8 µF +10 %) × 442² = **1.81 J** worst case, against the 1 J design cap (#113) and IEC 60335-2-76's 5 J. Bring-up T4★ (`../archive/rev-a/bringup-a.md`) proves the cut once per board, never again in the field. | Accept for rev A (bench). For the collar: a firmware self-test is not possible without charging past the target; a hardware option is two OV comparators on two dividers (OR into Q3). Owner's call when the collar layout starts. |
| E1-2 | RISK (known) | **Charge time against the 3 s firmware timeout.** `sim/out/charger.json` times are for 0.33 J on 6.8 µF; charge time scales with C (dt = C·V·dV/P(V), P independent of C), so 16.8 µF is ×2.47. | 3.6 V cell (the 15 % pulse floor): 0.81 s × 2.47 = 2.0 s, +10 % C = 2.2 s (27 % margin). 3.0 V: 1.10 × 2.47 × 1.1 = **3.0 s = the timeout**. Cold cell sag not modelled. Already in STATE.md (`CHARGE_TIMEOUT_MS`). | Re-run `sim/charger.py` at 16.8 µF and -40 °C cell resistance before the collar firmware sets the timeout; on the bench, T4 records the real time. |
| E1-3 | NOTE | **A hung CPU with the ARM PWM still running holds the store charged.** The nRF PWM peripheral runs without the CPU. The charger then stops at the OV cut (≤ 345 V), CHG_SLOW keeps the dump off, CHG_FAST blocks FIRE: no pulse is possible, but the store stays charged until a reset. | B4/B5: dump needs ARM to stop for ~0.14 s (below). | Collar firmware: a watchdog, and confirm a watchdog reset stops the PWM (nRF52840: peripherals reset with the CPU, INF from the reference manual's reset behaviour; check on the board). |
| E1-4 | NOTE | **A FIRE glitch inside the ~0.14 s after ARM stops fires once.** E.g. an MCU reset whose GPIO toggles high at boot. Outside that window the store is dumped and the interlock is open on nothing. | Window below. The pulse it fires is the one about to be fired anyway (ARM only runs to charge for a pulse). | None for rev A. Collar: keep FIRE low through boot (pull-down R28 already; check the pin's reset state). |

**TK5, the safe states, from the circuit alone:**
| Claim | Holds? | How |
|---|---|---|
| ARM idle = no charge | yes | C4 AC-couples ARM: a held level, high or low, gives no gate edges (B2) |
| ARM stops or battery lost = dump | yes | Q4's gate is fed from the store itself (4 × 2.49 MΩ), so the dump needs no battery; it waits only for CHG_SLOW to fall |
| OV cut stops the charger | yes, unless E1-1 | U2 on VBAT trips at 322-345 V, Q3 pulls the buffer input low |
| FIRE only after ARM stops | yes | Q6 holds FT low while CHG_FAST is up (P3 fix, R290) |

**The FIRE window (TK2/TK5):** after ARM stops, CHG_FAST (C8 10 nF × R14 100 kΩ = 1 ms) falls from ~1.6 V to Q6's
~0.5 V in ~1.2 ms: FIRE is accepted from then. CHG_SLOW (C9 1 µF × R15 220 kΩ = 0.22 s) holds Q5, and so the dump,
until it falls from ~1.4 V (CHG_FAST minus D8) to Q5's ~0.5-0.65 V: 0.22 × ln(1.4/0.5) = 0.23 s at 25 °C;
0.187 s (C9 -15 % cold) × ln(1.4/0.65) = **0.14 s at -40 °C**, plus ~10 ms for C10 × 10 MΩ to lift Q4's gate. The
firmware fires at `ARM_OFF_SETTLE_MS` = 80 ms (`firmware/common/include/op/limits.hpp:77`): inside, ~60 ms margin cold.
INF: Q5's release voltage at µA collector current is estimated, not from the MMBT3904 datasheet curves.

**TK3, energy:**
| Case | Voltage | Energy (16.8 µF -10 % … +10 %) |
|---|---|---|
| Firmware target | 312 V | 0.74 … 0.90 J |
| OV cut (hardware cap, any firmware fault) | 322-345 V | 0.78 … **1.10 J** (owner accepted 2026-12-09, #113) |
| TVS ceiling (OV cut and firmware both failed) | 400-442 V | 1.21 … **1.81 J** |
Where it goes: on a pulse, ~0.45 J into 500 Ω (sim, a research assumption), the rest in T2, Q8, D4 and R35; on a dump,
all of it in R16/R17 (≤ 0.55 J each; peak 345²/20 kΩ = 6 W shared, τ 0.34 s: E5 checks the pulse rating).

**TK6, hidden assumptions no document states:** the collar MCU holds FIRE low through reset (E1-4); a watchdog stops
the ARM PWM (E1-3); the cell can deliver ~1 A peaks at -40 °C without browning out the MCU (C3 is sized at 25 °C);
T2's primary inductance and leakage, which set Q8's di/dt (E2/E7: the board is only safe with a T2 that limits it).

**TK7, what matters most next:** E3 (the energy cap, E1-1 is its open question), E2 (Q8 di/dt depends on T2), E5 (dump
resistor pulse rating), then E7 (T2 assumptions, since any transformer may go on the pads for a first test).

## E2 result: fire stage, SCR Q8 (Claude, in session, 2026-12-09)
**Verdict: Q8 is adequate with the T2 the sims assume; one documentation BUG (fixed), one RISK that the "any
transformer on the pads" bench plan makes live.** BT151D figures from `datasheets/C967628_BT151D.pdf` (FUXINSEMI):
VDRM 600 V, ITSM 95 A (10 ms), I²t 45 A²s, dIT/dt 50 A/µs at IG = 2 × IGT, IGT ≤ 10 mA, VGT ≤ 1.3 V, IL ≤ 50 mA,
dVD/dt ≥ 200 V/µs (gate open, 125 °C), Tj -40..125 °C.

| ID | Sev | Finding | Arithmetic / evidence | Proposal |
|---|---|---|---|---|
| E2-1 | ~~BUG~~ fixed 2026-12-09 | **STATE.md said "D = board A with a jumper in place of T2".** A jumper across P1-P2 is a dead short of the store through Q8. | Wiring ~0.5 µH: peak √(16.8 µF / 0.5 µH) × 312 V ≈ **1.8 kA**, di/dt 312 V / 0.5 µH ≈ 620 A/µs against 50 A/µs: Q8 and R35 (2 mΩ, 10 A-class part) fail | Corrected in STATE.md: D = electrode 1 on P1 through ≥ 7 µH, electrode 2 on P2 |
| E2-2 | RISK | **di/dt is set by T2, which is off the board.** Turn-on current rises at V / L_series, L_series = T2 leakage (secondary loaded) + wiring. The board has no di/dt inductor of its own. | ≤ 50 A/µs needs L ≥ 345 V / 50 = **6.9 µH** at the OV cut, 442 / 50 = 8.8 µH at the TVS ceiling. The sim's candidate assumes 12 µH (`sim/system.py` XFMRC): 29 A/µs at 345 V. An ignition coil's or a fence-energiser transformer's leakage is unknown until measured | Bench rule for any stand-in transformer: measure its primary inductance with the secondary shorted (that is the leakage); under 7 µH, put an inductor ≥ 7 µH, ≥ 250 A peak-rated or air-cored, in series with P1. Written into STATE.md with E2-1 |
| E2-3 | NOTE | **Peak current 213-245 A against ITSM 95 A.** ITSM is for a 10 ms half sine; the pulse is ~45 µs. | Pulse width: π√(L·C) = π√(12 µH × 16.8 µF) = 45 µs. I²t of a half sine: I²·tp/2 = 245² × 45 µs / 2 = **1.4 A²s** against 45 A²s (3 %). The datasheet's ITSM-vs-tp curve (image) wasn't read; very short pulses are limited by turn-on spreading, which the di/dt rule covers | None if E2-2 holds |
| E2-4 | NOTE | **R35 lifts the cathode during the pulse.** 245 A × 2 mΩ = 0.49 V, plus trace inductance (~5 nH × 29 A/µs = 0.15 V, INF). | Cold gate drive with a 3.3 V cell: TRIG ≈ 3.3 - 0.1 - 0.85 = 2.35 V; at the current peak (2.35 - 0.64 - 1.3) / 22 Ω ≈ 19 mA. By then Q8 has latched (IL 50 mA is passed in well under 1 µs); the 2 × IGT turn-on condition applies in the first µs, when the cathode hasn't moved | None |
| E2-5 | NOTE | **Faults on Q8.** Shorted: the store can't charge (T1 → D3 → T2 primary → Q8 → GND), firmware `STIM_FAULT_NO_RISE` at 0.3 s. Open: no pulse, `STIM_MISFIRE`, then the dump. Gate-cathode short (C13): same as open. R33 open: dVD/dt sensitivity up; the store charges at ~312 V / 2 s = 0.00016 V/µs, so no false trigger from charging. All safe | `firmware/common/src/stim.cpp` | None |

**After the pulse:** ~~the primary current reverses at the half period and Q8 turns off (current below IH).~~ Wrong, corrected in E7: D4 holds the store at 0 V and the current freewheels through D4 and Q8 for 0.16-0.24 ms (24 ms with open electrodes). D4 stops the
store going negative. The magnetising current (Lm ~2 mH) then rings the anode; dv/dt there depends on T2's winding
capacitance, unknown. A re-trigger would only discharge what is left in the store (residual, not a second full
pulse). Left to E7 (T2 interface).

## E3 result: store, OV cut and the energy ceiling (Claude, in session, 2026-12-09)
> **Correction, 2026-12-10:** the figures below use the 16.8 µF store. At 15 µF (#121): worst single fault 0.98 J (was 1.10-1.11 J), TVS double fault 1.61 J with +10 % (was 1.81 J), 1.47 J nominal. See `docs/electrical-math-workbook.md` §1.

**Verdict: the hardware energy cap holds under any single fault (1.10 J), no BLOCKER or BUG. One new RISK for the
collar firmware: the margin between the firmware's 312 V stop and the OV cut's low end is smaller than the error in
the firmware's own reading.** The store parts' ratings were settled in the parts stage (P6 C6B dv/dt unknown, owner
kept it; P12 cut range; `checks/stress.py` rows C6, C6B, D5, D6) and aren't repeated.

| ID | Sev | Finding | Arithmetic / evidence | Proposal |
|---|---|---|---|---|
| E3-1 | RISK | **The firmware's 312 V can be the OV cut's 322 V.** P12 kept the cut's low end (322 V) above the target (312 V), a 3.2 % gap, assuming the firmware reads the store exactly. It reads it through its own divider and the MCU's ADC. If a board reads low, the cut stops the charger before the reading reaches 312 V and every pulse ends in `STIM_FAULT_TIMEOUT`. | Reading error, worst case: divider ratio ±2 % (four 2.74 MΩ 1 % over 82.5 kΩ 1 %), temperature ±1.3 % (±100 ppm/°C differential × 65 °C, INF: RC1206 datasheet class), nRF52840 SAADC gain error ±3 % (**INF**, from memory of the nRF52 product spec, check it): **±6.3 %** worst, ±3.4 % RSS. Reading 3.4 % low = 323 V real: at or past the cut's 322 V. | Per board, once: bring-up T4★ already runs the charger into the cut and records VCAP there (`../archive/rev-a/bringup-a.md`). Store that reading on the collar and set the target a fixed 4 % under it (312 V nominal). The firmware then calibrates against the cut itself; no tighter parts needed. Collar firmware item, nothing on board A changes. |
| E3-2 | NOTE | **Temperature drift is not in the 322-345 V cut range.** | Chain TCR ±100 ppm/°C (INF, class) × 65 °C = ±0.65 % → **~320-347 V**; 0.5 × 18.5 µF × 347² = **1.11 J** (was 1.10). | Update the range in P12 when the collar's resistors are picked |
| E3-3 | NOTE | **The cut acts fast enough; the charger then regulates at it.** | TP2021 propagation 13 µs (datasheet p.1). Per charger cycle ½·L·I² ≈ ½ × 6 µH (INF) × 0.8² ≈ 2 µJ; ~7 cycles at 500 kHz in 13 µs = 13 µJ → ΔV = E/(C·V) = 13 µJ / (16.8 µF × 333 V) ≈ 2 mV. Hysteresis 3-7 mV at OVD × 267 = 0.8-1.9 V at the store: the charger toggles in that band while ARM runs | None |
| E3-4 | NOTE | **TVS pair stays above the cut, cold too.** | VBR 200-221 V each at 25 °C; TC ~+0.1 %/°C (INF, class): -40 °C → 187 V min each, **374 V** pair, above 347 V. Stand-off 180 V each against 172.5 V at the cut (even sharing) and 156 V at the 312 V target. Unequal leakage could push one past its stand-off at the cut: it then leaks µA-mA, draining a little. Only reached if the firmware already failed | None |

**The energy cap, single faults:**
| Fault | What stops the charge | Worst stored energy |
|---|---|---|
| none | firmware at 312 V | 0.90 J |
| firmware (any) | OV cut, 322-347 V | **1.11 J** |
| R6-R9 open, R10 short, U2 output stuck low, R12 open, Q3 open (the OV path, silent: E1-1) | firmware at 312 V | 0.90 J |
| R10 open, U2 output stuck high, Q3 shorted | nothing charges: `STIM_FAULT_NO_RISE` | 0 |
| D5 or D6 shorted | the other TVS clamps at 187-221 V: firmware timeout | 0.45 J |
| C6 or C6B open | less capacitance | less |
| firmware **and** the OV path (double) | TVS 374-442 V | 1.81 J (under IEC's 5 J) |

So the core rule ("a hardware energy cap firmware cannot exceed") holds at 1.11 J for any single fault; the TVS pair is
the backstop for a double fault. With the OV path failed and the firmware running away, the TVS pair takes the
charger's ~1 W continuously (INF from the sim's charger power): SMB parts take that for the 3 s timeout, not forever.

## E4 result: charger, Q1, T1 and the current cut (Claude, in session, 2026-12-09)
**Verdict: the charger works as designed with a stiff ARM pin; one RISK needs a circuit choice from the owner (no fuse:
a shorted Q1 puts ~6 W into R3 with nothing to stop it), one needs a firmware setting (ARM pin drive).**
T1 (TDK ATB322524-0110, `datasheets/C249001_*`): 7.0 µH ±20 %, leakage ≤ 0.4 µH, 0.7 A rms, primary DCR ≤ 0.5 Ω,
-40..85 °C; inductance vs DC bias (p.2, read as an image): **5.65 µH at 0.8 A, 5.35 µH at 1.0 A, 2.9 µH at 1.5 A**,
a soft roll-off with no hard saturation. Q1 (HL2310A): 60 V, VGS(th) 0.9-2.0 V, RDS(on) ≤ 125 mΩ at 4.5 V (no 3 V
figure), IDM 10 A.

| ID | Sev | Finding | Arithmetic / evidence | Proposal |
|---|---|---|---|---|
| E4-1 | RISK (owner's choice) | **No fuse on VBAT. A shorted Q1 (or T1 primary to drain) puts T1 and R3 straight across the cell;** the current cut works by turning Q1 off, so it can't help, and no firmware action stops it. | 4.2 V / (R3 0.75 + T1 DCR ≤ 0.5 + Q1 short ~0.1 + cell and its protection ~0.15 Ω) ≈ **2.8 A**: R3 (1206, ~0.25 W class) takes 2.8² × 0.75 = **5.9 W** until it burns open; T1 up to 3.9 W in a 3.2 × 2.5 mm part. A cell protection circuit typically trips at 3-5 A or more (INF), so it may not. On a collar: a burnt board under the cover, not a shock hazard | **DONE 2026-12-09 (owner: "Add a ~1 A fuse"):** F1 Littelfuse 0466001.NRHF (C151135), 1 A fast, 0.075 Ω cold, opens ≤ 5 s at 2 A and ≤ 0.2 s at 3 A, -55..90 °C (datasheet). It feeds only the charger branch (new net VBAT_T1: T1, C1, C2, C5/R5), after C3, so the logic and the OV cut keep their supply. Cost: 75 mV at the 1 A peak (adds a little to E1-2). Board regenerated: 0 DRC errors, 0 unconnected; stress row added (0.50 A rms against 0.75 A, the 75 % rule) |
| E4-2 | RISK (firmware setting) | **The charger needs a stiff ARM pin.** `sim/charger.py` drives ARM from an ideal source. With the pin's own resistance added and U1 modelled with hysteresis (VT+ 1.75 V, VT- 0.9 V, INF from DS35124's range), one turn-on per ARM pulse holds from 1 Ω to 300 Ω; **at 600 Ω (3.0-3.7 V cell) the charger doesn't switch at all**. Without the hysteresis the same model double-pulses from 50 Ω up, so the real 74LVC1G17's hysteresis matters. | Run 2026-12-09 (`ngspice`, cases 3.0 V/300 V, 3.7 V/150 V, 4.2 V/50 V × 1-600 Ω; script in the session scratchpad, numbers here). Peak current stays ≤ 1.14 A in every case (the cut holds). nRF52840 standard drive ~ 1 kΩ-class, high drive ~ 50-80 Ω (**INF**, from memory of the product spec's VOH at 0.5 / 5 mA: check) | Collar firmware: ARM pin in high drive (nRF `H0H1`). Bench: the ESP32's default drive is strong (INF). Add the pin resistance and hysteresis to `sim/charger.py` when it is next touched |
| E4-3 | NOTE | **T1 at the cold cut.** Q2's VBE ≈ 0.6 V at 25 °C, ~0.73 V at -40 °C (-2 mV/°C), so the cut is 0.8 A warm, **~1.0 A cold**, ~0.7 A at +60 °C | 5.35 µH at 1.0 A (-24 %), -20 % tolerance → 4.3 µH: still no hard saturation (the curve's knee is past 1.2 A). rms at 500 kHz, cold: t_on = 5.35 µH × 1 A / 3.6 V = 1.5 µs, D ≈ 0.74, I_rms = 1 × √(0.74/3) = 0.50 A against 0.7 A | None |
| E4-4 | NOTE | **Q1 gate at a 3.0 V cell.** VGS = VBAT (U1 on VBAT) = 3.0 V against VGS(th) ≤ 2.0 V (25 °C, +~0.2 V cold, INF): 0.8 V overdrive at 0.8-1 A. RDS(on) isn't specified below 4.5 V; even at an assumed 0.4 Ω, 0.4 V lost out of 3.0 V (plus R3's 0.6 V at the cut) slows the ramp and adds to E1-2's charge time | Firmware pulses only above 15 % (~3.6 V, INF) | None |
| E4-5 | NOTE | **ARM held high or low:** no switching after the first edge (`sim/charger.py` dc mode: < 50 mW). **ARM at the wrong rate** (`fast` mode, 300 kHz at 0 V): peak current 1.0 A, bounded by the cut. Leakage spike: P10 (Q1 36.5-39.3 V, 45 V at the fault ceiling, of 60 V) | sim | None |

## E5 result: dump and bleed (Claude, in session, 2026-12-09)
**Verdict: no BLOCKER or BUG. The dump is self-powered from the store (it works with the battery unplugged), every single
fault in it fails to a safe side (stuck on: the charge times out; stuck off: the bleed chains take the store under 60 V in
about a minute, with D20 lit). 2 NOTE for firmware.**
Q4 BSS127S (`datasheets/C154890_*`): 600 V, VGSS ±20 V, ID 70 mA (40 mA at 70 °C), IDM 0.16 A, VGS(th) 3-4.5 V,
RDS(on) ≤ 190 Ω at 5 V / 16 mA, Qgd 0.50 nC. Dump R16 + R17 = 20 kΩ against C6 + C6B 16.8 µF: τ = 0.336 s.

| ID | Sev | Finding | Arithmetic / evidence | Proposal |
|---|---|---|---|---|
| E5-1 | NOTE (good) | **The dump needs no battery.** Q5 holds DG low only while CHG_SLOW is up; with the cell gone CHG_SLOW decays, Q5 lets go and R18-R21 (9.96 MΩ from the store) lift Q4's gate | DG ramps at 31 µA / C10 1 nF ≈ 31 V/ms (at 312 V), clamped at 15 V by D9: Vth in ~0.1 ms, far over the 4.5 V max | None |
| E5-2 | NOTE | **Q4 stays well inside its ratings.** VDS ≤ 345 V (442 V at the TVS fault ceiling) of 600 V. ID at dump start 345 V / 20 kΩ = 17 mA (22 mA at 442 V) of 40 mA hot. On: 17 mA × 190 Ω = 3.3 V, 55 mW. Turn-on through the linear region: Miller plateau Qgd 0.5 nC / 31 µA ≈ 16 µs at up to (345/2)² / 20 kΩ = 1.5 W: ~50 µJ. Turns off when the store is ~ Vth (≤ 4.5 V): 0.17 mJ left | datasheet; arithmetic | None |
| E5-3 | NOTE | **R16/R17 pulse load.** 1.0 J at 345 V, 0.5 J each; peak 3.0 W each decaying with τ/2 = 0.17 s, against 2 W continuous. Adiabatic, a 2512 (alumina ~12 mm³, ~0.036 J/K, INF) rises ~14 K. Voltage each: 172 V normal, 221 V at 442 V, of 300 V working | arithmetic; **HP12 datasheet (C2765765, read 2026-12-09): short-time overload = 2.5 × rated voltage (√(2 W × 10 kΩ) = 141 V → 354 V, under the 500 V max overload) for 5 s: 12.5 W, 62 J.** The dump is 3 W peak, 0.5 J | None: confirmed |
| E5-4 | NOTE | **Single faults in the dump, all fail safe-side.** Q4 / R16+R17 short or Q5 open: the dump runs while charging, the store stalls where V²/20 kΩ meets the charger's ~1.3 W (~160 V, INF) and the firmware's 3 s timeout ends it; R17 then takes ~0.65 W, under 2 W. R16 short alone: 34 mA (44 mA at 442 V, a little over the 40 mA hot rating, a short event), 12 W peak in R17 for ~0.1 s, ~28 K adiabatic. **Q4 / R16 / R17 / C10 open or D9 / Q5 short: no dump; the bleed is the dividers in parallel** (OV 11.0 MΩ, VCAP 11.0 MΩ, gate feed 9.96 MΩ, lamp 4.0 MΩ → 1.88 MΩ, τ 32 s): 345 V to 60 V in 55 s, to 30 V in 77 s, D20 lit throughout. D9 open: DG goes past VGSS ±20 V and Q4's gate fails (unknown which way: one of the two cases above) | arithmetic | None in hardware |
| E5-5 | NOTE (firmware) | **Two firmware checks the dump makes possible.** (a) After an abort, read VCAP at 1.5 s (≈ 4.5 τ: ~3.8 V if the dump works); above ~20 V store means the dump has failed: fault, no new charge, say so in the log. (b) ARM must be a hardware PWM that never pauses: a gap longer than ~0.1 s mid-charge lets CHG_SLOW fall and starts the dump against the charger (E1 timing) | E1; arithmetic | Recorded for the collar firmware (not built here) |

## E6 result: ARM detect and FIRE interlock (Claude, in session, 2026-12-09)
**Verdict: no BLOCKER or BUG. One RISK: the interlock can fail silently (Q6, R30 or C8 side), and nothing but bench test T3
finds it; a firmware that fires only after ARM has stopped (as it does) keeps that to a second layer. A dead pump is not
silent: it also drops the dump hold-off, so the charge stalls and times out.** Evidence used: `sim/system.py` T3 (FIRE
during charging: secondary peak < 0.1 A, store keeps rising), T6 (3 charge-fire cycles, 3 pulses), `sim/interlock_fix.cir`
(Q6 holds FT against the FIRE edge through R290 at -40 °C), E1's window (interlock clears ~1.2 ms after ARM stops, dump
starts ≥ ~140 ms after).

| ID | Sev | Finding | Arithmetic / evidence | Proposal |
|---|---|---|---|---|
| E6-1 | RISK | **The interlock can fail silently.** Q6 open, R30 open, or CHG_FAST held low on its own branch (C8 short) remove the "no FIRE while charging" block, while the pump, CHG_SLOW and the dump hold-off keep working, so charging looks normal. A FIRE during charge then fires the store at whatever it holds (≤ the 1.11 J cap), and the charger running on into a conducting SCR can hold it latched: the T8 case (SCR stuck on), which the firmware catches by the store failing to rise. It takes this fault **and** a FIRE during charge (a firmware bug or a glitch) to matter | sim T3 shows the block works when fitted; the fault cases by reading the circuit | Bring-up: ~~T3 on every board (already in the plan)~~ the bench plan had no such test (its T3 is ARM held level; the sim's T3 was meant): **T9 added to `../archive/rev-a/bringup-a.md` (E11-3)**. Collar: keep the firmware rule "FIRE only ≥ 80 ms after ARM stops", so the interlock stays a second layer. No self-test proposed (it would need a real fire) |
| E6-2 | NOTE (good) | **A dead pump is visible.** R13, C7 or D7 open: CHG_FAST and CHG_SLOW both stay low, so Q5 lets the dump run during charging: the store stalls (~160 V, E5-4) and the firmware's 3 s timeout ends it as a fault. D8 open: same through CHG_SLOW. D8 short: C9 loads CHG_FAST, its decay stretches to ~70 ms (1.01 µF × 69 kΩ), so the interlock may still block a FIRE at 80 ms: no pulse, a firmware fault, safe side | arithmetic | None |
| E6-3 | NOTE | **FIRE twice or late.** C12 passes edges only: a held FIRE gives one ~120 µs pulse, a bouncing FIRE gives one per rising edge, but the first empties the store and ARM is off, so the second fires nothing. FIRE later than ~140 ms after ARM stops meets a store the dump has started to drain: a weaker pulse, never a stronger one. Glitch on FIRE inside the window: E1-4 | arithmetic; E1 | None |
| E6-4 | NOTE (adds to E4-2) | **The ARM pin also feeds the pump**: R13 1 kΩ into C7 (3.3 mA peak), plus C4's edge current into R1 2.2 kΩ (1.5 mA). ~5 mA peak per edge: an nRF52840 pin in standard drive (~0.5 mA class, INF) can't hold the edge; high drive (~5 mA at 0.4 V, INF) can. Same proposal as E4-2: ARM on a high-drive pin | arithmetic; INF figures to check against the nRF52840 product spec | Firmware: ARM in high drive (E4-2) |
| E6-5 | NOTE | **Q6's hold at -40 °C.** Base ~25 µA (R30 33 kΩ from CHG_FAST 1.57 V); the FIRE edge through R290 10 kΩ pushes ≤ 330 µA into FT: Q6 needs hFE ≥ 13 at -40 °C and µA collector current. MMBT3904 hFE ≥ 40 at 0.1 mA, 25 °C (datasheet class figure, INF); cold roughly halves it: ~20, a 1.5× margin. `interlock_fix.cir` passed with the model's hFE | arithmetic; sim | Bench T3 in the freezer run (already listed) |

## E7 result: output, transformer interface and HIT sense (Claude, in session, 2026-12-09)
**Verdict: one BUG, fixed with the owner (D4 was a 1 A diode carrying the whole freewheel current); no BLOCKER. It also
corrects E2's "after the pulse" paragraph: with D4 across the store the primary current doesn't reverse. It freewheels
through D4 and Q8 and decays, so Q8 conducts for 0.16-0.24 ms, not 45 µs, and with open electrodes for ~24 ms.**
Sim: `sim/system.py --variant XFMRC` (16.8 µF, 12 µH, T2 as 2 mH / 1:40, k 0.99975, all assumed), a probe on D4, T1
sequence (charge, FIRE), loads 400 Ω, 25 Ω and open (1 MΩ). Max step 20 µs, so the peaks are approximate. Script in the
session scratchpad, numbers here.

| Load | Q8 peak | Q8 I²t | D4 peak | D4 I²t | Q8 conducts | Store minimum |
|---|---|---|---|---|---|---|
| 400 Ω | 250 A | 1.80 A²s | 188 A | 0.58 A²s | 159 µs | -19 V (the diode model's 0.1 Ω) |
| 25 Ω (wet) | 296 A | 3.43 A²s | 262 A | 1.93 A²s | 241 µs | -27 V |
| open | 28 A | 3.92 A²s | 28 A | 3.66 A²s | **~24 ms** | -3 V |

| ID | Sev | Finding | Arithmetic / evidence | Proposal |
|---|---|---|---|---|
| E7-1 | ~~BUG~~ **fixed 2026-12-09 (owner: "Swap to S5MC")** | **D4 (US1M, 1 A, 30 A surge) carries the freewheel current after every pulse**: up to 262 A, and with open electrodes (the common case: no skin contact) 28 A for ~24 ms, 3.7 A²s, the US1M's whole 8.3 ms surge rating (30² × 8.3 ms / 2) | sim above | **Done:** D4 = S5MC (hongjiacheng, C18199106, JLC preferred): 1 kV, 5 A, 150 A surge (~93 A²s), -55..150 °C (datasheet). SMC footprint; D4-D6 moved down 1.5 mm to clear the SB trace (2.5 mm); board regenerated, 0 DRC errors. Slow recovery doesn't matter: the current decays to zero, it is never forced off |
| E7-2 | NOTE (corrects E2) | **Q8 at 3.9 A²s, not 1.4.** E2-3 assumed a 45 µs half sine; the freewheel tail more than doubles it. Still 9 % of the BT151D's 45 A²s. 24 ms at 28 A with open electrodes is a long conduction for an SCR rated 12 A rms; I²t says fine, temperature per pulse small (INF) | sim | None; bench: scope Q8's current with electrodes open |
| E7-3 | NOTE | **Open electrodes put the whole store into T2's magnetising inductance** (sim: 28 A = 312 V × √(16.8 µF / 2 mH)) and then into D4, Q8 and T2's winding as heat. A real core that saturates (as fence-energiser cores do, `sim/xfmr_sat.py`) lets that current rise further. The sim's 2 mH is an assumption | arithmetic; sim | Bench: measure T2's magnetising inductance and scope D4's current, electrodes open. Firmware hard limits (pulses per event and day) already bound how often this happens |
| E7-4 | NOTE | **The TVS pair also conducts the freewheel.** With the store driven negative, D5 and D6 are forward biased in series across it, in parallel with D4. The sim models only D4 and one TVS lump. S5MC's lower drop should take most of it; unmeasured (INF) | reading the circuit | Bench: when scoping D4, check the TVS pair stays cool after a burst |
| E7-5 | NOTE | **D4's feed trace (0.8 mm, 1 oz) takes the same I²t.** Onderdonk: 0.028 mm² (55 cmil) fuses at ~65 A²s; 3.7 A²s gives ~25 K rise per pulse | arithmetic (Onderdonk) | None |
| E7-6 | NOTE | **The secondary is ground-referenced, not isolated.** S2 returns through R36 to GND; electrode 2 lands on GND through R40. Electrode 1 sits at ~20 kV+ to the collar's own ground in open air. A flashover from electrode 1 to anything on the collar's ground returns through R36 and reads as a HIT: HIT can't tell an animal from an arc to the collar | reading the circuit; E1's 21-24 kV open-air figure | For E8 (insulation): keep electrode 1's lead and the collar's ground apart; firmware: treat HIT as "current flowed", not "animal touched" |
| E7-7 | NOTE | **HIT has a floor.** R36 0.1 Ω: a secondary peak needs ~3 A before D10 (BAT54, ~0.3 V at a few mA) charges C14 at all; 6.5 A gives ~0.3 V on HIT. A light, dry contact may read as zero, the same as open. BAT54's drop moves -2 mV/°C (INF), so the cold reading is lower. T2 wired backwards (S2 swinging negative) reads zero on every pulse | arithmetic | Calibrate the HIT threshold on the bench (bring-up) and treat it as yes/no; silkscreen already marks S2. Collar: a larger shunt (0.5 Ω, as the sim once had) if HIT needs to grade contact |

## E8 result: insulation and spacing (Claude, in session, 2026-12-09)
**Verdict: no BLOCKER or BUG for rev A (bench, dry indoor air, uncoated, REQUIREMENTS.md "Sealing", owner). The board's
rules follow IPC-2221B B2 (uncoated, ≤ 3050 m) at the normal 345 V ceiling. Three places fall short of a stricter
reading, all for the collar design to settle, where conformal coating in a sealed box (owner, CHOSEN) changes the
numbers.** Standard figures below are from memory of the tables (**INF**); `STATE.md` already says the B2 transcription
is to be confirmed against the standard. Region altitude ~800-1200 m (Texas panhandle to Midland, INF): under IPC's
3050 m and IEC 60664-1's 2000 m, so no altitude correction.

| ID | Sev | Finding | Arithmetic / evidence | Proposal |
|---|---|---|---|---|
| E8-1 | NOTE | **MV1 nodes at the TVS ceiling sit in the next IPC band.** MV1 (first tap of each 4-resistor chain, ¾ of the store): 259 V at 345 V (B2 band 251-300 V: 1.25 mm, the rule) but **331 V at 442 V** (band 301-500 V: 2.5 mm). The rule MV1-LV / MV1-PWR is 1.25 mm. 442 V needs the OV cut failed (E1-1: it can fail silently) | IPC-2221B Table 6-1 B2 (INF transcription) | Rev A: none (dry bench; 1.25 mm of clean air holds well over 1 kV). Collar: size MV1 for 442 V, or the coated column B4 (0.8 mm at 301-500 V) covers it |
| E8-2 | NOTE | **IEC 60664-1 creepage asks more than IPC for the uncoated HV-LV gap.** Working 345 V, pollution degree 2, FR-4 (material group IIIb): ~3.5 mm (interpolating 3.2 mm at 320 V and 4.0 mm at 400 V, INF); pollution degree 3 (outdoor, condensation): ~5.5 mm. The board has 2.5 mm. IEC 60335-2-76 (energisers) builds on these tables | INF table values | Rev A: none (indoor, dry). Collar: coating per IEC 60664-3 and the sealed box make it PD1 under the coat; design the collar's HV gaps to the coated numbers and add slots where a gap is short |
| E8-3 | NOTE | **Gaps inside parts that the board, not the maker, provides.** The parts are rated, but the bare PCB between their pads is ours: T1 secondary to primary pads 0.78 mm edge to edge at up to ~345 V; Q4 drain (DMPD, up to 345 V) to gate/source pads ~0.6 mm (SOT-23); D3 pads 1.5 mm at ~390 V reverse. B2 would want 2.5 mm. Camera flash boards run ~330 V across T1-class gaps uncoated, so it is common practice, not a rating (INF) | footprint pad positions from `board/stimulus_a.kicad_pcb`, measured with pcbnew | Collar: coat these parts and keep flux residue off (wash after assembly). Rev A: none |
| E8-4 | NOTE | **HV copper reaches 2.15 mm from the board edge** (D3 pad 1, top edge; the "edge" rule is 0.5 mm for every class). The edge is where hands and the bench are | pcbnew bounding boxes (conservative) | Rev A: hold the board by the left edge (LV connectors); the DANGER silkscreen is there. Collar: HV ≥ 2.5 mm from the edge and the box wall |
| E8-5 | NOTE | **kV never lands on the board, by design** (T2's hot lead goes straight to electrode 1; P1/P2/S2 at 10 mm pitch). What the board can't control: T2's own primary-to-secondary insulation (a breakdown puts the kV winding onto P1/P2 and the store; the TVS pair then clamps what it can) and electrode 1's lead routing to the collar's ground (E7-6) | `gen/gen_sch.py` E1/T2 notes | Collar: T2 with rated reinforced insulation primary-to-secondary, and a lead-routing rule; bench: keep electrode 1's lead in the air, away from the board |

## E9 result: ground, return currents, interference (Claude, in session, 2026-12-09)
**Verdict: no BLOCKER or BUG. The big loops are local and away from the logic, with one exception the D4 swap made
visible: D4's freewheel loop (up to 262 A) crosses the middle of the board. 4 NOTE, layout proposals for the collar.**
Pad positions from `board/stimulus_a.kicad_pcb` (pcbnew, mm from the top-left corner). Sheet resistance of 1 oz copper
~0.5 mΩ/square; F.Cu and B.Cu GND pours stitched (229 vias), so roughly half that (INF).

| Loop | Current | Path | Near the logic? |
|---|---|---|---|
| Pulse (primary) | 250-296 A, ~45 µs rise | C6/C6B GND (90.5, 16.5 / 37) → T2 P1 (66, 71) → P2 → Q8 → R35 (83, 54) → GND → C6/C6B | No: right side, x ≥ 63 |
| Freewheel | up to 262 A, 0.16-0.24 ms (24 ms open at 28 A) | R35 GND (83, 54) → GND pour → **D4 anode (47.6, 27)** → HV trunk → T2 → Q8 | Middle of the board; logic is at x ≤ 37 |
| Charger | 1 A peaks, 500 kHz | C1/C2 (31, 22-25) → T1 (36, 10) → Q1 → R3 → GND | Top left, ~10 mm loop; U1 10 mm away |
| Delivery | ~6.5 A | S2 (86, 71) → R36 (88, 66) → GND → R40 (92.5, 56) → electrode 2 | No: right edge |

| ID | Sev | Finding | Arithmetic / evidence | Proposal |
|---|---|---|---|---|
| E9-1 | NOTE | **D4's freewheel crosses the board.** D4 sits by the store's HV end (47.6, 27), its partner R35 at (83, 54): ~45 mm of GND pour carries up to 262 A. Plane spreading resistance ≈ (0.25 mΩ / π) × ln(45 mm / 1 mm) ≈ 0.3 mΩ: **~80 mV** between the ends, and a loop of ~12 cm² radiating. The OV comparator, VCAP divider and FIRE one-shot are 10-20 mm left of D4's anode: a few tens of mV of ground shift during a pulse, when none of them is being read | arithmetic | Collar layout: D4 across P1 and R35's ground, at the T2/Q8 corner, so the freewheel loop is as small as the pulse loop. Rev A: optional (a layout change, ~30 min); not done |
| E9-2 | NOTE | **HIT is not a Kelvin measurement.** D10 takes RET from R36's top; C14's ground is at (80.8, 49), R36's at (88, 60), and the primary pulse returns between them (C6B GND → R35). The ground difference adds to the 0.65 V shunt signal (tens of mV to ~0.1 V, INF). The primary current is the secondary's × ~40 plus magnetising, so most of it is a gain error a bring-up calibration absorbs | pad positions; arithmetic | Calibrate HIT on the bench (already E7-7). Collar layout: a Kelvin pair from R36's pads to D10 and C14 |
| E9-3 | NOTE | **Bench ground loops.** The pulse loop is local, so no pulse current needs the cable. A scope ground clip on the board plus the MCU on USB to the same PC makes a second ground path; its metres of lead (µH) keep the share small over ~0.2 ms, but clip the scope ground at R35's GND or C6B's GND, not at J2 | reading the layout | Bring-up doc: where to clip the scope ground (for E11) |
| E9-4 | NOTE | **On the collar: the radio and GNSS.** The core rule keeps the radio out of the cue loop, so a pulse corrupting a LoRa packet only costs a retry. GNSS matters more: fence logic uses it ("heading outward"). A pulse's field and electrode 1's kV edge can upset the receiver for a moment (INF). Charging draws 1 A peaks at 500 kHz from the cell the MCU and radio share: on a cold cell (~0.2-0.3 Ω, INF) ~0.3 V of ripple | INF | Collar firmware: don't transmit while charging; ignore GNSS fixes for ~1 s after a pulse; keep F1/C1/C2's charger branch and the MCU's supply split at C3 |

## E10 result: parts, ratings, derating, temperature (Claude, in session, 2026-12-09)
**Verdict: no BLOCKER or BUG. `checks/stress.py` covers all 85 fitted parts (51 checks over 91 parts incl. variants),
every one rated to -40 °C or below (J1 is now the CJT A1257WR, -40..105 °C, so the old -25 °C note is closed). 0 FAIL,
the same 5 RISK rows the parts stage accepted. This audit added or corrected three rows.**

| ID | Sev | Finding | Evidence | Done / proposal |
|---|---|---|---|---|
| E10-1 | NOTE (fixed) | Q8's I²t row assumed a 207 A × 15 µs half sine (0.32 A²s); the sim with the freewheel tail gives 3.43-3.92 A²s (E7-2) | sim E7 | Row corrected: 9 % of 45 A²s, still OK |
| E10-2 | NOTE (added) | New rows: F1 (63 V; 0.50 A rms against the 0.75 A derated rating, E4-1) and D4 S5MC (1 kV; freewheel I²t 3.66 of 93 A²s, E7-1) | datasheets in `datasheets/` | Done |
| E10-3 | NOTE | **The 5 standing RISK rows**, all accepted in the parts stage (STATE.md P-rows): C6B dv/dt not in its datasheet (P6); D5/D6 at 96 % of VWM (by design, P17); R16/R17 peak 3 W against 2 W continuous (E5-3: ~14 K adiabatic); Q8 di/dt 41-52 A/µs against 50 (set by T2's leakage, E2-2); R36 peak 3.9-6.4 W for ~50 µs, ~0.2 mJ | `checks/stress.py` | None new: E2-2's bench measurement of T2's leakage settles the di/dt row |
| E10-4 | NOTE | **Pin and footprint check** passes with the two new parts: `checks/jlc_rotation.py`, 85 parts measured against their EasyEDA footprints, 0 problems (F1 C151135 and D4 C18199106 fetched 2026-12-09). Lifecycle: F1 active (Digi-Key via pcbparts, 2026-12-04); D4 (hongjiacheng) not tracked by Digi-Key; S5MC is made by many houses (30 listed at JLC), so a swap is easy | check run 2026-12-09 | None |

## E11 result: the bring-up test plan, in theory (Claude, in session, 2026-12-09)
**Verdict: one BUG, fixed in the docs: no bench test checked the FIRE interlock (E6-1's pointer was wrong). Added T9. Two
stale lines corrected. The pump holds the dump off at the bench drive's 40 kHz / 7 %, so T4 can't fail a good board on
that.** For each test: can a good board fail it, can a bad board pass it? `../archive/rev-a/bringup-a.md` as of `efea309`.

| ID | Sev | Finding | Evidence | Done / proposal |
|---|---|---|---|---|
| E11-1 | NOTE (fixed) | T2 said "U2 is unpowered while ARM is idle"; U2 (TP2021) runs from VBAT since the P1-P3 fix (the same doc says so above) | `gen/gen_sch.py` U2 pin 6 = VBAT | Line corrected |
| E11-2 | NOTE (fixed) | T5's FIRE window "~5 ms to ~0.4 s" (INF). Sim with today's parts at the bench rate (40 kHz, 1.7 µs, 3.3 V): CHG_FAST 1.79 V, CHG_SLOW 1.74 V; the interlock releases ~1.1 ms after ARM stops (τ ~1 ms to ~0.6 V), the dump starts ~0.25 s after (τ 0.22 s, Q5 lets go at ~0.55 V). T5's 50 ms is inside either way | `pump_now.cir` (scratchpad): today's C8 10 nF, R14 100 k, R30 33 k, Q5 holding DG against 9.96 MΩ from 312 V: DG 0.04 V. Also 45 kHz / 3.0 V: 1.69 / 1.63 V; 500 kHz / 3.0 V: 1.99 / 1.90 V. 25 °C models | Line corrected. `sim/pump_chgf.cir` still has the pre-fix parts (R14 10 k, LM4041): update it when the sim is next touched |
| E11-3 | ~~BUG~~ **fixed** | **No bench test of the interlock.** T6 raises FIRE before ARM starts (`F`, then `t`), so it tests edge-only firing, not "no FIRE while charging". A board with Q6 or R30 open passes every test | reading T3-T8 | **T9 added:** `t`, then `F` at ~0.5 V; pass = no click, charge continues, then the dump. No sketch change (`F` toggles at any time) |
| E11-4 | NOTE (fixed) | T4★'s pass band (2.36-2.63 V) had no room for the meter's own error: a good board at the band edge could fail by a digit | arithmetic | Band now says "widened by your meter's DC accuracy" with an example |
| E11-5 | NOTE | The tests that discriminate well: T7 (dump works: 150 → 30 V in ~0.8 s against a 2 s pass; a dead dump bleeds in ~51 s, fails clearly), T8 (dump without battery, E5-1), T4★ (the OV cut, not firmware, stops the charge). T1's "~1.9 MΩ" matches E5's bleed sum (1.88 MΩ) | E5 arithmetic | None |
| E11-6 | NOTE | Not tested on this board, by the owner's scope (multimeter only): the freewheel current through D4 (E7-1), HIT calibration (E7-7), T2's leakage and di/dt (E2-2), cold behaviour. These stay open until a scope and a transformer exist | `../archive/rev-a/bringup-a.md` "Not covered" | Listed in E12 |

## E12 result: the board against the project's safety rules (Claude, in session, 2026-12-09)
**Verdict: the board enforces in hardware what a pulse stage can: an energy ceiling firmware can't pass, edge-only
firing, no fire while charging, a dump that needs no battery, a charge rate that keeps full pulses far under 1 Hz. The
rules about *when* to pulse are firmware's and the board can't check them. The open gaps are the bench measurements a
multimeter can't make.** Rules from `AGENTS.md` "Core design rules"; limits from `firmware/common/include/op/limits.hpp`.

| Rule | Enforced by | Evidence | Gap |
|---|---|---|---|
| Hardware energy cap firmware cannot exceed | **Hardware.** OV cut U2 on VBAT with its own reference, independent of firmware: 1.11 J worst case, any single fault (E3); TVS pair 1.81 J if the cut fails (E1-1), the figure the owner accepted in #113 | E1, E3; bench T4★ | The cut can fail silently (E1-1); collar proposal: two comparators |
| Far below IEC 60335-2-76: 5 J | Hardware: 1.11 J single fault, 1.81 J double | E3 | None |
| ≤ 1 Hz | **Hardware for full pulses**: a full charge takes 1.5-3 s (E1-2), and FIRE only works after ARM has stopped (interlock). Firmware: `PULSE_MIN_INTERVAL_S` = 5 | E1, E6 | Firmware could fire small partial charges faster: a firmware rule only |
| ≤ 10 ms impulse | Hardware: the delivered pulse is ~0.05-0.2 ms into a load (E7). With open electrodes Q8 conducts ~24 ms, but no current reaches an animal then | E7 sim | IEC measures into its standard load: a bench measurement, not done on rev A (E11-6) |
| The pulse is never commanded over the air | Firmware and system: the board has no radio; FIRE is a GPIO | — | Not a board property |
| Pulse only after full audio escalation, only while heading outward | Firmware (`cue.cpp`) | — | Not a board property |
| Safe state on fault, low battery, bad GPS, no valid fence | Hardware where it can: ARM or FIRE held at a level does nothing (T3, T6); losing the battery dumps the store (E5-1, T8); a dead pump stalls the charge (E6-2); every dump fault fails safe-side (E5-4). A hung CPU with the PWM still running keeps the store charged but can't fire (E1-3: watchdog) | E1, E5, E6, bench T3/T6/T8/T9 | Watchdog and the dump-failed check (E5-5) are collar firmware, not built |
| No dog-collar 433 MHz triggering; purpose-built stage | Hardware: no radio on the board; SCR capacitor discharge into a large-animal transformer | schematic | None |

## After the audit: store 10 + 5 µF (2026-12-10, #121)
C6B changed from JURCC 6.8 µF (no dv/dt or peak-current rating in its datasheet, 28 mm tall) to KNSCHA 5 µF 600 V
(C55250715, 65 V/µs = 325 A, 32 × 20 × 11 mm). Store 15 µF: 0.73 J at 312 V, 0.89 J at the 345 V worst cut, 0.98 J
with +10 % tolerance, so the single-fault figure in E3 (1.11 J) falls under 1 J. Dump τ 20 kΩ × 15 µF = 0.30 s. System
sim XFMRC (15 µF): T1-T8 pass, 0.394 J into 400 Ω, OV cut holds at 335 V; stress 4 RISK, 0 FAIL. Q8/D4 I²t figures
in E7 used 16.8 µF and stay as conservative bounds.

## Summary of E1-E12 (2026-12-09)
**No BLOCKER. Three BUGs found and fixed with the owner or in the docs; two circuit changes made with the owner's yes.**

| What changed | Why | Status |
|---|---|---|
| **F1** 1 A fuse on the charger branch (owner) | E4-1: a shorted Q1 put ~6 W into R3 with nothing to stop it | On the board, checks pass |
| **D4 = S5MC** (owner) | E7-1: the 1 A reverse clamp carried up to 262 A of freewheel current, and 28 A for 24 ms with open electrodes | On the board, checks pass |
| T9, the bench interlock test | E11-3: no bench test checked "no FIRE while charging" | In `../archive/rev-a/bringup-a.md` |
| STATE.md "D = board with a jumper" | E2-1: a jumper on P1-P2 is a 1.8 kA short | Corrected |

**Open, and who settles it:**
| Item | Settled by |
|---|---|
| E2-2 di/dt depends on T2's leakage (≥ 7 µH) | Bench, with a transformer and a scope |
| E7-3 / E7-4 freewheel current with a real T2, TVS sharing | Bench, scope |
| E7-7 / E9-2 HIT threshold and calibration | Bench |
| E1-1 silent OV-cut failure (two comparators) | Owner, for the collar design |
| E3-1 firmware's 312 V target vs the cut: calibrate per board from T4★ | Collar firmware |
| E4-2 / E6-4 ARM on a high-drive pin; E1-3 watchdog; E5-5 dump-failed check; E9-4 radio/GNSS timing | Collar firmware |
| E8 insulation numbers, E9-1 D4 placement, Kelvin HIT | The collar layout |

The independent-review plan above (one reviewer per audit, PROPOSED) is the owner's call; this series is Claude's own
pass, not that review.
