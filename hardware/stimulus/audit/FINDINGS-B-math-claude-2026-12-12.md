# v1 order readiness: engineering math pass (Claude, 2026-12-12)

Owner's ask (2026-12-12): "Do more reasoning on v1 order readiness, for engineering math and things we missed."
Scope: v1 as released (`fab/B/` at d5a124e) and the collar firmware it runs. Read alongside `docs/readiness-v1.md` and
the earlier `FINDINGS-B-*` rounds; items they already settle are listed at the end, not repeated. Tags: DOC (datasheet or
file), SIM (ngspice in this repo), INF (reasoned here), RECALLED (from memory, not re-read).

**Verdict: nothing found blocks the order or needs copper.** Two new bring-up items about the delivery sense (HIT), both
for stage 3 (a real T2), with doc fixes applied here; one sim-fidelity note; seven checks that came out fine.

## New findings

### M1. T2's secondary phasing decides whether HIT sees the pulse (bring-up; docs fixed)
- Netlist (`gen/out/netlist_XFMR.json`): RET = T2.S2, R36.1, D10.2 (the BAT54W anode); E2 → R40 → GND; S1 is not on the
  board (it is electrode 1's lead). D10 charges the hold cap only while RET is **above** GND, i.e. while the secondary
  current leaves S2 into R36.
- The system sim puts the shunt at the secondary's dotted end, in phase with the primary end at the store
  (`sim/system.py`: `LPRI ls2 pk` dot on the store side, `LSEC shn sx` dot on the shunt side). BLOCKS.md:37 recorded this
  as "a build note for B9/B11"; no build or bring-up doc carried it to whoever wires T2.
- The pad name invites the wrong way round: with the usual "S1 in phase with P1" convention, S2 is in phase with P2, the
  main lobe drives RET **negative**, and D4 clamps the reverse lobe, so HIT reads ~0 on every pulse (INF).
- Consequence: every pulse is logged DELIVERY_NOT_SEEN (`firmware/common/src/stim.cpp:168`, reported in the pulse event,
  `collar.cpp:414`). It never stops pulsing, so this is wrong data, not a hazard.
- **Fix (applied):** T2's spec gains the phasing rule (`docs/t2-core-2026-12-10.md` item 5), and the bring-up doc gains
  the check (`docs/bringup-v1.md`): the secondary end in phase with P1 goes to S2; on a 400 Ω load HIT must read well
  above 150 mV; ~0 on every pulse means swap the two secondary leads.

### M2. HIT's 0.1 Ω shunt may not see deliveries into dry contact (stage 3; spares added to the buy list)
- HIT holds roughly 0.1 Ω × I_sec(peak) minus the BAT54W's forward drop. The drop is 0.18 V (implied by Codex CP2's
  0.44 V at 400 Ω) to ~0.35 V (datasheet max near 1 mA, RECALLED, plus ~0.1 V at -40 °C, INF). The firmware threshold
  is 150 mV (`limits.hpp` HIT_SEEN_MIN_MV), so a pulse counts only if I_sec ≥ 3.3-5.0 A.
- The secondary peak falls with load: 6.24 A at 400 Ω (SIM, `checks/stress.py` R36 row) and ~2.8 A at 3200 Ω (SIM:
  9 kV / 3.2 kΩ, CANDIDATE.md). A power law through those two points puts the cut-off at **~0.7-2.1 kΩ** (INF).
- The repo's own contact range is 400-3200 Ω, so HIT can read "not seen" on a real delivery into dry, hair-on contact.
  That is the case the hair question is about, and it is worst in the cold.
- With 0.33 Ω the cut-off moves past 3.2 kΩ: about 0.92 V at 2.8 A before the diode (INF). At shorted electrodes
  (~7 A) RET reaches ~2.3 V and HIT stays under D11's 3.0 V clamp and the ADC's 3.6 V full scale (DOC, overlay gain 1/6).
  Peak dissipation is ~13-16 W for ~50 µs, ~0.6 mJ a pulse; the 2512's pulse curve is **unchecked**.
- **Recommendation (PROPOSED, no re-release):** order v1 with 0.1 Ω as released. Buy 5 × FOJAN FRL2512FR330TS 0.33 Ω
  (LCSC C2960712, same family and footprint as R36, 500 V, $0.03; JLC snapshot 2026-12-12) as hand-swap spares. At
  stage 3, read HIT on 400 Ω, 1 kΩ and 3.3 kΩ loads with each value, then set R36 and the threshold from that.
  Added to `docs/readiness-v1.md` "Buy with the board".

### M3. The system sim's freewheel diode is not where the board's is (note; no action before the order)
- `sim/system.py` has DSCRB, a US1M **across the SCR** (line 107), and no D4. On board B the SW net is only Q8.2 and
  T2.P2 (no diode across Q8); D4 (S5MC) sits **across the store** (HV to GND).
- Both circuits follow the same path until the store crosses 0 V, so the HIT peak and the T1-T8 sequencing results hold
  (INF). After that point they differ: the sim's store rings back, while the board's clamps at about -1 V and the
  current freewheels forward through Q8 and D4. The stress numbers for that tail already came from a run with D4 probed
  (E7-1, LESSONS 2026-12-09).
- Next time the system sim changes, swap DSCRB for D4 across CS, along with the open "HIT sim still 0.5 Ω" item.

## Checked this pass, fine
| # | Check | Result | Source |
|---|---|---|---|
| V1 | Pulse-path copper | Store to P1 is a 1.5 mm F.Cu track, ~30 mm; SW 2.0 mm; SCRK 2.0 mm × 4 mm; the D4 branch 0.8 mm × 5.6 mm; the return runs in GND pours on both layers. Adiabatic rise per pulse at the stress rows' I²t (3.92 A²s through Q8, 3.66 A²s through D4): ~7 °C on 1.5 mm, ~25 °C on 0.8 mm. Onderdonk melt I²t is ≥ 230 A²s and ~70 A²s: ≥ 18× margin. Track R ~10 mΩ, so ~2.8 V drop at 280 A. Assumes 1 oz (35 µm) outer copper, JLC's default: confirm on the order form | measured from `board/stimulus_b.kicad_pcb` (pcbnew); INF |
| V2 | Can the charger hold the SCR on after a pulse? | No: ARM stops when the store reaches target and stays off through SETTLE, FIRE and CHECK; the next charge starts only on the next pulse request, so the freewheel tail ends with nothing holding Q8 above I_H | `stim.cpp` CHARGING→SETTLE→CHECK |
| V3 | Fire window | Firmware fires 80 ms after ARM stops. The circuit allows FIRE after ~3-5 ms and starts the dump after ~0.3-0.4 s: inside the window, ~4× margin to the dump | `limits.hpp` ARM_OFF_SETTLE_MS; BLOCKS.md B7/B5 |
| V4 | ADC settling and range | VCAP acquisition 40 µs (allows ≤ 800 kΩ source, RECALLED nRF52840 table) against ~82 kΩ; HIT 10 µs against R37's 1 kΩ; VCAP at the 444 V TVS ceiling = 3.32 V, under the 3.6 V full scale | `boards/wio_tracker_l1.overlay`:63-75 |
| V5 | NFC pads 09/10 as GPIO | The overlay's `nfct-pins-as-gpios` becomes NRF_CONFIG_NFCT_PINS_AS_GPIOS (`modules/hal_nordic/nrfx/mdk_config.h:489`); `system_nrf52.c:330` clears UICR.NFCPINS and resets once on first boot; the built collar's `zephyr.dts` carries it. A fresh Wio resetting once on first boot is expected. Source read, not run on a Wio | Zephyr v4.5.0 in `runs/zephyr` |
| V6 | BOM stock | All 47 LCSC lines found, Economic, none gone; agrees with ORDERS.md's check of the same day | pcbparts snapshot 2026-12-12T14:27Z |
| V7 | HIT ground offset | R36.2 sits on the primary return between R35.2 and C6B.2. ~1 square of two-layer pour carrying ~1/3 of the pulse, plus ~1 nH at ~12 A/µs, adds roughly +10-50 mV to the held HIT at 400 Ω. With open electrodes the primary peak is only ~27 A (store into 2 mH magnetising), ≤ ~5 mV: no false "seen" | positions from the board file; INF (0.49 mΩ/sq a layer) |

## Re-read, already covered, nothing new
R16/R17 at the 221 V fault (300 V working), the HV divider chains, Q4, T1 isolation, Q8 and D4 I²t, film-cap dv/dt, the
TVS with a failed cut (bounded by the 3 s charge timeout), bleed with the cell removed (self-biased dump; τ ~25 s passive
only if the dump fails open), SCR pinout (readiness row 4), gate drive cold (row 13).

## Ready to order? (this pass's part of the table)
| Verified | Can't know before a board or a T2 | Unchecked |
|---|---|---|
| V1-V7 above; M1's mechanism from the netlist and sim | T2's real phasing (M1) and HIT's real reach (M2); EMI from the real ~280 A pulse on the Wio's wires (the dummy load is 31 A); the CANDIDATE blockers 1-3 | R36 0.33 Ω pulse curve; copper weight on the order form (1 oz assumed); BAT54W Vf at -40 °C from the datasheet (recalled) |
