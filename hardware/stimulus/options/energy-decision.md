# How the pulse energy gets decided

Status 2026-12-08: **method PROPOSED (Claude), rule written before the evidence it waits on.** The owner asked for an
exact way to make this decision (2026-12-08) and does not treat the energy as settled. Nothing here is an owner choice
until he adopts it.

## What is being decided: a ceiling, not a dose
Firmware already sets each pulse's energy by the charge voltage (½CV², `collar.cpp` energy_to_mv, capped by the
compile-time limit), and the adaptive-dose idea (`adaptive-dose.md`) lowers it per animal. Halter does the same:
"the system is calibrated per individual animal to use the least amount of energy" (welfare charter). So the
hardware decision is **the maximum the module can deliver**, and a floor low enough for the gentlest setting. The
right dose for a given cow is a firmware and field question, later.

## The four numbers, and what sets each
| Number | Set by | Status |
|---|---|---|
| **E_max**: energy delivered per pulse into 500 Ω (the standard's load) | the rule below | provisional 0.45 J, pending adoption |
| Pulses and total per event | firmware hard limit, PULSE_MAX_PER_EVENT = 2 (#31), PULSE_MAX_PER_DAY = 20 | exists; unchanged by this |
| E_stored: ½CV² in the store | **derived**: E_max ÷ the architecture's transfer into 500 Ω | not decided, computed |
| E_fault: worst case with a part failed | safety: IEC 60335-2-76's 5 J per impulse in 500 Ω, ≤ 10 ms, ≤ 1 Hz, with ≥ 2× margin (≤ 2.5 J delivered) PROPOSED | to confirm by qualified review |

Transfer into 500 Ω (`sim/output_compare.py --loads 500`, sim, model transformer): A 48 %, F 56 %, Marx/D/E ~99 %.
A real transformer will differ (the inquiry, `transformer-inquiry.md`).

## The evidence and what each piece may count for
| Evidence | Says | Counts as |
|---|---|---|
| Halter charter (doc, self-reported) | per pulse max 0.45 J; 80-98 % of cows under 0.2 J; lowest < 0.1 J; per-animal | the best-documented ceiling, with a population behind it; basis (stored/delivered) not stated |
| UTAS 2025 (project summary, doc) | 4 energies in Halter's range: no significant effect on reaction, shocks needed or return to grazing; the cow explains 46 % | more energy inside that range buys little: no case for going above it |
| Nofence manual (doc) | up to 0.7 J per pulse, cattle | an upper reference; basis not stated; no population or response data found |
| Fence energisers (doc) | 0.5-15 J delivered | a different stimulus (a fence, contact by choice), not a collar reference |
| Our simulations | transfer ratios per architecture | converts E_max to E_stored only; **never a reason to move E_max** |

## The rule (pre-registered 2026-12-08)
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
5. Any change gets a dated line here and in `docs/decisions.md` #113, with the evidence that triggered it.

## What the provisional ceiling means per architecture (derived, sim transfer ratios)
| Option | E_stored for 0.45 J into 500 Ω | Store (at 312 V) | Note |
|---|---|---|---|
| A | ~0.94 J | ~19 µF film, ~40 cm³ | the store becomes A's biggest part; the old "1 J stored" lands here by coincidence |
| F | ~0.80 J | 2 × ~8 µF film | |
| Marx | ~0.46 J | 10 × ~0.95 µF | delivers almost all it stores |
| D / E | ~0.45 J | ~9.3 µF | ms pulse: a different stimulus, same energy |
So the ceiling feeds straight back into the architecture ranking: at 0.45 J delivered, A's size advantage over the
Marx shrinks or reverses unless a real transformer transfers better than the model. That is a reason to get the
transformer answer, not a reason to change E_max.

## Closing the unknowns, cheapest first
| Unknown | Route | Kind |
|---|---|---|
| How Halter and Nofence measure their joules | ask them (a technical inquiry); their compliance or welfare submissions (the DAFF addendum, not read) | supplier/external |
| The UTAS energies and effect sizes | the full report or paper | literature |
| Beef vs dairy, winter coats | literature on range cattle and virtual fencing (Nofence and eShepherd beef trials) | literature |
| Real transfer of a real transformer | the transformer inquiry, then a sample | supplier, then physical |
| Fault energy of the chosen design | `system.py` fault cases, then a qualified review | sim, then review |
Before any animal use: veterinary and welfare review of the energy range and the limits. Not a step we can take for ourselves.
