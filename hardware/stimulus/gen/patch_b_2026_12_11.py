#!/usr/bin/env python3
"""In-place patch of the released v1 board (fab/B at dcd34dc), 2026-12-11, owner's choice after Codex PR #111.

Why a patch and not a full regen: `gen_board_b.py auto 68 60` with the new R35/R40 land re-packs Q7, R271 and D11 by
8-10 mm and re-routes most nets, which would throw away the copper six audit rounds reviewed. This keeps every track
and part where it was and changes only:
- R35 (the SCR cathode, ~207 A pulse): KiCad R_2512_6332Metric -> fencecraft:R_2512_FOJAN_L, a land that covers the
  whole nominal 2.1 mm terminal (not the full tolerance envelope, Codex D1) of the 2512-L part fitted (C7420017; Codex CP4). Same centre and rotation; the old pad centres
  (x +-2.96) lie inside the new pads (x 1.1-3.575), so the tracks that ended there still land on copper.
- R40 (E2 to GND, ~6.5 A) keeps KiCad's land: E2, HIT and LEDG run between its pads, and FOJAN's land (or the fitted
  one) shorted them (DRC 12, then 5 errors). Its ~0.85 mm x 3.2 mm joint per end is ample for 6.5 A (INF).
- Q1: value AO3422 (C37130, Codex CP3); same SOT-23 footprint and pinout (G1 S2 D3), so no copper change.
gen_board_b.py carries the same footprint for a future full regen (its R35 geometry uses the new pitch).

Usage: python3 gen/patch_b_2026_12_11.py [BOARD]   (default board/stimulus_b.kicad_pcb, edited in place; then run DRC)
How v1 is rebuilt from code: gen_board_b.py auto 68 60 + tidy gave the board released at dcd34dc; this patch on that board
gives the committed one. checks/board_b_recipe.py proves it on every check run.
"""
import os
import sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
STIM = os.path.join(HERE, "..")
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(STIM, "board", "stimulus_b.kicad_pcb")
LIB = os.path.join(STIM, "lib", "fencecraft.pretty")

NEW = {ref: pcbnew.FootprintLoad(LIB, "R_2512_FOJAN_L") for ref in ("R35",)}   # load before the board (SWIG)
b = pcbnew.LoadBoard(PCB)
gone = []   # removed after the loop: removing inside it broke the SWIG wrappers of the next footprint
for ref in ("R35",):
    old = [f for f in b.GetFootprints() if f.GetReference() == ref and "FOJAN" not in f.GetFPIDAsString()]
    if not old:
        print(f"{ref}: already patched"); continue
    old = old[0]
    new = NEW[ref]
    new.SetReference(ref); new.SetValue(old.GetValue())
    new.SetFPID(pcbnew.LIB_ID("", "R_2512_FOJAN_L"))   # no library prefix, as T1 and the HV pads (KiCad warns on an unconfigured lib)
    new.SetPosition(old.GetPosition()); new.SetOrientation(old.GetOrientation())
    new.Reference().SetPosition(old.Reference().GetPosition()); new.Reference().SetTextAngle(old.Reference().GetTextAngle())
    new.Reference().SetVisible(old.Reference().IsVisible())
    new.Value().SetPosition(old.Value().GetPosition()); new.Value().SetVisible(old.Value().IsVisible())
    for f in ("LCSC", "Part"):
        if old.HasFieldByName(f) if hasattr(old, "HasFieldByName") else False:
            new.SetField(f, old.GetFieldText(f))
    for p in new.Pads():
        p.SetNet(old.FindPadByNumber(p.GetNumber()).GetNet())
        p.SetLocalZoneConnection(old.FindPadByNumber(p.GetNumber()).GetLocalZoneConnection())
    gone.append(old); b.Add(new)
    print(f"{ref}: footprint -> fencecraft:R_2512_FOJAN_L at the same place")
for old in gone:
    b.Remove(old)
q1 = b.FindFootprintByReference("Q1")
q1.SetValue("AO3422 55V")
print("Q1: value AO3422 55V")
for z in b.Zones():
    z.UnFill()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(PCB)
print("saved", PCB)
