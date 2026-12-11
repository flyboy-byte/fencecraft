#!/usr/bin/env python3
"""Project footprints (lib/fencecraft.pretty), generated: never hand-edit the .kicad_mod files.

TDK_ATB3225       TDK ATB322524 flash transformer, land pattern from the TDK datasheet (trans_atb3225_en, 20190221,
                  "recommended land pattern": pads 1.0 x 0.55 mm, inner gaps 2.0 / 1.22 mm, outer 4.0 / 2.32 mm).
                  Pin positions from its top view: 2 3 above, 1 4 below. Matches the EasyEDA pads for C249001.
HV_Wire_Pad       one through-hole pad for a silicone HV lead (drill 1.2 mm, pad 3.0 mm), to an electrode.
HV_Wire_4pad_P10mm  four such pads at 10 mm pitch for an off-board output transformer: P1 P2 S1 S2.
HV_Wire_3pad_P10mm  three pads P1 P2 S2 for an output transformer whose hot secondary lead (S1, ~21-24 kV open air) goes
                  straight to the electrode, off the board (2026-12-08, sim/xfmr_sat.py).
XR6014D_SMD8      XR6014D-S251018 SMD transformer (C52766632), from its approval sheet (2025-10-27) top view: pins 1-4 on the
                  right (1 at the bottom, white dot), 5-8 on the left (5 at the top); pitch 1.0 mm; lead tips 6.5 mm apart,
                  lead roots 4.0 mm apart, leads 0.4 mm wide. Pads 1.6 x 0.6 mm centred at x +-2.75 (INF land pattern:
                  the sheet gives none). Body 5.8 mm max.
OPTO_SMD4_LS10.3  4-pin SMD phototransistor opto (PC817C GOODWORK, C3025164): pads 2.5 x 1.5 mm at x +-4.3, y +-1.27,
                  from the EasyEDA footprint for C3025164 (OPTO-SMD-4_L4.6-W6.5-P2.54-LS10.3); KiCad's SMDIP-4_W9.53mm
                  sits 0.46 mm wider. Pins: 1 anode, 2 cathode, 3 emitter, 4 collector (GOODWORK datasheet block diagram).
R_2512_FOJAN_L    FOJAN FPM253 2512-L large-electrode alloy shunt (C7420017, R35/R40): FOJAN's recommended land, datasheet
                  FJ-JS-3001 V1.0 p.4: recommended pads b 3.1 (along the body) x a 4.0, inner gap 1.3. Body 6.4 x
                  3.2, terminals 2.1 (p.4). Used: pads x 1.1-3.575 at 3.35 wide (fitted to v1's routing; see main()). KiCad's R_2512_6332Metric covered only ~0.85 mm of each terminal (Codex CP4, 2026-12-11).
Usage: python3 gen/gen_fp.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "lib", "fencecraft.pretty")


def text(kind, val, y, layer):
    return (f'  (property "{kind}" "{val}" (at 0 {y} 0) (layer "{layer}")\n'
            f'    (effects (font (size 1 1) (thickness 0.15))))\n')


def rect(x0, y0, x1, y1, layer, w):
    return (f'  (fp_rect (start {x0} {y0}) (end {x1} {y1}) (stroke (width {w}) (type solid)) (fill no) '
            f'(layer "{layer}"))\n')


def fp(name, desc, attr, body, ymax):
    return (f'(footprint "{name}" (version 20241229) (generator "fencecraft_gen_fp") (generator_version "1")\n'
            f'  (layer "F.Cu")\n  (descr "{desc}")\n' + text("Reference", "REF**", -ymax - 1.2, "F.SilkS")
            + text("Value", name, ymax + 1.2, "F.Fab") + f"  (attr {attr})\n" + body + ")\n")


def smd(num, x, y, w, h):
    return f'  (pad "{num}" smd rect (at {x} {y}) (size {w} {h}) (layers "F.Cu" "F.Paste" "F.Mask"))\n'


def tht(num, x, y, d=3.0, drill=1.2):
    return f'  (pad "{num}" thru_hole circle (at {x} {y}) (size {d} {d}) (drill {drill}) (layers "*.Cu" "*.Mask"))\n'


def main():
    os.makedirs(LIB, exist_ok=True)
    px, py, pw, ph = 1.5, 0.885, 1.0, 0.55        # centres: (2.0 + 4.0)/4, (1.22 + 2.32)/4; sizes (4.0-2.0)/2, (2.32-1.22)/2
    body = "".join(smd(n, x, y, pw, ph) for n, x, y in (("1", -px, py), ("2", -px, -py), ("3", px, -py), ("4", px, py)))
    body += rect(-1.6, -1.25, 1.6, 1.25, "F.Fab", 0.1) + rect(-2.25, -1.7, 2.25, 1.7, "F.CrtYd", 0.05)
    for y in (-1.35, 1.35):   # silk only between the pad columns (pads span x 1.0-2.0)
        body += f'  (fp_line (start -0.85 {y}) (end 0.85 {y}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
    body += '  (fp_circle (center -2.3 1.6) (end -2.15 1.6) (stroke (width 0.12) (type solid)) (fill yes) (layer "F.SilkS"))\n'   # pin 1
    out = {"TDK_ATB3225": fp("TDK_ATB3225", "TDK ATB3225 flash transformer, primary 1-4, secondary 2-3", "smd", body, 1.7)}
    body = tht("1", 0, 0) + rect(-2.0, -2.0, 2.0, 2.0, "F.CrtYd", 0.05)
    out["HV_Wire_Pad"] = fp("HV_Wire_Pad", "HV silicone lead pad, drill 1.2 mm", "through_hole", body, 2.0)
    body = "".join(tht(n, 10 * i, 0) for i, n in enumerate(("P1", "P2", "S1", "S2")))
    body += rect(-2.0, -2.0, 32.0, 2.0, "F.CrtYd", 0.05)
    body3 = "".join(tht(n, 10 * i, 0) for i, n in enumerate(("P1", "P2", "S2"))) + rect(-2.0, -2.0, 22.0, 2.0, "F.CrtYd", 0.05)
    out["HV_Wire_3pad_P10mm"] = fp("HV_Wire_3pad_P10mm", "off-board transformer leads P1 P2 S2 (S1 goes to the electrode)", "through_hole", body3, 2.0)
    out["HV_Wire_4pad_P10mm"] = fp("HV_Wire_4pad_P10mm", "off-board transformer leads P1 P2 S1 S2, 10 mm pitch", "through_hole", body, 2.0)
    body = "".join(smd(n, x, y, 2.5, 1.5) for n, x, y in (("1", -4.3, -1.27), ("2", -4.3, 1.27), ("3", 4.3, 1.27), ("4", 4.3, -1.27)))
    body += rect(-2.3, -3.25, 2.3, 3.25, "F.Fab", 0.1) + rect(-5.8, -3.5, 5.8, 3.5, "F.CrtYd", 0.05)
    for y in (-3.35, 3.35):
        body += f'  (fp_line (start -2.3 {y}) (end 2.3 {y}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
    body += '  (fp_circle (center -5.4 -2.6) (end -5.25 -2.6) (stroke (width 0.12) (type solid)) (fill yes) (layer "F.SilkS"))\n'
    out["OPTO_SMD4_LS10.3"] = fp("OPTO_SMD4_LS10.3", "4-pin SMD phototransistor opto, 2.54 mm pitch, 10.3 mm lead span", "smd", body, 3.5)
    pos = {"1": (2.75, 1.5), "2": (2.75, 0.5), "3": (2.75, -0.5), "4": (2.75, -1.5),
           "5": (-2.75, -1.5), "6": (-2.75, -0.5), "7": (-2.75, 0.5), "8": (-2.75, 1.5)}
    body = "".join(smd(n, x, y, 1.6, 0.6) for n, (x, y) in pos.items())
    body += rect(-2.9, -2.9, 2.9, 2.9, "F.Fab", 0.1) + rect(-3.8, -3.15, 3.8, 3.15, "F.CrtYd", 0.05)
    body += '  (fp_circle (center 3.4 2.6) (end 3.55 2.6) (stroke (width 0.12) (type solid)) (fill yes) (layer "F.SilkS"))\n'
    out["XR6014D_SMD8"] = fp("XR6014D_SMD8", "XR6014D-S251018 SMD flyback transformer, primary 8-5, secondary 4-1", "smd", body, 3.15)
    # Fitted to v1's routed board (2026-12-11): FOJAN's full land (3.1 x 4.0 at +-2.2) shorted an E2 via and two tracks under
    # and beside R40 and crowded R17 beside R35. This land covers the whole nominal 2.1 mm terminal (x 1.1-3.2; at the worst tolerances ~0.35 mm sits off copper, Codex D1) plus a 0.375 mm
    # toe, at the old 3.35 mm width: pads x 1.1-3.575, 2.475 long, centred +-2.3375. Narrower and shorter-toed than FOJAN
    # recommends (INF: adequate; the terminal is fully on copper, which the KiCad land wasn't).
    body = smd("1", -2.3375, 0, 2.475, 3.35) + smd("2", 2.3375, 0, 2.475, 3.35)
    body += rect(-3.2, -1.6, 3.2, 1.6, "F.Fab", 0.1) + rect(-3.83, -1.93, 3.83, 1.93, "F.CrtYd", 0.05)
    body += '  (model "${KICAD10_3DMODEL_DIR}/Resistor_SMD.3dshapes/R_2512_6332Metric.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n'
    out["R_2512_FOJAN_L"] = fp("R_2512_FOJAN_L", "FOJAN FPM253 2512-L alloy shunt, terminal-covering land 2.475 x 3.35 mm, gap 2.2 mm", "smd", body, 1.93)
    for n, t in out.items():
        open(os.path.join(LIB, n + ".kicad_mod"), "w").write(t)
    print("wrote", ", ".join(out))


if __name__ == "__main__":
    main()
