# Option B: 10-stage opto-triggered Marx (MARX)

Status 2026-12-08: **sim** (output, triggering) + netlist variant MARX. Not built, not chosen. System sequences not run.

## How it works
Ten 0.33 µF 450 V film caps charge in parallel to 312 V through 2 kΩ resistors (0.16 J stored). On FIRE, ten BT151
SCRs, each fired by its own MOC3052 opto triac (LED side at GND), switch the stages into series: ~3.1 kV at the
electrodes. Netlist: `gen/gen_sch.py` variant MARX (B9-Marx block; opto LEDs on LEDN through Q11).

## Numbers (sim; `marx_trigger.py`, `capability.py`)
| Load | Energy | Peak |
|---|---|---|
| 25-3200 Ω | 0.155-0.159 J (flat) | 2.4 kV at 50 Ω, 3.0 kV at 400 Ω |
| 10 kΩ | 0.143 J (400 µs window) | 3.15 kV |
| hair gaps 0.3-4 kV | 0.158 J | |
| 6 kV gap | 0.158 J* (*model ringing, fragile) | |
| open air | 0 | ~3.1 kV; each stage keeps ~143 V after (the 312 V dump still works) |
- Triggering: A1 breakover cascade **failed** (0/9 stages); A2 opto per stage **passes** (9/9 into loads, 8/9 into
  gap/air, last stage within 5 µs). Optos were driven from ideal sources there; the real drive (Q11, 68 Ω, 27-44 mA)
  is sized for the cold corner by hand (doc curves + reason), not yet simulated with the Marx.
- Switch stress: **unknown**. The behavioural SCR gives 60-220 A peaks into 400 Ω (impossible: the load takes ~8 A):
  model artefacts. Energy holds 0.13-0.15 J across output inductance 1-220 µH, so an output inductor costs nothing.

## Faults (reason)
DC-coupled: a shorted switch chain lets the charger push DC through the animal until firmware stops ARM (D's sim
figure: 21.5 mA; B's not simulated). OV cut watches stage 1 only. Dump: stages bleed through the charge chain (~18 s).
A single shorted stage switch: one stage's voltage missing from the output (reason); other stages still work.

## Parts, sourcing, manufacturing
173 parts, 21 THT, $9.72 @1 / $7.65 @100, all catalog; film caps (C47279112, 10 a board) limit one listing to 79
boards (other makers exist). Board 62 × 136 mm uncoated (17.5 mm kV gap). Nothing custom. Potting voids between
stages at 3 kV matter.

## What it asks of the collar
A long board (2.4 × 5.4 in) or a folded/stacked module; 3 kV spread across the board (potting, creepage); no HV lead
beyond the electrodes. Firmware: the VCAP-rise rule for the DC fault. Delivered energy is ~equal to stored, so the
hard limit (#113, in stored energy) would mean something different here than for A: a cap of 1 J stored is ~1 J delivered.

## Under the owner's kV hypothesis
Passes at ~3 kV — only if hair breaks at ≤ ~3 kV. Fence practice (2-5 kV on the wire, reported) sits around and above
that, so B is marginal if cattle-neck hair needs more than 3 kV. More stages = more kV and more parts.

## Strongest case for / against
For: entirely catalog and reproducible by anyone (FOSS fit), same energy wet or dry, ~92 % of stored energy delivered,
no magnetics. Against: largest boards with C, ten floating switches at up to 3 kV, switch stress unknown, more parts
to fail, opto working isolation at 3 kV continuous not confirmed (5 kV rms is a 1-minute test).

## Open, and the cheapest way to close each
| Question | Closes by |
|---|---|
| SCR stress and timing spread in a real stack | vendor SPICE model (none found for BT151), else bench (phys) |
| Opto continuous isolation at 3 kV | datasheet working-voltage line (doc) |
| Does it misfire (one stage late or early) | bench (phys); the sim guessed 5 µs spread |
| DC fault current | `sim/system.py --variant MARX` (sim, to write) |
| Is 3 kV enough | the hair question (shared) |

## Electrolytic stages for compactness (2026-12-08, `sim/marx_esr.py`; owner: multipliers should be more compact)
Same Marx, each stage cap with series ESR; 0.33 J and 1 J stored give the same fractions (sim):
| ESR per stage | 50 Ω | 400 Ω | 2 kΩ | 2 kV hair gap |
|---|---|---|---|---|
| 0 (film) | 98 % | 99 % | 99 % | 99 % |
| 0.5 Ω | 89 % | 98 % | 99 % | 98 % |
| 2 Ω | 70 % | 95 % | 98 % | 94 % |
| 6 Ω | 45 % | 86 % | 96 % | 86 % |
| 20 Ω | 20 % | 66 % | 90 % | 66 % |
It follows a plain divider: delivered ≈ R / (R + 10 × ESR) (reason, matches every row). ESR turns the Marx into a
source with an output resistance: a wet cow gets less, like the transformer.
**What ESR the candidate parts have** (doc + reason): JVL450V2R2M6X10 (C53446704: 2.2 µF 450 V, SMD 6.3 × 10.5 mm,
-40..105 °C, $0.11, 7,433 stock) lists no ESR; Vishay MAL215299701E3 (same value) lists 14.5 Ω (frequency not on the
listing). A 450 V, 2.2 µF can at 25 °C is ~15-50 Ω across the pulse's kHz content (reason from typical tan δ). So:
- **Warm (25 °C):** ~65-75 % into 400 Ω. 10 × 2.2 µF stores 1.07 J in ~3.3 cm³ (0.2 in³) vs ~43 cm³ of film: the
  compactness claim **holds when warm**, at a ~30 % energy cost.
- **Cold:** electrolytic ESR typically rises ~10× or more at -40 °C (class behaviour, INF; datasheets rarely state it).
  At ~150 Ω a stage, delivery into 400 Ω falls to ~20 %. **The compactness claim fails cold** unless a part's cold ESR
  is known to be low.
**Cold, checked against datasheets (doc, 2026-12-08):** 450 V series specify Z(-40 °C)/Z(20 °C) ≤ 10 (a Farnell-listed
series, farnell.com/datasheets/2280836.pdf; an Arrow-hosted 400-450 V series) to ≤ 20 (TDK B43645), at 100-120 Hz;
Z(-25 °C)/Z(20 °C) ≤ 5-10. These are limits, not typicals, and at low frequency, but they confirm the class behaviour:
**at -40 °C an electrolytic Marx delivers a fraction of its warm output; at -25 °C, roughly half (reason from the
divider rule).** Ways round it, none tested: heat the stack before a pulse (battery cost), film below a temperature
(two stacks), a lower cold rating for the product (the -40 °C rule is AGENTS.md's outdoor rule; the Texas panhandle's
record lows are around -25 to -30 °C, recalled, to check), or adaptive dose charging higher when cold (only up to the
330 V cut). A mixed film/electrolytic stack is no help (every stage carries the full current).

## B-E: electrolytic Marx as a V1 netlist (2026-12-08, `gen/gen_sch.py` variant MARXE)
Same Marx circuit (switches, optos, charge links, drive) with 10 × 2.2 µF 450 V SMD electrolytics (C53446704) as
stages: **1.07 J stored at 312 V** (6.7× the film Marx's 0.16 J). Self-check PASS. Module numbers (module_metrics.py,
gen_pcb.py): 173 parts, **11 THT** (film Marx 21), courtyard 4,690 mm², **$9.95 @1 / $7.83 @100**, board 62 × 134 mm
uncoated (film Marx 62 × 136), supply limit 630 boards (no film bottleneck; 7,433 caps in stock).
Read (reason): at the same area the electrolytic stack holds ~6.7× the energy and is reflow-assembled; the board area
of a Marx is set by the kV gap, the 10 SCRs, 9 optos and 36 charge resistors, not by its caps. A film Marx at 1 J would
need ~2 µF 450 V films per stage (~20 × 12 × 22 mm class, reason): much bigger. Not simulated as a system yet.

**Conflict found: the 1 J stored cap (#113) vs fault margins, every option at 1 J (reason).** Stored energy goes as V²:
the shared OV cut (330 V) is 1.12× nominal energy and the TVS backup (~420 V) 1.81×. MARXE at 1.07 J nominal is
1.20 J on the OV cut and **1.94 J on the TVS backup**. The 0.33 J designs stayed under 1 J on the backup (0.60 J);
a 1 J nominal design doesn't. For "≤ 1 J in any single fault": nominal ≤ ~0.55 J with today's TVS, or ≤ ~0.89 J if
the OV cut counts as the hardware cap, or a lower TVS (closer to 330 V, leaking at nominal: the CW problem). Whether
the cap is nominal or worst-fault energy is the owner's to say (#113 says "1 J stored ... bench starting point").
**Owner answered 2026-12-08: the 1 J is the normal charge** (#113 clarified); fault energy up to ~1.9 J on the TVS
backup is accepted as the design stands (under IEC's 5 J).

## System sequences, MARXE (2026-12-08, `sim/system.py --variant MARXE`; stage switches close with the output SCR's
latch, no opto spread; 10 × 2.2 µF; same front end and same sequence timings as A)
| Case | Result |
|---|---|
| T1 | FIRE at 1.3 s found the stack at **238 V, not 312 V** (22 µF total charges slower; the sequence's timing is A's): 1 pulse, 5.3 A peak, **0.51 J into 400 Ω**, HIT 2.5 V |
| T2 dump | VCAP 41.9 V 1 s after ARM stops (mark < 50 V): passes **with little margin**; the dump (20 kΩ) was sized for 6.8 µF, and the stack is 3× that |
| T3 interlock | no pulse while charging |
| T4 ARM never stops | 293.8 V after 2.5 s: never reached the OV cut, too slow to test it |
| T5 / T6 / T7 | 1 pulse / 3 pulses (1.54 J total) / 41.9 V 1 s after the cell is lost |
| T8 output SCR shorted | **5.7 mA DC through the animal**; VCAP plateaus at ~110-116 V (the links feed the load) and the VCAP-rise rule (≥ 150 V by 0.3 s) catches it |
Read (reason): the circuit logic holds at 1 J, but **every timing in the sequences and the firmware was set for 0.33 J**:
charge to 312 V takes > 1.3 s (charger.json scaling: ~2.3 s at 3.7 V with the TDK, ~1.5 s with the XR part), the dump
is ~3× slower, and T4 can't exercise the OV cut in 2.5 s. A 1 J store of any option needs a bigger dump (or a
2.2 kΩ-class second dump stage) and its own sequence timings. Pass marks were not changed.
**Film MARX system sequences: not run (2026-12-08).** `sim/system.py --variant MARX` timed out in T1 (ngspice 900 s):
the 0.33 µF stages' µs discharge inside a 2.6 s run is too stiff for this model. Fix to try: run the charge phase
with the stage switches out, then the pulse from the charged state with a fine step (as marx_trigger.py does). Until
then the film Marx's sequences are covered only by MARXE's logic (same circuit, bigger caps) and marx_trigger.py.

### MARXE with its own dump and timings (2026-12-08, rerun; marks unchanged)
Changes: dump 3 × 2.2 kΩ 2 W pulse-rated (TE CRGP2512F2K2, C2075262; R16A-C, MARXE only) instead of 2 × 10 kΩ, tau
~0.15 s as the 6.8 µF board; sequences given 1 s more charge window (`SHIFT` in system.py; T6's recharges between
pulses not shifted).
| Case | Before → after |
|---|---|
| T1 | 238 V, 0.51 J → **284 V, 0.79 J into 400 Ω**, 6.6 A peak, HIT 3.1 V |
| T2 dump, 1 s after ARM | 41.9 V → **12.9 V** |
| T4 ARM never stops | 294 V → 319 V (OV cut at ~330 V still not reached in 3.5 s at 3.7 V) |
| T5 / T6 / T7 | pass / 3 pulses 1.82 J total / 12.9 V |
| T8 shorted SCR | unchanged: 5.7 mA DC, VCAP stalls ~110 V, rule catches it |
PASS. Still open: at 3.7 V and the TDK charger the stack is not full at 2.3 s; a 1 J option needs ARM_LEAD_MS and
CHARGE_TIMEOUT_MS (limits.hpp: 2000 / 3000) raised, or the XR charger (~1.5 s), or both. The dump's per-pulse heat
(~0.36 J per resistor, ~5 W for ~0.1 s) against the CRGP's pulse curve is unchecked (its datasheet).

### Film MARX system sequences, second try (2026-12-08): still not run
`sim/marx_system.py` splits the run: the non-pulse cases as written, and the pulse from a charged stack (50 ms, 1 µs
step). It did not get past its first case, **T2, which has no pulse in it**: > 10 min in ngspice, killed. A 100 nH /
0.1 Ω stage-wiring parasitic added for the try was removed (ns time constants against 0.33 µF); T2 alone was still
stuck after 10 min. So the stiffness is in the charge, not the discharge. Cause, INFERRED and not checked: the firmware
model stops ARM on VCAP, which reads stage 1 only; with 0.33 µF stage 1 fills in ms and then sags as the other nine
stages draw through the 2 kΩ links, so ARM chatters at the threshold. MARXE (2.2 µF) charges slowly enough not to.
If that is right, it is a real design point, not only a sim problem: **a Marx's VCAP sense sees the first stage, not
the stack**, and the stack lags it by ~10 × 2 kΩ × C. To check: plot v(armon) and v(vc) over the first 50 ms of T2
(cheap: tstop 0.05). Fixes to weigh: sense the top stage, or the firmware holds ARM for a fixed time after VCAP first
reaches target.

### Film MARX system sequences, third try (2026-12-08): ran; the stall was the model's firmware, not the circuit
Bisected the T2 charge: fine to 0.45 s, stuck by 0.52 s at stage 1 ≈ 308-312 V; with the firmware stop off it runs
to 0.6 s in 1 s. So the cause was the sim's firmware stop, a bare comparator (ARM while VCAP < target) chattering as
stage 1 sags into the other stages. The real firmware has hysteresis (`firmware/common/src/stim.cpp:100-140`: stop at
target, settle 80 ms, top up only below target − 15 V, `limits.hpp` VCAP_BAND_MV). `sim/marx_system.py` now latches
ARM off at the first crossing (top-ups not modelled). The earlier "ARM chatters" guess above was right about where,
wrong to call it a design flaw: it is a model artefact. What stays true: **VCAP reads stage 1, not the stack.**
| Case | Result (marks from system.py, written before its first run) |
|---|---|
| T1 + T5 (pulse from a 312 V stack, FIRE held high 49 ms) | **1 pulse**, 3.12 kV erected (ideal), 7.2 A peak, **0.148 J into 400 Ω** of 0.161 J stored (92 %), HIT 3.4 V, VCAP 0.5 V at 50 ms |
| T2 dump | 313.5 V max, 2.7 V 1 s after ARM stops |
| T3 FIRE at 0.5 s | **no pulse** (0 A), but **FAILS its mark**: the mark assumes the charge is still running at 0.5 s (VCAP at 0.7 s > at 0.49 s); the film stack reached target at ~0.48 s, so FIRE landed in the 80 ms settle with CHG still up and VCAP then fell (dump, no top-ups). The interlock held; the test's precondition did not. Mark not changed; rerun with FIRE at ~0.2 s |
| T4 ARM never stops | 328.8 V ≤ 340: the OV cut holds |
| T7 cell lost | 285 V at loss (sagged by the dump since the latched stop: no top-ups in this model), 2.7 V 1 s after |
| T8 output SCR shorted | **6.3 mA DC through the animal**, VCAP stalls at ~116 V: the VCAP-rise rule catches it |
| T6 train of 3 | not run (MARXE covers the logic) |
Read (reason): the film Marx's sequences hold where they ran. Two design points carried forward: (1) VCAP sees
stage 1; after a stop it sags as the stack equalises, so real firmware will log top-ups on a Marx and its ½CV²
energy estimate reads one stage; a top-stage sense or a firmware hold-time would make the reading mean the stack.
(2) Like D and E, the shorted-SCR fault puts mA-level DC through the animal; F puts none (sim) and A, also transformer-coupled, should not (reasoned; A does not run T8).
**T3 rerun inside the charge (2026-12-08, `sim/t3_early.py MARX`, marks written first):** FIRE high 0.20-0.30 s while
stage 1 rises 238 → 279 V: no output current (0 A), charge continues. PASS. The T3 fail above was its precondition.

## Reach: from 3.1 kV toward 4-5 kV (2026-12-08, reason, numbers from `gen/module_metrics.py` and the part data)
The 10-stage film Marx erects 3.12 kV ideal (system sim T1). The outside guidance gathered so far (README) is ≥ 2 kV
summer / ≥ 4 kV winter on a fence, 5 kV for training; a collar electrode on the hide is not a fence, so whether 3 kV
is short is itself unknown (the hair question, phys). Two levers, both reasoned, neither simulated:

| Route | Erected (ideal) | Board (module_metrics: the ladder adds ~360 mm², ~10 parts, ~$0.36 per stage over D) | Top opto stands off | Energy at today's 0.33 µF/stage |
|---|---|---|---|---|
| today, 10 × 312 V | 3.12 kV | 4886 mm², 173 parts, $9.72 @1 | ~2.8 kV | 0.16 J |
| 13 × 312 V | 4.06 kV | ~5960 mm², ~203 parts, ~$10.8 | ~3.7 kV | 0.21 J |
| 16 × 312 V | 4.99 kV | ~7040 mm², ~233 parts, ~$11.9 | ~4.7 kV | 0.26 J |
| 10 × 400 V (front end retuned) | 4.0 kV | as today | ~3.6 kV | 0.26 J |

- **More stages** is a straight line in area and parts; at 16 the module is ~1.4× today's, already the largest option.
- **A higher stage voltage** helps every option at once (D, E deliver 400 V; A, F need less ratio), so it is a
  shared front-end lever, not a Marx one. What it touches: OV cut and TVS chain (≈ 420 V cut needs ≥ 2 × SMBJ200A-class),
  the 450 V film caps and 450 V electrolytics (cut at ~420 V leaves < 7 % margin: tight), the charger's secondary at
  400 V (TDK: rating not found; XR6014D: 500 VAC hipot, its sheet's only HV figure), efficiency of the averaged
  charger above 330 V (charger.py has no data there), and the link resistors (2 × 1k at 200 V each: fine).
  BT151D (600 V, C967628 listing) is fine either way.
- **Both routes raise the opto's job.** The MOC3052SM (UMW, C3014301) datasheet gives only VISO 5000 Vrms, a 1-minute
  test figure; it states no working or repetitive peak isolation (read 2026-12-08). The top opto already sees ~2.8 kV
  per pulse at 10 stages, so the reach question and the isolation question are the same question: either a coupler
  with a stated working rating ≥ the top-stage voltage (a reinforced-isolation part, doc to find) or stage triggering
  that needs no ground-referenced coupler. The breakover cascade (A1) failed in sim and stays dead (BLOCKS.md).
Read (reason, not a pick): the cheapest kV lever on paper is the shared front-end voltage, but it spends the 450 V
parts' margin. More stages buy kV in area. Neither moves until the hair question says how much kV is needed.

## Chained opto trigger, A3 / A3b (2026-12-08, `sim/marx_chain.py`; marks C1-C3 written before the first run)
Aim: no opto stands off the whole stack. Opto k's LED sits in stage k-1's gate path, so it lives at stage k-1's
potential; only opto 1 is driven from the ground FIRE one-shot. The opto's turn-on time is not in the UMW sheet, so it
is swept (TAU_ON, INF).
- **A3, LED in series with the gate current: FAILS.** The LED pulse ends when SCR k-1 latches (0.7-1.5 µs): 9/9 stages
  only if the opto turns on in 0.5 µs, 1/9 at 2 and 5 µs; LED peaks to 138 mA (abs max 60 mA). Dead.
- **A3b, pulse stretched by a local 2.2 nF (charged from its own stage through 1 MΩ, feeding the triac and the next LED
  through 6.8 kΩ):**

| Opto turn-on | 50 Ω | 400 Ω | 2 kΩ |
|---|---|---|---|
| 2 µs | 9/9 by 5.4 µs, 2.41 kV, **opto stress 1743 V** | 9/9, 2.96 kV, 896 V | 9/9, 3.05 kV, 484 V |
| 5 µs | 9/9 by 11 µs, 2.37 kV, 758 V | 9/9, 2.06 kV, 616 V | 9/9, 3.03 kV, 623 V |
| 10 µs | 9/9 by 13 µs, **0.12 kV** (stages dump before the top joins), 652 V | 9/9, **1.05 kV**, 1359 V | 9/9 by 25 µs, 2.97 kV, 623 V |

  LED current 45 mA flat on every stage (≤ 60 mA abs max). No FIRE at 330 V: nothing fires (C2 passes). C1 (all fire
  within 100 µs) passes everywhere. **C3 (≤ 2 stages = 624 V across any opto) fails** under 50 and 400 Ω loads.
Read (reason): A3b solves triggering and takes the worst opto stress from ~2.8 kV (A2) to 0.5-1.7 kV, but not to one
or two stages under heavy loads, and it trades speed: a slow opto lets the lower stages discharge into a wet, low-
resistance animal before the stack is up. Into 2 kΩ, the high-impedance case that kV reach is for, stress stays
~480-620 V and the stack erects fully. The stress figure is sensitive to the SCR model and the 5 pF strays (both
guesses); it did not fall steadily with opto speed (1743 V at 2 µs, 652 V at 10 µs, 50 Ω), which itself says the
model is near its limits there. Parts: +1 per stage (CD and 1 MΩ in, the 68 Ω LED feed from VBAT out), and FIRE no
longer has to light nine LEDs from the cell at once (9 × 27-44 mA today). Fault behaviour: a stage that fails to fire
stops the chain above it (less energy, not more). Not run: hair (50 pF) and air (15 pF) loads. Still needed whichever
way: an opto whose datasheet states a repetitive-peak isolation rating, and its real turn-on time.

### The opto rating, read (2026-12-08, onsemi MOC3051M/MOC3052M datasheet, Rev 1.7, via JLC C8965)
- **VIORM (maximum working insulation, repetitive peak) 850 Vpeak; VIOTM (highest allowable transient overvoltage)
  6000 Vpeak**; installation class I-IV below 150 Vrms (DIN VDE table). The certified ordering codes carry a V
  (MOC3052SR2VM, C899825, 201 at JLC, $0.80); the plain SMD part (MOC3052SR2M, C19864, 4706, $1.11) is the same die
  without the certificate. The UMW part on the board today (C3014301) states no such table.
- Timing: guaranteed to trigger at IFT 10 mA with a **3 µs** LED pulse; the switching edge t(f) is ~1 µs; shorter
  pulses need more current (its Figure 6). So A3's 0.7-1.5 µs pulse is too short on paper too, and A3b's 45 mA for
  ~22 µs is ample. The sim's 2-5 µs TAU_ON rows are the ones to read.
| Trigger | Worst stress on one opto (sim) | Against VIORM 850 Vpk |
|---|---|---|
| A2, every LED at ground (on the board today) | ~2.8 kV, the top stage, every pulse | **3.3× over** |
| A3b, chained, 2 kΩ (the kV-reach case) | 484-623 V | inside |
| A3b, chained, 400 Ω | 616-896 V | at or just over |
| A3b, chained, 50 Ω | 758-1743 V | over (and the stack barely erects there) |
Read (reason): with a rated part, A3b is the first Marx trigger that sits inside a published insulation rating, but
only into high-impedance loads; a wet, low-resistance contact pushes it over, for µs per pulse. Whether µs repetitive
excursions above VIORM but far below VIOTM wear the insulation is a partial-discharge question the datasheet does not
answer (qualified review or a test). Not swapped on the board yet: the trigger choice (A2 vs A3b) comes first.
