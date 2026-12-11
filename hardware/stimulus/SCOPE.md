# Pulse board: scope (2026-11-26)

> **Partly superseded (2026-12-08):** energy, voltage and the bench-board framing changed (#113, #116). Current requirements:
> the table at the top of `DESIGN.md`. Kept for the risk probes and bring-up tests, which still apply.

> **Status:** scoping. Nothing decided. The owner's current idea (2026-11-26, decision #43 LEANING) is an SCR
> capacitor-discharge stage, fence-charger style, dialed back to collar energy. Everything else is PROPOSED (Claude).
> Tags: **DOC** datasheet/vendor/standard, **REP** reported (another project, forum, press), **INF** Claude's
> estimate. Background, references and the control/trigger design: [`../docs/stimulus-scope.md`](../docs/stimulus-scope.md).

## 1. What this board is
A small add-on board in the collar that turns two logic signals from the collar's main board (ARM, FIRE) into one
energy-capped pulse at two electrodes, and reports its storage-cap voltage (VCAP) back. **No MCU, no radio, no
firmware of its own.** Power comes from the collar's cell.

```
collar board (MCU, GPS, LoRa)            pulse board                                   animal
  VBAT, GND  ───────────────────────►  charger (on only while ARM toggles)
  ARM  (square wave) ─────────────────►  └► storage cap C, V_MAX by feedback + independent clamp
  FIRE (edge) ────────────────────────►  gate pulse ► SCR ► pulse transformer primary
  VCAP_SENSE ◄─────────────────────────  divider on C                transformer secondary ──► 2 electrodes
                                          bleed resistor across C
```

## 2. Carried over from the pcb-design skill and the wideband project
What applies here, and what doesn't.

| From | Use here |
| --- | --- |
| Skill workflow: stages with exit conditions, generated KiCad, drift check, `release.py` money gate, second-model audit | **Yes, all of it.** Scaffolded in this folder |
| Skill: "is a breakout or perfboard enough?" | **Yes, for stage 0** (§5): prove the circuit on perfboard before any PCB |
| Budget mode: 2 layers, one size up, one routing run, scripts do the checking, one audit round, order 5 | **Yes.** This is a ~20-part, 2-layer board: no routing sweeps, no 30-run loops |
| Owner bench: multimeter + iron, no scope, no bench supply | **Big constraint**: shapes the bring-up tests (§6) and the measurement gap (§4) |
| Hand-fitted parts iron-friendly (through-hole, 0805+); JLC does SMD | The transformer, HV cap and electrode leads are likely hand-fitted, through-hole |
| -40 °C on every part outdoors | Yes. Electrolytics and cheap transformers are the usual -25 °C offenders |
| Wideband: budget every part on a clamped rail with the clamp voltage, not nominal | Yes: charger, bleed and divider resistors at V_MAX (and the TVS clamp voltage on fault) |
| Wideband: check every "default state" claim against every driver, incl. MCU internal pulls in boot | **Critical here**: ARM/FIRE must be safe through the collar MCU's boot, reset and brown-out |
| Wideband: pair JLC pads by pin function, not number (the reversed-diode catch) | Yes: SCR (A/K/G), diodes, polarised HV cap |
| Wideband: simulate the stage that matters with the maker's model, prove the run finished | Yes: charge, discharge and SCR turn-off in ngspice before layout |
| Wideband: LCSC stock ≠ JLC assembly stock; check on JLC's API | Yes, on order day |
| Wideband cost: 5 + 5 boards ≈ $180-215, driven by an STM32, a precision op-amp and 7-10 Extended part fees (REP, wideband ROADMAP) | This board has no MCU and few parts. Est. **~$50-90 for 5 assembled + shipping** (INF: setup + stencil ~$10, 4-6 Extended fees ~$12-18, parts, $20-35 shipping). Hand-fitted transformer/cap bought separately |
| Wideband: 7 audit rounds, many routing runs | Not needed here. One audit round on a 2-layer, ~20-part board (budget mode) |

## 3. Functions and the risk probes they trigger
| Function | Probe | Proposed answer (owner to confirm) |
| --- | --- | --- |
| Draws from a lithium cell | protection, real off switch, brown-out behaviour | The collar's cell and protection are upstream. This board must draw ~0 when ARM is idle (target < 5 µA, INF) and be safe when VBAT sags mid-charge |
| Converts power (boost to a few hundred V) | input range 3.0-4.2 V, switch off for sleep, hot-loop layout | Charger enable driven only by the ARM charge pump; tight charger loop; ground plane |
| High voltage on the board (~300 V on C, kV on the secondary) | spacing, moisture, handling | Creepage/clearance sized for the cap voltage; conformal coat or pot the board; secondary goes off-board on HV wire; bleed resistor so a dead collar holds no charge |
| Switches a load (SCR into a transformer) | peak current, snubber, latch-up | Series R/L on the primary to set peak current; gate RC + standard-gate SCR; charger current limit below the SCR holding current |
| Touches an animal | energy ceiling, rate limit, fail-safe | (2026-12-11: now 1 J stored ceiling, #113; no hardware rate limit, owner 2026-12-08) ~~Hardware ceiling ≤ 0.45 J cattle / ≤ 0.34 J sheep into 500 Ω; recharge ≥ 1 s~~; the rules in `hardware/docs/stimulus-scope.md` §8 |
| Outdoors on an animal | temperature, water, vibration | -40 °C to +85 °C parts; potted; no tall unsupported parts |

## 4. The two unknowns that decide the board
1. **The pulse transformer.** It sets the output voltage, pulse width and energy transfer, and it's the part least
   likely to be a stock LCSC item. Options: a small ignition/pulse transformer, a salvaged dog-collar or energizer
   transformer (bench only), a custom wind on a small ferrite core. **This is the first thing to source.** Small
   xenon-flash trigger transformers are cheap but are made for millijoules, not tenths of a joule (INF: check
   before using).
2. **Measuring the output without a scope.** The owner has a multimeter. That covers the energy ceiling (INF): the
   energy stored is E = ½CV², with C from the meter's capacitance mode and V_CAP read on the 600-1000 V DC range of a
   CAT-rated meter. Delivered energy can't exceed stored energy. **Peak output voltage and pulse width need a scope +
   HV probe.** Either buy a cheap pair (INF ~$100-200) or borrow or pay for a lab session before animal use. Owner's call.

## 5. Proposed stages
| # | Stage | Exit condition |
| --- | --- | --- |
| 0 | **Perfboard proof** (skill: "is perfboard enough?") | Through-hole SCR, HV cap, transformer and a charger module on perfboard. Hits V_MAX, fires into 500 Ω, every abuse test in §6 passes on the multimeter |
| 1-11 | The pcb-design stages in `STATE.md` | As listed there |

Stage 0 is cheap (INF ~$20-40 in loose parts), uses only the iron, and settles §4.1 before any money goes on a PCB. If
the perfboard works, the PCB is a cleanup of a proven circuit, not a new design.

## 6. Bench tests (multimeter only), proposed
> Superseded for board A by `archive/rev-a/bringup-a.md` (2026-12-09, owner: multimeter only, T10 dropped). Kept as the draft.
Draft of `REQUIREMENTS.md`'s "what working means". All with the electrodes on a 500 Ω power resistor.

| # | Do | Measure | Pass (draft) |
| --- | --- | --- | --- |
| T1 | Unpowered: meter VBAT-GND and across C | resistance | no short (> 1 kΩ; C charging up is fine) |
| T2 | Power on, ARM and FIRE idle | supply current (USB meter or series resistor) | < 5 µA target (INF) |
| T3 | ARM held high, then low, then floating, 30 s each | V_CAP | stays < 5 V |
| T4 | ARM toggling | V_CAP settles at | ≤ V_MAX for the variant (computed from measured C so E ≤ ceiling) |
| T5 | ARM stopped, FIRE edge | V_CAP before/after; 500 Ω resistor warm or a neon flashes | drops to near 0; one pulse |
| T6 | FIRE held high while ARM toggles | count discharges (V_CAP never recovers past V_MAX/2 with FIRE high) | ≤ 1 pulse per ARM cycle |
| T7 | Stop ARM at full charge, no FIRE | V_CAP vs time | below 50 V within 10 s (bleed) |
| T8 | Defeat the charger feedback (test jumper) | V_CAP max | held by the independent OV cut at V_MAX + margin |
| T9 | Reset / brown-out the source mid-charge | V_CAP, discharges | no pulse; C bleeds |
| T10 (needs scope) | One pulse into 500 Ω | peak V, width, ∫V²/R | within targets; after the owner decides on §4.2 |

## 7. Requirements still to answer
In `REQUIREMENTS.md`. The real questions only (no obvious ones):
1. Board size and where it sits in the collar (top box beside the brain board, or bottom by the electrodes).
2. Stage 0 first (perfboard) or straight to PCB.
3. Scope + HV probe: buy, borrow or lab.
