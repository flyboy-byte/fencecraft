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
rm -rf $T
echo "wrote $O: top, bottom, iso, iso-back, copper-top"
