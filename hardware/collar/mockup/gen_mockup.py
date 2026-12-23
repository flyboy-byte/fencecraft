"""Inert mock-up of the v1 top unit: the closure, fit and service test the audits asked for (Codex F1/F2, 2026-12-11).

    python gen_mockup.py            # writes mockup-v1.json and coupon.json (SolidCraft command files), prints expected volumes
    python gen_mockup.py --build    # also runs them in SolidCraft: collisions, .sc, .step and print/*.stl (needs solidcraft-cli)

Nothing electrical goes in it. PROPOSED (Claude, 2026-12-23): a plug lid with a 3 mm cord round its edge, held by six M3 screws
through the side walls above the seal. A gasket under the lid would need its screws outside it, and that narrows the mouth to
51 mm, less than the 60 mm pulse board. Outside stays 75 x 141 x 58 mm (decision #128). All mm.
"""
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from shapely.geometry import box

HERE = Path(__file__).parent
WALL, HB, LID, RC = 2.5, 54.0, 4.0, 8.0     # RC 14 (the restyle) puts cell B and the pulse board 2 mm into the wall
FLOOR, STRAP_W, STRAP_D = 7.0, 46.0, 4.5
CORD = 3.0
GAP, GROOVE_D, GROOVE_W = 0.2, 2.05, 4.0    # lid plug to bore, a side; cord gland. Squeeze (3 - 2.25) / 3 = 25 %
BORE_R = 11.5                               # corner radius at the seal: a 3 mm cord needs a gentle bend
Z_LIP, Z_G0, Z_G1, Z_LEAD, Z_SCREW = 41.2, 42.4, 46.4, 46.9, 50.0
LEAD = 0.3                                  # the mouth is this much wider above the seal, so the cord misses the screw holes
BACK = 1.5                                  # plastic behind the gland


def rr(hx, hy, r):
    return box(-hx + r, -hy + r, hx - r, hy - r).buffer(r, quad_segs=90)


class Build:
    def __init__(self):
        self.cmds, self.n = [], 0

    def add(self, command, **params):
        self.cmds.append({"command": command, "params": params})

    def slab(self, name, hx, hy, r, z0, z1, op="new", inner=None, body=None):
        """A rounded rectangle (or the ring between two) from z0 to z1."""
        self.n += 1
        self.add("sketch.create", plane="XY", offset=z0, name=f"S{self.n} {name}")
        self.add("sketch.rectangle.rounded", p0=[-hx, -hy], p1=[hx, hy], radius=r)
        kw = {}
        if inner:  # a loop inside another is its hole
            ix, iy, ir = inner
            self.add("sketch.rectangle.rounded", p0=[-ix, -iy], p1=[ix, iy], radius=ir)
        self.add("sketch.finish")
        if body:
            kw["targets"] = [body]
        if op == "new":
            kw["body_name"] = name
        self.add("solid.extrude", distance=round(z1 - z0, 4), operation=op, name=name + (" block" if op == "new" else ""), **kw)

    def box(self, name, x, y, z, op, body=None):
        kw = {"body_name": name} if op == "new" else {"targets": [body]}
        self.add("solid.box", center=[(x[0] + x[1]) / 2, (y[0] + y[1]) / 2, (z[0] + z[1]) / 2], length=x[1] - x[0],
                 width=y[1] - y[0], height=z[1] - z[0], operation=op, name=name + (" block" if op == "new" else ""), **kw)

    def cyl(self, name, base, axis, d, h, op, body=None):
        kw = {"body_name": name} if op == "new" else {"targets": [body]}
        self.add("solid.cylinder", base=base, axis=axis, diameter=d, height=h, operation=op, name=name + (" block" if op == "new" else ""), **kw)


def closure(b, hx, hy, screws, z_floor, tag="", z_bottom=0.0):
    """Base with a sealed mouth and its plug lid, for the full unit and for the coupon. Returns expected volumes."""
    ix, iy = hx - WALL, hy - WALL
    base, lid = "Base" + tag, "Lid" + tag
    b.slab(base, hx, hy, RC, z_bottom, HB)
    b.slab(f"Cavity{tag}", ix, iy, RC - WALL, z_floor, Z_LIP + 0.3, "cut", body=base)
    b.slab(f"Seal bore{tag}", ix, iy, BORE_R, Z_LIP + 0.3, Z_LEAD, "cut", body=base)
    b.slab(f"Mouth{tag}", ix + LEAD, iy + LEAD, BORE_R + LEAD, Z_LEAD, HB, "cut", body=base)
    v_base = (rr(hx, hy, RC).area * (HB - z_bottom) - rr(ix, iy, RC - WALL).area * (Z_LIP + 0.3 - z_floor)
              - rr(ix, iy, BORE_R).area * (Z_LEAD - Z_LIP - 0.3) - rr(ix + LEAD, iy + LEAD, BORE_R + LEAD).area * (HB - Z_LEAD))
    px, py, pr = ix - GAP, iy - GAP, BORE_R - GAP
    inner = (px - GROOVE_D - BACK, py - GROOVE_D - BACK, pr - GROOVE_D - BACK)
    groove = (px - GROOVE_D, py - GROOVE_D, pr - GROOVE_D)
    b.slab(lid, hx, hy, RC, HB, HB + LID)
    b.slab(f"Plug lip{tag}", px, py, pr, Z_LIP, Z_G0, "join", inner, lid)
    b.slab(f"Plug behind the cord{tag}", *groove, Z_G0, Z_G1, "join", inner, lid)
    b.slab(f"Plug top{tag}", px, py, pr, Z_G1, HB, "join", inner, lid)
    a_in = rr(*inner).area
    v_lid = (rr(hx, hy, RC).area * LID + (rr(px, py, pr).area - a_in) * (Z_G0 - Z_LIP + HB - Z_G1)
             + (rr(*groove).area - a_in) * (Z_G1 - Z_G0))
    for side in (1, -1):
        for y in screws:
            t = f"{tag} {'+' if side > 0 else '-'}x y{y:g}"
            x0, x1 = side * (inner[0] + 0.5), side * (px - 6.9)
            b.box(f"Insert pad{t}", sorted((x0, x1)), (y - 5.5, y + 5.5), (Z_SCREW - 4, HB), "join", lid)
            b.cyl(f"Insert hole{t}", [side * (px + 1), y, Z_SCREW], [-side, 0, 0], 4.0, 7.0, "cut", lid)
            b.cyl(f"Screw hole{t}", [side * (hx + 1), y, Z_SCREW], [-side, 0, 0], 3.4, WALL + 2, "cut", base)
    mid = rr(groove[0] + 1.125, groove[1] + 1.125, groove[2] + 1.125).length
    print(f"{base}: {v_base:.0f} mm3, {lid}: {v_lid:.0f} mm3 before pads and holes; cord {mid:.0f} mm at its middle, cut {mid * 0.985:.0f} (1.5 % stretch)")
    return v_base, v_lid


def full():
    b = Build()
    closure(b, 37.5, 70.5, (-45, 0, 45), FLOOR)
    b.box("Strap channel", (-39, 39), (-STRAP_W / 2, STRAP_W / 2), (-1, STRAP_D), "cut", "Base")
    for x in (-30, 30):
        for y in (-28, 28):
            b.cyl(f"Clamp insert {x} {y}", [x, y, -1], [0, 0, 1], 4.0, 6.5, "cut", "Base")
    b.cyl("Vent hole M6", [15, 71.5, 34], [0, -1, 0], 6.4, 5, "cut", "Base")
    for s in (1, -1):
        b.cyl(f"Lead boss {s:+d}", [s * 36, 15, 14], [-s, 0, 0], 11, 9, "join", "Base")
        b.cyl(f"Lead hole {s:+d}", [s * 39, 15, 14], [-s, 0, 0], 5, 13, "cut", "Base")
    b.box("Panel pocket", (-33.25, 33.25), (-33.25, 33.25), (HB + 2, HB + LID + 1), "cut", "Lid")
    b.box("Pry slot", (-6, 6), (-72, -68.8), (HB - 1, HB + 1.5), "cut", "Lid")
    for s in (1, -1):
        n = f"ClampBar{'A' if s > 0 else 'B'}"
        b.box(n, sorted((s * 25, s * 35)), (-33, 33), (-3, 0), "new")
        for y in (-28, 28):
            b.cyl(f"{n} hole {y}", [s * 30, y, -4], [0, 0, 1], 3.4, 5, "cut", n)
    # Stand-ins, 1 mm off the floor (a pad): the old model had the capacitors and T2 at zero clearance.
    z = FLOOR + 1
    b.box("BoardProxy", (-30, 30), (-65.5, 2.5), (z + 24.5, z + 26.1), "new")
    b.box("Board C6", (-5.2, 10.3), (-58.1, -26.1), (z, z + 24.5), "join", "BoardProxy")
    b.box("Board C6B", (-24, -12.4), (-58.1, -26.1), (z + 4.5, z + 24.5), "join", "BoardProxy")
    # Where the parts really are (board/stimulus_b.kicad_pcb): nothing over 6 mm but the bench header J2, 5 mm clear at the corners.
    b.box("Board top parts", (-28, 28), (-60, 0.5), (z + 26.1, z + 32.1), "join", "BoardProxy")
    b.box("J2 header", (-24.6, -8.3), (-9, -5.4), (z + 26.1, z + 34.6), "join", "BoardProxy")
    b.box("T2Proxy", (-22.5, 22.5), (3, 48), (z, z + 45), "new")
    b.box("T2 pocket for weight", (-20.5, 20.5), (5, 46), (z + 2, z + 46), "cut", "T2Proxy")
    b.cyl("CellA", [20, -67, 16.3], [0, 1, 0], 18.4, 65, "new")
    b.cyl("CellB", [-32.5, 57.7, 16.3], [1, 0, 0], 18.4, 65, "new")
    b.box("WioEnvelope", (-27.5, 27.5), (-60.5, -5.5), (z + 36.1, z + 44.1), "new")
    return b


def coupon():
    b = Build()
    closure(b, 27, 27, (0,), 32.0, " C", z_bottom=29.0)  # 3 mm floor, just deep enough for a paper towel
    b.cyl("Test port", [0, 28, 37], [0, -1, 0], 6.4, 5, "cut", "Base C")
    return b


PRINT = {"mockup-v1": {"base": ["Base"], "lid": ["Lid"], "clamp-bars": ["ClampBarA", "ClampBarB"], "stand-in-board": ["BoardProxy"],
                       "stand-in-t2": ["T2Proxy"]}, "coupon": {"coupon-base": ["Base C"], "coupon-lid": ["Lid C"]}}


def build(name):
    """Run it in SolidCraft: check for collisions, then write the .sc, the STEP and one STL a printed part."""
    extra = [{"command": "inspect.interference", "params": {}}]
    extra += [{"command": "file.export_stl", "params": {"path": str(HERE / "print" / f"{part}.stl"), "bodies": bodies, "flat_faces": "compact", "curved_faces": "chord"}}
              for part, bodies in PRINT[name].items()]
    script = json.loads((HERE / f"{name}.json").read_text())
    script["commands"] += extra
    (HERE / "print").mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp()) / "out.json"
    r = subprocess.run(["solidcraft-cli", "run", "-", "--quiet", "--results", "--json-out", str(out), "--save", str(HERE / f"{name}.sc"),
                        "--out", str(HERE / f"{name}.step")], input=json.dumps(script), text=True, capture_output=True)
    if r.returncode:
        sys.exit(r.stderr[-1500:])
    results = json.loads(out.read_text())
    results = results if isinstance(results, list) else results["results"]
    clash = [(i["a"], i["b"], round(i["volume_mm3"], 2)) for x in results for i in ((x.get("result") or x).get("interferences") or [])]
    checked = [(x.get("result") or x).get("checked") for x in results if "interferences" in (x.get("result") or x)]
    assert checked, "the collision check did not run"
    print(name, "collisions:", clash or "none", "among", checked[0], "bodies")
    return clash


if __name__ == "__main__":
    for name, b in (("mockup-v1", full()), ("coupon", coupon())):
        (HERE / f"{name}.json").write_text(json.dumps({"about": __doc__.split("\n")[0], "commands": b.cmds}, indent=1))
        print(name, len(b.cmds), "commands")
    print(f"cord area {math.pi * CORD**2 / 4:.2f} mm2 in a gland of {GROOVE_W * (GROOVE_D + GAP):.2f} ({math.pi * CORD**2 / 4 / GROOVE_W / (GROOVE_D + GAP):.0%} full)")
    if "--build" in sys.argv:
        sys.exit(any([build(n) for n in PRINT]))
