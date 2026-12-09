# Option A: 312 V store, SCR, 1:40 output transformer (XFMR)

Status 2026-12-08: **sim** (circuit, safety sequences, saturation) + netlist variant XFMR. Not built, not chosen.
The classic fence-energiser topology at collar scale. The reference the other options were sized against.

## How it works
Store C6 (6.8 µF 500 V PP film, 0.33 J at 312 V) -> series L (7.5 µH, as leakage or a part) -> primary of an
off-board 1:40 transformer T2 -> SCR Q8 (BT151D) to GND. FIRE gates Q8; the store rings into the primary; the
secondary puts kV across the electrodes. Electrode 1 is the transformer's hot lead itself (never on the PCB); the
return comes back through the 0.5 Ω delivery shunt. Netlist: `gen/gen_sch.py` variant XFMR (T2 pads P1 P2 S2, C6, Q8).

## Numbers (sim unless marked; `sim/output_compare.py`, `capability.py`, `xfmr_sat.py`, `system.py`)
| Load | Energy into animal | Peak |
|---|---|---|
| 25 Ω (very wet) | 0.011 J | |
| 50 Ω | 0.022 J | 0.31 kV |
| 400 Ω | 0.136-0.142 J | 2.2 kV |
| 3.2 kΩ | 0.30 J | 8.4 kV |
| 10 kΩ | 0.31 J | 11.2 kV |
| hair gap 0.3-6 kV | 0.136 J (all) | |
| open air | 0 | **21-24 kV** (winding C 15-500 pF; real step-up, not an artefact) |
- Rises ~27× from wet to dry skin: the transformer's impedance sets it. Pulse ~15-25 µs.
- SCR: 213-218 A peak, 37 A/µs (74 % of the BT151D's 50 A/µs) with a core of N·Ae ≥ 100 turn·cm²; 94 A/µs with an
  undersized core (17) into air. I_TSM 95 A is a 10 ms figure; a 15 µs, 218 A pulse is outside what the datasheet covers (doc + reason).
- ESR: an electrolytic store (ESR 1-6 Ω) cuts delivered energy 58-90 % (sim) -> film store required.
- System sequences T1-T7: **sim pass** (`sim/system.py`), gate drive 71 mA peak.

## Faults (reason, BLOCKS.md round 2)
Shorted SCR: one pulse, then the transformer blocks DC: **the animal sees no DC**. OV cut failed: TVS holds 380-420 V,
0.60 J stored (under the 1 J cap). Dump failed: 37 s bleed. FIRE stuck: one pulse.

## Parts, sourcing, manufacturing
83 parts, 4 THT, $4.55 @1 / $3.68 @100 excluding the transformer (`module_metrics.py`). Store limits supply to 131
boards from one listing. **The transformer is custom**: N_pri·Ae ≥ ~100 turn·cm² (e.g. 100 t primary on 1 cm², 4,000 t
secondary), ≥ 25 kV secondary insulation or a clamp, potted, -40..85 °C. Routes: winding house (quote, MOQ unknown);
a fence-energiser spare (ratio unknown); hand-wound (5 units, not 100). Board 62 × 53 mm uncoated; film store 28 mm tall.

## What it asks of the collar
- Enclosure: a ~24 kV lead from the transformer to electrode 1, insulated and sealed against wet tracking; or a
  secondary clamp (not designed) that gives up some reach. The transformer's own mass and volume (unknown until one exists).
- Power, firmware: shared front end only; no DC-fault rule needed for this fault.
- Production: hipot test of the transformer; the transformer is a single-supplier part.

## Under the owner's kV hypothesis
Passes: it is the kV design par excellence; 2-8 kV into realistic loads, 11 kV at 10 kΩ. If hair needs far less, A
still works but wastes energy (only ~41 % into 400 Ω in the model) and delivers little to a wet animal.

## Strongest case for / against
For: fewest parts, transformer-isolated (safest single fault), what energisers have proved for decades, energy rises
where it's needed (dry, high-impedance contact). Against: a custom magnetic before anything can be built, 24 kV in a
wet collar, little energy into a wet animal, model efficiency unknown until a real winding is measured.

## Open, and the cheapest way to close each
| Question | Closes by |
|---|---|
| Real transformer losses, leakage, capacitance, breakdown | one wound or bought sample, measured (phys) |
| SCR survives 218 A × 15 µs repeatedly | vendor surge curve for µs, or a bench run (phys) |
| What arcs first in air: electrode gap or insulation | electrode design + a sample (phys) |
| Is a fence spare transformer close to spec? | desk: teardown photos, spare-part listings (doc) |
| US1M reverse clamp under ring-back (tens-100 A) | bigger diode, or sim with a vendor model |

## Research leads
Battery energiser output transformers (Gallagher/Speedrite/Patriot spares, 0.1-0.5 J class); dog e-collar patents
(US 6184790 "low impedance transformer"); flyback/ignition coil makers who wind to spec in low volume.

## The two transformer routes the owner named (2026-12-08)
**A1, self-wound (prototype route).** Turns follow from N_pri·Ae ≥ ~100 turn·cm² at 0.33 J (sim, xfmr_sat.py); at 1 J
the pulse is ~1.7× longer (√3, reason), so ~170. **Superseded 2026-12-08 by sim:** at 0.45 J into 500 Ω (17.5 µF)
N·Ae 100 is still enough; saturation only clips dry-skin loads (`energy-decision.md`, "The core at 0.45 J"). Catalog ferrite E-cores (Ae from maker tables, to confirm: E25/13/7
~0.52 cm², E32/16/9 ~0.83, ETD39 ~1.25, ETD44 ~1.73):
| Core | Primary turns (0.33 J / 1 J) | Secondary at 1:40 (0.33 J / 1 J) |
|---|---|---|
| E25 | 190 / 330 | 7,700 / 13,000 |
| E32 | 120 / 205 | 4,800 / 8,200 |
| ETD39 | 80 / 135 | 3,200 / 5,400 |
| ETD44 | 58 / 100 | 2,300 / 4,000 |
Read (reason): thousands of fine secondary turns with layer insulation good for ~24 kV. Possible on a hand coil
winder for a few units, not for 100. JLC stocks no ferrite cores or bobbins (searched 2026-12-08): DigiKey/Mouser
(TDK/EPCOS, Ferroxcube). A gapped or bigger core trades turns for volume; a lower ratio (F's 1:20) halves secondary turns.

**A2, commercial (fence-energiser) transformer.** Premier 1 lists a spare transformer for its Solar IntelliShock
30/60/100/120/120X/180 energisers at $28.93; a buyer's note says a good one reads ~9 Ω (winding not stated) (doc of
the listing; ratio, size, weight, energy class unknown). Fence transformers are built for exactly this job (kV, potted,
outdoor) but for a different store (their own cap and voltage). What to learn before any design: ratio, primary
inductance, the store voltage it expects, size and mass. Desk route: maker manuals and teardown photos.
Desk search 2026-12-08 (doc/reported): every energiser source found uses our topology (store -> SCR -> step-up
transformer primary: patents US4394583, AU2003100627A4; ozvalveamps.org repair notes, which say lightning commonly
kills the SCR). No commercial teardown with turns ratio, store value or charge voltage found. **Best lead:** Silicon
Chip, April 1993, "A Solar-Powered Electric Fence", a published build whose EHT transformer is described in the
article (siliconchip.com.au; paywalled, not read). Next: a specific energiser model's service manual or teardown
(battery 0.5 J class: Patriot PBX50, Power Wizard 0.5 J), or measure a spare (owner's call; not a purchase suggestion).

**At 1 J (the #113 cap), the store dominates A's size, whichever transformer:** A needs film (ESR, data round). PP film
at 500 V is ~40-60 cm³ per joule (JURCC 6.8 µF: 31 × 16.5 × 28 mm for 0.33 J), so 1 J is ~43 cm³ (2.6 in³) of film,
before the transformer. Paralleling SMD electrolytics doesn't rescue it: 10 × 2.2 µF at ~14.5 Ω each (Vishay listing)
is ~1.5 Ω, and 1 Ω already cuts A's output 58 % (sim).
