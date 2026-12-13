#!/usr/bin/env python3
"""Last step after `board_main.py auto W H`: closes what the autorouter and the 0.25 mm finisher left (shrink pass,
2026-12-12, 70 x 74 mm: FT and PMP open, and two GND pads on a front-pour island: R28.2, Q4.2).

1. Re-runs checks/finish_routes.py on the open non-GND nets with 0.2 mm track (the board's floor).
3. Places reference labels: each at the first spot, around its part, that overlaps no other label, silk line, pad or the
   board edge, at 0.8 mm text (the board's floor); a label with no free spot is hidden (the assembly drawing still has it).
2. Gives every GND pad that DRC lists as unconnected a short 0.3 mm track to a via in the back pour, at the nearest
   spot where the via sits 0.35 mm inside the B.Cu GND fill and clears other nets' copper by 0.3 mm on both layers.
Run: python3 gen/board_fixup.py [board/main.kicad_pcb], then checks/kicad_check.py drc board/main.kicad_pcb.
"""
import json, math, os, subprocess, sys, tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "checks")); import finish_routes as fr
mm, T = pcbnew.FromMM, pcbnew.ToMM


def drc(path):
    out = os.path.join(tempfile.mkdtemp(), "d.json")
    subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-error", "--refill-zones", "-o", out, path],
                   capture_output=True)
    return json.load(open(out))


def gnd_pads_open(d):
    found = []
    for u in d["unconnected_items"]:
        for it in u["items"]:
            s = it["description"]
            if s.startswith("Pad ") and "[GND]" in s:   # "Pad 2 [GND] of Q4 on F.Cu"
                found.append((s.split(" of ")[1].split(" ")[0], s.split(" ")[1]))
    return found


def island_pads(b):
    """One GND pad from each front-pour island that holds no GND via or through-hole GND pad."""
    gv = [t.GetPosition() for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"]
    gv += [pd.GetPosition() for f in b.GetFootprints() for pd in f.Pads()
           if pd.GetNetname() == "GND" and pd.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    smd = [(f.GetReference(), pd.GetNumber(), pd.GetPosition()) for f in b.GetFootprints() for pd in f.Pads()
           if pd.GetNetname() == "GND" and pd.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and pd.IsOnLayer(pcbnew.F_Cu)]
    out = []
    for z in b.Zones():
        if z.GetNetname() != "GND" or not z.IsOnLayer(pcbnew.F_Cu): continue
        s = z.GetFilledPolysList(pcbnew.F_Cu)
        for i in range(s.OutlineCount()):
            o = s.Outline(i)
            if any(o.PointInside(v) for v in gv): continue
            pads = [(r, n) for r, n, v in smd if o.PointInside(v)]
            if pads: out.append(pads[0])
    return out


def stitch(b, ref, num):
    gnd = b.GetNetsByName()["GND"]
    BK = [z.GetFilledPolysList(pcbnew.B_Cu) for z in b.Zones() if z.GetNetname() == "GND" and z.IsOnLayer(pcbnew.B_Cu)]
    def in_b(v, m):
        for s in BK:
            for i in range(s.OutlineCount()):
                o = s.Outline(i)
                if o.PointInside(v) and o.SquaredDistance(v, True) >= mm(m) ** 2 and all(
                        not s.Hole(i, h).PointInside(v) and s.Hole(i, h).SquaredDistance(v, True) >= mm(m) ** 2
                        for h in range(s.HoleCount(i))):
                    return True
        return False
    others = [pd for f in b.GetFootprints() for pd in f.Pads() if pd.GetNetname() != "GND"]
    others += [t for t in b.GetTracks() if t.GetNetname() != "GND"]
    def clear(shape, layer, c=0.3):
        return not any(it.IsOnLayer(layer) and it.GetEffectiveShape(layer).Collide(shape, mm(c)) for it in others)
    pad = [pd for f in b.GetFootprints() if f.GetReference() == ref for pd in f.Pads() if pd.GetNumber() == num][0]
    c = pad.GetPosition()
    for r in [x / 10 for x in range(8, 40, 2)]:
        for k in range(24):
            a = 2 * math.pi * k / 24
            v = pcbnew.VECTOR2I(int(c.x + mm(r) * math.cos(a)), int(c.y + mm(r) * math.sin(a)))
            if not in_b(v, 0.35): continue
            circ = pcbnew.SHAPE_CIRCLE(v, mm(0.3))
            if clear(pcbnew.SHAPE_SEGMENT(c, v, mm(0.3)), pcbnew.F_Cu) and clear(circ, pcbnew.F_Cu) and clear(circ, pcbnew.B_Cu):
                t = pcbnew.PCB_TRACK(b); t.SetStart(c); t.SetEnd(v); t.SetWidth(mm(0.3)); t.SetLayer(pcbnew.F_Cu)
                t.SetNet(gnd); b.Add(t)
                via = pcbnew.PCB_VIA(b); via.SetPosition(v); via.SetWidth(mm(0.6)); via.SetDrill(mm(0.3)); via.SetNet(gnd)
                b.Add(via)
                return f"{ref}.{num} -> via ({T(v.x) - 50:.2f}, {T(v.y) - 50:.2f})"
    return f"{ref}.{num}: no spot"


def labels(b):
    """Reference labels clear of each other, of silk lines, of pads and of the edge (see the docstring, step 3)."""
    edge = b.GetBoardEdgesBoundingBox()
    def r(bb, g=0.0):
        return (T(bb.GetLeft()) - g, T(bb.GetTop()) - g, T(bb.GetRight()) + g, T(bb.GetBottom()) + g)
    def hit(a, c): return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]
    E = r(edge)
    fixed = []          # silk lines and pads, which labels may not cover
    for f in b.GetFootprints():
        for it in f.GraphicalItems():
            if it.GetLayer() == pcbnew.F_SilkS and it.Type() != pcbnew.PCB_FIELD_T and not isinstance(it, pcbnew.PCB_TEXT):
                fixed.append(r(it.GetBoundingBox()))
        for pd in f.Pads():
            if pd.IsOnLayer(pcbnew.F_Cu): fixed.append(r(pd.GetBoundingBox(), 0.15))
    for d in b.GetDrawings():
        if d.GetLayer() == pcbnew.F_SilkS: fixed.append(r(d.GetBoundingBox()))
    placed, hidden = [], []
    fps = sorted([f for f in b.GetFootprints() if not f.IsFlipped()], key=lambda f: f.GetReference())
    for f in fps:
        ref = f.Reference()
        if ref.GetLayer() != pcbnew.F_SilkS: continue
        ref.SetVisible(True)
        cy = r(f.GetBoundingBox(False, False)); cx, cyy = (cy[0] + cy[2]) / 2, (cy[1] + cy[3]) / 2
        done = False
        for h in (0.8,):
            ref.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); ref.SetTextThickness(mm(h * 0.15))
            for ang in (0, 90):
                ref.SetTextAngle(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T))
                spots = []
                for d in (0.25, 0.6, 1.0):
                    o = h * 0.5 + d
                    spots += [(cx, cy[1] - o), (cx, cy[3] + o), (cy[0] - o - h, cyy), (cy[2] + o + h, cyy),
                              (cy[0], cy[1] - o), (cy[2], cy[3] + o), (cy[0], cy[3] + o), (cy[2], cy[1] - o)]
                for x, y in spots + [(cx, cyy)]:
                    ref.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
                    bb = r(ref.GetBoundingBox(), 0.05)
                    if bb[0] < E[0] + 0.3 or bb[1] < E[1] + 0.3 or bb[2] > E[2] - 0.3 or bb[3] > E[3] - 0.3: continue
                    if any(hit(bb, c) for c in fixed) or any(hit(bb, c) for c in placed): continue
                    placed.append(bb); done = True; break
                if done: break
            if done: break
        if not done:
            ref.SetVisible(False); hidden.append(ref.GetText())
    return hidden


def main():
    path = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "board", "main.kicad_pcb"))
    os.environ["PATH"] = "/usr/bin" + os.pathsep + os.environ["PATH"]
    b = pcbnew.LoadBoard(path)
    for z in b.Zones(): z.UnFill()
    fr.W, fr.CLEAR = 0.2, 0.25
    fr.finish(b, path)                       # only what DRC still lists as open, GND left to the pours
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(path)
    for ref, num in gnd_pads_open(drc(path)) + island_pads(b):
        print("stitch:", stitch(b, ref, num))
    hidden = labels(b)
    print("labels: hidden", len(hidden), ", ".join(hidden))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(path)
    d = drc(path)
    e, u = sum(v["severity"] == "error" for v in d["violations"]), len(d["unconnected_items"])
    print(("PASS" if e == 0 and u == 0 else "FAIL") + f" fixup: {e} DRC errors, {u} unconnected")


if __name__ == "__main__":
    main()
