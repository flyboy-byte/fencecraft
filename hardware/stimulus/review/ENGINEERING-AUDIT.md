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
| E1 | `audit/E1-2026-12-09/` at commit of 2026-12-09 (zip adds the 47 datasheets; not in git) | — | built, **not sent**: on hold until stages 1-2 are done (owner, 2026-12-09) |
| E2-E12 | not built | — | — |
