# How the pulse energy gets decided

Status 2026-12-08: **method PROPOSED (Claude); every number in it is a research assumption, not a specification**
(owner, 2026-12-08: "the proposed numerical requirements should remain research assumptions rather than adopted
specifications pending stronger evidence and qualified review"). The method stands; the numbers and triggers are
expected to move as evidence arrives, with a dated line each time.

## What is being decided: a ceiling, not a dose
Firmware already sets each pulse's energy by the charge voltage (½CV², `collar.cpp` energy_to_mv, capped by the
compile-time limit), and the adaptive-dose idea (`adaptive-dose.md`) lowers it per animal. Halter does the same:
"the system is calibrated per individual animal to use the least amount of energy" (welfare charter). So the
hardware decision is **the maximum the module can deliver**, and a floor low enough for the gentlest setting. The
right dose for a given cow is a firmware and field question, later.

## The four numbers, and what sets each
| Number | Set by | Status |
|---|---|---|
| **E_max**: energy delivered per pulse into a reference load (500 Ω for now, see below) | the rule below | research assumption 0.45 J |
| Pulses and total per event | firmware hard limit, PULSE_MAX_PER_EVENT = 2 (#31), PULSE_MAX_PER_DAY = 20 | exists; unchanged by this |
| E_stored: ½CV² in the store | **derived**: E_max ÷ the architecture's transfer into 500 Ω | not decided, computed |
| Fault limits: what a single failed part may put into the animal | **not settled; IEC 60335-2-76 is a weak basis for a worn device** (below) | research question, qualified review |

Transfer into 500 Ω (`sim/output_compare.py --loads 500`, sim, model transformer): A 48 %, F 56 %, Marx/D/E ~99 %.
A real transformer will differ (the inquiry, `transformer-inquiry.md`).

## Two weaknesses in the method itself (owner's challenges, 2026-12-08; Claude agrees)
**The reference load is ours, not a shared one.** 500 Ω is the fence standard's test load; our own sims called 400 Ω
"Halter's patent estimate" of a cow (`../sim/output_compare.py` header). No source says how Halter or Nofence measure
their joules: stored, delivered, into what load. So "delivered into 500 Ω" is a consistent yardstick *between our
architectures*, not a claim of equivalence with anyone's published figure. Report every option as stored and as
delivered into 50 Ω, 500 Ω and 2 kΩ, and convert a competitor figure only once its basis is known.

**A fence standard is not a wearable standard.** IEC 60335-2-76 limits single impulses (5 J in 500 Ω, 10 ms, 1 Hz) for
a fence an animal touches briefly and can leave. A collar is strapped on: the electrodes sit on the skin for hours,
contact is not chosen and cannot be broken, and exposure repeats for years. What that changes:
- **Sustained faults matter more than one big pulse.** With the output switch shorted, D and E put ~21.5 mA DC and the
  Marx ~6 mA DC through the animal until firmware notices (sim, `system.py` T8); DC on skin for minutes risks
  electrolytic burns, which no impulse limit covers. A and F (transformer-isolated) put none (F sim, A reasoned).
- **Repetition and duration:** the daily and per-event caps (firmware) and the module's own energy cap both count.
- **Where to look for a better basis:** none adopted. Candidates to read, not to borrow blindly: medical-device
  thinking on patient-applied parts (DC leakage in µA, single-fault conditions), dog training-collar test regimes
  (no IEC standard found), and how Halter / Nofence / Gallagher argued safety to regulators (the DAFF material).
Until then: a fault limit is a research question for qualified review, stated per fault (DC current and how long,
energy per pulse, pulses before detection), not one joule figure.

## The evidence and what each piece may count for
| Evidence | Says | Counts as |
|---|---|---|
| Halter charter (doc, self-reported) | per pulse max 0.45 J; 80-98 % of cows under 0.2 J; lowest < 0.1 J; per-animal | the best-documented ceiling, with a population behind it; basis (stored/delivered) not stated |
| Verdon et al., JDS Communications 2026, doi 10.3168/jdsc.2026-1025 (trial Sept 2025; title and journal confirmed on Crossref; full text not read here, publisher blocks fetches; findings from the UTAS project summary) | 4 energies in Halter's range: no significant effect on reaction, shocks needed or return to grazing; the cow explains 46 %. The authors say the short trial cannot show longer-term learning (owner, via ChatGPT's reading) | inside that range, more energy bought no more response *over 3 days*; says nothing yet about learning, beef cattle or winter coats |
| Nofence manual (doc) | up to 0.7 J per pulse, cattle | an upper reference; basis not stated; no population or response data found |
| Fence energisers (doc) | 0.5-15 J delivered | a different stimulus (a fence, contact by choice), not a collar reference |
| Our simulations | transfer ratios per architecture | converts E_max to E_stored only; **never a reason to move E_max** |

## The rule (pre-registered 2026-12-08; its numbers are research assumptions, to be revised as evidence warrants)
1. **E_max = 0.45 J delivered into 500 Ω**, provisionally. Reading Halter's maximum as *delivered* is the reading that
   over-builds rather than under-builds: if it turns out to be stored, the true need is lower and we only carry spare
   capacity. Floor: firmware must be able to go to **≤ 0.05 J delivered**.
2. **Raise to 0.7 J delivered** only if both: Nofence's 0.7 J is confirmed as delivered into 500 Ω, **and** there is
   evidence that range beef cattle (our herds: Texas panhandle, winter coats) are not held by 0.45 J (a study, a
   competitor's beef data, or our own trials later).
3. **Lower to 0.3 J delivered** if Halter's 0.45 J is confirmed as stored energy (their delivered maximum would then be
   ~0.2-0.45 J depending on their output stage).
4. **Things that do not move E_max:** simulation results, a single anecdote, a competitor figure with no stated basis,
   cost or size pressure (those change the architecture, not the requirement; say so if they push).
5. Any change gets a dated line here, with the evidence that triggered it. Nothing goes into `docs/decisions.md` as a
   specification until the owner adopts it after qualified review.

## What the provisional ceiling means per architecture (derived, sim transfer ratios)
| Option | E_stored for 0.45 J into 500 Ω | Store (at 312 V) | Note |
|---|---|---|---|
| A | **~0.79 J** (swept, below) | **~16 µF film**, e.g. 3 × 6.8 µF 500 V JURCC (27.5 mm pitch) ≈ 27 cm³ | transfer rises with store size, so less than the 0.94 J first estimated |
| F | ~0.80 J | 2 × ~8 µF film | |
| Marx | ~0.46 J | 10 × ~0.95 µF | delivers almost all it stores |
| D / E | ~0.45 J | ~9.3 µF | ms pulse: a different stimulus, same energy |
**A swept (`sim/output_compare.py --only XFMR --loads 500,50,2k --estore E`, 2026-12-08, sim, model transformer):**
| Stored | Into 500 Ω | Transfer | Into 50 Ω | Into 2 kΩ | Peak kV at 2 kΩ | Peak SCR current |
|---|---|---|---|---|---|---|
| 0.33 J (6.8 µF) | 0.158 J | 48 % | 0.022 J | 0.285 J | 6.7 | ~200 A |
| 0.66 J (13.6 µF) | 0.365 J | 55 % | 0.056 J | 0.571 J | 7.7 | 262 A |
| 0.94 J (19.3 µF) | 0.548 J | 58 % | 0.089 J | 0.810 J | 8.2 | 293 A |
| 1.2 J (24.7 µF) | 0.720 J | 60 % | 0.122 J | 1.03 J | 8.5 | 315 A |
Interpolated: 0.45 J into 500 Ω at ~0.79 J stored (~16 µF). What the sim cannot show, and what grows with it:
- **The transformer core:** see "The core at 0.45 J" below: it does not need to grow.
- **The SCR** (FUXINSEMI BT151D datasheet, C967628, read 2026-12-08): ITSM 95 A and I²t 45 A²s at tp = 10 ms
  (non-repetitive), dIT/dt 50 A/µs at IG = 2 × IGT, Tj -40 to +125 °C; Fig. 5 gives ITSM for tp < 10 ms (a curve, not
  read off). Our pulse: ~280 A for ~20 µs, I²t ≈ 280² × ½ × 20 µs ≈ 0.8 A²s, about 2 % of the fusing figure, so heating
  is not the issue. **di/dt is:** 312 V / 7.5 µH = 42 A/µs at turn-on, 84 % of the rating, and it does not depend on
  the store size (it was already this at 0.33 J). Also the rating assumes a gate drive of 2 × IGT and is a
  surge rating, while we fire up to 20 times a day for years. Cheapest fixes, to sim before choosing: LSER 7.5 → 12 µH
  (26 A/µs, ~52 %; slightly longer pulse), or a bigger SCR in the same DPAK. Holds for every architecture that
  fires a store through one SCR at ~300 V (A, F, D, E).
  **Simmed** (`output_compare.py --only XFMR --estore 0.79 --lser L`, 2026-12-08): at 0.79 J stored, 7.5 µH gives
  0.450 J into 500 Ω (confirms the interpolation), 278 A; 12 µH 0.417 J, 241 A; 15 µH 0.399 J, 225 A. So 12 µH halves
  the di/dt margin problem for 7 % less energy, recovered with ~0.85 J stored (~17.5 µF). Leaning (Claude): 12 µH.
- **Charge time** scales with the store: 6.8 µF reaches ~300 V in ~0.7 s (`sim/system.py` XFMR T3: 271 V at 0.49 s,
  299 V at 0.7 s), so ~16 µF takes ~1.6 s: inside CHARGE_TIMEOUT_MS 3000 and the 5 s minimum pulse interval. No firmware
  change needed (reasoned from the sim, not simulated at 16 µF). Battery energy per pulse ~0.8 J ÷ charger efficiency.

**The core at 0.45 J** (`sim/xfmr_sat.py --only A45 --nae ...`, 2026-12-08, sim; saturating core, B_sat 0.3 T, no core
loss; 17.5 µF, 12 µH, 1:40). This model gives 0.48 J into 500 Ω where `output_compare.py` gives 0.42 (different
leakage modelling); the trend is what counts.
| N·Ae (turn·cm²) | 500 Ω | 400 Ω | 3.2 kΩ (dry) | Open air: SCR peak, di/dt |
|---|---|---|---|---|
| 40 | 0.39 J | 0.38 J | 0.19 J | 325 A, 54 A/µs (over the 50 rating) |
| 60 | 0.47 J | 0.42 J | 0.30 J | 318 A, 44 A/µs |
| 80 | 0.48 J | 0.42 J | 0.39 J | 312 A, 36 A/µs |
| 100 | 0.48 J | 0.42 J | 0.48 J | 305 A, 30 A/µs |
| 170 | 0.48 J | 0.42 J | 0.68 J | 282 A, 24 A/µs |
| linear | 0.48 J | 0.42 J | 0.77 J | 29 A, 24 A/µs |
- **The core does not need to grow with the store.** N·Ae ≈ 100, the size already estimated for 0.33 J, passes the full
  500 Ω and 400 Ω pulse. The earlier "~170 at 1 J" (A-transformer.md, reasoned from pulse length) overstated it:
  low-impedance pulses are short and never reach saturation.
- **Saturation acts as an energy cap on dry skin:** at N·Ae 100 the 3.2 kΩ pulse is held at 0.48 J instead of 0.77 J.
  Choosing the core sets that cap, which is a safety feature (INF; unmodelled: core loss, hysteresis, temperature).
- **The floor is the SCR into open air:** below ~80 the saturated core lets di/dt climb past the BT151D's 50 A/µs.
  Proposed (Claude): N·Ae 100 with 12 µH (e.g. ~80 primary turns on an ETD39, 3,200 secondary, per A-transformer.md).

So the ceiling feeds straight back into the architecture ranking: at 0.45 J delivered, A's size advantage over the
Marx shrinks or reverses unless a real transformer transfers better than the model. That is a reason to get the
transformer answer, not a reason to change E_max.

## Closing the unknowns, cheapest first
No outreach to researchers, competitors or suppliers (owner, 2026-12-08). Unknowns close from published sources,
our own analysis and, later, our own measurements.
| Unknown | Route | Kind |
|---|---|---|
| How Halter and Nofence measure their joules | ask them (a technical inquiry); their compliance or welfare submissions (the DAFF addendum, not read) | supplier/external |
| The UTAS energies and effect sizes | the full report or paper | literature |
| Beef vs dairy, winter coats | literature on range cattle and virtual fencing (Nofence and eShepherd beef trials) | literature |
| Real transfer of a real transformer | the transformer inquiry, then a sample | supplier, then physical |
| Fault limits for a worn device | read medical-device and training-collar practice; ask the competitors how they argued it; then a qualified review | literature, external, review |
| What the UTAS paper measured (energies, basis, load) | the full text (owner/ChatGPT have it), or ask the authors | literature, researchers |
Before any animal use: veterinary and welfare review of the energy range and the limits. Not a step we can take for ourselves.
