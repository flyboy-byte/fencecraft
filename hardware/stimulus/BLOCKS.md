# Pulse stage: block spec (2026-12-08)

The collar pulse stage, block by block. Each block: what it must do, options, the proposed pick (PROPOSED (Claude)
unless marked owner), a first-pass circuit with values, parts (JLC stock 2026-12-08), how it is checked, open points.
Requirements now: [REQUIREMENTS.md](REQUIREMENTS.md); the 2026-12-08 design summary: [archive/DESIGN-2026-12-08.md](archive/DESIGN-2026-12-08.md). Nothing here is built or measured; circuits are first
passes for audit and for `sim/system.py`.

## Index
**Per-option files (start here to audit one option): [options/README.md](options/README.md).** This file keeps the history.
| # | Block | Proposed | Status | Owner choice needed |
|---|---|---|---|---|
| B1 | Interface and power in | 6-pin locking connector, local bulk cap | drafted | connector vs potted leads |
| B2 | Charger | discrete flyback, TDK ATB322524 | **simulated, a check** | — |
| B3 | Storage and energy ceiling | 6.8 µF 450 V, OV cut 330 V, TVS backup | **system sim passes** | — |
| B4 | ARM detect (CHG_FAST / CHG_SLOW) | charge pump from the ARM wave, two time constants | **system sim passes** | — |
| B5 | Dump and bleed | self-biased 600 V FET + 20 kΩ, held off while armed | **system sim passes** | — |
| B6 | VCAP sense | 11 MΩ / 100 kΩ to the ADC | drafted | — |
| B7 | FIRE trigger and interlock | AC-coupled one-shot, blocked while charging | **system sim passes** | — |
| B8 | Output switch | SCR, ground-referenced | **system sim passes** | SCR part |
| B9 | Output stage | **two carried to the schematic** (owner, #116 i): 1:40 transformer (sourcing open, #116 h) and opto-triggered 10-stage Marx | both simulated | transformer source route |
| B10 | Output clamp (off-skin pulse) | open | options only | **clamp route** |
| B11 | Delivery sense ("did current flow") | secondary-return shunt + VCAP drop | **CHOSEN (owner, #116 g)** | — |
| B12 | Layout, insulation, potting | 312 V rules on board, kV off board | notes | — |

## Whole-stage check: `sim/system.py` (2026-12-08, marks written before the first run)
Blocks B3-B8 and B11 as drawn below, charger averaged from `sim/charger.py` (VBAT 3.7 V), 1:40 into 400 Ω.
| Case | Mark | Result |
|---|---|---|
| T1 one pulse (charge, ARM stops, FIRE 10 ms later) | 1 pulse, > 2 A, > 0.08 J, VCAP < 30 V after 1 s, HIT > 0.5 V | **pass**: 312 V before, 5.1 A secondary, 0.17 J into 400 Ω, ~0 V after, HIT 2.36 V |
| T2 ARM stops, no FIRE | VCAP < 50 V within 1 s, no pulse | **pass**: 2.1 V |
| T3 FIRE edge while charging | no pulse, VCAP keeps rising | **pass**: 0 A; 271 → 299 V |
| T4 firmware never stops ARM | VCAP ≤ ~~340~~ 345 V (raised cut, 2026-12-09) | **pass**: 329 V (OV cut) |
| T5 FIRE stuck high, recharge, ARM stops | exactly 1 pulse | **pass**: 1; cap dumped after |
| T6 train of 3 | 3 pulses | **pass**: 3, 0.51 J into 400 Ω in total |
| T7 cell lost while charged | VCAP < 50 V within 1 s | **pass**: 2.1 V |
Bugs the run caught in the first draft (netlist, not idea): TVS backup drawn forward across the cap; the secondary's
polarity put the main lobe negative on the HIT shunt (the shunt goes at the winding end that swings positive: a
build note for B9/B11). Not modelled: charger switching (its own check), SCR di/dt and gate details, transformer
saturation, real TVS and comparator parts, temperature.

## Safety rules each block serves (`../docs/stimulus-scope.md` §8, AGENTS.md design rules)
| Rule | Blocks |
|---|---|
| Energy exists only while armed | B2 (no ARM wave, no switching), B4, B5 |
| ARM is dynamic (DC, low or floating = safe) | B2 (AC coupling), B4 (charge pump) |
| One pulse per FIRE edge; FIRE blocked while charging | B7 |
| Hardware energy ceiling per pulse | B3 (C value, OV cut, TVS) |
| The MCU can check before and after | B6, B11 |

---
## B1 Interface and power in
**Must:** carry VBAT, GND, ARM, FIRE, VCAP, HIT between the collar MCU board and this stage; survive the charger's
pulsed draw (up to ~1.0 A peaks at 450-560 kHz, ~0.5-1.2 W average for ~1 s per pulse) without browning out the MCU.
| Option | For | Against |
|---|---|---|
| **A. 6-pin locking connector (JST-GH 1.25 mm)** | swap boards, probe, rework | a connector in a wet, vibrating collar; must be potted over or sealed |
| B. Solder pads / flying leads into a potted module | most robust in the field | rework means cutting potting |
| C. Pogo pads to the MCU board | no cable | mechanical design not decided (owner: waits for hardware) |
Proposed: A now, B for field units. Pins: 1 VBAT, 2 GND, 3 ARM, 4 FIRE, 5 VCAP (0-3 V), 6 HIT (0-3 V peak hold).
Power in: 2 × 22 µF X5R 0805 at the flyback primary + 220 µF polymer bulk; no reverse diode (the drop costs charge
time; the connector is keyed). Open: the collar cell's own pulse capability (cell choice is in `hardware/collar/bom.py`).

## B2 Charger (simulated, `sim/charger.py`, the check)
Discrete flyback, TDK ATB322524 (1:10.2, 7 µH, C249001). ARM PWM → 1 nF / 2.2 kΩ AC coupling + BAT54 DC restore →
74LVC1G17 Schmitt buffer on VBAT → AO3422 (55 V, C37130; was HL2310A, Codex CP3 2026-12-11) → 0.75 Ω sense → GND; NPN (MMBT3904) from sense (22 Ω)
pulls the buffer input low at ~0.8 A. RCD clamp: US1M-class fast diode, 22 nF ∥ 22 kΩ to VBAT. Output US1M → C_STORE.
Result: 0 → 0.33 J (312 V) in 0.85 s at 3.5 V; ≤ 1.0 A; drain ≤ 37 V; DC ARM: no switching. Options considered and
dropped: LT3750/LT3751 (stock), split ±300 V (600 V dropped). Open: buffer part check at 3.0 V; ATB NRND (fallback
Coilcraft DA2032, 300 V rated, ~$7).

## B3 Storage and energy ceiling
**Must:** hold one pulse (~0.33 J nominal); cap the stored energy in hardware whatever firmware does.
Circuit:
- C_STORE: AISHI EGD2WM6R8G12OTG 6.8 µF 450 V, Ø10 × 12 mm, -40..105 °C (C106335, 31,403, $0.08). Through-hole.
- Reverse clamp: US1M across C_STORE (cathode to +), so a ringing discharge can't reverse the electrolytic.
- **Changed again 2026-12-09 (owner chose "raise the cut", STATE.md P12):** R10 41.2 kΩ 0.1 %: cut 333 V nominal, 322-345 V worst case, so the 312 V firmware target always fits; TVS backup to 2 × SMBJ180A (400-442 V) to stay above it. Worst case 1.10 J with 16.8 µF + 10 % (was 1.07 J).
- **Changed 2026-12-09 (STATE.md P1-P3): U2 is now a TP2021 with its own 1.248 V reference on VBAT, R10 42.2 kΩ, cut 325 V;
  the text below is the first design.** OV cut: TLV7031 comparator (315 nA, C2869832) powered from CHG_FAST (B4: alive only while armed, zero idle current);
  its own divider (independent of B6): 11 MΩ (4 × 2.74 MΩ 1206) / 41.2 kΩ → 330 V = 1.23 V against an LM4041-1.2
  reference fed from CHG_FAST. Output high → pulls the B2 buffer input low (same node as the current cut): no switching.
- Last backup: ~~2 × SMBJ170A in series (Vbr 209 V each, ~418 V; C41376104, 28,505)~~ 2 × SMBJ180A (VBR 200-221 V each, 400-442 V; Ruilon C28657, since 2026-12-09) across C_STORE, under the cap's 450 V.
Energy per pulse: nominal ½ × 6.8 µF × 312² = 0.33 J; worst case +20 % C at the 330 V cut = 0.44 J; if the OV cut failed
too, the TVS at ~420 V: 0.72 J (all INF, arithmetic). Per shock (3-4 pulses) is a firmware limit (open, firmware model).
| Option for the ceiling | For | Against |
|---|---|---|
| **C value + OV comparator + TVS (proposed)** | three independent layers | TVS conducts the charger's ~1 W if both other layers fail: it heats, check its steady rating |
| C value + charger IC regulation | IC does it | no stocked IC (B2) |

## B4 ARM detect: CHG_FAST and CHG_SLOW
**Must:** tell the board "armed" from the ARM wave itself; a DC, low or floating ARM reads as not armed.
Circuit: ARM → 100 nF → BAT54S doubler → **CHG_FAST**: 100 nF ∥ 10 kΩ (τ ≈ 1 ms; ~4-5 V while ARM runs at ≥ 40 kHz).
CHG_FAST → BAT54 → **CHG_SLOW**: 1 µF ∥ 220 kΩ (τ ≈ 0.22 s).
Uses: CHG_FAST powers the OV comparator and its reference (B3) and blocks FIRE (B7). CHG_SLOW holds the dump off (B5).
Result: after ARM stops, FIRE is allowed after ~3-5 ms (charger certainly off) and the cap dumps after ~0.3-0.4 s if no
FIRE came: the firmware fires inside that window, and a stopped or crashed MCU leaves the cap dumped within ~1 s.
(v0 lesson, 2026-11-26: one shared CHG node meant a charged cap couldn't be held; two time constants fix it.)

## B5 Dump and bleed
**Must:** empty the cap whenever not armed, battery present or not.
Circuit: BSS127S (600 V, 70 mA, C154890, 42,733) with 2 × 10 kΩ 2 W 2512 in series (FRP2512F1002TS, C52033501; each sees
≤ 156 V, under its 200 V rating) from C_STORE+ to GND. Gate self-biased from C_STORE: 10 MΩ (4 × 2.49 MΩ 1206) → gate,
15 V zener + 1 nF to GND (τ ≈ 10 ms). Hold-off: MMBT3904 from gate to GND, base from CHG_SLOW via 100 kΩ.
Numbers (INF): τ = 20 kΩ × 6.8 µF = 0.14 s; 312 → 30 V in ~0.32 s; first-instant 4.9 W shared by two 2512s (check
their pulse curve). Passive bleed with no dump: the two dividers and the gate feed in parallel, ~3.7 MΩ, τ ≈ 25 s.
| Option | For | Against |
|---|---|---|
| **Self-biased FET dump (proposed)** | works with the cell removed | 31 µA through the gate feed while charged (seconds only) |
| Passive bleed only | simplest | τ ≈ 25 s: a charged cap sits for a minute |
| Dump through the output transformer (fire into the load) | no extra parts | a shock as the way to make safe: no |

## B6 VCAP sense
11 MΩ (4 × 2.74 MΩ 1206, each ≤ 85 V) / ~~100 kΩ → 312 V = 2.81 V~~ 82.5 kΩ (2026-12-09, P13) → 312 V = 2.33 V, 418 V = 3.12 V; 100 nF at the ADC pin (MCU ADC needs a
low source impedance). Independent of the OV divider (one failed resistor can't defeat both). Open: 1206 resistor
working voltage and tolerance stack.

## B7 FIRE trigger and interlock
**Must:** one gate pulse per FIRE rising edge; no pulse from a DC level; no pulse while the charger can run.
Circuit: FIRE → 10 nF → node T (10 kΩ to GND, τ 100 µs) → 1 kΩ → NPN Q_F (MMBT3904); Q_F collector ← VBAT via 47 Ω
→ SCR gate (1 kΩ gate-cathode resistor, 10 nF gate-cathode cap for dv/dt). Gate current ≈ (3.5 - 0.2 - 1.3) / 47 ≈ 40 mA
for ~170 µs (BT151 IGT ≤ 15 mA). Interlock: NPN Q_I from node T to GND, base from CHG_FAST via 100 kΩ: while armed, an
edge on FIRE can't reach Q_F.
| Option | For | Against |
|---|---|---|
| **Discrete one-shot + interlock (proposed)** | 4 parts, analysable | RC timing spreads with temperature |
| 74LVC1G123 monostable | precise width | a powered IC that must be alive and correctly wired; a stuck output = repeated gate drive |

## B8 Output switch
**Must:** dump C_STORE into the transformer primary on a gate pulse; turn off after (current through it falls under
I_H once the cap is empty, since the charger is off by the interlock).
| Option | For | Against |
|---|---|---|
| **BT151D 600 V DPAK (C967628, 22,431, $0.20)** | 1.9× margin at 312 V, standard-gate noise immunity | di/dt rating to check against ~37 A/µs |
| JieJie JCT151K-800R (C191693, 9,881) | 800 V | same class; not needed at 312 V |
| IGBT / MOSFET | can turn off on command (cut a pulse short) | needs gate drive held for the pulse; a stuck gate = continuous conduction while charging |
Peak ~214 A for ~15 µs into 400 Ω (sim): I²t ≈ 0.34 A²s against ~45 A²s for this class (INF): fine on heat; di/dt open.

## B9 Output transformer and series L (sourcing unresolved)
**Must:** step ~312 V to kV (1:40 proposed), carry ~0.33 J pulses of ~15 µs, survive saturation when firing into air,
insulate kV secondary to primary and core.
Target spec (first pass, INF): N1 ≈ 30, N2 ≈ 1200, Ae ≥ 1.2 cm², power ferrite, primary-referred series L ≈ 7.5 µH
(leakage or discrete), secondary DCR ≤ ~100 Ω, hipot ≥ 15 kV secondary to primary/core, potted, -40..85 °C.
| Option | For | Against | Fits 5 / 100 / 1000 |
|---|---|---|---|
| **A. Custom wound to our spec (winding house)** | the right part; repeatable | spec + samples + measurement; lead time and MOQ unknown | samples / yes / yes |
| B. A battery fence energiser's output transformer (spare part or teardown, 0.1-0.5 J class) | made for exactly this pulse energy | heavy (tens of g, INF), ratio unknown, supply by SKU uncertain | yes / maybe / no |
| C. Small-engine CDI ignition coil | cheap, everywhere | ~100 g+, ratio ~1:100, made for µs sparks | bench only |
| D. Hand-wound on a catalog E-core + bobbin (Ae ~1.2 cm²) | owner can make 5; any ratio | 1200 secondary turns by hand; insulation by hand | yes / no / no |
Proposed: D or B to get first numbers, A for collars; ask a winding house for a quote on the A spec now (lead time).
Series L: as designed leakage (no part, but a controlled spec at the winding house) or a discrete air-core coil (~7.5 µH,
a few turns, catalog-controllable): open.

### B9 architectures, one stint each (owner, 2026-12-08: design every one we've gone round on; all six carried to the board as fitting variants, #116 k)
Same front end (B1-B8, B11). Each stint: circuit as a variant in `gen/gen_sch.py`, `sim/output_compare.py --only <X>`
on the same five loads, sized for ~0.14 J into 400 Ω (what A gives), one row here.
| # | Architecture | Stint | Into 400 Ω | Into 50 Ω (wet) | Into hair / air | Output parts | Status |
|---|---|---|---|---|---|---|---|
| A | 312 V store, 1:40 output transformer | done earlier | 0.136 J, 2.1 kV, µs | 0.022 J | 24 kV linear model (saturates) | 1 custom transformer | sim + netlist (XFMR) |
| B | opto-triggered 10-stage Marx | done earlier | 0.147 J, 3.0 kV, µs | 0.126 J | 3.1 kV appears | ~90 catalog | sim + netlist (MARX) |
| C | Cockcroft-Walton ladder off the flyback secondary | **4, done** | 0.129 J, 2.9 kV, µs | 0.126 J | through 1/2/4 kV gaps 0.128 J; 2.8 kV left on the stack into air | 18 film caps, 18 diodes, 10 SCR + 10 opto string | sim + netlist (CW) |
| D | direct 312 V, no step-up | **1, done** | 0.160 J, 312 V, **1.3 ms** | 0.160 J | **nothing: 312 V can't cross hair (INF, unmeasured)** | none | sim + netlist (DIRECT) |
| E | hybrid: kV trigger breaks the hair, energy at 312 V | **2, done** | 0.161 J, ms | 0.160 J | 5.4 kV into air; through 1/2/4 kV gaps: **0.160 J** | 1:20 trigger coil (**no catalog part found**), 2nd SCR, 47 nF, 16 × US1M | sim + netlist (HYBRID) |
| F | 600 V split ±312 V + 1:20 transformer | **3, done** | 0.159 J, 2.4 kV, µs | 0.026 J | through 1/2/4 kV gaps 0.159 J | custom 1:20 transformer, 2nd charger, floating opto trigger | sim + netlist (SPLIT); owner reversed (#116 c) |
Dead, no stint: breakover-cascade Marx (failed, A1); a fence-energiser transformer (a sourcing route for A).
Hair-gap model (stint 2): a gap that conducts above V_bd and holds while > 50 mA flows, then 400 Ω. V_bd is
unmeasured; run at 1, 2, 4 kV. Delivered through the gap: A 0.136 J (all three), B 0.327 J (the 0.33 J-stored Marx of
the comparison), D **0** (312 V never breaks it), E 0.160 J. So D only works if hair breaks below ~300 V, and E is D
plus a ~2 mJ kV starter.
E notes: kV only for breakdown, energy at 312 V, so the output magnetics are tiny (2.3 mJ) instead of the full pulse;
but no stocked trigger coil was found (JLC, a DigiKey search), so its one magnetic is still a sourcing question,
smaller than A's. Relies on the hair arc holding at 312 V once struck (INF, the model assumes it).
F notes: half A's SCR current (118 vs 213 A), otherwise A's trade-offs plus a second charger, a floating trigger and
624 V spacing; still a custom transformer. Its negative rail has only a passive bleed (tau ~11 s): no dump, OV cut or
sense there (level-shifted control, not designed). The linear transformer model gives nonsense into air (cap "left"
at -8 kV): ignore A and F open-circuit numbers until saturation is modelled.
C notes: no AC drive needed after all (the flyback secondary swings ~-37..+312 V, ~350 V per stage, as in CRT TVs),
but it needs B's whole switch count again (10 SCR + 10 opto, blocking 3.1 kV) plus 36 ladder parts, and the stack top
is a standing 3 kV: the switch string's sharing resistors leak ~0.14 mA DC into the animal while charged, and there is
no dump for stages 2-9 beyond the bleed. Its OV cut needs re-setting (stage 1 sits at ~350 V). Dominated by B on every
count found so far.
D notes: simplest possible (no output parts at all); the pulse is ms long, not µs (IEC 60335-2-76 allows up to 10 ms,
INF from memory of the standard, check); full energy into a wet animal, like B; useless if the hair gap needs kV.

### B9 data round (2026-12-08): capability, part stress, module numbers. Data, not choices (owner: lock nothing)
**Capability map** (`sim/capability.py`; energy into the animal, J; models as in output_compare.py, each at its stint size):
| | 25 Ω | 50 | 100 | 200 | 400 | 800 | 1.6k | 3.2k | gap 0.3 kV | 0.5 | 1 | 2 | 3 | 4 | 6 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A XFMR | 0.011 | 0.022 | 0.042 | 0.078 | 0.136 | 0.209 | 0.272 | 0.299 | 0.136 | 0.136 | 0.136 | 0.136 | 0.136 | 0.136 | 0.136 |
| B MARX | 0.155 | 0.157 | 0.158 | 0.159 | 0.159 | 0.159 | 0.159 | 0.158 | 0.158 | 0.158 | 0.158 | 0.158 | 0.158 | 0.158 | 0.158* |
| C CW | 0.123 | 0.126 | 0.127 | 0.128 | 0.129 | 0.129 | 0.129 | 0.129 | 0.128 | 0.128 | 0.128 | 0.128 | 0.128 | 0.128 | 0 |
| D DIRECT | 0.159 | 0.160 | 0.160 | 0.160 | 0.160 | 0.160 | 0.160 | 0.156 | 0.159 | 0.159* | 0 | 0 | 0 | 0 | 0 |
| E HYBRID | 0.160 | 0.160 | 0.160 | 0.160 | 0.161 | 0.161 | 0.161 | 0.158 | 0.159 | 0.159 | 0.160 | 0.160 | 0.160 | 0.160 | 0 |
| F SPLIT | 0.014 | 0.026 | 0.051 | 0.093 | 0.159 | 0.238 | 0.299 | 0.318 | 0.159 | 0.159 | 0.159 | 0.159 | 0.159 | 0.159 | 0.159 |
\* depends on 2× LC ringing in the model (1 µH, 50 pF): fragile, not a capability. Read across: A and F deliver
**27× more into a dry animal than a wet one**; B-E are flat (same energy whatever the skin). Which is better is a
welfare and effectiveness question, not settled here. Hair breakdown voltage decides D (≤ ~0.3 kV) and E (≤ ~5 kV).

**Part stress found** (datasheet numbers DOC; the rest INF or sim):
- **Storage-cap ESR kills A and F with an electrolytic.** Sim, 400 Ω: ESR 0/1/3/6 Ω gives A 0.135/0.057/0.024/0.013 J;
  D 0.160/0.159/0.159/0.157 J. A 450 V electrolytic's ESR is ohms (INF: datasheets give tan δ at 120 Hz only). So A and
  F need a polypropylene film store: 10 µF 500 V, KNSCHA C55250713, $0.85, 27.5 mm pitch (large). D and E keep
  electrolytics. **Done 2026-12-08:** XFMR C6 is a 6.8 µF 500 V PP film (JURCC C47279143, $0.87, 131 in stock, body
  31 × 16.5 × 28 mm, keeps 0.33 J at 312 V so the OV cut is unchanged); SPLIT C17/C18 are 3.3 µF 500 V PP films (JURCC
  C47279117, $0.46, 90 in stock, 24.5 × 12 × 22.5 mm). Both are "not for reflow" (datasheet): hand or wave soldered,
  like the other THT parts. Second source with depth: Faratronic C328775 3.3 µF 450 V polyester, 1906 in stock (polyester
  has more loss than PP; untested in the sim). The 28 mm height sets the enclosure height if XFMR is fitted.
- **BT151D** (FUXINSEMI datasheet, DOC): I_TSM 95 A (10 ms), I²t 45 A²s, di/dt 50 A/µs at I_G = 2 × I_GT, I_L 50 mA,
  I_H 40 mA, dV/dt 200 V/µs. A: 213 A peak, 37 A/µs (74 % of di/dt), peak 2.2× the 10 ms surge figure for a 15 µs pulse
  (the datasheet doesn't cover µs pulses: test). B, C, D, E: turn-on di/dt through ~1 µH of wiring is hundreds of A/µs
  for the first ns, though peaks are only 1-50 A: a small series inductor (~6 µH at 312 V, more at 3 kV) would bring it
  inside the rating, one part per switch (INF). Gate drive 40 mA = 4× I_GT: meets the di/dt test condition.
- **Reverse clamp US1M on the store (A, F):** carries the ring-back current, tens to ~100 A for µs (INF) against a
  30 A (8.3 ms) surge rating (typical for the class, INF): a bigger diode (3 A class) is the likely change.
- **Dump resistors** (2 × 10 kΩ 2 W 2512): 0.08-0.17 J each per dump in ~0.1 s; the 2512 pulse curve isn't on the LCSC
  listing: check the FOJAN datasheet, or split into more resistors.
- **Supply depth** (JLC stock 2026-12-08): ATB charger transformer 641 (NRND) limits every variant; B's film cap
  (793 in stock, 10 per board) limits B to ~79 boards from one listing (other 0.33 µF 450 V films exist).

**Module numbers** (`gen/module_metrics.py`, rerun after depth round 2's L1 and drive rework; every placed part has an LCSC number since 2026-12-08, prices from the JLC
snapshot that day, 100-qty = 0.8 × for generics (INF); courtyard area is a floor, HV spacing comes on top; off-board
magnetics not counted; stock limit = the scarcest listing ÷ how many a board uses):
| Variant | Parts | THT | Courtyard mm² | Parts $ @1 / @100 | Off-board | Stock limit (boards) |
|---|---|---|---|---|---|---|
| D DIRECT | 84 | 3 | 1271 | 4.34 / 3.34 | - | 630 (2.74 M divider resistor; other makers exist) |
| E HYBRID | 105 | 5 | 1958 | 4.95 / 3.83 | trigger coil | 630 (same) |
| A XFMR | 83 | 4 | 1876 | 4.55 / 3.68 | transformer | 131 (6.8 µF film store) |
| F SPLIT | 112 | 6 | 2479 | 6.57 / 5.18 | transformer | 45 (3.3 µF film stores) |
| C CW | 180 | 30 | 5194 | 9.10 / 7.14 | - | 50 (0.15 µF films, 18 a board) |
| B MARX | 173 | 21 | 4886 | 9.72 / 7.65 | - | 79 (0.33 µF films, 10 a board) |
Every limit is one listing on one day; each film value has other makers at LCSC not yet compared. The ATB charger
transformer (641, NRND) sits behind all of them. **Temperature gap found:** the JST GH connector (and its clone) is
rated -25 °C; the collar needs -40 °C (AGENTS.md outdoor rule): a -40 °C connector or soldered leads is open.

**Board size** (`gen/gen_pcb.py`, 2026-12-08, rerun after depth round 4: A/F hot lead off the board, hybrid zone gap
for its 5.4 kV open-air output (27 mm uncoated / 15.7 mm coated); every footprint packed by zone at a fixed 62 mm width, unrouted; a size
estimate, not a layout. HV gaps between zones from IPC-2221B Table 6-1 as transcribed by Altair: B2 uncoated 2.5 mm
for 301-500 V + 0.005 mm/V above; B4 coated 0.8 mm + 0.00305 mm/V. Transcriptions disagree (JLCPCB's blog gives B2 0.5 mm,
B4 0.4 mm for 301-500 V): **confirm against the standard before layout**. Single-variant rows pack only that variant's
fitted parts. Routing usually adds area (INF):
| Board | Uncoated W × H | Coated W × H | Tallest part |
|---|---|---|---|
| D DIRECT | 62 × 43 mm (2.4 × 1.7 in) | 62 × 41 mm | 13 mm electrolytic |
| A XFMR | 62 × 53 mm (2.4 × 2.1 in) | 62 × 51 mm | 28 mm film store |
| F SPLIT | 62 × 71 mm (2.4 × 2.8 in) | 62 × 67 mm | 22.5 mm films |
| E HYBRID | 62 × 89 mm (2.4 × 3.5 in) | 62 × 76 mm | 13 mm electrolytic |
| B MARX | 62 × 136 mm (2.4 × 5.4 in) | 62 × 127 mm | film stack, 17.5 mm kV gap |
| C CW | 62 × 143 mm (2.4 × 5.6 in) | 62 × 134 mm | same |
| all six on one board | 62 × 377 mm (2.4 × 14.8 in) | 62 × 338 mm | - |
Read across: the kV routes (B, C) are about twice the board of the 312 V routes, and the all-in-one board is a long
development strip, not a collar board. That's the cost of carrying all six on one PCB (#116 k); a per-variant
board is the alternative (a choice for the owner when it matters, not made here).

### B9 depth round 5 (2026-12-08): D through the system safety sequences, and its DC fault. Sim, not physical
`python3 sim/system.py --variant DIRECT` (B9 swapped for store -> L1 6.8 µH -> 400 Ω -> SCR -> 0.5 Ω shunt; marks as A's,
written before the run; the pulse counter's threshold was changed after the first run from 1 A to 0.3 A because D's
peak is physically 312 V / 400 Ω = 0.78 A and the transformer threshold counted none of its pulses: a counter fix, not
a retuned gate). Results:
| Case | D result | Mark |
|---|---|---|
| T1 one pulse | 1 pulse, 0.78 A peak, **0.329 J into 400 Ω** (A: ~0.14 J), VCAP 2 V 1 s after | pass |
| T1 HIT (delivery sense) | **0.31 V** | **fail (> 0.5 V)**: 0.78 A × 0.5 Ω minus the BAT54 drop. A real D finding: firmware may still read 0.31 V, but at 3.2 kΩ (0.1 A) HIT would be ~0 V. Options, not chosen: a 2.2-4.7 Ω shunt for D (I²R loss < 1 % of the pulse, INF), or HIT from VCAP's drop instead of a shunt |
| T2 no FIRE, dump | VCAP 2 V 1 s after ARM stops | pass |
| T3 FIRE while charging | no pulse, VCAP keeps rising | pass |
| T4 ARM never stops | VCAP max 328.8 V (OV cut) | pass |
| T5 FIRE stuck | 1 pulse | pass |
| T6 train | 3 pulses, 0.99 J total | pass |
| T7 cell lost | VCAP 2 V 1 s after | pass |
| T8 output SCR shorted, ARM 1 s | **21.5 mA DC through the animal**, VCAP held at 8.6 V | rule catches it (VCAP < 150 V at 0.3 s) |
T8 replaces the hand estimate (~32 mA at ~12 V) with a sim figure from the averaged charger model (its low-voltage
power is extrapolated: INF). Without the firmware rule, 21.5 mA flows for as long as ARM runs; with it, ~0.3 s. Whether
0.3 s of ~20 mA DC is acceptable is a safety judgment for the owner, not settled here (perceptible, under the
let-go range for a person by common tables, INF). B and E share this fault (DC path); A, F and C do not.

### B9 barriers to a qualified, manufacturable module (2026-12-08; summary of rounds 1-4, no winner, #117)
Evidence levels: **sim** (ngspice in this repo), **doc** (datasheet/standard), **reason** (worked by hand, INF), **—**
(nothing yet), **phys** (only a built board, an animal or the field can settle it). ✓ = met at that level; ✗ = a known
barrier; ? = open.
| Criterion | A XFMR | B MARX | C CW | D DIRECT | E HYBRID | F SPLIT | Closes by |
|---|---|---|---|---|---|---|---|
| Energy into 50-3200 Ω | ✓ sim (rises 27× wet→dry) | ✓ sim (flat) | ✓ sim (flat, 0.11-0.13 J) | ✓ sim (flat) | ✓ sim (flat) | ✓ sim (rises) | phys |
| Through hair | ✓ sim to 6 kV gaps | ✓ sim to 4 kV* | ✓ sim to 4 kV | ✗ sim above ~0.3 kV | ✓ sim to 4 kV | ✓ sim to 6 kV | **phys: V_bd unmeasured** |
| Open-air voltage (insulation) | ✗ 21-24 kV off-board lead | ~3.1 kV on board | ~3.0 kV standing | 0.31 kV | 5.4 kV on board | ✗ 21-24 kV | doc (insulation parts) + phys |
| Single fault → safe | ✓ reason (no DC) | ✗ reason (DC via charger) | ✓ reason (string redundant); stages 2-9 no dump | ✗ sim: 21.5 mA DC until firmware stops ARM (round 5) | ✗ reason (DC) | ✓ reason; − rail logic-sim only | firmware VCAP-rise rule (PROPOSED) + per-variant sim |
| System safety sequences | ✓ sim (system.py) | — | — | ✓ sim except HIT 0.31 V (round 5) | — | — | sim (system.py --variant) |
| Hardware energy cap | ✓ reason (≤0.60 J at TVS) | ✓ (0.29) | ✓ | ✓ (0.29) | ✓ (0.29) | ✓ + rail; − rail via shared cut | reason ✓ |
| Cold (-40 °C) triggering | ✓ doc+sim (25 °C models), cold by hand | same + opto drive | same + opto drive | same | same | same + opto drive | phys (cold soak) |
| Switch stress in rating | ✓ sim 37 A/µs; µs surge beyond datasheet | ? models can't answer | ? same | ✓ reason with L1 | ✓ reason with L1 | ✓ sim 20 A/µs | B/C: vendor SPICE model or phys; A: phys |
| Magnetics sourced | ✗ custom: N·Ae ≥ 100 turn·cm², ≥ 25 kV | none needed | none | none | ✗ trigger coil: no source found | ✗ custom: N·Ae ≥ 170 | sourcing / winding |
| HV spacing values | ? IPC-2221B transcriptions disagree | same | same | same | same | same | doc (the standard itself) |
| Supply depth (one JLC listing) | 131 (film) | 79 (film) | 50 (film) | 630 | 630 | 45 (film) | more makers compared; ATB charger 641 NRND behind all |
| Assembly (THT parts) | 4 | 21 | 30 | 3 | 5 | 6 | doc ✓; films not reflow-safe |
| Parts $ / board @1 | 4.55 | 9.72 | 9.10 | 4.34 | 4.95 | 6.57 | doc ✓ (LCSC 2026-12-08) |
| Board (uncoated) | 62×53 mm | 62×136 | 62×143 | 62×43 | 62×89 | 62×71 | layout |
| All parts -40 °C | ✗ J1 connector -25 °C (shared) | same | same | same | same | same | doc (another connector) |
| Production test | — | — | — | — | — | — | design: self-test with VCAP + HIT into a fixture resistor |
\* B through 6 kV gaps relies on model ringing (round 1 table). Shared by all six: the charger, OV cut, ARM detect,
dump, VCAP sense, FIRE drive and delivery sense: **sim** (charger.py, system.py) for the logic, **phys** for everything.
**Only physical evidence closes:** hair breakdown voltage and skin impedance; whether a given energy turns a cow; SCR µs
surge; cold soak; moisture and potting; a real transformer's losses and breakdown. **Simulation can still close:**
per-variant system sequences (B-F), the VCAP-rise firmware rule, B/C switch stress if a vendor SCR SPICE model exists.

### B9 depth round 2 (2026-12-08): faults, switch stress, cold triggering. Data, not choices
**Single faults, per variant** (reasoning from the netlists, INF; nothing simulated unless stated). The question for
each: what reaches the animal, and does anything stop it.
| Fault | A XFMR | B MARX | C CW | D DIRECT | E HYBRID | F SPLIT |
|---|---|---|---|---|---|---|
| Output switch shorted | one pulse as the store empties through the primary, then the transformer blocks DC: **animal sees no DC** | animal sits from the stack top to GND: store empties through the charge chain at 312 V, then **charger DC through the animal** while ARM runs | one switch of the 10-SCR string shorted: the other 9 still block (9 × 600 V) | animal straight on the store: one 312 V discharge, then **charger DC through the animal** while ARM runs | as D | transformer-coupled as A; the negative rail's own faults are unguarded (no dump/OV) |
| What limits it | primary DC only loads the charger (current cut 0.8 A) | the charger's ~0.4 W average and firmware stopping ARM (it sees VCAP not rising and HIT current with no FIRE) | the string's redundancy | same as B | same as B | as A |
| OV cut fails | TVS pair holds ~380-420 V: 0.60 J on 6.8 µF (vs 0.33) | 0.29 J on 3.3 µF of stages (stage 1 only is watched) | ladder stage 1 at ~350 V by design: OV threshold not yet reset for CW (known) | 0.29 J | 0.29 J | + rail as A; - rail **unbounded by its own parts** (tracks + rail through the shared switch only) |
| Dump fails open | store bleeds through the two 11 MΩ dividers: tau ~37 s | ~18 s, stages bleed through the charge chain | stages 2-9 have no dump at all (known) | ~18 s | ~18 s | - rail 3.3 MΩ bleed, tau ~11 s |
| FIRE stuck high | one pulse (edge-coupled C12) | same | same | same | same | same |
Read across: **D, E and B are DC-coupled**: a shorted output switch lets the charger push DC through the animal until
firmware stops ARM. A and F are transformer-coupled and fail to "no output". C's string is redundant against one short.
Every variant stays under the 1 J stored cap (#113) even on the TVS backup. A DC-coupled variant could add a hardware
stop (e.g. a series fuse or a DC-blocking output cap); not designed.

**Switch stress, measured where the models allow:**
- D, E: 312 V across ~1 µH of wiring is ~312 A/µs at Q8 turn-on, 6× the BT151D's 50 A/µs (FUXINSEMI datasheet). Fixed
  in the netlist: L1 6.8 µH 8 A (Vishay IHLP-2525CZ, C506575, $0.59), ~40 A/µs. Its L/R time (0.14 µs at 50 Ω) is
  negligible against the ms pulse (INF). A: the transformer leakage already sets ~37 A/µs.
- B (Marx): two sweeps of output inductance 1-220 µH (scratch runs on sim/marx_trigger.py, with and without 50 nH per
  stage loop). **Energy holds at 0.13-0.15 J** across them, so an output inductor costs nothing. **Switch peak current
  and di/dt are not usable**: 60-220 A peaks into 400 Ω where the load can only take ~8 A, i.e. artefacts of the
  behavioural SCR. Marx switch stress needs a vendor SPICE model or a bench measurement.
- Trigger coil for E: not in the JLC catalog (searched "trigger", "high voltage" in Power Transformers: none). Leads:
  Excelitas TR-180B (through-hole flash trigger transformer, listed at DigiKey, ratings not seen); Murata/Pulse MAX253
  family is general-purpose. Still open.

**Cold triggering (-40 °C), from the datasheet curves (scaled):**
- BT151D Fig. 6: I_GT ×2.4 (24 mA max), I_L and I_H ×1.85. The old drive (emitter follower whose base was the decaying
  FIRE edge, 47 Ω) gave ~31 mA at the start of the pulse, falling: under the 2 × I_GT di/dt test condition.
- MOC3052 (UMW) Fig. 3: I_FT ×1.25 (12.5 mA max); Fig. 4: pulses under 100 µs need more (×2-3 at 10-30 µs); Fig. 1: LED
  V_F ~1.45 V at -55 °C. The old LED drive (same follower, 100 Ω) gave ~10 mA for a few tens of µs: **Marx, CW and
  SPLIT optos might not have fired at all** (marx_trigger.py drove them from ideal 5 V sources, so it never saw this).
- **Reworked (gen_sch.py B7, all variants):** U5 Schmitt buffer on VBAT makes a clean ~120 µs pulse (LEDG) from the FIRE
  edge; Q7 (now SS8050, C2150) follows it for the SCR gates through 22 Ω; Q11 (HL2310A) switches every opto LED cathode,
  LEDs fed from VBAT through 68 Ω (27 mA cold at 3.3 V, 44 mA at 4.2 V; abs max 60 mA). sim/system.py runs the new
  drive with a gate junction added to its SCR model: **71 mA peak, 137 µs above 48 mA per pulse at 3.7 V**, all 7
  sequences still PASS. Cold low-battery corner by hand: ~55 mA (INF).

### B9 depth round 3 (2026-12-08): gaps closed or bounded. Data, not choices
- **F SPLIT negative rail: dump and OV cut designed** (gen_sch.py R273-R287, Q12, Q13, U6, U7, D13, D14, C19). A
  BSS127S dump with its source at NEG, gate fed from GND through 4 × 2.49 MΩ and clamped 15 V, held off by a PC817C
  (GOODWORK C3025164, 5 kV rms, CTR >= 200 %, -55..110 °C) whose LED runs from VBAT only while CHG_SLOW is up: no
  battery or no charging = dump on. OV: 4 × 2.74 MΩ from NEG to a node tied to VREF by 41.2 kΩ crosses 0 V at
  -326 V; a second TLV7031 (IN+ GND, IN- that node) ORs into the existing cut transistor Q3. A logic check (scratch
  ngspice, ideal opto as a current source of 2 × LED current): dump gate 0 V while charging, 14.9 V otherwise; cut low
  at -330 V, high at -340 V; LED 0.73-1.13 mA (opto sinks ~50 × the 31 µA gate feed). Footprint OPTO_SMD4_LS10.3
  generated from the EasyEDA land pattern (KiCad's SMDIP-4_W9.53mm sits 0.46 mm wider). Sense on this rail: still none.
- **C CW OV threshold: not a fault, a choice.** Stage 1 is the HV node, so the 330 V cut simply stops it at 330 V:
  ladder top ~2.97 kV instead of ~3.1 kV, ~0.114 J instead of 0.128 J (energy ∝ V², INF). Raising the cut to ~370 V
  would need the TVS backup raised too: 349 V is already above two SMBJ170A's 340 V stand-off, so the TVS leaks at the
  ladder's normal point (DOC stand-off, effect INF). Either is a recorded option.
- **Dump resistors: within rating.** FOJAN FRP2512 datasheet: 2 W, 200 V working, 400 V overload; short-time overload
  test 5 × rated (10 W) for 5 s. A dump puts <= 0.17 J in each resistor, peak ~2.4 W for ms, 156 V each (210 V each
  if the TVS backup holds 420 V: above working, under overload).
- **DC-coupled variants (B, D, E) after a shorted output switch: only firmware can stop it.** The charger is a
  constant-power source (~0.4 W): into 400 Ω that is ~12 V, ~32 mA through the animal while ARM runs (INF). The HIT
  shunt sees 3 mV (0.1 Ω): below the ADC's use. A fuse can't tell 32 mA from normal. A DC-blocking output cap would
  need ~10 × the store to pass 90 % of the energy (C_b/(C_s+C_b)): 30 µF at 312 V, impractical. What works is a
  firmware rule: **VCAP must reach ~150 V within ~0.3 s of ARM starting (T3 reaches 271 V by 0.49 s), else stop ARM and
  flag a fault** (PROPOSED (Claude), not in firmware yet). Exposure until then: ~0.1 J as low-voltage DC (INF).
  A and F need no such rule for this fault (the transformer blocks DC), though the rule also catches other faults.

### B9 off-board magnetics, what to source or wind (2026-12-08; INF from the sim models, no core picked)
The models are linear, so they never saturate; these numbers say what core a real part needs. Core flux is set by the
volt-seconds across the magnetising inductance, i.e. the secondary voltage referred to the primary, not the store voltage
(the 7.5 µH series L drops most of the store voltage at 400 Ω).
| | A XFMR 1:40 | F SPLIT 1:20 | E HYBRID trigger 1:20 |
|---|---|---|---|
| Primary drive | 6.8 µF at 312 V through 7.5 µH | 3.3 µF ×2 at ±312 V (624 V) through 30 µH | 47 nF at 312 V |
| Pulse (half period, model) | ~24 µs | ~same order | ~1-2 µs |
| Volt-seconds at 400 Ω | ~0.5 mV·s (53 V referred × ~15 µs) | ~1 mV·s | - |
| Volt-seconds dry / open | up to ~5 mV·s (312 V × 24 µs × 2/π) | up to ~10 mV·s | ~0.6 mV·s |
| N_pri × Ae at ΔB 0.3 T (ferrite, unipolar, hot) | 17 turn·cm² at 400 Ω; 170 for no saturation open | 34; 340 | ~20 |
| Secondary insulation | open-air ~21-24 kV (round 4): >= 25 kV or a clamp | same | ~5.4 kV open-air (sim) |
| Energy per pulse | 0.14 J delivered | 0.16 J | 2.3 mJ |
~~**A useful choice the linear model hides:** size the core to saturate ... a built-in voltage limit~~ **Withdrawn
2026-12-08 (round 4, sim/xfmr_sat.py):** saturation does not limit the open-air voltage. Into open air the pulse is a
fast ring (~1.4 µs) whose volt-seconds never reach saturation, so A and F reach ~21-24 kV whatever the core; the
earlier "linear-model artefact" label was also wrong: it is real resonant step-up (2 × 312 V × 40), limited only by
losses, winding capacitance (15-500 pF: 24 -> 21 kV) and, physically, breakdown in air or insulation. What core size
does decide is energy into a dry animal and SCR stress: see round 4. Insulation for A and F must be rated for the
open-air voltage, not 10 kV.

### B9 depth round 4 (2026-12-08): saturating core, open-air voltage, the standard's load. Data, not choices
**Saturating output transformer** (`sim/xfmr_sat.py`; flux-linkage model, B_sat 0.3 T, Lm 2 mH, no hysteresis or loss;
checked against output_compare.py: A linear at 400 Ω 0.142 J / 218 A / 37 A/µs vs 0.136 / 213 / 37):
| N_pri·Ae (turn·cm²) | A: 400 Ω | A: 3.2 kΩ | A: open, SCR di/dt | F: 400 Ω | F: 3.2 kΩ | F: open, SCR di/dt |
|---|---|---|---|---|---|---|
| 17 | 0.133 J* | 0.079 J | 94 A/µs | 0.069 J | 0.029 J | 54 A/µs |
| 50 | 0.142 | 0.226 | 61 | 0.148 | 0.105 | 47 |
| 100 | 0.142 | 0.303 | 37 | 0.149 | 0.205 | 31 |
| 170 | 0.142 | 0.305 | 37 | 0.149 | 0.283 | 20 |
| linear | 0.142 | 0.305 | 37 | 0.149 | 0.305 | 20 |
\* through a 2 kV hair gap; into plain 400 Ω the same. Read: **A needs N·Ae >= ~100 turn·cm², F >= ~170** to keep
full energy into a dry animal and keep the SCR under its 50 A/µs when the electrodes are in air. An undersized core
both starves a dry animal and spikes the SCR. Example: Ae 1 cm² means >= 100 primary turns (A), 4,000 secondary.

**Open-air voltage is an architecture property** (sim where stated, else INF from the topology):
| D DIRECT | B MARX | C CW | E HYBRID | A XFMR | F SPLIT |
|---|---|---|---|---|---|
| 0.31 kV (the store) | ~3.1 kV (N × V0, bounded by stage count) | ~3.0 kV (ladder top) | ~5.4 kV (sim, output_compare HYBRID open; my first estimate 12.5 kV was wrong) | 21-24 kV (sim, winding C 15-500 pF) | 21-24 kV (sim) |
It sets insulation, creepage, connector, lead wire and enclosure for each, and what a person touching the electrodes in
air feels (energy-limited by the store either way). **Netlist change (2026-12-08):** in A and F the hot secondary lead
(S1) no longer lands on the board: on a PCB 24 kV needs ~72 mm coated / ~120 mm uncoated (IPC-2221B as transcribed,
B4/B2). Electrode 1 is the transformer's lead; only the return (S2 -> shunt) comes back. E's 5.4 kV and B/C's ~3 kV
stay on the board in their zones. A/F would need >= 25 kV-rated secondary, leads and electrode
insulation, or a secondary clamp (spark gap or TVS stack, not designed) that trades away part of the hair-gap reach.

**IEC 60335-2-76 impulse duration (challenge to my own concern).** D and E's pulse is RC: 1.3 ms at 400 Ω, 10.6 ms at
3.2 kΩ, so a dry animal could see > 10 ms. But the standard measures duration in **its 500 Ω standard load**
(IEC 60335-2-76:1997/AMD1:1999, iteh.ai preview: "the impulse duration of the impulse in the 500 Ω component of the
standard load shall not exceed 10 ms"; 2018 edition not checked): there D's RC is 1.65 ms, under 10 ms by any
definition up to ~6 RC. Not a compliance issue under that edition; a longer pulse in a dry animal is a welfare
question for the owner, not settled here. Same amendment: 5 J per impulse in 500 Ω (all variants far under).

### B9 alternatives: Marx and Cockcroft-Walton vs the transformer (`sim/output_compare.py`, 2026-12-08)
Owner asked to test multipliers before writing the transformer spec (#116 f). All three store ~0.33 J at 312 V per stage;
same loads; switches ideal plus a diode drop; parasitics guessed. A comparison, not a check, with no pass marks.
| Option | 400 Ω delivered | 400 Ω peak | 50 Ω delivered | Switch peak (400 Ω) | Into air (open) |
|---|---|---|---|---|---|
| **Transformer 1:40** (current) | 0.136 J (41 %) | 2.1 kV | 0.022 J | 213 A, one SCR at ground | 24 kV linear model (a real core saturates); the cap rings back to -305 V |
| **Marx, 10 stages** | 0.328 J (99 %) | 3.1 kV | 0.324 J | 7.8 A per switch | 9.9 kV spike; **3.1 kV left on the stack** |
| **Cockcroft-Walton, 5 stages** | 0.274 J | 2.9 kV | 0.265 J | 7.2 A, one switch | **2.9 kV left on the stack** |
What the numbers say (INF unless marked):
- **The transformer wastes most of the pulse in this model:** ~0.1 J rings back into the cap as reverse voltage and
  ~20 % goes in the guessed 100 Ω secondary. A better-wound part would do better; how much is unknown until one is measured.
- **Marx and CW put almost all the stored energy into any load**, 50 Ω included, at a flat ~3 kV. So the same 0.33 J
  stored is ~2.4× the energy into a cow. Compared at **equal delivered** energy (~0.14 J into 400 Ω), a Marx stores only
  ~0.14 J: 10 × ~0.29 µF. The hard limit (#113) is written in stored energy; if the output changed it would have to be
  restated as delivered energy. A safety point, not a detail.
- **Marx:** every part is catalog (film 0.68 µF 450 V, P = 10 mm, e.g. JURCC JWMPP85-684K450VDCP10C5, C47279135, 660 in
  stock, $0.15; BT151 SCRs; resistors). Each switch carries only ~8 A, which is easy. The hard part is **triggering 10 switches
  together, 9 of them floating up to 3 kV**: isolated gate drive, or self-breakover (spark gaps can't be potted;
  breakover diodes: none found at JLC). No SIDAC listed at JLC on 2026-12-08.
- **CW:** needs an **AC drive** (the flyback makes DC now), 10 caps at ≥ 624 V (film 0.22 µF 1 kV, P = 22.5 mm, C280722,
  309 in stock, $0.47: big) and **one switch that blocks the full 3 kV**. Worst of the three for size and switch.
- **Off-skin:** both multipliers keep ~3 kV on a stack after firing into air, so the dump must work at kV, not 312 V.
  The transformer's open-circuit problem is saturation instead. All three need B10.
- Not modelled: Marx switch jitter and stray capacitance (real Marxes misfire), cap ESR, saturation, temperature.

### Marx triggering (`sim/marx_trigger.py`, 2026-12-08; owner asked for this before any change of output stage)
10 stages × 0.33 µF at 312 V = **0.16 J stored**, sized to give a cow about what the transformer gives (0.14 J). Pass marks
were written before the first run and haven't changed.
- **A1, breakover cascade (one ground trigger, TVS breakover gates): FAILED, 0 of 9 stages fired.** Pulling the top of
  the stack down drags the whole stack through the charge resistors, so each switch sees only ~347 V, not the ~470 V
  breakover. A real Marx cascades on stray capacitance, and SCRs are too slow for that unless the charge resistors are so
  large that charging takes minutes. With 10 kΩ, stages 3-10 never reached 95 % in 0.6 s.
- **A2, every stage fired by its own opto triac (LED side at GND), stages up to 5 µs apart, 2 kΩ charge resistors:
  PASSES.**

| A2 | 50 Ω | 400 Ω | 2 kΩ | hair gap 50 pF | air 15 pF |
|---|---|---|---|---|---|
| stages fired | 9/9 | 9/9 | 9/9 | 8/9 | 8/9 |
| last fired after FIRE | 3.2 µs | 3.4 µs | 4.0 µs | 4.8 µs | 5.0 µs |
| delivered | 0.126 J | **0.147 J** (92 %) | 0.133 J | — | — |
| peak | 2.4 kV, 48 A | 3.0 kV, 7.4 A | 3.1 kV | 3.1 kV | 3.1 kV |
No FIRE, stack held at 330 V for 2 ms: nothing fires. Charging from 0 (312 V ramp over 0.3 s): every stage reaches 95 % by
0.37 s. Into air, ~3.1 kV still appears at the electrodes (enough to arc through hair, INF), and afterwards each stage
holds ~143 V on its own (the stages fall back in parallel when the SCRs drop out), so the 312 V dump still works.
- Parts per collar (JLC 2026-12-08): 10 × film 0.33 µF 450 V P = 10 mm (JURCC JWMPP85-334K450VDCP10C3, C47279112, 793,
  $0.09); 9 × MOC3052SM opto triac (600 V, random phase, 5 kV rms test isolation, C3014301, 24,909, $0.21); 10 × BT151
  ($0.20); 18 × 2 kΩ charge + 9 × 1 kΩ gate + 9 × 1 kΩ gate-cathode resistors. About $5 in parts, ~65 parts, no custom
  part. (The transformer stage is 1 SCR + 1 custom transformer + 1 cap.)
- **Wet cow:** at 50 Ω the Marx puts in 0.126 J; the transformer, 0.022 J (its impedance limits low-ohm loads). So the
  Marx gives a wet cow about the same as a dry one, the transformer far less. A difference in kind for the energy limit.
- Not checked: the opto's *working* isolation at 3 kV (5 kV rms is a 1-minute test figure; the continuous rating is lower:
  datasheet), opto turn-on spread (5 µs is a guess), SCR model (behavioural two-transistor), PCB spacing for 3 kV
  between stages (potting), temperature, and whether 10 stages fit the collar.

### B9 as manufactured modules (2026-12-08; Claude/ChatGPT review, owner constraints #116 j)
Every cell is INF unless marked; nothing here is built. Evidence level of each route: **simulated** at most (not
characterised, not demonstrated).
| | Transformer 1:40 | Opto-triggered Marx, 10 stages |
|---|---|---|
| Obtainable now | no: custom winding (a supplier, by hand, or a fence spare not in an open BOM) | yes: all catalog, JLC stock 2026-12-08 |
| Parts in the output stage | 3 | ~65, ~20 through-hole |
| Small-batch assembly | easy once the part exists | SMT + hand THT + potting; slower per unit |
| Entry cost (first 5) | unknown (quote, minimum order) | ~$5 parts + PCB; finished, tested cost unknown |
| Unit cost at ~1000 | probably lower (fewer parts, less potting) | probably higher |
| Into a 50 Ω (wet) load, same 400 Ω delivery | limited (sim 0.022 J) | not limited (sim 0.126 J): energy limit must be stated as delivered |
| Insulation | kV inside one winding; can't be inspected | 3 kV spread across the board; potting voids matter |
| Retained energy, service | one cap | 10 caps inside potting |
| Reproducible by others | no, unless a buyable part is found | yes |
Service model: a sealed, replaceable module; the rancher needs "replace" vs "reseat", not the internal cause.
Diagnostics (#116 g) report **observations, not causes**, and a sensing fault (shunt, peak hold, VCAP divider) can
produce each one: current seen = output confirmed; no current with VCAP dropped = store discharged with no current
through the load; no current with VCAP held = output did not switch; VCAP slow to reach target = charge fault. Both
routes, no added parts; to be confirmed by fault injection on a real module.
Simulation can settle: circuit logic, safety sequencing, stresses, sizing. Only measurement can settle: the voltage
needed through hair, real transformer and opto behaviour, potting, finished cost, fault signatures, durability. Only
supervised animal use (after review) can settle: whether the cue works and is humane.

## B10 Output clamp (off-skin pulse)
**Must:** when the electrodes don't touch, keep the secondary voltage below what the winding and the collar's insulation
take (linear model: 25 kV; a real core saturates first, by how much is unknown).
| Option | For | Against |
|---|---|---|
| A. Spark gap on the secondary (PCB or two electrodes, ~3-4 mm for ~10 kV, INF) | free; fence practice | needs air (can't pot it), drifts with humidity and wear |
| B. Rely on core saturation | no parts | unmeasured; insulation must take whatever comes |
| C. Primary-side clamp (limits reflected voltage, so secondary ≤ n × V_clamp) | on the low-voltage side; catalog TVS | dissipates the pulse in the clamp when off-skin; sizing open |
| D. Electrode gap as the clamp (the electrodes themselves arc to each other) | no parts | depends on mechanical design, which waits for hardware |
No proposal yet: needs the first transformer's measured open-circuit voltage.

## B11 Delivery sense ("did current flow")
**Must:** tell the MCU whether the pulse went through the animal (for logging, and so a pulse into air isn't counted
as delivered). Halter's patent: secondary shunt, "delivered" above ~4 A (DOC of the patent text).
| Option | For | Against |
|---|---|---|
| **A. Shunt in the secondary return (one electrode tied to collar GND through ~1 Ω), peak hold → HIT** | measures what reached the electrodes; open circuit reads ~0 | loses the floating secondary (the collar has no earth, so likely fine, INF) |
| B. Shunt in the SCR cathode (primary) | ground-referenced, simple | firing into air saturates the core and draws a big primary current: reads "delivered" falsely |
| C. VCAP drop only | no parts | says the energy left the cap, not where it went |
**CHOSEN (owner, 2026-12-08, #116 g): A + C.** Peak hold: BAT54 + 100 nF + 1 MΩ to the ADC, clamped to 3.3 V.

## B12 Layout, insulation, potting
- 312 V nets (C_STORE, flyback secondary, SCR anode, dump, dividers' top) in one zone with an HV net class; clearance
  and creepage from IPC-2221B for 301-500 V (values to look up, not from memory); a routed slot between HV and logic.
- kV never on the PCB: the transformer secondary leaves on HV wire to the electrodes (or the transformer is off-board).
- Board potted or conformally coated (a wet collar); a spark gap (B10 A) can't be potted.
- Test pads: VCAP (through the divider), CHG_FAST, CHG_SLOW, gate, HIT; fault-injection jumpers (ARM held high, OV
  divider open, dump FET open) from the sprint rules.
