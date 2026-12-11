**Pre-mortem on v1 (board B, fab/B at dcd34dc): "it arrived and didn't work". Nothing found that makes the board dead on arrival. Two
bench-plan bugs would make a good board look failed, and one unknown part value decides whether it ever reaches 312 V.**

Claude, 2026-12-11, owner asked ("pour a ton of effort into looking for the bugs"). Self-review, **not independent**.
Method: each failure the owner named (wrong part, pinout, math, overlap, simple slip) checked against the files that would
be uploaded and the datasheets, not the docs' claims. Datasheets fetched to a scratch folder (not committed).

## Checked and holding (evidence)
| Item | Result | Evidence |
|---|---|---|
| Upload files | 5/5 hashes match RELEASE.json; board/pro/dru unchanged since release | `sha256sum`, `git log dcd34dc..HEAD -- board gen` |
| Stock | 51/51 LCSC parts in stock and Economic, 2026-12-11 (C55250713, C55250715, C967628 live) | pcbparts `jlc_get_parts`, `jlc_stock_check` |
| U2 TP2021-TR pins | 1 Out, 2 V-, 3 +In, 4 -In, 5 Ref, 6 V+; Ref tied to -In is right for -TR (U2 variant has LATCH on 5: not this part) | 3PEAK datasheet p.10 |
| Q8 BT151D pins | K1, A2 (tab), G3 = KiCad TO-252-2 | FUXINSEMI datasheet p.1 |
| T1 ATB322524 | 1-4 primary (few turns), 2-3 secondary; footprint pad corners and 2.0/4.0, 1.22/2.32 mm land match; 5.6 µH at 0.8 A | TDK datasheet p.2-3 (drawing read as image) |
| ~~Q1 HL2310A~~ | ~~Vth 0.9-2.0 V: full on from a 3.0 V cell~~ **Withdrawn 2026-12-11 (Codex CP3):** at the cut its source sits at 0.6 V, so a 3.0 V cell gives ~2.4 V gate-source, and RDS(on) is specified only at 4.5/10 V. Readiness row 15 | hongjiacheng datasheet |
| Q4 BSS127S dump | Vth 3-4.5 V; gate clamped 15 V, then follows HV: dumps to ~4.5 V | Diodes DS35476 |
| Q7 SS8050 | 1 B, 2 E, 3 C | JCET datasheet |
| D7 BAT54S | pin 1 anode to GND, 3 common to the pump, 2 cathode to CHGF: a doubler | Nexperia pinout |
| C6, C6B | 2 pins, 27.5 mm pitch, 0.8 mm leads in 1.2 mm holes | EasyEDA C55250715 (hole 1.4); C6 datasheet (P7) |
| J3 | 0.5 mm square pins, CJT recommends Ø0.70 hole; ours 0.75 | CNJM A2001WV drawing |
| Silk | J2 "1 VBAT".."6 HIT" and J3 "1+"/"2-" sit on the right pads; P1/P2/S2 likewise | pad positions vs B.SilkS/F.SilkS text in the .kicad_pcb |
| Math | OV cut 1.248 V × 11.00 M/41.2 k = 333 V; VCAP 133.8 × (312 V → 2.33 V; 442 V → 3.30 V) | arithmetic |
| FIRE edge | FT peaks 3.0 V (10 k/100 k) vs U5 VT+ ≤ 2.6 V at 4.2 V; Q6 sinks ~2.6 mA vs 0.33 mA edge | arithmetic, DS35124 |

## Findings
### PM-1 · BUG (bench plan) · The 40 kHz bench drive can't reach the OV cut, so stage 2 fails a good board
**RAN.** `sim/charger.py`'s netlist at the sketch's fixed 40 kHz / 1.71 µs, VBAT 3.7 V: 66 mW out at 200 V, 44 at 250, 21 at 300
(8 pF secondary). The board's own bleed is 1.88 MΩ (OV 10.96 M ‖ VCAP 11.04 M ‖ dump feed 9.96 M ‖ lamp 4 M): 21, 33, 48 mW.
The store settles near **~265 V** (~250 V at 20 pF). T4★ expects 322-345 V; T5★/T7★ start from there.
Stage 1 (≤ 150 V) is unaffected: 79 mW in, 12 mW bleed at 150 V.
**Proposal.** The sketch steps ARM up with VCAP like the firmware's `f_sched` (ESP32 LEDC does 500 kHz at 7 bits). Software only.

### PM-2 · BUG (bench plan) · "Check ARM with the battery off" can't be done
**READ.** `docs/bringup-v1.md:30` says start `t` with the battery off J3. The sketch refuses every command but `x` when
VBAT < 2.5 V, and `loop()` stops any mode on the same test.
**Proposal.** A sketch command that runs ARM for 10 s with no battery (nothing can charge without VBAT), named in the step.

### PM-3 · UNKNOWN (board) · Whether the charger reaches 312 V depends on T1's secondary capacitance, which TDK doesn't publish
**RAN.** Firmware schedule (`f_sched`, 508 kHz at 3.7 V), 312 V: 213 mW out at 8 pF (the sim's guess), 163 mW at 20 pF,
**25 mW at 40 pF**, against 52 mW of bleed. At 40 pF level 3 never arrives and the collar latches STIM_FAULT_TIMEOUT. At 20 pF the
turn-on spike in R3 reaches 1.5-1.9 A (the cut has no blanking; it didn't false-trip in the sim). The sim also loads the store with
4 MΩ, not the real 1.88 MΩ: charge time to 312 V moves from 2.6 to **2.9 s at a 3.0 V cell (8 pF)**, against `CHARGE_TIMEOUT_MS` 3000.
Tried to find the capacitance: LT3485/LT3484 datasheets (TDK charge-time figures) timed out on fetch; not filled from memory.
**Proposal.** Stage 1 T4 doubles as the measurement: record the 0→150 V time and the VCAP curve; fitting the sim to it gives the
effective capacitance before any collar work. Cheap board-side lever, owner's call: the lamp chain is 47 % of the bleed (78 of
165 µA); R400-R430 at 2.74 M (C488718, already on the BOM) cut it to 28 µA, at the cost of a fainter lamp.

### PM-4 · RISK (bench plan) · T1's secondary polarity is a guess, and no step says what a wrong guess looks like
**READ.** R200/R201 fitted (pin 2 to GND, pin 3 to D3); TDK's drawing has no dots. Wrong way, the stage charges forward-mode to
~10.2 × VBAT (38-43 V, VCAP ~0.3 V) and stops; the 0.8 A cut and the clamp keep Q1 under 60 V (reasoned), so nothing breaks.
**Proposal.** In T4: "stops near VCAP 0.3 V → discharge, move the two 0 Ω links from R200/R201 to R202/R203".

### PM-5 · RISK (procedure) · A reversed battery lead kills the logic, and nothing on the board stops it
**READ.** VBAT has no reverse protection; F1 guards only the charger branch. A cell reversed on J3 forward-biases U1, U2, U5's
supply clamps and reverses C3. PH battery leads have no standard polarity. The docs say to read the silk, not to meter the lead.
**Proposal.** Handling step 5: meter the lead first (red probe on the plug's contact that will meet "1+": reads +3-4.2 V).

### PM-6 · NOTE · The dummy load's di/dt is unknown
A 10 Ω wirewound's inductance (~1-3 µH, INFERRED) gives 50-300 A/µs at turn-on against the BT151D's 50 A/µs (at 2 × IGT;
this gate gets ~10×), though only to 15 A (150 V) or 31 A (312 V). The 7 µH rule in STATE.md for T2 stand-ins isn't applied to it.
Low risk at stage 1; at stage 2 a few µH air coil in series costs nothing.

### PM-7 · NOTE (integration, not this order) · J1's pin 1 end differs between CJT and JST numbering
`checks/jlc_rotation.py` PAD_MAP pairs J1 by position. Meter J1 against the Wio cable before it is ever plugged in.

## Not covered
No fresh DRC or copper review (the recorded checks were trusted); no independent model; T2 and delivered output out of scope as before.

## Triage
Claude, 2026-12-11 (owner: "follow this line of thought").
- PM-1 **done**: `FULL` follows the firmware schedule (`docs/bench-drive-a.md`); compiles, not run.
- PM-2 **done**: command `a` (battery off only); `docs/bringup-v1.md` uses it.
- PM-3 **open**: measured by T4's charge curve; lamp-chain swap is the owner's call (`docs/readiness-v1.md` row 8).
- PM-4 **done**: T4 says what a reversed T1 secondary looks like and how to swap R200/R201 → R202/R203.
- PM-5 **done**: handling step 5 meters the battery lead first.
- PM-6 **done 2026-12-11** after Codex RD3: an ≥ 7 µH air coil in series from stage 1 (`docs/bringup-v1.md`). PM-7 stays for integration.
Readiness table: `docs/readiness-v1.md`.
