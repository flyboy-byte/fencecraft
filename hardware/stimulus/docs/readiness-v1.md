# Is v1 ready to order? (board B, fab/B at dcd34dc)

Written 2026-12-11 by Claude (self-review, **not independent**). Rule (owner, 2026-12-11): "ready" is never said without
this table: what was verified and how, what only a built board can show (each with a fix by soldering iron, not a new
order), and what was not checked. A second model's job is to argue with the "Verified" column.

**Answer: ready for its purpose** (a bench board that charges, fires and dumps in order at ≤ 150 V, then ≤ 345 V once coated).
Every order-killing class below is verified against the uploaded files; every board-only unknown has an iron or firmware
fix. **Not ready as the collar's final pulse stage:** whether it reaches 312 V is unknown until a board is measured (row 8).

## Order-killers: a mistake here wastes the order
| # | Class | Verified, and how | Date |
|---|---|---|---|
| 1 | Uploaded files are the design | 5/5 hashes = `fab/B/RELEASE.json`; board, project and rules unchanged since the release (`git log dcd34dc..HEAD`) | 2026-12-11 |
| 2 | Every pad carries the intended net | script: each pad's net in `board/stimulus_b.kicad_pcb` against `gen/out/netlist_XFMR.json`, 212 pins, 0 mismatches (only intended gaps: NC pins, T1B/C4B/J4/J5 not on v1) | 2026-12-11 |
| 3 | The netlist does what each block should | traced by hand, block by block (charger, OV cut, pump, dump, VCAP, FIRE one-shot and interlock, SCR, HIT): `audit/FINDINGS-B-premortem-claude-2026-12-11.md` | 2026-12-11 |
| 4 | Pinouts | against datasheets: TP2021-TR (3PEAK p.10), BT151D (FUXINSEMI p.1), ATB322524 (TDK drawing, read as image), SS8050, BAT54S; the rest by EasyEDA pin names (`checks/jlc_rotation.py`, 0 problems) | 2026-12-11 |
| 5 | Footprints and holes fit the real parts | SMD: pad positions fitted to EasyEDA's footprints (`jlc_rotation.py`); T1's custom footprint against TDK's land pattern; THT: C6/C6B 0.8 mm leads in 1.2 mm holes, J3 0.5 mm square pins in 0.75 mm (CJT recommends 0.70), J2 standard | 2026-12-11 |
| 6 | Orientation in assembly | `jlc_rotation.py` (85 parts, 12 corrected, 0 problems); **last check is the owner's: JLC's placement preview** (ORDERS.md lists what to look at) | 2026-12-10 / at order |
| 7 | Right part on every line | BOM and owner-parts LCSC numbers = the design's, every fitted part on a list; 51/51 in stock 2026-12-11; ratings: `checks/stress.py` 0 FAIL, 4 RISK all reasoned | 2026-12-11 |

## Only a built board can show: each has a fix without a new order
| # | Unknown | What a wrong answer looks like | Fix |
|---|---|---|---|
| 8 | T1's secondary winding capacitance (TDK doesn't publish it): sets the highest voltage the charger reaches | sim: 8 pF reaches 312 V in ~1.9 s; 40 pF never does (PM-3) | firmware: lower the provisioned `vmax_mv` (less energy); iron: lamp chain R400-R430 to 2.74 M (C488718) cuts 47 % of the bleed. T4's charge curve measures it. **Kept as released** (Claude, owner delegated the call 2026-12-11): swapping now helps only if the capacitance lands in a narrow band, costs a re-release and leaves the bench's only charged-store warning near invisible (13 µA at 150 V); the same swap is a 10-minute iron job after T4 if needed |
| 9 | T1's secondary polarity (no dots on TDK's sheet) | store stops near 40 V (VCAP ~0.3 V) | iron: move two 2512 0 Ω links R200/R201 → R202/R203 (pads on the board) |
| 10 | Charger cut and clamp in the real layout (loop inductance, Q2's threshold cold) | slow charge, or Q1 drain spike | iron: R3 (1206), R4, R5/C5 swap; a 0805 cap bridges Q2 pins 1-2 if the turn-on spike trips the cut (sim says it doesn't) |
| 11 | Pump, interlock and dump timing on real parts (P1-P3 were found in sim only) | FIRE refused, or the dump starts early | iron: R14/C8, R30, C9/R15, R29/C12 are 0805s |
| 12 | OV cut point | cut outside 322-345 V | iron: R10 |
| 13 | SCR gate drive cold | no fire at -40 °C | iron: R32 |
| 14 | Delivered output, T2, HIT | (stage 3 work, off the board) | T2 is on wire pads; HIT scale in firmware |

## Not checked
- No fresh copper review by eye beyond renders (2026-12-11 top/bottom looked at: no part, label or hole surprise; "DANGER 345 V"
  is clipped at the top edge, cosmetic). DRC trusted from the recorded run.
- No independent model has read this table yet: prompt `review/PROMPT-readiness-v1.md` (owner: Codex or ChatGPT, 2026-12-11).
- Charger heat at ~500 kHz: sim only.
- T1 has no second source on v1 (T1B was dropped); T1 is NRND with 2,626 in stock. Buy spares with the order.

## The test plan works with the owner's gear (meter, iron, no scope, no bench supply)
Fixed 2026-12-11 (PM-1, PM-2, PM-4, PM-5): `FULL` now follows the firmware schedule (40 kHz stalls ~265 V); `a` checks ARM
with the battery off; T4 says what a reversed T1 secondary looks like; the handling sheet meters the battery lead first (v1
has no reverse protection). Sketch compiles for `esp32:esp32:esp32` (core 3.3.11), never run on a board.
Meter caveat: a cheap meter's duty mode may misread 7 % at 40 kHz; Hz alone is enough to go on.

## Buy with the board (nothing above works without these)
ESP32 dev board · protected 18650 with a 2-pin JST PH lead · 10 Ω ≥ 5 W wirewound (dummy load; at stage 2 add a few µH air
coil in series, PM-6) · 10 kΩ ≥ 5 W bleeder · conformal coating (stage 2) · insulated clip leads · 2-3 spare ATB322524 (C249001).
