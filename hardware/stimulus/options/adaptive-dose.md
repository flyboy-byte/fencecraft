# Adaptive dose: a theory (owner idea, 2026-12-08; analysis by Claude). Not a decision, not built

**Owner's idea:** fixed kV reach, variable dose. Set each pulse's energy within the compile-time maximum (1 J, #113):
a baseline from conditions (dry day 1 J, wet day 0.5 J, sent by the server), then tuned per cow from how she reacted
(accelerometer: a big lurch means she felt it, so go down), with the data points kept so the collar predicts the
least dose that works. Firmware, later; recorded so the hardware doesn't rule it out.

## What the hardware already gives (reason)
- **The dose knob exists:** firmware stops ARM at a VCAP target. E = ½CV², so 0.5 J is 71 % of the 1 J voltage.
  Regulate on measured VCAP, not charge time (charge time drifts 0.62-1.11 s with the cell, sim charger.json).
- ~~**The collar can measure the cow every pulse:** VCAP drop + HIT current give her load resistance~~ **Overclaimed
  (corrected 2026-12-08):** the VCAP sense has a ~10 ms filter (100 kΩ ∥ 11 MΩ with C11 100 nF), so it sees only
  before/after, never the decay of a µs-ms pulse; HIT is a peak hold through a BAT54 (nonlinear, temperature-dependent
  drop, ~100 ms hold). What they can give: energy that left the store (before/after) and a peak current. A load
  resistance follows from the peak only for D and B (I_pk ≈ V/R, with a calibrated HIT and, for an electrolytic B,
  a known ESR); for A and F the peak depends on the load through the transformer and would need a per-module model.
  A dose controller keyed to "her resistance" therefore needs either a faster sense (an ADC sample burst on a less
  filtered tap) or module-specific calibration, plus the accelerometer for the response. Better and offline compared with a regional weather feed; a server baseline is still
  allowed by the rules (air changes settings within hard limits; the pulse itself never commanded over the air).

## Which options it suits (sim numbers from the option files)
- Delivered ≈ stored (B Marx, E, D): the VCAP target is a direct, predictable dose. Best fit.
- A and F (transformer): delivered energy swings ~27× wet to dry for one stored level; the controller would have to
  use the measured resistance to compensate. Workable, not simple.
- 1 J at 312 V needs ~20 µF stored: cheap as electrolytic (D, E, and B if electrolytic stages hold up: `sim/marx_esr.py`);
  large as film (A, F need film).

## Challenges (reason; to test, not rules)
- No lurch ≠ didn't feel it (she may already be turning). Success = she turns back (GPS heading/speed in the next
  seconds); a lurch is the overdose signal.
- Going **up** is the risky direction (an escaping or panicked cow): down freely, up slowly and capped; escaped cows
  stay under the way-home rule (#112).
- Predictability drives virtual-fence learning (cue -> pulse); big jumps in what a pulse feels like may slow it.
- Trained cows are rarely pulsed: per-cow data is sparse. A herd prior adjusted per cow, not a per-cow model.
- Needs an accelerometer on the collar (PLAN item 8 lists "accelerometer or not" as open).
- Patents: adaptive stimulus may be claimed (Halter, others): a freedom-to-operate check before relying on it.
- Business: "least stimulus that works, every pulse logged" is a welfare story for ranchers, vets and regulators.
