# Is v1 ready to order? (board B, fab/B re-released at d5a124e, 2026-12-11)

Written 2026-12-11 by Claude; **revised the same day after two independent Codex reviews** (PR #111:
`audit/FINDINGS-B-premortem-codex-2026-12-11.md` CP1-CP4, `audit/FINDINGS-B-readiness-codex-2026-12-11.md` RD1-RD3), which
found claims in the first version that went past the evidence. Rule (owner, 2026-12-11): "ready" is never said without
this table: what was verified and how, what only a built board can show, and what was not checked.

**Answer: manufacturing data checked; an experimental bench build.** The uploaded files match the design, every pad carries
its intended net, parts and orientation check out. Whether it reaches full voltage, and whether each board-only unknown
can be recovered with an iron, is **not proven**. The first version said "every unknown has an iron or firmware fix"; that
was a list of parts that can be changed, not a shown recovery (RD1), and was withdrawn.

What the order buys: a board that shows charge, hold, fire and dump in order with a meter and the collar (a Wio), at ≤ 150 V bare and
higher once coated, and measures the numbers no sim can (T1's capacitance, the real charge curve).

## Manufacturing data: a mistake here wastes the order
| # | Class | Verified, and how | Scope left out |
|---|---|---|---|
| 1 | Uploaded files are the design | 5/5 hashes = `fab/B/RELEASE.json`. **d5a124e (2026-12-11, Claude):** fresh export matches `fab/B` (`gen/fab_a.py B --check`); only the Gerber silkscreen changed (logo, AUDIT round 9), BOM and CPL identical. Earlier: (Claude; Codex recomputed for the 92ce20b release). **83bd3d4 (2026-12-11, Claude):** a fresh export from the committed board matches `fab/B` (`gen/fab_a.py B --check`); against the 92ce20b release only F.Cu, B.Cu and F.Silkscreen differ (the PR #117 fixes); masks, paste, drills, outline, BOM and CPL identical | none |
| 2 | Every pad carries the intended net | pad nets against `gen/out/netlist_XFMR.json`: 0 mismatches (Claude 212 net pins; Codex 217 numbered pads incl. NC; both 0) | says the board = the netlist, not that the netlist is right |
| 3 | Topology of each block | traced by hand (charger, OV cut, pump, dump, VCAP, FIRE one-shot and interlock, SCR, HIT): `audit/FINDINGS-B-premortem-claude-2026-12-11.md` | **behaviour is sim only**, with guessed parts models; the HIT system sim used a 0.5 Ω shunt, the board has 0.1 Ω (CP2) |
| 4 | Pinouts | by datasheet: TP2021-TR, BT151D, ATB322524, SS8050, BAT54S (Claude); 74LVC1G17 U1/U5 against Diodes p.1 (Codex); the rest by EasyEDA pin names | `jlc_rotation.py` declares no pin functions for U1/U2/U5, so its "0 problems" doesn't cover them (Codex) |
| 5 | Footprints and holes | SMD pad positions fitted to EasyEDA footprints; T1 against TDK's land pattern; THT holes checked; body/lead geometry for 65 of 85 parts (Codex) | **R35 re-landed 2026-12-11 (owner):** pads x 1.1-3.575 mm at 3.35 mm wide cover the whole **nominal** 2.1 mm terminal (KiCad's land covered ~0.85 mm); at the datasheet's worst tolerances (body 6.2, terminal 2.35, width 3.4 mm) ~0.35 mm of each terminal is off copper (Codex D1, PR #114). Delta independently checked (PR #114): no BLOCKER or BUG; Gerbers and drills re-exported to match `fab/B`. Narrower and shorter-toed than FOJAN's 3.1 × 4.0 because FOJAN's own land shorted nearby copper. **R40 keeps the old land:** E2, HIT and LEDG run between its pads; it carries ~6.5 A (INF: ample). Patched in place (`gen/patch_b_2026_12_11.py`): all 1,050 tracks identical, DRC 0 errors, 137 warnings as before (then `gen/patch_b_2026_12_11b.py`, PR #117: one stray track out, 1,049; 132 warnings) |
| 6 | Orientation in assembly | `jlc_rotation.py` 85 parts, 12 corrected, 0 problems (Claude and Codex) | **JLC's placement preview, at order: the owner's** (ORDERS.md lists what to look at) |
| 7 | Right part on every line | BOM LCSC numbers = the design's; 51/51 in stock (2026-12-11 snapshot, min 816); `checks/stress.py` 0 FAIL, 4 RISK | Q1 now AO3422 (C37130, 46,463 in stock live 2026-12-11, Extended): VDS 45 V fault / 55 V = 82 %, a stress RISK in the OV-cut-failed case only |
| - | DRC | 0 errors, 0 unconnected; **132 warnings** (71 silk over copper, 61 silk overlap), none a copper short or open. The 4 silk-at-edge and 1 dangling track were fixed after PR #117, and the GND pour now keeps 2.5 mm from HV pads (AUDIT round 8). Measured on the board, pour to every HV-class pad: ≥ 2.5 mm, TVM pads (172 V) 1.25 mm, each its class rule | silk legibility at the factory preview |

## Only a built board can show
"Adjustment point" means a part on the board that can be changed; **recovery is not demonstrated** for any row unless it says so.
| # | Unknown | What a wrong answer looks like | Adjustment point, and its limit |
|---|---|---|---|
| 8 | T1's secondary capacitance (TDK doesn't publish it): sets the top voltage | sim with the board's real 1.88 MΩ bleed: 8 pF delivers 213 mW at 312 V against 52 mW of bleed (reaches it, ~2 s); 40 pF delivers ~25-28 mW and **stalls below 312 V** (Claude and Codex ran it) | lower the provisioned `vmax_mv`: a smaller pulse, **not a recovery to 312 V**. Lamp swap R400-R430 → 2.74 M cuts total bleed **~30 %** (first version said 47 %: that was the lamp's share, RD2) and still doesn't reach 312 V at 40 pF. Kept as released (Claude, owner delegated 2026-12-11; Codex agrees). T4's charge curve measures it |
| 9 | T1's secondary polarity (no dots on TDK's sheet) | store stops near 40 V (VCAP ~0.3 V) | **route confirmed** (Codex): R200/R201 → R202/R203, 2512 pads on the front; remove the first pair before fitting the second |
| 10 | Charger cut and clamp in the real layout | slow charge; a meter can't see a drain spike | R3, R4, R5/C5; a cap across Q2 1-2 also delays the 0.8 A cut (RD1). Values unbounded |
| 11 | Pump, interlock and dump timing on real parts | FIRE refused, or the dump starts early | R14/C8, R30, C9/R15, R29/C12 (0805). They interact; "can resolder", not "will fix" |
| 12 | OV cut point | cut outside 322-345 V | R10 recalibrates a divider error only |
| 13 | SCR gate drive cold | no fire at -40 °C | R32; limited by the emitter follower and buffer, not only R32 (RD1) |
| 14 | Delivered output, T2, HIT | (stage 3, off the board) | T2 on wire pads. HIT: the board's 0.1 Ω gives ~0.44 V peak (Codex, CP2); the firmware's 150 mV threshold sits under it. The HIT system sim still has 0.5 Ω. **2026-12-12 (Claude, `../audit/FINDINGS-B-math-claude-2026-12-12.md`):** HIT sees the pulse only if T2's secondary end in phase with P1 is on S2 (M1, bring-up note added); with 0.1 Ω it may miss deliveries above ~0.7-2.1 kΩ (M2, inferred), so 0.33 Ω spares are on the buy list |
| 15 | Q1 at a low cell (CP3) | at a 3.0 V cell Q1 sees ~2.4 V gate-source at the 0.8 A cut; HL2310A is specified only at 4.5/10 V; its typical curve carries ~3 A at 2.5 V, a high-threshold part may not | **Swapped 2026-12-11 (owner):** Q1 is AOS AO3422, 200 mΩ max at Vgs 2.5 V (datasheet). Same SOT-23 pinout and rotation (180°) as HL2310A. Real switching at a 3.0 V cell still unmeasured |

## Collar firmware (not on the board, but the board is useless without it)
- **Fixed 2026-12-11 (CP1):** the Wio drove ARM at a fixed 40 kHz, which settles near ~265 V and misses the charge deadlines.
  `op::arm_schedule` now follows `sim/charger.py` `f_sched` (~45 kHz empty to ~500 kHz near 300 V), re-set from each V_CAP
  reading; ARM pin on high drive. Host test passes (66/66), builds for the Wio with `FC_PULSE_BOARD=y`; **never run on a board**.
- **Set from bring-up, not the sim (Claude A1/A2, 2026-12-11, `audit/FINDINGS-B-assess-claude-2026-12-11.md`; updated by
  #131/#132):** the collar stops charging when its reading reaches the per-collar `vmax` (default 312 V, settable 100-345 V
  with the Wio's `cal` command) and gives up after the per-collar charge timeout (default `CHARGE_TIMEOUT_MS`, 3 s; settable
  1-10 s). A timeout or a store that never rises skips that one pulse with an alert and the next event tries again (#131);
  only a dangerous board (over-voltage, an uncommanded or precharged store) latches SAFE. Both numbers come from T4★ (the
  cut or plateau, and the charge time) and are set with `cal`. Firmware only: no new board.
- Pads 09/10 are the nRF52840's NFC pins, which Nordic calls low-frequency I/O; ARM now runs up to ~500 kHz there (AUDIT F-B7,
  unchanged: check with a Wio in hand; Grove D0/D1 is the fallback).

## Not checked
- Copper by eye beyond renders. The pulse path was measured 2026-12-12 (store to P1 1.5 mm, SW and SCRK 2.0 mm, D4 branch 0.8 mm: ≤ ~25 °C a pulse, ≥ 18× under melting, assuming 1 oz outer copper; findings V1).
- Charger heat at ~500 kHz: sim only.
- T1 has no second source on v1 (T1B dropped); T1 is NRND with 2,626 in stock. Buy spares with the order.

## The test plan works with the owner's gear (meter, iron, no scope, no bench supply)
A meter shows charge and dump end points, gross current and that each command does what it says. It **cannot** show the drain
spike, SCR turn-on or fast interlock margins. The drive is a Wio Tracker L1 running the collar firmware (owner,
2026-12-11; the earlier ESP32 sketch is retired): its bench commands (`vcap`, `charge`, `hold`, `pulse`, `ilock`, `run`,
`fire`, `stop`) work only before provisioning, and the charge wave follows the same schedule as a running collar.
`docs/bringup-v1.md` has the steps. Builds for the Wio, never run on a board.

**Dummy load inductance (RD3):** the BT151D allows 50 A/µs at turn-on, so the load needs ≥ 3 µH at 150 V and ≥ 7 µH at 345 V.
A wirewound resistor's inductance is unspecified, so the load gets a coil in series from stage 1: 30 turns of 22 AWG
PVC hook-up wire close-wound on 3/4" PVC pipe (26.7 mm / 1.05" OD) ≈ 11 µH (Wheeler's formula, inferred; a meter can't
check it). Air core: it can't saturate at 31 A.

## Buy with the board
Seeed Wio Tracker L1 (~$40, the collar board itself; drives bring-up with the collar firmware, owner 2026-12-11) and a small LiPo for it · 5 jumper wires · protected 18650 with a 2-pin JST PH lead · 10 Ω ≥ 5 W wirewound plus the coil above (a 15 cm length of 3/4"
PVC pipe and ~3 m of 22 AWG hook-up wire) · 10 kΩ ≥ 5 W bleeder · conformal coating (stage 2) · insulated clip leads ·
2-3 spare ATB322524 (C249001) · 5 × FOJAN FRL2512FR330TS 0.33 Ω 2512 (C2960712), hand-swap spares for R36 at stage 3 (findings M2).
