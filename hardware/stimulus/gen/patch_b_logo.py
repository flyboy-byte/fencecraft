#!/usr/bin/env python3
"""v1 silkscreen branding, back side (owner asked 2026-12-11: "Logo and stuff on the board"). Silk only: no copper,
mask, drill or part changes. Applied after patch_b_2026_12_11b.py.

Adds, on B.SilkS in the clear band above C6 (x 79-114, y 53.5-69 mm):
- the app's logo (app/web/icon.svg: a fenced pasture with three cows), 11 mm, as an outline and three filled dots;
- "FENCECRAFT", "pulse board v1  2026-12", "open hardware  GPL-3.0-or-later", "github.com/flyboy-byte/fencecraft".
The existing back title (DANGER 345 V) stays.

Usage: python3 gen/patch_b_logo.py [BOARD]   (default board/stimulus_b.kicad_pcb, in place)
"""
import os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "board", "stimulus_b.kicad_pcb")
MM = pcbnew.FromMM
b = pcbnew.LoadBoard(PCB)
L = pcbnew.B_SilkS
if any(isinstance(d, pcbnew.PCB_TEXT) and d.GetText() == "FENCECRAFT" for d in b.GetDrawings()):
    sys.exit("already branded")

# logo: icon.svg's 512 box -> 11 mm, centre (107.5, 61); x mirrored so it reads right from the back
CX, CY, S = 107.5, 61.0, 11.0 / 512
P = lambda u, v: pcbnew.VECTOR2I(MM(CX - (u - 256) * S), MM(CY + (v - 256) * S))
pts = [(120, 170), (300, 110), (400, 250), (330, 390), (140, 360)]
for (u1, v1), (u2, v2) in zip(pts, pts[1:] + pts[:1]):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(u1, v1)); s.SetEnd(P(u2, v2)); s.SetWidth(MM(0.4)); s.SetLayer(L); b.Add(s)
for u, v, r in ((230, 235, 30), (295, 285, 22), (212, 305, 18)):
    c = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_CIRCLE)
    c.SetCenter(P(u, v)); c.SetEnd(P(u + r, v)); c.SetFilled(True); c.SetWidth(MM(0.15)); c.SetLayer(L); b.Add(c)

def text(s, x, y, h, w):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s); t.SetLayer(L); t.SetMirrored(True)
    t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextThickness(MM(w))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); b.Add(t)

text("FENCECRAFT", 89.5, 57.2, 2.2, 0.35)
text("pulse board v1  2026-12", 89.5, 60.6, 1.0, 0.16)
text("open hardware  GPL-3.0-or-later", 89.5, 62.6, 1.0, 0.16)
text("github.com/flyboy-byte/fencecraft", 89.5, 64.6, 1.0, 0.16)
pcbnew.SaveBoard(PCB, b)
print("branded", PCB)
