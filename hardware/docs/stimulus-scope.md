# Stimulus (pulse) stage: scope and references (2026-11-26)

> **Partly superseded (2026-12-11 note):** R1's 0.45 J is now a 1 J stored ceiling (#113); there is **no hardware rate
> limit** (R4; owner 2026-12-08: firmware limits are enough); the output is transformer only (#116). Current state:
> `../stimulus/REQUIREMENTS.md`, `../stimulus/STATE.md`; safety layers: `SPEC.md` §7. §8's rules hold where they don't conflict.

> **Status: nothing here is decided.** The owner's proposal (2026-11-26, #43 LEANING) is an SCR capacitor-discharge
> fence charger, dialed back. Everything else is **PROPOSED (Claude)**. It scopes the problem and lists designs to start
> from. Evidence tags: **DOC** = vendor/standard/datasheet, **REP** = reported (press, project summary, forum),
> **INF** = Claude's estimate or reasoning.

## 1. What the stage has to do
Turn a FIRE command from the collar MCU into one short high-voltage pulse at two skin electrodes, with an **energy
ceiling set by the hardware** that no firmware bug, stuck pin or boot glitch can exceed. It also has to be small,
light, waterproof and cheap, and run off the collar's single cell.

## 2. Reference numbers
| Source | Figure | Tag |
|---|---|---|
| Nofence | up to 0.7 J cattle, 0.34 J sheep/goat | DOC (user guide) |
| Halter | max 0.45 J per pulse; devices typically deliver ~0.1 J; 80-98% of cows get < 0.2 J depending on season; trained at the low level and raised only if the cow fails to respond | DOC (vendor charter) / REP (UTAS summary) |
| UTAS dairy study (Halter, 4 energy levels, 40 cows, Sept 2025) | energy level had no significant effect on reaction score, shock count or time to resume grazing; the individual animal explained 46% of variation | REP (project summary, no paper found yet) |
| eShepherd, Vence | ~800 V pulse quoted; energy not published | REP |
| Dog e-collars | multi-kV open circuit (> 6 kV into very high impedance); a "momentary" stimulus was 8 × 1 ms pulses; delivered output depends heavily on neck impedance | REP (Lines, van Driel, Cooper 2013, Vet Record) |
| Dog collar patents | step-up transformer, secondary straight to electrodes; output impedance kept < 1000 Ω so wet/hairy contact still delivers | DOC (US6184790, US6459378) |
| IEC 60335-2-76 (fence energizers) | ≤ 5 J per impulse into the 500 Ω standard load, impulse ≤ 10 ms, ≤ 1 Hz | DOC (standard excerpts) |

**What this implies (INF):** a usable range is roughly **0.1 J default, ~0.45 J ceiling for cattle**, with sheep at
or below Nofence's 0.34 J. The UTAS result suggests more energy doesn't buy much; start low. Halter's "start low, raise
per animal only on non-response" fits our design as a firmware feature, always inside the hardware ceiling.

## 3. Proposed requirements (all PROPOSED)
| # | Requirement | Draft value |
|---|---|---|
| R1 | Hardware energy ceiling per variant | sheep ≤ 0.34 J, cattle ≤ 0.45 J into 500 Ω; set by part values, not code |
| R2 | Firmware levels below the ceiling | 3-4 steps, default lowest (~0.1 J) |
| R3 | Pulse shape | single short pulse, well under the IEC 10 ms; exact width set by the transformer, measured |
| R4 | Hardware rate limit | recharge time ≥ 1 s from component values (well inside IEC 1 Hz) |
| R5 | Fail-safe | can't fire from a DC-stuck pin; separate ARM and FIRE; cap discharged/bled at power-off; off at boot |
| R6 | Self-check | MCU reads storage-cap voltage (divider → ADC) before firing |
| R7 | Contact | works on dry cattle hide and through wool (output impedance low, like the dog-collar patents) |
| R8 | Battery cost | ~0.75 J drawn per 0.45 J pulse at ~60% efficiency ≈ 0.06 mAh; 20/day ≈ 1 mAh (INF; negligible) |
| R9 | Size and mass | ≤ ~40 g incl. transformer and cap, potted |
| R10 | Interface to the brain | ARM, FIRE, V_CAP sense, GND, VBAT: 5 wires to the Wio's header |

## 4. Topologies to choose from
All three are the same family: store energy, then dump it through a step-up transformer. The difference is where the
energy limit comes from.

### A. Camera-flash style capacitor discharge (high-voltage cap)
Li-ion → **photoflash charger IC** (e.g. LT3468 family: single Li-ion input, charges a cap to ~300 V and stops by
itself) → storage cap ~300 V → SCR/IGBT → pulse transformer → electrodes.
- Energy cap: E = ½CV² with the charger's regulated voltage plus a TVS clamp as backup. 0.45 J at 300 V ≈ 10 µF;
  0.34 J ≈ 7.6 µF (INF, arithmetic).
- Pros: the charger IC sets the voltage in hardware. Proven in billions of cameras and in every fence energizer (SCR +
  cap + transformer, per the energizer patents).
- Cons: 300 V parts on the board (creepage, safety while handling). LT parts cost more and may not be stocked at LCSC
  (unchecked). The pulse transformer has to be sourced or wound.

### B. Low-voltage capacitor discharge (Claude's earlier pick)
Li-ion → small boost converter regulated to ~50-80 V → electrolytic storage cap → MOSFET → higher-ratio pulse
transformer → electrodes.
- Energy cap: same E = ½CV², with the boost's feedback resistor plus a zener/TVS clamp setting V. E.g. 100 µF at
  80 V ≈ 0.32 J, 140 µF at 80 V ≈ 0.45 J.
- Pros: only the transformer secondary is high voltage. Cheap common parts (boost IC, MOSFET, electrolytic). Easier
  to make safe on the bench. The species variant is just a different cap value.
- Cons: the transformer needs a higher turns ratio. A 100 µF / 100 V electrolytic is ~10 × 20 mm (fine for size).

### C. Dog-collar style burst (direct drive)
Li-ion → MOSFET chops the transformer primary N times → electrodes. Energy = pulse count × width → **set by firmware**.
- Pros: smallest and cheapest. Most existing collars work this way.
- Cons: no physical energy cap unless you add a hardware one-shot/limiter. That breaks R1/R5 as-is. **Not recommended**
  as the main path.

### Rejected
Off-the-shelf "high voltage generator" modules: no energy control, not made for repeated pulses on animals.

## 5. What to base the board on (references to study)
1. **Fence energizer patents**: the CD + SCR + transformer core, timing and protection. US4394583, US4114185,
   AU2003100627A4 (Google Patents, free, with figures).
2. **Silicon Chip fence controllers**: solar-powered (Apr 1993), low-power around an automotive ignition coil (Jul
   1995), high-power CD with a DC-DC inverter and rise-time inductor (Apr 1999). Full circuits and part lists;
   paywalled but cheap per article.
3. **Dog collar patents US6184790 / US6459378**: low-impedance output transformer for wet/hairy contact (R7).
4. **ADI/Linear photoflash charger notes** (LT3468, LT3484/85, DN303, "Photoflash capacitor chargers fit into tight
   spots"): the charging stage for topology A, and the regulation idea for B.
5. **Lines, van Driel, Cooper 2013** (Vet Record, DOI 10.1136/vr.101144): how to measure collar output against real
   neck impedance. Copy their method for our bench tests.
6. **Halter welfare charter**: policy model (low default, raise per animal only on non-response, disable on
   repeated non-response). Matches our escape state.

No open-source livestock stimulus design was found (prior-art doc §9). Ours would be the first published one.

## 6. Measurement (before any animal)
- Load: 500 Ω non-inductive (IEC standard load). Later also measured cattle/sheep contact impedance, wet and dry.
- Tools: HV probe (1000:1) + scope. E = ∫ V²/R dt over the pulse. Check against R1 at every variant and level, on
  every board built.
- Abuse tests: hold FIRE high, toggle FIRE fast, brown-out the battery, reset mid-charge. It must never exceed R1/R4.

## 7. Suggested path (owner's call)
The owner's current proposal is the SCR fence-charger route (§8). The steps below were written for topology B and apply to either.
1. Breadboard topology B from modules and loose parts (boost module, electrolytic, logic-level MOSFET, a small
   ignition/pulse transformer) and measure into 500 Ω.
2. If it hits the numbers, turn it into a schematic and 2-layer board with the toolbox `pcb-design` workflow
   (~20 parts, no MCU, no RF).
3. If B can't get through wool, try A's higher primary voltage.

LCSC part lookups for the charger ICs and pulse transformers were inconclusive in this pass. Do them at the schematic
step.

## 8. SCR stage (owner leaning, #43): control and trigger (PROPOSED, Claude)
The owner's rule: the power stage can be simple (a standard fence charger, scaled down), but **control and trigger
have to be perfect**. The approach below makes every way of failing end in "no pulse".

### Power path (standard fence charger, scaled)
```
VBAT -> [charger, enabled only by ARM] -> storage cap C (V_MAX set by feedback + independent clamp)
                                              |
                             SCR (anode) -> pulse transformer primary -> back to C-
                             gate <- [trigger stage, fed from FIRE]
transformer secondary (floating, not tied to collar ground) -> 2 electrodes
bleed resistor across C: drains it within seconds whenever not armed
```
Dialing back: a fence charger stores 1-5 J. We store ≤ 0.45 J (cattle) / ≤ 0.34 J (sheep). At ~300 V that's ~10 µF /
~7.6 µF. A lower cap voltage with a bigger C also works; pick from the parts.

### Rule 1: energy only exists right before a pulse
- The cap is **empty by default**: the charger is off unless ARM is active, and the bleed resistor drains C.
- Firmware starts ARM only in the last ~2 s of the audio scale, if the animal is still heading out. If it turns back,
  ARM stops and C bleeds down. Wasted energy is tiny (§3 R8).
- So a stuck or crashed MCU at any other time has nothing to fire.

### Rule 2: ARM is a dynamic signal, not a level
- ARM = a square wave (e.g. 1-10 kHz) through a coupling cap into a small charge pump / rectifier that drives the
  charger's enable. Held high, held low or tri-stated (MCU crashed, reset, brown-out, boot strapping) → no wave → the
  charger turns off and C bleeds. This is the standard "dynamic enable" safety pattern.

### Rule 3: FIRE can only make one pulse
- FIRE is AC-coupled into the gate driver: one edge = one short gate pulse (~tens of µs). Holding FIRE high gives one
  pulse at most, then nothing, because the cap is already spent and ARM has to come back to recharge it.
- Gate-cathode resistor + small cap and a **standard (not sensitive) gate SCR**, so noise, dV/dt and ESD on the
  electrodes can't trigger it.
- FIRE is on a different MCU pin from ARM, neither is a strapping pin, and both have pull-downs.

### Rule 4: the SCR must turn off
- An SCR stays latched while current is above its holding current. If the charger keeps feeding it, it never turns
  off. So firmware drops ARM *before* FIRE, and the charger's current limit is designed below the SCR's minimum holding
  current. Both, not either.

### Rule 5: hardware sets the ceiling, firmware only goes lower
- V_MAX is set by the charger feedback resistors. An **independent** over-voltage comparator (or zener + transistor)
  kills the charger enable if C goes above V_MAX + margin. A TVS across C is a last backup.
- Levels: firmware stops charging at a lower V_CAP for lower levels (E ∝ V², so 0.1 J is ~47% of the 0.45 J
  voltage). It can never exceed V_MAX.
- The minimum recharge time comes from the charger current limit, giving a hardware rate limit (R4).

### Rule 6: the MCU checks everything it can see
- V_CAP divider → ADC. Before FIRE: V_CAP within the expected band for the level, or abort + FAULT.
- After FIRE: V_CAP must drop. No drop = misfire (log, no retry this event).
- **A drop without a FIRE command = uncommanded discharge → FAULT latch, stim disabled until serviced.**
- Every check result goes in the PULSE/FAULT log record.

### Firmware sequence for one pulse
```
preconditions ok (fix, fence, not SAFE/ESCAPED, caps, battery, temp)
log PULSE_INTENT
start ARM wave  (last ~2 s of audio scale, still heading out)
wait V_CAP >= target(level)   -- timeout -> FAULT, stop ARM
stop ARM; confirm charger off
check V_CAP in band           -- else FAULT
FIRE edge
check V_CAP dropped           -- else MISFIRE
log PULSE_DONE (level, V_before, V_after)
```

### Bench abuse tests (must all give no pulse, or at most one in-cap pulse)
Hold ARM high; hold ARM low; hold FIRE high through a charge; toggle FIRE at 1 kHz; reset the MCU mid-charge;
brown-out the cell; inject ESD/noise on the electrodes; disconnect the V_CAP sense line. Measured into 500 Ω with the HV
probe each time.

## 9. Research notes (2026-11-26): SCR chargers, triggering, interference, open collars
Findings only, tagged by evidence. Nothing here is a decision.

### 9.1 How SCR fence chargers are built
- **Core:** the storage cap, the transformer primary and the SCR in series; a timer fires the gate and the cap dumps
  into the primary. Output voltage = cap voltage × the transformer's step-up, minus losses. **DOC** (US4394583,
  US6020658, AU2003100627A4).
- **Pulse shaping sets the width.** A series inductor and a second "timing" cap in the discharge path limit the rise
  and shape the decay. One patent: 66 µH + 30 µF. Another: a timing cap ~½ the storage cap. One design uses the windings
  as a 1:10 autotransformer. **DOC** (patents; no formula given).
- **Freewheel / commutation diode** across the SCR + primary takes the return current so the SCR can turn off. This is
  the same in CDI ignition. **DOC** (CDI patents).
- **Protection:** energizers put a device on the primary side to protect the circuit from voltage induced back
  through the transformer (lightning on a fence). Diodes, MOVs and TVSs each have limits there. **DOC** (US20090002912A1).
  A collar has no long fence wire, so lightning matters less than for a fence. The electrode side still needs it for
  arcs and ESD. **INF**
- **Same family:** CDI ignition (cap + SCR + coil, trigger-coil gated). Silicon Chip has a small-engine CDI module
  (May 2008). **DOC**

### 9.2 Triggering the SCR without false fires
- **Gate-cathode termination decides noise immunity:** dV/dt capability varies **more than 100:1** with how the
  gate-cathode is terminated. **DOC** (onsemi AN1048).
- **Sensitive-gate SCRs** (I_GT < 200 µA) have no internal resistor: add ~1 kΩ gate-cathode. Higher values cut dV/dt
  immunity and max temperature. **DOC** (onsemi AN1048).
- **Gate-cathode cap:** shunts transients and filters drive noise, with a resistor still in parallel. It can improve a
  sensitive SCR's dV/dt **> 10×** with 100 nF, but does little for a standard-gate part (I_GT > ~5 mA, already a low
  internal resistance). Caps can raise failure risk under repetitive or high dI/dt. **DOC** (ST AN4030).
- **RC snubber** across the SCR limits dV/dt that could falsely turn it on. The cost is a big cap and a high-wattage
  resistor. **DOC** (onsemi AN-3008, thyristor patent US4047054).
- **Test:** in the real circuit, at the highest temperature, with the parts that have the lowest measured trigger
  current. **DOC** (onsemi AN1048). Add this to the abuse tests.
- **Takeaway (INF):** this supports §8 Rule 3: a standard-gate SCR, a gate resistor (plus a small cap only if bench
  tests show a need), an AC-coupled one-shot gate drive, and a snubber sized on the bench.

### 9.3 Interference from the HV stage and the step-up
- **Cause:** abrupt voltage changes. Fence makers reduce RFI by slowing the discharge (resonant transformer circuit)
  and shaping the pulse toward a sine/raised-cosine. **DOC** (energizer patents US4859868, US5767592). Old units: arcing
  contacts. An energizer on a long wire acts like a low-frequency transmitter. **DOC**
- **On radio boards generally:** on-board DC-DC converters are among the noisiest self-generated sources and
  desense GPS/cellular receivers. Fixes: small hot loop over a solid ground, antennas and coax away from switchers,
  near-field probing, and swapping the converter for a battery to confirm the cause. **REP** (Practical EMC, Altium,
  Interference Technology). Nothing specific to HV pulsers near GPS/LoRa was found.
- **What this means for the collar (INF):**
  1. The pulse board is a separate board away from the GPS and LoRa antennas, with the HV secondary routed away from both.
  2. The secondary floats, so discharge current never flows in logic ground. Star the pulse board's return at the cell.
  3. Series L / shaping on the primary (as fence chargers do) for a slower edge: less RFI and lower peak current.
  4. The charger switches only during the ~2 s ARM window. Firmware already has the fix it needs from before, and the
     radio doesn't transmit during ARM/FIRE.
  5. An open-circuit pulse (electrode off skin) arcs = broadband noise. Limit open-circuit voltage on the secondary.
  6. Bench test: a GPS fix and a LoRa packet during repeated ARM/FIRE cycles, with SNR/C/N0 logged against idle.

### 9.4 Open or reverse-engineered dog collars
- **No open dog-collar output-stage design was found.** The open ecosystem is RF control of commercial collars:
  **OpenShock** (ESP32 firmware, AGPL-3.0, ~1,000 commits; its KiCad hardware is transmitters/hubs), Shockies
  (Petrainer over 433 MHz), and protocol write-ups for Petrainer, PetRoom and SportDOG SD-400. **REP** (GitHub, project
  pages). All of it is the 433 MHz remote-trigger path the owner ruled out, and OpenShock's AGPL would be a problem anyway.
- One hobby project aims to replace a collar's firmware long term. Not followed up.
- **Patents are the best public description of collar output stages:** step-up transformer, secondary straight to
  the electrodes, output impedance < 1 kΩ for wet/hairy contact, multi-kV open circuit. **DOC** (US6184790, US6459378).
  Measured behaviour (8 × 1 ms pulse trains, output depends on neck impedance): Lines et al. 2013. **REP**

### 9.5 Other topologies to discuss (not yet compared)
| Topology | Energy limit | Fit |
|---|---|---|
| SCR capacitor discharge (owner's idea) | ½CV², hardware | Simple, proven (fences, CDI); pulse shape set by the transformer |
| Dog-collar burst (MOSFET chops the transformer) | firmware pulse count/width | Smallest; needs an added hardware limiter |
| **Current-controlled stimulator (TENS/EMS style)** | charge per pulse (current × time), hardware current limit | Open designs exist: a 300 V-compliance open stimulator (Howland current source on a boost, biphasic) in Sci. Rep. 2023, openTENS (H-bridge, hardware safety), a 150 mA open FES stimulator (Sensors 2022). Dose doesn't depend on skin impedance (wool, wet). Not yet checked for animal use or licence. **DOC/REP** |

## Sources
- Nofence safety instructions: https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/safety-instructions
- Halter system overview: https://halterhq.com/animal-welfare-charter/system-overview
- UTAS shock-energy project: https://www.utas.edu.au/tia/research/research-projects/project/livestock-production/behavioural-response-of-dairy-cows-to-virtual-fencing-training
- eShepherd/Vence voltage: https://encyclopedia.pub/entry/41598 ; https://www.merck-animal-health-usa.com/wp-content/uploads/sites/54/2025/06/10-Virtual-fences-are-not-more-stressful-than-conventional-electric-_2025_Range.pdf
- Lines et al. (e-collar characteristics): https://hiddenfence.com.au/?p=712 ; https://ncbi.nlm.nih.gov/pubmed/23315767
- Dog collar patents: https://patents.google.com/patent/US6184790 ; https://patents.google.com/patent/US6459378
- Energizer patents: https://patents.google.com/patent/US4394583 ; https://patents.google.com/patent/US4114185 ; https://patents.google.com/patent/AU2003100627A4/en
- Silicon Chip: https://www.siliconchip.com.au/Issue/SC/1993/April/A+Solar-Powered+Electric+Fence ; https://www.siliconchip.com.au/Issue/SC/1995/July/A+Low-Power+Electric+Fence+Controller ; https://www.siliconchip.com.au/Issue/SC/1999/April/High-Power+Electric+Fence+Controller
- Photoflash chargers: https://www.analog.com/en/products/lt3468.html ; https://www.analog.com/en/resources/technical-articles/photoflash-capacitor-chargers-fit-into-tight-spots.html ; https://www.analog.com/en/design-notes/photoflash-capacitor-charger.html
- IEC 60335-2-76 excerpts: https://cdn.standards.iteh.ai/samples/2975/6085cc0cfcf541aa9a82576e3a06ac83/IEC-60335-2-76-1997-AMD1-1999.pdf ; https://cdn.standards.iteh.ai/samples/100512/a3bc6105f4e4458f9072ba41ca021414/IEC-60335-2-76-2018.pdf
- SCR energizer patents: https://patents.google.com/patent/US6020658A/en ; https://patents.google.com/patent/US20090002912A1/en ; https://patents.google.com/patent/US5767592 ; https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/4859868
- CDI: https://siliconchip.com.au/Issue/2008/May/Replacement+CDI+Module+For+Small+Petrol+Motors ; https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/4036200
- SCR gate/snubber: https://onsemi.com/pub/Collateral/AN1048-D.PDF ; https://www.onsemi.com/pub/Collateral/AN-3008.pdf ; https://st.com/resource/en/application_note/an4030-gate-to-cathode-capacitor-impact-on-triac-immunity-and-reliability-stmicroelectronics.pdf
- EMI on radio boards: https://www.signalintegrityjournal.com/blogs/17-practical-emc/post/3350-mitigating-self-generated-interference-for-wireless-or-iot-products ; https://interferencetechnology.com/ten-tips-to-minimize-emi-from-on-board-dc-dc-converters/
- Open collar control: https://github.com/OpenShock/Firmware ; https://github.com/OpenShock/Hardware ; https://github.com/Aerizeon/Shockies
- Open stimulators: https://www.nature.com/articles/s41598-023-30545-8 ; https://osrtos.com/projects/opentens-open-source-electrical-stimulation-system ; https://doaj.org/article/750a251e12d24573b78d324d1f2a7b04
