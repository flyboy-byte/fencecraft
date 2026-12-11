# v1 (board B) pictures, as released

All of these show v1 as released at **d5a124e** (2026-12-11, not ordered; back silkscreen now carries the logo): board file `board/stimulus_b.kicad_pcb` sha256
`a3f089a7202b`, fab zip `fab/B/stimulus_b-gerbers.zip` sha256 `266459ff4fc8` (= `fab/B/RELEASE.json`). After any board
change, re-make them: `sh gen/render_b.sh` (board file) and `gen/render_b_gerbers.py` (released Gerbers; needs pygerber,
see its header).

Two sources, on purpose:
- **From the released Gerbers** (`fab-*`, `hv-gap-*`, `danger-label`): what the factory gets. Colours are a preview.
- **From the board file** (the rest): 3D with part models, assembly drawings. `gen/fab_a.py B --check` proves the board
  file and the Gerbers agree.

## What the factory makes (from fab/B)

| | |
|---|---|
| ![front](fab-top.png) | ![back, turned over](fab-bottom.png) |
| `fab-top.png`: front | `fab-bottom.png`: back, as seen turned over |
| ![front copper](fab-F_Cu.png) | ![back copper](fab-B_Cu.png) |
| `fab-F_Cu.png`: front copper alone | `fab-B_Cu.png`: back copper alone (turned over) |

## The PR #117 fixes, from the released files

Yellow bar = 2.5 mm. Measured on the board file: GND pour to each pad below.

| | |
|---|---|
| ![D4](hv-gap-D4.png) | ![Q4](hv-gap-Q4.png) |
| D4 pad 1 (HV, 345 V): 2.5 mm (was 0.20) | Q4 pad 3 (DMPD, 345 V): 2.5 mm (was 0.20) |
| ![D6](hv-gap-D6.png) | ![DANGER](danger-label.png) |
| D6 pad 1 (TVM, 172 V): 1.25 mm, its class rule (was 0.20) | front "DANGER 345 V", now fully on the board |

## 3D, from the board file

| | |
|---|---|
| ![top](top.png) | ![bottom](bottom.png) |
| `top.png` | `bottom.png`: the two film caps C6/C6B on the back |
| ![iso](iso.png) | ![iso back](iso-back.png) |
| `iso.png` | `iso-back.png` |
| ![HV corner](iso-hv.png) | ![front edge](side-front.png) |
| `iso-hv.png`: the HV corner (Q8, D4, T2 pads) | `side-front.png`: heights; the caps hang below |
| ![right edge](side-right.png) | |
| `side-right.png` | |

T2 (the output transformer) is off the board on wire pads P1/P2/S2, so it is in none of these.

## Drawings, from the board file

| | |
|---|---|
| ![copper top](copper-top.png) | ![copper bottom](copper-bottom.png) |
| `copper-top.png`: front copper, mask, silk | `copper-bottom.png`: the same for the back (turned over) |
| ![assembly top](assembly-top.png) | ![assembly bottom](assembly-bottom.png) |
| `assembly-top.png`: part outlines and references, for bring-up | `assembly-bottom.png`: back (turned over) |

`index.html` is the 2026-12-10 fit-check page (before fab files), kept as it was; `v1-h13-routed.png` is the first fully
routed picture (H13). Neither shows the released board.
