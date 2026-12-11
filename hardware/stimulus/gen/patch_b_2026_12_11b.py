#!/usr/bin/env python3
"""Second in-place patch of v1 (after patch_b_2026_12_11.py), 2026-12-11: sidewinderzz's order audit, PR #117.

Applied on top of the first patch; checks/board_b_recipe.py runs both in order. Changes, and nothing else:
- S1: the "inside <part>" DRC exemptions now leave zones out (board/stimulus_b.kicad_dru, gen/gen_board_a.py). This patch
  refills the pours under that rule, so the F.Cu GND pour pulls back from D4 (HV), Q4 (DMPD) and D6 (TVM) pads from
  0.20 mm to the 2.5 mm HV-LV gap. No track moves.
- S3: deletes the dangling 17 mm VCAP_ADC router leftover on B.Cu, (62.0, 100.36) -> (74.0, 88.36); the real route
  beside it, (62.05, 100.25) -> (72.25, 90.05), stays.
- S2: the front "DANGER 345 V" sat half off the bottom edge (centre y 110.2, edge 110.05). It moves to (94.4, 103.1), just
  above T2's output pads S2/P2/P1, the one spot near the bottom found clear of pads, silk and vias (search 2026-12-11).
  The C3, J3 and D4 references that crossed the edge move to clear spots nearby.

Usage: python3 gen/patch_b_2026_12_11b.py [BOARD]   (default board/stimulus_b.kicad_pcb, edited in place; then run DRC)
"""
import os
import sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "board", "stimulus_b.kicad_pcb")
MM = pcbnew.FromMM
b = pcbnew.LoadBoard(PCB)

# S3: the stray VCAP_ADC segment
near = lambda p, x, y: abs(p.x - MM(x)) < MM(0.02) and abs(p.y - MM(y)) < MM(0.02)
stray = [t for t in b.GetTracks() if t.GetNetname() == "VCAP_ADC" and t.GetLayer() == pcbnew.B_Cu
         and t.Type() == pcbnew.PCB_TRACE_T and near(t.GetStart(), 62.0, 100.36) and near(t.GetEnd(), 74.0, 88.36)]
if len(stray) != 1:
    sys.exit(f"expected one stray VCAP_ADC segment, found {len(stray)}")
b.Remove(stray[0])

# S2: the front warning and the references over the edge
dang = [d for d in b.GetDrawings() if isinstance(d, pcbnew.PCB_TEXT) and d.GetText() == "DANGER 345 V"
        and d.GetLayer() == pcbnew.F_SilkS]
if len(dang) != 1:
    sys.exit(f"expected one front DANGER text, found {len(dang)}")
dang[0].SetPosition(pcbnew.VECTOR2I(MM(94.4), MM(103.1)))
# spots found clear of pads, silk outlines and vias by a search around each part (2026-12-11; a plain 1.6 mm shift
# put J3's on its own pad and C3's on its outline)
for ref, x, y in (("C3", 56.25, 71.5), ("J3", 53.4, 82.1), ("D4", 115.95, 95.8)):
    b.FindFootprintByReference(ref).Reference().SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))

# S1: refill every pour under the board's rules (the .kicad_dru beside the board)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b)
print("patched", PCB)
