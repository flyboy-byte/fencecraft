# Lab preliminary triage (2026-12-06 night)

**Superseded 2026-12-07** by the [audit](../audits/opus-lab-2026-12-07.md); open items are in [open-items](../history/open-items-to-2026-12-07.md) "Test lab findings". Kept as history: its "pressure" fix (low grass) turned out to remove pressure (O71).

Written by Claude from 509 valid random sims and about 30 paired runs (2 per axis, so every paired number is
**INFERRED, not decision-grade**). Simulated cattle. Marginal tables mix settings, so they only point at things to pair.

## What looks real (agrees in both views, or is mechanical)
| Finding | Evidence | Strength |
|---|---|---|
| Wide warning zone is expensive: at 50 m, +107 audio cues/cow-day, pulses 5x, lowest charge down 0.63 (2/2 pairs); even 15 m costs 0.32 | paired | REPORTED (n=2, consistent direction) |
| Radio settings (SF, collar TX power, path loss) do not change containment or escapes | paired, all inside noise | consistent with the design rule that fence logic runs on the collar; INFERRED |
| Track mode: more escapes, pulses and safety violations than doppler | marginal 155 runs + 2 pairs | REPORTED (O64) |
| Hot season has the most escapes (0.25 vs 0.08-0.15 per cow-day) | marginal | INFERRED, confounded |

## What looks wrong or is unexplained (triage; each needs a look at the code, not more runs)
1. **Cow "poor response" changes nothing** (O69). Escapes 0.137 normal vs 0.142 poor in 338 sims; paired -0.02 +/- 0. Either the sim cows react to the fence geometry and ignore cues, or the `poor` setting barely touches them. If the cow's response to the cue has no effect on containment, the sim cannot tell a good cue design from a bad one, which is the point of it. Check what `response` changes in `sim/opsim/cattle/`.
2. **A higher pulse level does not reduce escapes** (O70). Marginal escapes/cow-day: level 1 0.108, level 2 0.180, level 3 0.158; paired differences all inside noise. Stronger stimulus should hold cattle better. Possible causes: the cow model has no level dependence, escape counting also counts re-entries, or the herd is rarely pushing (containment 0.999 at defaults).
3. **GPS error shows in marginals but not yet in pairs.** Escapes 0.045 at 0.5 m vs 0.298 at 6 m in 338 sims, but pairs show nothing (baseline escapes about 0.02: a floor effect, 2 pairs). The grass-level change should open that room; this is the first thing to recheck in the morning (O71).
4. **Zone width is non-monotone in the marginals** (25 m best at 0.033, 50 m worst at 0.248, 5 m 0.172). Pairs say wider means more audio and pulses, not fewer escapes at 50 m. Plausible: a very wide zone means constant warnings and lots of pulsing near the line. Needs 12 pairs before it is believed.

## Shape of the data
- 83% of sims are inside 0.99 containment: most runs are easy. The informative ones are the 16 under 0.97 and the pressure axes added tonight.
- Two sim sizes of failure: shapes plan on `nm-dry-cows` (0.746) and on `demo` at sigma 6 (0.761) are the worst doppler runs; look at these two first (`runs/lab/jobs/000585-sim-376`, `000775-sim-487`).

## Next
Read the paired table once there are 10+ pairs on `sigma_m`, `zone_w`, `level`, `response`, `biomass0`. If `response` and `level` still show nothing at 30% grass, O69/O70 are sim problems to fix before trusting any cue-design result.
