# T2 reference: measure the energiser you already have (#137)

Written 2026-12-12 (Claude, PROPOSED procedure for the owner's CHOSEN path #137: "measure a fence energiser he already has
… as the reference, alongside v1; buy nothing for it"). Nothing here needs the v1 board.

**Gear.** Part A0 needs only the Fluke 87. The inductance steps (A2-A4) need a handheld LCR meter, which the owner doesn't
have: PLAN names one (~$100, price unchecked) as the only buy, and #137 says buy nothing, so that buy is his call. Without it
you still get the core, the turns ratio, the resistances and the output (A0, A1, A5 with the ratio, A6, B); you don't get
the leakage, which is the number that decides the series coil.

**What it answers.** `t2-core-2026-12-10.md` lists what the board needs from T2 and says "no energiser transformer was
measured". This sheet fills in the numbers a real energiser uses, so T2 is copied from a working part, not guessed:

| T2 spec item (`t2-core-2026-12-10.md`) | Measured here as | Step |
|---|---|---|
| 1. Series inductance ≥ 7 µH | primary inductance with the secondary shorted (leakage) | A4 |
| 2. N·Ae ≥ ~42 turn·cm² (steel) | primary turns (test-winding ratio) × core cross-section (ruler) | A2, A5 |
| Turns ratio (sim assumes 1:40) | √(L secondary ÷ L primary) | A3 |
| Core material and size | look, magnet, ruler, kitchen scale | A1 |
| Winding resistance (loss) | Fluke Ω | A6 |

## Before opening it: make it dead (do these in order)
An energiser stores enough charge to hurt badly even when switched off. Treat it as live until step 4 says otherwise.
1. Switch off. Unplug the mains lead, or disconnect the battery and the solar panel. Unclip both fence and earth leads.
2. Wait 5 minutes (the energiser's own bleeder, if it has one).
3. Open the case. Find the big capacitor (the store: a film or electrolytic can, often 10-50 µF). Don't touch its leads.
4. Fluke on **V DC, 1000 V range**, insulated probes, one hand. Measure across the store capacitor. Under 5 V: go on.
   Above 5 V: hold the bring-up kit's **10 kΩ ≥ 5 W bleeder** across it on insulated clip leads for 30 seconds, then
   measure again. Repeat until under 5 V.
5. Clip a jumper wire across the store capacitor and leave it on until the case is closed again.
6. Mains energiser: the mains side has its own capacitors. Measure across the mains input capacitor too, same rule.

## A. The transformer, unpowered (LCR meter and Fluke)
Find the output transformer: the part with thick wires on one side (primary, to the SCR and store) and fine wire or
potting on the other (secondary, to the fence and earth terminals). Photograph it and its label with a ruler beside it.
Unsolder or unclip **both** primary leads so the meter sees the winding alone. The secondary can stay connected to the
output terminals as long as nothing else is.

0. **A0 Turns ratio, Fluke only.** Feed the **secondary** (fence and earth terminals, primary leads unsoldered) from a plain
   transformer wall adapter, 9-12 V AC output (the label says "AC"; never mains directly). Fluke on V AC: read across the
   secondary, then across the primary leads. Ratio = V secondary ÷ V primary (12 V in at 1:40 gives ~0.3 V on the
   primary). Feed the secondary, never the primary: a ~20-turn primary at 60 Hz would saturate the core and short the
   adapter (≈ 11 T needed at 12 V, 20 turns, 2 cm², INFERRED), while the secondary runs at well under 1 T. Everything stays
   under 12 V this way. No AC adapter: skip, A3 gives it.
1. **A1 Core.** Laminated steel (thin plates, a magnet sticks), ferrite (grey-black ceramic, a magnet sticks weakly,
   chips like pottery) or potted (can't see: note "potted"). Ruler: outside size of the core, width of the centre leg
   (tongue), stack depth (the thickness of the plate stack). Weight of the whole transformer if it comes out.
2. **A2 Primary turns, by a test winding.** Wind **10 turns** of thin hook-up wire through the core window, around the
   centre leg, outside the existing windings (snug, all in the same direction). LCR meter at **1 kHz** (or the lowest
   frequency it has above 100 Hz), series inductance mode:
   - L_test = the 10-turn winding
   - L_p = the primary
   - Primary turns N_p = 10 × √(L_p ÷ L_test). (Same core, so the core's permeability cancels out.)
3. **A3 Turns ratio.** L_s = the secondary (between the fence and earth terminals). Ratio = √(L_s ÷ L_p).
   Secondary turns ≈ N_p × ratio.
4. **A4 Leakage (the number that sets the SCR's di/dt).** Short the secondary with a clip lead across fence and earth
   terminals. Measure the primary again: that is the leakage inductance seen from the primary. Remove the short.
5. **A5 Cross-section.** Ae (cm²) = centre-leg width (cm) × stack depth (cm) × 0.95 (steel stacking; for ferrite use 1.0).
   N·Ae = N_p × Ae.
6. **A6 Resistance.** Fluke Ω on each winding (null the leads first: touch the probes together, note the reading,
   subtract it).
7. Put the primary leads back, take the jumper off the store capacitor last, close the case.

If the LCR meter offers 100 Hz, 1 kHz and 10 kHz, take A2-A4 at all three: steel reads lower at higher frequency
(eddy currents), and the 10 kHz numbers are closest to what the pulse sees (the pulse's quarter period is ~20 µs).

## B. Its output (optional, a rough number only)
Without a scope this gives a **lower bound** on peak voltage, not the waveform. The Fluke's peak capture (87V: Peak
MIN MAX, ~250 µs) is about as long as the whole pulse, so it reads low (INFERRED from the meter's spec and typical
energiser pulse widths of 100-300 µs). Skip it if the Fluke has no peak mode.
- Load: 22 × 22 Ω, 3-5 W metal-oxide resistors in series (~480 Ω, near the 500 Ω used to rate energisers), on a
  board or terminal strip, each resistor ≥ 10 mm from its neighbours' leads. The Fluke reads across the **last 22 Ω
  only** (the earth-terminal end), so it sees ~1/22 of the output: 8 kV → ~360 V.
- The load string is at fence voltage everywhere except near the earth end. Hands off while it runs; switch it on and
  off with the energiser's own switch.
- Reading × 22 = output peak (lower bound). Note the energiser's label rating next to it.

## Record (fill in, commit, and tell Claude)
| Item | Value | Units | Note (meter, frequency) |
|---|---|---|---|
| Energiser make/model, label rating (stored J / output J / kV) | | | |
| Power: mains / battery / solar | | | |
| Store capacitor (from its label) | | µF, V | |
| Core material (A1) | | | |
| Core outside size; centre-leg width; stack depth | | mm | |
| Transformer weight | | g | |
| L_test (10 turns) | | µH | |
| L_p (primary) | | µH | |
| L_s (secondary) | | mH | |
| Leakage, secondary shorted (A4) | | µH | |
| N_p = 10 × √(L_p/L_test) | | turns | |
| Ratio √(L_s/L_p); N_s | | | |
| Ae; N·Ae | | cm²; turn·cm² | |
| R primary; R secondary | | Ω | |
| Output peak on ~480 Ω (B, lower bound) | | kV | |

## What Claude does with it
Compare with `t2-core-2026-12-10.md`'s two requirements: leakage ≥ 7 µH (if lower, the air-core coil in the primary
lead stays in the plan), N·Ae against 42 turn·cm² for steel, and the ratio against the sim's 1:40. Then put the
measured core, turns and leakage into `sim/xfmr_sat.py` and rerun the system sim with them in place of the assumed 12 µH,
so the next T2 decision rests on a part that works in a real energiser.
Its weight and core size against its joule rating also test `sim/t2_size.py` (150-300 g estimated for our pulse): a
real 0.3-0.5 J transformer far lighter than that means E3 is too strict (`t2-core-2026-12-10.md`, "Size and mass").
