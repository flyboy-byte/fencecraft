#!/usr/bin/env python3
"""How big and heavy T2 comes out, from the core it needs: a sizing estimate, not a design. Data, not a check.

Why (2026-12-13): the collar CAD and the T2 spec (M1 <= 45 x 45 x 40 mm, M2 <= 100 g) carry T2 as a ~45 mm cube of
about 100 g, a guess. This sizes the smallest part that meets the spec's own E3 (volt-seconds) with the insulation
I1 needs, so packaging and the counterweight can plan on a number with its reasons.

Inputs (each names its source):
  volt-seconds 4.6 mV.s per pulse at 345 V                         docs/t2-spec.md section 2 and E3
  ratio 1:40                                                        t2-spec E1
  hot-end peak 24.5 kV into open air, whatever the core size        sim/out/xfmr_sat.json, "A45 * open" (the
                                                                    first-microsecond ring, before flux builds)
  primary DCR <= 0.1 ohm, secondary <= 150 ohm                      t2-spec E5, E6 (this uses half the primary budget)
  usable flux swing: silicon steel 1.0 T, nanocrystalline 1.1 T,    t2-core-2026-12-10.md (typical values, INF)
  ferrite 0.22 T
Model (INF throughout):
  core: scrapless EI proportions (tongue 2a, window a x 3a, outline 6a x 5a, iron 24 a^2; IEC 60740-1 series,
  e.g. EI84 = 84 x 70 mm, tongue 28, window 14 x 42), stacking factor 0.95. Nanocrystalline and ferrite are run in
  the same shape: a cut C-core or an E-core differs, so read those rows as a scale, not a part.
  winding, from the tongue out: bobbin 1.0 mm, primary (inner, low voltage), 0.3 mm barrier, secondary layer-wound
  with its cold end (S2) inside and the hot end outside. Layer k sits at k/L of the hot-end voltage; its ends keep a
  margin max(0.5 mm, d_hv x k/L) from the flanges; tape between layers holds 2 x the layer voltage at 20 kV/mm
  (min 0.05 mm). The hot layer keeps d_hv from the outer legs. Potting skin 2 mm, d_hv over the hot layer where the
  winding stands out of the stack.
  d_hv, hot end to core through vacuum-potted epoxy, = hot-end peak / working stress: 12, 8 (ignition-coil practice)
  and 5 kV/mm, i.e. 2.0, 3.1 and 4.9 mm at 24.5 kV; short-term epoxy breakdown is ~20 kV/mm (typical datasheets). A sectioned bobbin does better than
  this layer model; a maker's design decides.
  mass = core + copper + potting (filled epoxy 1.6 g/cm3); leads and case left out.
  The floor table needs no winding model: the core alone for E3 with a square tongue (stack = tongue), at the primary
  turns that make it so. More turns shrink the core but need 40 x as many secondary turns in its smaller window.
Usage: python3 sim/t2_size.py [--vs 4.6e-3] [--tape 20] [--vhot 24.5e3]   -> tables, sim/out/t2_size*.json
"""
import json, math, os, sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
VS = float(sys.argv[sys.argv.index("--vs") + 1]) if "--vs" in sys.argv else 4.6e-3   # V.s per pulse, t2-spec E3
TAPE = float(sys.argv[sys.argv.index("--tape") + 1]) if "--tape" in sys.argv else 20.0  # kV/mm working, layer tape
RATIO = 40
V_HOT = float(sys.argv[sys.argv.index("--vhot") + 1]) if "--vhot" in sys.argv else 24.5e3   # hot-end peak, V
RHO_CU, D_CU, D_POT = 1.72e-8, 8.96, 1.6          # ohm.m, g/cm3, g/cm3
STACK_FILL, WALL, BARRIER, SKIN = 0.95, 1.0, 0.3, 2.0
MATERIALS = {"silicon steel": (1.0, 7.65), "nanocrystalline": (1.1, 7.3), "ferrite": (0.22, 4.8)}   # dB (T), g/cm3
EI = [28, 30, 33, 35, 38, 41, 42, 48, 54, 57, 60, 66, 76, 84, 96]                                  # outline width, mm
PRI = [(0.75, 1.05), (1.0, 1.25), (1.5, 1.5)]          # mm2, OD mm (round enamelled, about 17-15 AWG)
SEC = [(0.10, 0.12), (0.125, 0.145), (0.15, 0.17), (0.18, 0.20), (0.20, 0.225), (0.25, 0.28)]   # copper dia, OD (mm)


def design(a, n1, dB, dens, d_hv):
    """One core size and primary turn count -> a dict, or None if it doesn't fit. Lengths in mm."""
    nae = VS / dB * 1e4                                # turn.cm2
    ae = nae / n1 * 100                                # mm2
    t = 2 * a
    s = ae / (t * STACK_FILL)
    if not 0.75 * t <= s <= 2.0 * t:                   # bobbins come for stacks of about 1-2 tongues
        return None
    h = 3 * a - 2 * WALL                               # winding length between the flanges
    # primary: inner layers, the smallest wire that keeps DCR under 0.05 ohm
    for area, od in PRI:
        per = int(h // od)
        layers_p = math.ceil(n1 / per)
        build_p = layers_p * od
        mlt_p = 2 * (t + s) + 2 * math.pi * (WALL + build_p / 2)
        r_p = n1 * mlt_p * 1e-3 * RHO_CU / (area * 1e-6)
        if r_p <= 0.05:
            break
    else:
        return None
    n2 = RATIO * n1
    r0 = WALL + build_p + BARRIER                      # where the secondary starts, from the tongue
    for dia, od in SEC:
        left, r, layers, cu_len = n2, r0, [], 0.0
        while left > 0:
            per = int(h // od)                          # settle the layer's end margin from its own top voltage
            for _ in range(3):
                frac = min(1.0, (n2 - left + min(per, left)) / n2)
                per = int((h - 2 * max(0.5, d_hv * frac)) // od)
                if per <= 0:
                    break
            if per <= 0:
                layers = None
                break
            turns = min(per, left)
            v_layer = V_HOT * turns / n2
            tape = max(0.05, 2 * v_layer / (TAPE * 1e3))
            mlt = 2 * (t + s) + 2 * math.pi * (r + od / 2)
            cu_len += turns * mlt
            r += od + tape
            layers.append(turns)
            left -= turns
        if layers is None:
            continue
        r_s = cu_len * 1e-3 * RHO_CU / (math.pi * (dia / 2) ** 2 * 1e-6)
        if r_s <= 150:
            break
    else:
        return None
    if r + d_hv > a:                                    # hot layer to the outer leg
        return None
    X, Y = 6 * a + 2 * SKIN, 5 * a + 2 * SKIN
    Z = s + 2 * (r + max(SKIN, d_hv))
    core_cm3 = 24 * a * a * s * STACK_FILL / 1e3
    cu_cm3 = (n1 * mlt_p * area + cu_len * math.pi * (dia / 2) ** 2) / 1e3
    env_cm3 = X * Y * Z / 1e3
    pot_cm3 = env_cm3 - core_cm3 - cu_cm3
    mass = core_cm3 * dens + cu_cm3 * D_CU + pot_cm3 * D_POT
    return dict(core=f"EI{round(6 * a)}", tongue=round(t, 1), stack=round(s, 1), n1=n1, n2=n2, ae_cm2=round(ae / 100, 2),
                pri_mm2=area, sec_dia=dia, sec_layers=len(layers), r_pri=round(r_p, 3), r_sec=round(r_s),
                outline=[round(X), round(Y), round(Z)], env_cm3=round(env_cm3), core_g=round(core_cm3 * dens),
                cu_g=round(cu_cm3 * D_CU), pot_g=round(pot_cm3 * D_POT), mass_g=round(mass))


def best(dB, dens, d_hv):
    found = [d for w in EI for n1 in range(6, 81) if (d := design(w / 6, n1, dB, dens, d_hv))]
    return sorted(found, key=lambda d: d["mass_g"])


def main():
    out = {"vs": VS, "ratio": RATIO, "v_hot": V_HOT, "tape_kv_mm": TAPE, "cases": {}, "floor": []}
    dB, dens = MATERIALS["silicon steel"]
    print(f"Core alone, silicon steel, square tongue, N.Ae {VS / dB * 1e4:.0f} turn.cm2 (no winding, no potting):")
    for w in (30, 38, 42, 48, 54, 60):
        a = w / 6
        n1 = VS / dB * 1e4 * 100 / ((2 * a) ** 2 * STACK_FILL)
        g = 24 * a * a * 2 * a * STACK_FILL / 1e3 * dens
        out["floor"].append(dict(core=f"EI{w}", n1=round(n1, 1), n2=round(RATIO * n1), core_g=round(g), window=[a, 3 * a]))
        print(f"  EI{w}: {w} x {5 * a:.0f} x {2 * a:.0f} mm core, N1 {n1:4.0f}, N2 {RATIO * n1:5.0f} in a {a:.1f} x {3 * a:.0f} mm window, core {g:4.0f} g")
    print()
    print(f"T2 sized for {VS * 1e3:.2f} mV.s per pulse, 1:{RATIO}, {V_HOT / 1e3:.1f} kV hot end (INF model; see docstring)")
    print(f"{'core material':16} {'kV/mm':>5}  {'core':6} {'N1':>3} {'N2':>5} {'Ae cm2':>6} {'stack':>5}  "
          f"{'outline mm':14} {'cm3':>4}  {'core g':>6} {'Cu g':>4} {'pot g':>5} {'total g':>7}  {'R1 ohm':>6} {'R2':>4}")
    for name, (dB, dens) in MATERIALS.items():
        for e_work in (12.0, 8.0, 5.0):                  # kV/mm working stress, hot end to core
            d_hv = V_HOT / 1e3 / e_work
            rows = best(dB, dens, d_hv)
            out["cases"][f"{name} {e_work:g} kV/mm"] = rows[:5]
            if not rows:
                print(f"{name:16} {e_work:>5g}  nothing fits up to EI{EI[-1]}")
                continue
            # lightest, and the lightest that also fits M1's 45 x 45 x 40 mm box (any orientation)
            fit = [d for d in rows if sorted(d["outline"]) <= [40, 45, 45] and all(x <= y for x, y in zip(sorted(d["outline"]), [40, 45, 45]))]
            for d, tag in ((rows[0], "lightest"), (fit[0] if fit else None, "in M1 box")):
                if d is None:
                    print(f"{'':16} {'':>5}  {'(none fits 45 x 45 x 40)':>40}")
                    continue
                o = " x ".join(str(x) for x in d["outline"])
                print(f"{name if tag == 'lightest' else '':16} {e_work if tag == 'lightest' else '':>5}  {d['core']:6} {d['n1']:>3} "
                      f"{d['n2']:>5} {d['ae_cm2']:>6} {d['stack']:>5}  {o:14} {d['env_cm3']:>4}  {d['core_g']:>6} "
                      f"{d['cu_g']:>4} {d['pot_g']:>5} {d['mass_g']:>7}  {d['r_pri']:>6} {d['r_sec']:>4}  {tag}")
    os.makedirs(OUT, exist_ok=True)
    tag = ("" if VS == 4.6e-3 else f"_{VS * 1e3:.2f}mVs") + ("" if TAPE == 20.0 else f"_tape{TAPE:g}") + ("" if V_HOT == 24.5e3 else f"_{V_HOT / 1e3:g}kV")
    with open(os.path.join(OUT, f"t2_size{tag}.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
