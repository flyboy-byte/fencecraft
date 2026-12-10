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
  `parts_research.md` gives each part's facts with a URL; `docs/board-a-guide.md` gives the node voltages.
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
| E10 | Parts: ratings, derating, temperature | Every part against its datasheet: voltage, current, power and pulse ratings with margin, -40 °C rating (J1 is -25 °C, known), pinout against the footprint (`docs/pin-check-a.md`), lifecycle |
| E11 | Test plan theory | For each bring-up test: can a good board fail it, can a bad board pass it, and is every pass number derived with its tolerance stack? (Round 2 caught T4, round 3 caught T8) |
| E12 | The board against the project's safety rules | Does the board enforce what `SPEC.md` and AGENTS.md promise? (Pulse never commanded over the air; a hardware energy cap firmware can't exceed; far below IEC 60335-2-76's 5 J / 1 Hz / 10 ms; safe on fault, low battery, bad GPS.) Which of those are hardware, which firmware, and which only paper? |

## Order gate (PROPOSED, owner decides)
The order waits until every audit E1-E12 has had one independent reviewer with the datasheets, and every BLOCKER or
BUG found is fixed or accepted by the owner. This is in addition to the release gate (`checks/release.py`).

## Status
| ID | Pack | Reviewer | Result |
| --- | --- | --- | --- |
| E1 | in session (pack `audit/E1-2026-12-09/` not sent) | Claude, 2026-12-09 | **done: no BLOCKER/BUG; 2 RISK, 2 NOTE** (below) |
| E2-E12 | not built | — | — |

## E1 result: whole circuit, theory pass (Claude, in session, 2026-12-09, commit after `d414661`)
**Verdict: no BLOCKER or BUG.** Each block (B1-B11) does what its reason in `gen/gen_sch.py` says, and the four safe
states hold from the circuit alone. Four findings, worst first. Arithmetic shown; datasheets in `datasheets/`.
Nothing was powered; the parts-stage findings P1-P17 (STATE.md) are not repeated.

| ID | Sev | Finding | Arithmetic / evidence | Proposal |
|---|---|---|---|---|
| E1-1 | RISK | **The OV cut can fail silently.** One open resistor in R6-R9 (or R10 shorted) leaves OVD at ~0 V and the cut never trips; nothing reports it. The firmware still stops at 312 V (its own VCAP divider, B6, independent: one failed resistor can't defeat both), so a *second* fault (firmware or VCAP sense) is needed to go higher; then the TVS pair holds the store at 400-442 V. | 0.5 × 18.5 µF (16.8 µF +10 %) × 442² = **1.81 J** worst case, against the 1 J design cap (#113) and IEC 60335-2-76's 5 J. Bring-up T4★ (`docs/bringup-a.md`) proves the cut once per board, never again in the field. | Accept for rev A (bench). For the collar: a firmware self-test is not possible without charging past the target; a hardware option is two OV comparators on two dividers (OR into Q3). Owner's call when the collar layout starts. |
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
