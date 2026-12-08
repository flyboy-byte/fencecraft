# Option D: direct 312 V, no step-up (DIRECT)

Status 2026-12-08: **sim** (output, capability, system sequences with the DC fault) + netlist variant DIRECT. Not
built, not chosen. The simplest option; its viability is a question about hair and electrodes, not circuits.

## How it works
Store (electrolytic; stint 3.3 µF / 0.16 J, system sim 6.8 µF / 0.33 J) -> L1 6.8 µH (IHLP-2525, limits SCR di/dt
to ~40 A/µs) -> R204 -> electrode 1; animal; electrode 2 -> SCR Q8 -> 0.5 Ω shunt -> GND. An RC discharge.
Netlist: `gen/gen_sch.py` variant DIRECT.

## Numbers (sim; `capability.py`, `system.py --variant DIRECT`)
| Load | Energy (3.3 µF) | Pulse (RC) |
|---|---|---|
| 25-1600 Ω | 0.159-0.160 J (flat) | 0.08-5 ms |
| 3.2 kΩ | 0.156 J | 10.6 ms |
| 10 kΩ | ~0.16 J (reason: all of it, slowly) | **33 ms** (68 ms with 6.8 µF) |
| hair gap 0.3 kV | 0.159 J; ≥ 1 kV: **0** | |
| open air | 0 | 312 V |
- Peak current 312 V / R: 0.78 A at 400 Ω, flat in voltage, not in current.
- IEC 60335-2-76 measures duration in its 500 Ω load: 1.65 ms with 3.3 µF, 3.4 ms with 6.8 µF, under 10 ms (doc+reason).
  A dry, high-impedance animal gets a pulse of tens of ms: a welfare question, open.
- System (6.8 µF): T1-T7 pass, 0.329 J into 400 Ω, except **HIT 0.31 V** (fails the 0.5 V mark; ~0 V at 3.2 kΩ).
  Shunt sweep (sim, 2026-12-08, T1 into 400 / 3200 Ω): 0.5 Ω -> HIT 0.31 / 0.04 V; 2.2 Ω -> 1.59 / 0.19 V (1.8 mJ
  lost, 0.5 %); 4.7 Ω -> 3.50 / 0.42 V (3.8 mJ, 1.1 %; 400 Ω exceeds the 3.3 V ADC, so the existing clamp matters).
  D's HIT reads current, which falls as 1/R: no single shunt covers 50 Ω to 10 kΩ. A ~3.3 Ω shunt (interpolated, not
  run) with a lower firmware threshold, or HIT plus VCAP drop together, are the candidates; not chosen.
- **DC fault (shorted SCR): 21.5 mA DC through the animal**, VCAP held at 8.6 V, until firmware stops ARM; the
  proposed VCAP-rise rule (≥ 150 V by 0.3 s) catches it at 0.3 s (sim).

## Parts, sourcing, manufacturing
84 parts, 3 THT, $4.34 @1 / $3.34 @100, no magnetics, no film; 62 × 43 mm. Cheapest, smallest, simplest to build
and test. Supply limited only by the shared charger (641, NRND).

## What it asks of the collar
Electrodes must reach skin (prongs that part hair, pressure from the strap): the electrode becomes the critical
part. Only 312 V to insulate. Firmware rule for the DC fault is mandatory. Pulse length grows with impedance.

## Under the owner's kV hypothesis
**Fails** unless the electrode touches skin. Fence experience (kV through coats, reported) argues against it on hair.
If prongs reach skin (dog e-collars use prongs for this; reported), D is back in play; that's an electrode test, not a
circuit one.

## Strongest case for / against
For: nothing to source, smallest, cheapest, lowest voltage (sealing, safety, certification), same energy wet or dry.
Against: depends entirely on skin contact; DC-coupled; long pulses into dry animals; a weak delivery signal.

## Open
| Question | Closes by |
|---|---|
| Does a pressed prong reach skin through a winter coat | electrode trial on an animal (phys; owner's hands-on knowledge first) |
| Is ~20 mA DC for 0.3 s acceptable | owner's safety judgment; a qualified review |
| HIT fix | one sim rerun with a bigger shunt (sim) |
