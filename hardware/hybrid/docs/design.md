# Hybrid pulse board, 1 J class: design (2026-12-12)

PROPOSED (Claude), research only (#143). Tags: DOC (datasheet or listing), SIM (`sim/hybrid.py`), INF (inferred).

## Blocks
```
VBAT ─ charger (v1's: ATB322524 flyback, 0.8 A cut, OV cut 333 V) ─ HV 312 V ─┬─ store C15 10 µF + C15B 2.2 µF
                                                                               ├─ dump, VCAP divider, lamp (v1's)
                                                                               ├─ L1 6.8 µH ─ H1 ═══╗ head: DH1 CL04-12 ─┐
                                                                               └─ R205 1M ─ R205B 1M ─ TP (D30 150 V clamp)
                                                                                   C16 150 nF ─ H2/H3 ═══╗ coil T3 ─ DT1 ────┤
                                                                                   Q9 switches H3 to GND                      E1 ── animal ── E2
E2 ─ Q8 (upper SCR) ─ SWM ─ Q8B (lower SCR) ─ R34 ─ RET ─ R36 0.1 Ω shunt ─ GND;  HIT = peak of RET
FIRE edge ─ one-shot ─ TRIG (VBAT level) ─┬─ R32 ─ Q8B gate
                                          ├─ DU1 ─ R32U ─ Q8 gate (DU1 blocks when SWM floats high)
                                          └─ R206 ─ Q9 gate
```
Two boards: the **main board** (everything up to the 312 V store, 70 × 74 mm) and a **trigger head** (the coil, two
12 kV diodes and electrode 1, 42 × 52 mm, potted), joined by four silicone HV wires: H1 HV, H2 T+, H3 T-, H4 GND.
The main board never sees the kV, so it keeps v1's spacing rules. One FIRE edge fires all three SCRs. The trigger pulse (a few kV, µs) breaks the hair; the store then discharges
through the spark at 312 V for a few ms. DH blocks the kV from the store; DT blocks the store from the coil.

## Changes from v1's HYBRID variant (2026-12-08), each in `gen/netlist.py`
| Change | Why |
|---|---|
| Store 3.3 µF → 10 + 2.2 µF SMD electrolytics | 1 J class: 0.594 J at 312 V; 0.871 J at the 345 V worst cut with +20 % tolerance (#113: under 1 J). Reflow-safe, JLC places them |
| One return SCR → two in series (Q8 + Q8B, DU1, R32U, R33U, C13U) | A shorted SCR put DC through the animal (v1 sim 21.5 mA; here 19.3 mA). With the pair: 0.000 mA. BT151D is 600 V, so either one alone blocks the 442 V fault ceiling. No sharing resistors, so no DC path through the animal while charged |
| Trigger: 47 nF at 312 V, coil unsourced → 150 nF (2 × 100 nF 630 V 1812 X7R) at a 170 V tap, MODE 90-150-0 | The coil found is rated 170 V in. R205 + R205B (2 × 1 M) and D30 (SMBJ150A, VBR 167-185 V) hold the tap there: 71 µA, 0.3 s to recharge |
| Diode strings 8 × US1M → one YFW CL04-12 each (12 kV, 60 A surge, microwave-oven diode) | Trigger peak into open air 7.0-7.7 kV (SIM); 2 parts instead of 20, and the 22 mm body is the kV spacing. VF ≤ 12 V at 450 mA (DOC); above that unpublished, so the sim brackets it |
| kV parts on a separate potted head | The main board stays ≤ 442 V worst case under v1's rules; the head keeps 22.8 mm (IPC-2221B B4 at 7.4 kV) between the kV pair and everything else (`gen/board_head.py` measures 26.5) |
| C15B: jieerrui D6.3 → Nichicon ULH2W2R2MNL1GS D8 × 10 (C250885) | The D6.3 footprint's pads are 2.1 mm apart, under the 2.5 mm HV-GND rule; the Nichicon is also -40..125 °C |
| v1's charged lamp added; J2 header and J3 battery plug left out (shrink pass) | The lamp shows a charged store; J1 (GH 6-pin) carries all six signals, so the bench drives it with a GH pigtail |
Everything else (charger, OV cut, ARM detect, dump, VCAP sense, FIRE one-shot, delivery sense) is v1's, audited there.

## Simulated (`sim/hybrid.py`, ESR 5 Ω guessed; 0.594 J stored; CL04-12 bracketed by `--rs 3.8` / `--rs 1`)
| Load | Delivered | Peak | Switch peak |
|---|---|---|---|
| 400 Ω | 0.546-0.549 J (92-93 %) | 1.11 kV (trigger) | 2.8 A |
| 50 Ω (wet) | 0.470-0.493 J (79-83 %) | 0.31 kV | 6.0-6.2 A |
| 2 kΩ (dry) | 0.554-0.555 J (93 %) | 3.03 kV | 1.5 A |
| hair gap breaking at 1 / 2 / 4 kV, then 400 Ω | 0.542-0.545 J each | 4.18 kV at the 4 kV gap | 2.8 A |
| open air | 0.001 J | **6.96 kV** (7.74 with the US1M strings) | 0.7 A |
| upper or lower SCR shorted, then FIRE | as 400 Ω (the other one switches it) | | |
| one SCR of the pair shorted, charger on 1 s, no FIRE | **0.000 mA** DC through the animal; store reaches 202 V | | |
| single SCR (v1's variant) shorted, same | 16.4 mA DC; store held at 15 V | | |
The two CL04-12 cost about 3 % at 400 Ω and 5-9 % at 50 Ω against the US1M strings (0.565 / 0.516 J): the price of
two parts instead of twenty. At 20 Ω ESR (cold electrolytic, INF) the US1M-string run gave 0.554 J into 400 Ω and
0.415 J into 50 Ω; not re-run with the CL04-12.

Parts against their ratings (SIM peaks, DOC ratings): L1 6.3 A vs Isat 8 A; CL04-12 6.3 A for ms vs 60 A surge (one
60 Hz half-cycle) and 7.0 kV vs 12 kV VRRM;
BT151D 6.3 A vs 95 A surge; R36 0.63 V at 6.3 A, HIT clamp at 3 V; store pulse current 6.3 A for ms (ripple rating
160 mA rms is a heating figure; one pulse every few seconds is far under it, INF).

## Open (none blocks a bench board; all block a collar)
1. **Hair breakdown and arc holding at 312 V:** unmeasured. The bench test below.
2. **Delivered-energy limit:** #113 is stored energy. At ~95 % transfer, 0.871 J worst stored ≈ 0.83 J delivered,
   about 2.4 × v1. Owner's call before any animal use.
3. **Trigger coil facts:** pinout, insulation, temperature range, size of the MODE 90-150-0: from a part in hand.
   Coupling 0.95 in the sim is a guess.
4. **Upper SCR turn-on:** it fires only once the lower one has pulled SWM down; the sim fires both at once. A ~µs
   delay is expected (INF); the 120 µs gate pulse covers it. Check on the bench.
5. **Open-air 7 kV** sits on E1, the two diodes' cathodes and the coil lead: all on the potted head
   (`gen/board_head.py`). The head's potting compound and process are not chosen.
7. **CL04-12 in the cold:** YFW lists storage -40..130 °C but no operating minimum. Ask or test before a collar.
6. **Cold:** electrolytic capacitance down and ESR up at -40 °C (typical ×10 Z, INF); the 50 Ω column falls. Measure.

## Tests, bench, no animal (in order; Fluke 87 only)
1. **Store and charge:** VCAP reaches 312 V, the OV cut holds 333 V, the dump empties it (as v1's bring-up).
2. **Trigger into air** across a spark gap set by a feeler gauge: it should jump ~2 mm (INF: ~3 kV/mm in air).
3. **Into a 400 Ω, 10 W resistor:** the store's drop from 312 V to near 0 V on the Fluke is the delivered energy
   (½CV², minus a small dump share).
4. **Hair:** the same resistor with a strip of hide with hair (from a butcher or tannery) across the electrodes:
   does the store empty? That one result decides whether the hybrid lives.
5. **Fault:** short Q8B's anode to cathode with a wire, run the charger: the 400 Ω resistor must show ~0 V.
