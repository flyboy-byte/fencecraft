#!/usr/bin/env python3
"""Whole-collar concept, built on top-unit-v1.sc (the 75 x 141 x 58 mm top unit, #128): a strap loop around a cow-neck
cross-section, Monil-style electrode bars on the strap's inner face (owner leaning 2026-12-10), a curved steel
counterweight at the bottom, buckle, and a tapered neck stand-in. Writes collar-v1-full.json (and -noneck), replayable:
  solidcraft-cli run collar-v1-full-noneck.json --in top-unit-v1.sc --save collar-v1-full.sc --out collar-v1-full.step
(collar-v1-full.json is the same with the neck stand-in, for the worn render)
Shapes are INFERRED (Claude, 2026-12-11) from three photos the owner supplied (a black cow's neck behind the poll, two
Monil collars on cattle), not measured: the neck behind the ears is deeper than wide, so the loop is a superellipse
(A = 118 mm half-width, C = 175 mm half-height, p = 2.5; ~0.99 m round), flat-ish under the module. Strap 44.45 x 4.5 mm
(OpenCollar common standard). Frame: Y along the neck axis (head toward +Y), X across the neck, top unit on the crest;
z = 0 is the strap's inner face under the unit.
"""
import json, math, sys

A, C, P = 118.0, 175.0, 2.5   # loop half-width, half-height, superellipse exponent
T = 4.5            # strap thickness
SW = 44.45         # strap width (along Y)
WEIGHT_T = 9.0     # counterweight thickness (steel 290 g, collar/README.md)
WEIGHT_HALF = 45.0 # counterweight half length along the strap, mm
EL_S = 110.0       # electrode bars sit this far along the strap from the unit's centre, each side
EL_W = 30.0        # electrode bar length along the neck axis
with_neck = "--no-neck" not in sys.argv
stepped = "--step" in sys.argv   # shape study: the cell end steps down (cell B is only 26 mm tall, T2 ends at y = 47)

N = 1440
def base_pt(i, k=1.0):
    th = math.pi / 2 - 2 * math.pi * i / N          # crest first, then toward +X
    ct, st = math.cos(th), math.sin(th)
    return (k * A * math.copysign(abs(ct) ** (2 / P), ct),
            k * C * math.copysign(abs(st) ** (2 / P), st) - C)   # centre at z = -C, crest at z = 0
BASE = [base_pt(i) for i in range(N)]
cum = [0.0]
for i in range(1, N + 1):
    a, b = BASE[i - 1], BASE[i % N]
    cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
PERIM = cum[-1]

def normal(i):                                      # outward
    x0, z0 = BASE[i - 1]; x1, z1 = BASE[(i + 1) % N]
    dx, dz = x1 - x0, z1 - z0; L = math.hypot(dx, dz)
    return (-dz / L, dx / L)
def idx(s):
    s %= PERIM
    lo, hi = 0, N
    while hi - lo > 1:
        m = (lo + hi) // 2
        if cum[m] <= s: lo = m
        else: hi = m
    return lo
def off_pt(i, off):
    nx, nz = normal(i % N)
    return (BASE[i % N][0] + off * nx, BASE[i % N][1] + off * nz)
sk = lambda p: [round(p[0], 3), round(-p[1], 3)]    # world (x, z) -> sketch on XZ (x, -z)

cmds = []
def add(command, **params): cmds.append({"command": command, "params": params})

def sector(name, s0, half, off1, off2, width, body, step=4):
    """A piece of the strap: arc length s0 +- half (mm) from the crest, between offsets off1 and off2 from the strap's
    inner face (outward positive), extruded symmetric across the strap by `width`."""
    i0, i1 = idx(s0 - half), idx(s0 + half)
    if i1 < i0: i1 += N
    ids = list(range(i0, i1 + 1, step)) + ([i1] if (i1 - i0) % step else [])
    outer = [sk(off_pt(i, off2)) for i in ids]
    inner = [sk(off_pt(i, off1)) for i in reversed(ids)]
    add("sketch.create", plane="XZ", name=name + " sketch")
    add("sketch.line", points=outer + inner, closed=True)
    add("sketch.finish")
    add("solid.extrude", distance=width, direction="symmetric", operation="new", name=name, body_name=body)

# the v1 file carries a placeholder counterweight 150 mm below the unit; the curved one below replaces it
add("selection.delete", items=[{"id": 12, "type": "feature"}])

# restyled housing (2026-12-11, owner: the plain box "looks like shit"): same 75 x 141 x 58 envelope and the same internals,
# R6 plan corners retain space for the rectangular board and transverse cell. The base keeps a 2.5 mm wall and
# a 7 mm floor above the strap channel. The inset lid, rounded edge and three-dot mark remain.
add("selection.delete", items=[{"name": "TopUnitBase", "type": "body"}, {"name": "Lid", "type": "body"}])
add("sketch.create", plane="XY", name="Housing sketch")
add("sketch.rectangle.rounded", p0=[-37.5, -70.5], p1=[37.5, 70.5], radius="rc")
add("sketch.finish")
add("solid.extrude", distance=54, operation="new", name="Housing base", body_name="TopUnitBase")
add("sketch.create", plane="XY", offset="wall + strap_d", name="Electronics cavity sketch")
add("sketch.rectangle.rounded", p0=["-L/2 + wall", "-W/2 + wall"],
    p1=["L/2 - wall", "W/2 - wall"], radius="rc - wall")
add("sketch.finish")
add("solid.extrude", distance="Hb - wall - strap_d + 1 mm", operation="cut",
    targets=["TopUnitBase"], name="Electronics cavity")
add("sketch.create", plane="XY", name="Strap tunnel sketch")
add("sketch.rectangle.two_point", p0=[-45, -23.0], p1=[45, 23.0])
add("sketch.finish")
add("solid.extrude", distance=4.5, operation="cut", targets=["TopUnitBase"], name="Strap tunnel")
add("sketch.create", plane="XY", name="Lid sketch", offset=54)
add("sketch.rectangle.rounded", p0=[-35.5, -68.5], p1=[35.5, 68.5], radius="rc - 2 mm")
add("sketch.finish")
add("solid.extrude", distance=4, operation="new", name="Housing lid", body_name="Lid")
add("solid.fillet", edges=[[35.5, 0, 58]], radius=2.5, body="Lid", name="Lid edge")
add("sketch.create", plane="XY", name="Panel pocket sketch", offset=58)
add("sketch.rectangle.two_point", p0=[-33.3, -33.3], p1=[33.3, 33.3])
add("sketch.finish")
add("solid.extrude", distance=0.9, direction="negative", operation="cut", targets=["Lid"], name="Panel pocket")

if stepped:
    # side profile cut: from T2's end (y = 47, z = 58) an S-curve down to z = 36 at the cell end; front end eased 12 mm
    ys = [47 + 23.5 * i / 12 for i in range(13)]
    ease = lambda t: t * t * (3 - 2 * t)
    curve = [[round(y, 3), round(36 + 22 * (1 - ease((y - 47) / 23.5)), 3)] for y in ys]
    back = [[47.0, 58.0]] + curve[1:] + [[70.7, 36.0], [70.7, 60.0], [47.0, 60.0]]
    front = [[-70.7, 60.0], [-70.7, 46.0]] + [[round(-70.5 + 12.5 * i / 8, 3), round(46 + 12 * ease(i / 8), 3)] for i in range(0, 9)] + [[-58.0, 60.0]]
    for nm, pts in (("Step cut back", back), ("Step cut front", front)):
        add("sketch.create", plane="YZ", name=nm + " sketch")
        add("sketch.line", points=pts, closed=True)
        add("sketch.finish")
        add("solid.extrude", distance=100, direction="symmetric", operation="cut", targets=["TopUnitBase", "Lid"], name=nm)

# the strap loop: two nested outlines make a ring
add("sketch.create", plane="XZ", name="Strap sketch")
add("sketch.line", points=[sk(off_pt(i, 0)) for i in range(0, N, 6)], closed=True)
add("sketch.line", points=[sk(off_pt(i, T)) for i in range(0, N, 6)], closed=True)
add("sketch.finish")
add("solid.extrude", distance=SW, direction="symmetric", operation="new", name="Strap loop", body_name="Strap")

# electrode bars: an inner bar through the strap, and an outer anchor plate, each side of the neck
for sg, side in ((1, "R"), (-1, "L")):
    sector(f"Electrode bar {side}", sg * EL_S, 8.0, -6.0, 2.0, EL_W, f"Electrode{side}")
    sector(f"Electrode anchor {side}", sg * EL_S, 7.0, T, T + 1.4, EL_W - 8, f"Anchor{side}", step=6)

# curved steel counterweight under the throat, and a keeper/buckle low on the right side
sector("Counterweight", PERIM / 2, WEIGHT_HALF, T, T + WEIGHT_T, SW, "Counterweight")
sector("Buckle", PERIM * 0.37, 14.0, T, T + 3.0, SW + 6, "Buckle", step=6)

# the top unit's lid: solar panel in its pocket (66 x 66, Voltaic P123), four lid screws, a status lens
add("solid.box", length=66.0, width=66.0, height=0.9, center=[0, 0, 57.45], operation="new", name="Solar panel", body_name="Solar")
for i, (x, y, r) in enumerate(((-3.0, -49.0, 3.0), (2.4, -53.5, 2.2), (-4.2, -55.5, 1.8)), 1):
    add("solid.cylinder", radius=r, height=0.6, base=[x, y, 58.0], axis=[0, 0, 1], operation="new",
        name=f"Mark dot {i}", body_name=f"Dot{i}")
add("solid.cylinder", radius=2.2, height=0.8, base=[0, 41.0 if stepped else 52.0, 58.0], axis=[0, 0, 1], operation="new",
    name="Status lens", body_name="Lens")

if with_neck:
    # tapered stand-in for the neck behind the poll: smaller toward the head (+Y), wider toward the shoulder (-Y)
    secs = ((120.0, 0.80), (0.0, 1.0), (-110.0, 1.15), (-260.0, 1.32))
    names = []
    for y, k in secs:
        nm = f"Neck section y{int(y)}"
        names.append({"sketch": nm})
        pts = []
        for i in range(0, N, 12):
            x, z = BASE[i]                  # scaled about the crest, so the top line stays under the unit
            nx, nz = normal(i)
            pts.append(sk((k * (x - 3.0 * nx), k * (z - 3.0 * nz))))
        add("sketch.create", plane={"origin": [0, y, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, -1]}, name=nm)
        add("sketch.line", points=pts, closed=True)
        add("sketch.finish")
    add("solid.loft", sections=names, operation="new", name="Neck stand-in", body_name="Neck")

look = {"Strap": "#f2c14e", "ElectrodeR": "#c9ced4", "ElectrodeL": "#c9ced4", "AnchorR": "#c9ced4", "AnchorL": "#c9ced4",
        "Counterweight": "#7d848c", "Neck": "#3a2a22", "Buckle": "#b9bec4", "Solar": "#16284d", "Lens": "#3ddc84",
        "Dot1": "#e9ecef", "Dot2": "#e9ecef", "Dot3": "#e9ecef",
        "TopUnitBase": "#2b3036", "Lid": "#363c43", "Wio": "#1a6b3a", "T2": "#b8651b", "PulseBoard": "#2e7d32",
        "PulseTop": "#6b4aa0", "C6": "#aa3333", "C6B": "#aa3333", "CellA": "#2d6cb5", "CellB": "#2d6cb5"}
def pbr(m, r): return {"metallic": m, "roughness": r, "dielectric_ior": 1.5}
finish = {"Strap": pbr(0, 0.85), "Neck": pbr(0, 0.95), "Solar": pbr(0, 0.12), "Lens": pbr(0, 0.2),
          "TopUnitBase": pbr(0, 0.38), "Lid": pbr(0, 0.28)}
for b in ("ElectrodeR", "ElectrodeL", "AnchorR", "AnchorL", "Counterweight", "Buckle"):
    finish[b] = pbr(1, 0.3)
for b, c in look.items():
    if b == "Neck" and not with_neck:
        continue
    add("appearance.assign", bodies=[b], color=c, **({"pbr": finish[b]} if b in finish else {}))

out = ("collar-v1-stepped" if stepped else "collar-v1-full") + (".json" if with_neck else "-noneck.json")
json.dump({"commands": cmds}, open(out, "w"))
print("wrote", out, len(cmds), "commands; loop perimeter %.0f mm" % PERIM)
