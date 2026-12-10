# v1 layout, round 1: Claude's self-review (NOT independent), 2026-12-10

Reviewer: Claude (Opus 5.5), the designer of this layout, so this is a **self-review, not an independent audit**
(owner: "u also can perform 2 too"). It does not count as the stage-2 outside review. Board:
`board/stimulus_b.kicad_pcb` at commit 0036640 (last board change b4a516e). Tasks: `review/TASKS-v1.md`.

**Would I order v1 once its fab files exist, with this layout?** Yes, after F-B1 (a 2-minute widening). Nothing found
is a BLOCKER; the gaps in TK8 must be closed before stage 3.

## Findings

| ID | Severity | Location | Evidence | Smallest fix |
|---|---|---|---|---|
| F-B1 | ~~RISK~~ **fixed 2026-12-10** (owner: "Widen to 2 mm"): the two fixed SCRK segments now 2.0 mm, in the board and `gen_board_b.py:144`; DRC 0 errors, 0 unconnected; 18/18 checks; picture looked at | SCRK, Q8.1 (39.9, 45.8) → R35.1 (35.9, 46.4), F.Cu, 0.8 mm | The whole discharge (250-296 A peak, then the freewheel ~262 A for 0.16-0.24 ms; `review/ENGINEERING-AUDIT.md` E9 table) runs ~5 mm on 0.8 mm × 35 µm copper. I²t ≈ 280² × 45 µs / 2 + 262² × 0.2 ms / 3 ≈ 6.4 A²s (INFERRED shape). Adiabatic rise ΔT = I²t·ρ / (A²·c_v) = 6.4 × 1.7e-8 / ((2.8e-8)² × 3.45e6) ≈ 40 K per pulse, less with the pads sinking it. Onderdonk fusing for 0.2 ms ≈ 570 A, I²t ≈ 65 A²s: ~10× margin. Rev A has the same 0.8 mm (not caught in rounds 1-4 or E1-E12) | Widen the Q8.1 → R35.1 run to 2.0 mm (as SW). One line in `gen/gen_board_b.py`, then reroute and run_all |
| F-B2 | NOTE | D4 (63.9, 42.6-49.5) vs R35 GND (35.9, 40.5) | E9-1 asked the collar layout to put D4 at the T2/Q8 corner so the freewheel loop is as small as the pulse loop. v1's freewheel loop R35 GND → pour → D4 → HV → T2 → Q8 → R35 spans ~28 × 16 mm ≈ 4.5 cm² (rev A ~12 cm²). Better, not done | Accept, or move D4 next to R35's GND end on a later pass. Ground shift on the logic during a pulse: tens of mV (E9-1), nothing is read then |
| F-B3 | ~~NOTE~~ **fixed 2026-12-10**: `kicad_check.py` DRC now runs with `--refill-zones`; both boards 0 errors | `checks/kicad_check.py` (DRC) | DRC runs without `--refill-zones`; `tidy` removes vias after the generator's last fill. Checked on a copy: `kicad-cli pcb drc --refill-zones` gives 0 errors, 0 unconnected, so nothing is hidden today | Add `--refill-zones` to the DRC check |
| F-B4 | NOTE | C6.2 / C6B.2 (GND leads), top side | Courtyards of R36, R32, D10 (by C6B.2) and U2, R21, R27 (by C6.2) come within 1 mm of the leads, whose joints are on the top side (THT caps on B.Cu). Hand soldering: fine. JLC selective/wave on THT would want a keep-out | Decide how C6/C6B are fitted (JLC THT or hand); if JLC, check their THT keep-out and move those six parts if needed |
| F-B5 | ~~NOTE~~ **fixed 2026-12-10**: check renamed (rev A store; v1's 15 µF is the system-sim check) | `checks/checks.json`, "charger sim, current design: 0.33 J to ~312 V on 6.8 uF" | v1's store is 10 + 5 µF; the 6.8 µF is rev A's C6B. The 15 µF store is covered by the system-sim check ("store 10 + 5 uF ... T1-T8"), so this is a stale name for a rev A charger check, not a gap | Rename to say rev A, or point it at 15 µF |
| F-B6 | NOTE | HV-edge rule, D4.1 and T2.P1 | 2.55 mm against a 2.5 mm rule: passes by 0.05 mm. Fine as built; a 0.1 mm nudge in a reroute could trip it | None (DRC enforces it) |

## Checked and found correct
- **TK1 netlist:** all 218 netlist pins (T1B and C4B not fitted) match the board's pads net for net. Exceptions, all
  intended: J1's mounting pads on GND; J4/J5 dropped (D4 fitted, `gen_board_b.py:8,59`); U1.1 and U5.1 no-connect with
  no net. No board-only nets or parts besides H1-H4.
- **TK2 HV:** HV nets are HV, SW, SA, SB, SEC, DMPD. Measured from shapes, not DRC: nearest HV to a screw hole 3.85 mm
  (rule 3.65), to the edge 2.55 mm (rule 2.5). H1-H4 are NPTH, so the HV-screw rule applies. DRC with refilled zones:
  0 errors, 0 unconnected.
- **TK3 loop:** HV trunk 1.5 mm on F.Cu at x = 58.4 runs through both caps' + leads to T2.P1; SW 2.0 mm; caps' GND leads
  sit by R35's GND (C6B.2 at (30.9, 48.2), R35.2 at (35.9, 40.5)). Primary loop area ~7 cm² for C6, ~2 cm² for C6B:
  tens of nH, small against the ≥ 7 µH the SCR needs from T2 (E2-2).
- **TK7:** the v1 checks in `checks.json` point at `stimulus_b` (DRC, rules fire, DRC record, via-in-pad, JLC rotation);
  18/18 pass in `checks/last_run.json`.

## Second pass (same day, owner: "Skipping [outside review] for now ... Do it for now")
- **v1's three extra DRC rules now proven to fire:** `checks/rules_fire.py` breaks each in a copy: HV track 1.45 mm from the
  edge (HV-edge, 2.5 mm), 2.0 mm from H2 (HV-screw, 3.65 mm), an HV via under a film cap (HV-under-caps). Before this they
  were only known to be quiet.
- **Pulse return (TK4):** R35.2 joins the pour solid; C6.2, C6B.2 and D4.2 by thermal spokes 0.8 mm (gap 0.5 mm) plus 0.5 mm
  tracks. Spokes are ~0.5 mm long against the pad's heat sink: a few K per pulse (INFERRED), against ~40 K on the old SCRK.
  GND is one net piece (DRC 0 unconnected with zones refilled).

## Gaps before stage 3 (TK8)
1. No v1 fab generator (rev A's is `gen/fab_a.py`): BOM, CPL, Gerbers for `stimulus_b`.
2. No v1 schematic PDF (rev A's: `board/sch_a/`); v1 = rev A's netlist + F1 + S5MC, still worth its own drawn sheet.
3. v1 bring-up and handling docs. Rev A's bring-up T1 meters "P1 to J4": **v1 has no J4**; use J2 pin 2 or J3 pin 2.
4. JLC assembly of the back-side THT caps (F-B4).
5. TK6: the top-unit CAD (`../collar/cad/top-unit-v1.json`) has the board stack but no screw bosses or wire exits yet.

## Not checked
- Creepage on the back side under the film caps (the HV-under-caps rule exists; not re-derived here).
- Thermal of R35 and Q8 per pulse (E-series covers parts; F-B1 is copper only).
- Anything needing the parts in hand (T2, the Wio pads).
