#!/usr/bin/env python3
"""v1's board is rebuildable from code: the board released at dcd34dc (gen_board_b.py auto 68 60 + tidy) with
gen/patch_b_2026_12_11.py and gen/patch_b_2026_12_11b.py applied equals board/stimulus_b.kicad_pcb, footprint for footprint (place, rotation, footprint,
value, pad nets) and track for track. Added 2026-12-11 (owner: "make sure we properly rebuild the board").
A full `gen_board_b.py auto` today gives a different, unreviewed layout (it re-packs Q7/R271/D11), so it is not the recipe.
Prints one line; exit 1 on a difference."""
import os, subprocess, sys, tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
STIM = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(STIM, "..", ".."))
BASE = "dcd34dc"
PATCHES = ("patch_b_2026_12_11.py", "patch_b_2026_12_11b.py", "patch_b_logo.py")   # in order (b: PR #117; logo: silk only)


def snap(path):
    b = pcbnew.LoadBoard(path)
    fps = sorted((f.GetReference(), f.GetPosition().x, f.GetPosition().y, round(f.GetOrientationDegrees(), 3),
                  f.GetFPIDAsString(), f.GetValue(),
                  tuple(sorted((p.GetNumber(), p.GetNetname(), p.GetPosition().x, p.GetPosition().y,
                                p.GetSize(pcbnew.F_Cu).x, p.GetSize(pcbnew.F_Cu).y) for p in f.Pads())))
                 for f in b.GetFootprints())
    trk = sorted((t.GetClass(), t.GetNetname(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y,
                  t.GetLayer() if t.GetClass() != "PCB_VIA" else -1) for t in b.GetTracks())
    return fps, trk


tmp = tempfile.mkdtemp(prefix="recipe_b_")
base = os.path.join(tmp, "stimulus_b.kicad_pcb")
src = subprocess.run(["git", "show", f"{BASE}:hardware/stimulus/board/stimulus_b.kicad_pcb"], cwd=REPO,
                     capture_output=True, text=True, check=True).stdout
open(base, "w").write(src)
for patch in PATCHES:
    r = subprocess.run([sys.executable, os.path.join(STIM, "gen", patch), base], capture_output=True, text=True)
    if r.returncode:
        print(f"FAIL board recipe: {patch} did not run:", (r.stderr or r.stdout).strip().splitlines()[-1:]); sys.exit(1)
a, b = snap(base), snap(os.path.join(STIM, "board", "stimulus_b.kicad_pcb"))
fa, fb = set(a[0]), set(b[0])
diff = sorted({x[0] for x in fa ^ fb})
if diff or a[1] != b[1]:
    print(f"FAIL board recipe: committed board differs from {BASE} + patch: footprints {diff[:8]}, tracks equal {a[1] == b[1]}")
    sys.exit(1)
print(f"PASS board recipe: {BASE} + gen/patch_b_2026_12_11.py, _11b.py, patch_b_logo.py = the committed board ({len(fb)} footprints, {len(b[1])} tracks/vias)")
