# The pulse module seen from the rest of the collar (all options)

Status 2026-12-08: **reason** (Claude), from the sims and netlists; PROPOSED as a way to design the collar before an
option is chosen. Nothing here is an owner decision.

## Idea
Treat the pulse stage as a module behind a fixed boundary. If every option meets the same boundary, the enclosure,
power system and firmware can be designed now and an option fitted later (or swapped in the field).

## The boundary
| Item | Value | Source |
|---|---|---|
| Signals | VBAT, GND, ARM (wave), FIRE (edge), VCAP_ADC (0-3.3 V), HIT (peak hold), electrode return | `../pinmap.csv`, gen_sch.py |
| Energy per pulse from the cell | 0.53-0.61 J for 0.33 J stored (54-63 % overall; efficiency falls to 30-45 % near 300 V) | sim, charger.json integrated |
| Cell current while charging | **average up to 275 / 337 / 397 mA at 3.0 / 3.7 / 4.2 V; switch peaks 0.77-1.0 A** (my first estimate, 150-200 mA, was half) | sim, charger.json |
| Charge time | 0.33 J in 1.11 / 0.77 / 0.62 s at 3.0 / 3.7 / 4.2 V; longer cold | sim, charger.json |
| Electrode voltage (open air) | D 0.31 kV, B/C ~3 kV, E 5.4 kV, A/F 21-24 kV | sim |
| HV exit | D-E: on board; A/F: a lead from the off-board transformer | gen_sch.py |
| Board | 62 × 43 (D) to 62 × 143 mm (C), uncoated, unrouted | gen_pcb.py |

## What follows for the rest of the collar (reason)
- **Battery energy is not the issue.** 100 pulses a day ≈ 50 J; a 3 Ah Li-ion cell holds ~40 kJ (0.1 %). GPS dominates.
- **Peak current and cold are.** The charger draws 0.3-0.4 A on average, with ~1 A switching peaks, from the cell that also runs GPS and LoRa. At -40 °C a
  Li-ion cell's internal resistance rises several-fold: charging during a LoRa transmit risks a brownout. Firmware
  should never charge during TX; a bulk cap or a separate domain may be needed. Li-ion can't be charged below 0 °C
  (solar in a panhandle winter). These hold for every option.
- **Pulse rate is set by the charger, not the cap.** "1 J" as 3 × 0.33 J arrives over ~2.7 s; a faster charger means
  more peak current (above). Whether 3 pulses over 2.7 s is the cue we want is open.
- **The enclosure differs mostly in the HV exit**, not board area: 312 V (D) vs 3-5 kV on the board (B, C, E) vs a
  24 kV lead (A, F). Wet tracking over plastic, potting and lead exits are where options cost differently.
- **The envelope is the one real coupling.** A bay sized for D/A/F (~62 × 55 mm plus A/F's transformer) excludes B and
  C on size; one sized for B/C (~62 × 140 mm) makes every collar bigger. Owner's product judgment.
- **Electrodes are shared and unstudied.** Prong shape, spacing and pressure may matter more than the circuit.
- **Parts cost doesn't separate options** ($4-10 vs the rest of the collar); certification effort, magnetics sourcing
  and field failures do.
- **The stage can measure itself.** VCAP and HIT give stored voltage, delivered current and decay per pulse: into a few
  resistors (cents) a built module characterises itself; on an animal it logs every delivered pulse (welfare record).

## Same pins, different behaviour (2026-12-08; prompted by the ChatGPT review: an identical interface doesn't make modules interchangeable)
What firmware must know about the fitted module, from the sims and netlists (reason unless marked):
| Behaviour | A XFMR | B MARX / MARXE | C CW | D DIRECT | E HYBRID | F SPLIT |
|---|---|---|---|---|---|---|
| Shorted switch -> DC into the animal | no | yes | no (redundant) | yes (sim 21.5 mA) | yes | no |
| Needs the VCAP-rise rule for that fault | no | yes | no | yes | yes | no |
| Delivered / stored, normal cow | ~0.4 | ~0.9 film; ~0.65-0.75 electrolytic warm | ~0.8 | ~1 | ~1 | ~0.45 |
| HIT at 400 Ω means | secondary peak through a transformer | V/R (minus ESR) | V/R | V/R (weak: 0.31 V) | V/R | as A |
| Stores energy between pulses | 1 cap | 10 caps | 18 caps, stages 2-9 undumped | 1 cap | 1 cap + trigger cap | 2 caps, 2 rails |
| Charge time scales with | C | C (+ link RC) | ladder pumping (slower, not simulated) | C | C | C, 2 chargers |
So one firmware can drive every module only if it knows which is fitted. **Proposal (Claude):** a module-ID strap on
the connector (a resistor to GND read by the ADC) selecting the fault rules, HIT interpretation and charge-time
limits. Cheap; one more pin (J1 is 6-pin today).

## Charge time vs the firmware's timing (found 2026-12-08)
Firmware `limits.hpp`: CHARGE_TIMEOUT_MS 3000, ARM_LEAD_MS 2000 (ARM starts 2 s before the audio scale ends). Charge
time at 312 V scales with stored C (sim charger.json, warm cell): 0.33 J -> 0.62 / 0.77 / 1.11 s at 4.2 / 3.7 / 3.0 V;
**1 J -> ~1.9 / 2.3 / 3.4 s**. So a 1 J-per-pulse store would arrive late after the 2 s lead and **time out (fault) at
3.0 V**, before cold makes it worse. The 0.33 J-per-pulse design fits. Which one applies depends on whether 1 J is per
pulse or per shock: DESIGN.md (now `../archive/DESIGN-2026-12-08.md`) says per shock (3-4 × 0.33 J, #116 e); MARXE and the 2026-12-08 question treated it as per
pulse. With the XR6014D second-source charger retuned (README, shared front end): 1 J in 1.28-2.03 s warm, inside the
3 s timeout. Not resolved; firmware's ceiling is per arm (½CV² of the store, `collar.cpp`), capped by the store voltage.
