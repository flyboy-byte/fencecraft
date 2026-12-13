# ARCHIVED 2026-12-12: superseded by `../docs/t2-spec.md` and `../docs/t2-rfq.md` (15 µF store). Kept whole for the record.

# (Not to be sent: no outreach, owner 2026-12-08. Kept as the spec list for a transformer we design or wind ourselves.)
# Output transformer inquiry (options A and F), plus the charger transformer question

Status 2026-12-08: **draft, not sent.** Written by Claude so the owner can send it, or a version of it, to a winding
house or a fence-energiser maker. Sending it is the owner's call. Every number below comes from simulation
(`../sim/output_compare.py`, `../sim/xfmr_sat.py`, `../sim/system.py`) or firmware limits, unless marked
TARGET (a proposal of ours, open to the supplier's judgement).

Why this and not more simulation: every model of A and F rests on assumed transformer values (magnetising inductance
2 mH, leakage used as the series L, winding capacitance 15-500 pF, no core loss). Only a real part, or a maker's
numbers for one, tells us whether A/F hold up, and at what size, mass and price. That single answer moves the lead
options more than any further model can.

## What we would send (plain text, ready to adapt)

> We are developing an open-source livestock virtual-fence collar and need a small output transformer for a
> capacitor-discharge stimulus, the same topology as a battery electric-fence energiser, at about a tenth of the energy.
>
> **Drive (option A):** a 6.8 µF polypropylene film capacitor charged to 312 V (0.33 J; our energy target is not
> fixed, so please also size for 1 J stored: 20 µF) discharged by an SCR into the primary. Pulse length about 15-25 µs. Primary peak current about 220 A.
> **Drive (option F):** ±312 V on two 3.3 µF capacitors (624 V across the primary), primary peak about 120 A.
> **Ratio:** 1:40 for A, 1:20 for F. **Core:** our model needs N_primary × Ae ≥ about 100 turn·cm² for A (≥ 170 for F)
> to avoid saturation during the pulse; we would welcome your own sizing.
> **Load:** an animal through its hair coat, roughly 50 Ω (wet) to 10 kΩ (dry), and open circuit. Open-circuit peak in
> our model is 21-24 kV, so the secondary needs insulation for ~25 kV peak pulses, or tell us what clamp you would
> fit and what that costs in output.
> **Duty:** at most 1 pulse per second, at most 2 per event, at most 20 per day; typically a few per week once
> animals are trained. Life target 5 years outdoors.
> **Environment:** -40 to +85 °C operating, fully potted, rain and condensation, constant vibration and knocks on an
> animal's neck. **TARGET size and mass:** as small as the energy allows; we would like to know what ~40 × 40 × 30 mm
> and ≤ 60 g buys.
> **Quantities:** 5 prototypes now; pricing at 100 and 1,000.
>
> Please tell us: whether a part you already make (battery energiser class, 0.1-0.5 J) fits, and its ratio, primary
> inductance, leakage inductance, winding resistances, secondary capacitance, insulation rating and hipot test,
> core material and size, mass, price and MOQ; or what a custom part would take.

## To the charger-transformer maker (Dongguan Xiangru, XR6014D-S251018, LCSC C52766632)
The second-source charger transformer (`README.md`, shared front end) has no saturation current, temperature range or
leakage figure on its approval sheet. Ask: primary saturation current (we peak ~1.07 A in faults, sim), operating
temperature range, leakage inductance, and secondary voltage rating in continuous flyback use at 330 V. Xiangru also
winds custom transformers, so the same contact may quote the output transformer above.

## Who to ask (leads, not vetted)
- Winding houses that build to print in low volume (Xiangru, above; others on LCSC/Alibaba under "high voltage pulse
  transformer" or "electric fence transformer").
- Fence-energiser makers' spare-part lines: Premier 1 sells a spare for its Solar IntelliShock 30-180 range ($28.93,
  ratio and size unknown, `A-transformer.md`). A spare's datasheet or a teardown would tell us what a 0.1-0.5 J
  energiser transformer weighs and measures, even if we never use it.

## What the answer changes
| Answer | Then |
|---|---|
| A catalogue part close to spec, small enough | run its numbers through xfmr_sat.py; A becomes the first option worth a physical sample |
| Custom only, reasonable size and price | same, with the maker's numbers |
| Nothing under ~60 g / ~50 cm³ at 0.33 J | A/F's collar fit is in doubt: revisit B (Marx) or E, and the energy target |
| 25 kV insulation impractical at that size | a secondary clamp (lower reach) or F's lower ratio; re-run the reach numbers |

What stays uncertain even with a good answer: how the part behaves potted at -40 °C on a moving animal, and whether
our electrode spacing arcs before the insulation does. Those are physical tests, later.
