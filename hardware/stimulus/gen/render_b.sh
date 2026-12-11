#!/bin/sh
# v1 (board B) renders for renders/B/ and the review page: 3D top, bottom, two isometric views, and a top-copper plot.
# Run after any board change (2026-12-11: the renders had no script and went stale after the Q1/R35 patch).
#   sh gen/render_b.sh
set -e
cd "$(dirname "$0")/.."
B=board/stimulus_b.kicad_pcb
O=renders/B
kicad-cli pcb render --quality high -w 1568 -h 1376 --side top -o $O/top.png $B >/dev/null
kicad-cli pcb render --quality high -w 1568 -h 1376 --side bottom -o $O/bottom.png $B >/dev/null
kicad-cli pcb render --quality high -w 1568 -h 1176 --side top --rotate '-45,0,45' -o $O/iso.png $B >/dev/null
kicad-cli pcb render --quality high -w 1568 -h 1176 --side bottom --rotate '-45,0,-45' -o $O/iso-back.png $B >/dev/null
T=$(mktemp -d)
kicad-cli pcb export svg --layers F.Cu,F.Mask,F.SilkS,Edge.Cuts --mode-single --fit-page-to-board --exclude-drawing-sheet \
  -o $T/top.svg $B >/dev/null
rsvg-convert -w 1600 $T/top.svg -b white -o $O/copper-top.png
kicad-cli pcb export svg --layers B.Cu,B.Mask,B.SilkS,Edge.Cuts --mode-single --fit-page-to-board --exclude-drawing-sheet \
  --mirror -o $T/bot.svg $B >/dev/null
rsvg-convert -w 1600 $T/bot.svg -b white -o $O/copper-bottom.png
# assembly drawings: part outlines and reference designators only (values hidden in a temporary copy), for bring-up
# and hand soldering (bottom mirrored)
python3 -c "
import pcbnew, sys
b = pcbnew.LoadBoard(sys.argv[1])
for f in b.GetFootprints(): f.Value().SetVisible(False)
pcbnew.SaveBoard(sys.argv[2], b)" $B $T/asm.kicad_pcb
kicad-cli pcb export svg --layers F.Fab,F.CrtYd,Edge.Cuts --mode-single --fit-page-to-board --exclude-drawing-sheet \
  -o $T/asm-top.svg $T/asm.kicad_pcb >/dev/null
rsvg-convert -w 2000 $T/asm-top.svg -b white -o $O/assembly-top.png
kicad-cli pcb export svg --layers B.Fab,B.CrtYd,Edge.Cuts --mode-single --fit-page-to-board --exclude-drawing-sheet \
  --mirror -o $T/asm-bot.svg $T/asm.kicad_pcb >/dev/null
rsvg-convert -w 2000 $T/asm-bot.svg -b white -o $O/assembly-bottom.png
rm -rf $T
# edge views: part heights (film caps on the back, T2 off-board)
kicad-cli pcb render --quality high -w 1600 -h 700 --side front -o $O/side-front.png $B >/dev/null
kicad-cli pcb render --quality high -w 1600 -h 700 --side right -o $O/side-right.png $B >/dev/null
# close 3D look at the HV corner (D4, D5, D6, Q8, T2 pads)
kicad-cli pcb render --quality high -w 1600 -h 1200 --side top --rotate '-35,0,30' --zoom 2.0 --pan '-2.6,1.4,0' \
  -o $O/iso-hv.png $B >/dev/null
echo "wrote $O: top, bottom, iso, iso-back, iso-hv, side-front, side-right, copper-top, copper-bottom, assembly-top/bottom"
echo "fab-file pictures (from fab/B/, not the board): python3 gen/render_b_gerbers.py (needs pygerber; see its header)"
