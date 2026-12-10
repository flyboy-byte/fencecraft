# v1 (board B) stage-2 pass: what Claude could check without KiCad 9 (2026-12-10)

Fresh session, not the one that built v1. **Partial** answer to `review/TASKS-v1.md`: only the tasks that need no KiCad.
Board `stimulus_b.kicad_pcb` sha256 `86c0490d63b0`, main at `0036640`. PROPOSED; findings are for the owner to pick from.
Not done: TK2 (HV clearance, needs DRC), TK5/TK6 (JLC assembly and the top-unit CAD), any DRC or rotation re-run (the container
has KiCad 7; the files are KiCad 9).

| ID | Task | Sev | Finding | Evidence | Smallest fix | Status |
|---|---|---|---|---|---|---|
| B1-1 | TK1 | OK | Every pad of every part on the board carries the netlist's net: 97 parts, 0 mismatches. Differences are only intended: T1B, C4B not fitted; J4, J5 dropped (`gen_board_b.py:59`); the two NC pins (U1 pin 1, U5 pin 1) have no net, as designed; H1-H4 are mounting holes | Python parse of `.kicad_pcb` pad nets against `gen/out/netlist_XFMR.json` (script in this PR's thread, 30 lines) | none | checked |
| B1-2 | TK8 | NOTE | J4 is gone, but rev A's handling step 3 (bleed clip to J4), bring-up T1 and the board guide still use it. v1 has no handling sheet, bring-up plan or board guide of its own yet. GND on v1 is J2 pin 2 and J3 pin 2 | `docs/handling-a.md:10`, `docs/bringup-a.md:40` | Copy the A docs to v1 versions with J2/J3 GND as the clip point; keep the 0.73 J, 2 s and 150 V stage-1 numbers | open |
| B1-3 | TK3/TK4 | NOTE | There is no GND pour: GND is 0.5 mm tracks (163 mm F.Cu, 65 mm B.Cu) plus 89 vias. The HV trunk is 0.8 mm; SCRK 0.8 mm. Adiabatic copper heating (INF): 262 A for ~15 µs effective in 0.5 mm × 35 µm is ~16 K; the open-electrode freewheel tail (3.7 A²s, STATE E7) is ~60 K in 0.5 mm, ~23 K in 0.8 mm. Both survivable, neither generous. Pulse return path width and inductance on the real copper are still unmeasured | arithmetic (copper 1.7e-8 Ω·m, 3.45e6 J/m³K) and track widths from the file | Make the pulse return (R35 to caps) a wide pour or ≥ 1.5 mm; have KiCad 9 report loop length | open |
| B1-4 | TK7 | NOTE | Charger check is named "0.33 J to ~312 V on 6.8 µF": it validates the charger model at the old store, not v1's. Charge time scales with C: 15 / 6.8 = 2.2× the "1.6-2 s", so about 3.5-4.5 s at the collar's firmware rate (INF). The whole-system sim (15 µF) is the one that matches v1 | `checks/checks.json:3`, `sim/system.py:168` | Rename the check, or run charger.py at 15 µF | open |
| B1-5 | E3 | NOTE | Peaks from 16.8 µF sims are conservative at 15 µF: an underdamped discharge scales with √C, so 207 A → ~196 A and 262 A → ~248 A (INF, not re-simulated; the sims in `sim/` model 6.8 µF stints in places) | √(15 / 16.8) = 0.945 | none; log as closed-conservative | checked (INF) |
| B1-6 | E6 | OK | IPC-2221 2.5 mm for 301-500 V external uncoated is correct (see reassessment-2026-12-10.md). TVS fault 400-442 V stays in that band | web table; `.kicad_dru` rules | none | checked |
