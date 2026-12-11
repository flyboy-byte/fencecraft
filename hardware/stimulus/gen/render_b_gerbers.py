#!/usr/bin/env python3
"""Pictures of v1 made from the RELEASED fab files (fab/B/stimulus_b-gerbers.zip), not from the board file: what the
factory will make. gen/render_b.sh makes the board-file renders; this is the other half, so a reviewer can see the
uploaded files themselves. Needs pygerber (2.4) and Pillow, which the repo doesn't install:
    python3 -m venv /tmp/gv && /tmp/gv/bin/pip install 'pygerber[svg]'
    /tmp/gv/bin/python gen/render_b_gerbers.py
Writes into renders/B/:
  fab-top.png, fab-bottom.png   the board as made: green mask, HASL pads, white silk, drilled holes (bottom mirrored as
                                you'd see it turned over)
  fab-F_Cu.png, fab-B_Cu.png    each copper layer alone (copper dark, bare board light)
  hv-gap-D4.png, hv-gap-Q4.png, hv-gap-D6.png, danger-label.png
                                close-ups of the PR #117 fixes from the released F.Cu/F.Silk, with a 2.5 mm scale bar
Colours are a preview, not JLC's exact shades.
"""
import io, os, re, sys, tempfile, zipfile
from decimal import Decimal
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps
from pygerber.common.rgba import RGBA
from pygerber.gerberx3.api.v2 import ColorScheme, GerberFile, ImageFormatEnum

_K, _Wt = RGBA(r=0, g=0, b=0, a=255), RGBA(r=255, g=255, b=255, a=255)
MONO = ColorScheme(background_color=_K, clear_color=_K, solid_color=_Wt, clear_region_color=_K, solid_region_color=_Wt)

HERE = os.path.dirname(os.path.abspath(__file__))
STIM = os.path.dirname(HERE)
ZIP = os.path.join(STIM, "fab", "B", "stimulus_b-gerbers.zip")
OUT = os.path.join(STIM, "renders", "B")
DPMM = 24                                         # pixels per mm
X0, Y0, X1, Y1 = 49.8, 49.8, 118.2, 110.2        # board window in KiCad mm (y down); board is 49.95..118.05 x 49.95..110.05
W, H = round((X1 - X0) * DPMM), round((Y1 - Y0) * DPMM)


def layer_mask(path):
    """1-bit-ish L image of a Gerber layer, aligned to the board window (white = drawn)."""
    pf = GerberFile.from_file(path).parse()
    info = pf.get_info()
    buf = io.BytesIO()
    pf.render_raster(buf, color_scheme=MONO, dpmm=DPMM, image_format=ImageFormatEnum.PNG)
    lay = Image.open(buf).convert("L")
    canvas = Image.new("L", (W, H), 0)
    # Gerber y is up (KiCad y negated): image top = max_y_mm
    left = round((float(info.min_x_mm) - X0) * DPMM)
    top = round((-float(info.max_y_mm) - Y0) * DPMM)
    canvas.paste(lay, (left, top))
    return canvas


def drills(path):
    """Excellon (KiCad, metric, absolute): list of (x_mm, y_mm_kicad, d_mm)."""
    tools, cur, out = {}, None, []
    for line in open(path):
        line = line.strip()
        m = re.match(r"T(\d+)C([\d.]+)", line)
        if m: tools[m.group(1)] = float(m.group(2)); continue
        m = re.match(r"T(\d+)$", line)
        if m: cur = m.group(1); continue
        m = re.match(r"X(-?[\d.]+)Y(-?[\d.]+)", line)
        if m and cur: out.append((float(m.group(1)), -float(m.group(2)), tools[cur]))
    return out


def px(x, y):
    return (x - X0) * DPMM, (y - Y0) * DPMM


def board_shape(edge):
    """Fill the Edge.Cuts outline from the centre."""
    im = Image.new("L", (W + 2, H + 2), 0)
    im.paste(edge, (1, 1))
    ImageDraw.floodfill(im, (W // 2, H // 2), 255)
    return im.crop((1, 1, W + 1, H + 1))


def compose(L, side, holes):
    cu, mask, silk = L[f"{side}_Cu"], L[f"{side}_Mask"], L[f"{side}_Silkscreen"]
    shape = board_shape(L["Edge_Cuts"])
    img = Image.new("RGB", (W, H), (24, 24, 24))
    img.paste((40, 88, 46), mask=shape)                                    # substrate under mask
    img.paste((56, 124, 60), mask=ImageChops.multiply(cu, shape))          # copper under mask, lighter
    img.paste((200, 200, 196), mask=ImageChops.multiply(mask, cu))         # mask openings over copper: HASL
    img.paste((170, 150, 110), mask=ImageChops.subtract(mask, cu))         # openings over bare board
    silk_ok = ImageChops.subtract(silk, mask)                              # factory clips silk off openings
    img.paste((245, 245, 240), mask=silk_ok)
    d = ImageDraw.Draw(img)
    for x, y, dia in holes:
        cx, cy = px(x, y); r = dia / 2 * DPMM
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(24, 24, 24))
    d.bitmap((0, 0), L["Edge_Cuts"], fill=(230, 230, 230))
    return img


def scale_bar(img, text, mm=2.5):
    d = ImageDraw.Draw(img)
    try: f = ImageFont.truetype("DejaVuSans-Bold.ttf", 22)
    except OSError: f = ImageFont.load_default()
    w = mm * DPMM * img.info.get("zoom", 1)
    x, y = 16, img.height - 30
    label = f"{mm} mm  |  {text}"
    d.rectangle((x - 8, y - 34, x + max(w, d.textlength(label, font=f)) + 8, img.height - 6), fill=(0, 0, 0))
    d.rectangle((x, y, x + w, y + 8), fill=(255, 210, 0))
    d.text((x, y - 30), label, fill=(255, 255, 255), font=f)
    return img


def closeup(img, cx, cy, half, text, zoom=4):
    x0, y0 = px(cx - half, cy - half); x1, y1 = px(cx + half, cy + half)
    c = img.crop((round(x0), round(y0), round(x1), round(y1)))
    c = c.resize((c.width * zoom, c.height * zoom), Image.NEAREST)
    c.info["zoom"] = zoom
    return scale_bar(c, text)


def main():
    td = tempfile.mkdtemp()
    with zipfile.ZipFile(ZIP) as z: z.extractall(td)
    f = lambda n: os.path.join(td, f"stimulus_b-{n}")
    L = {n: layer_mask(f(n + ext)) for n, ext in (("F_Cu", ".gtl"), ("B_Cu", ".gbl"), ("F_Mask", ".gts"),
          ("B_Mask", ".gbs"), ("F_Silkscreen", ".gto"), ("B_Silkscreen", ".gbo"), ("Edge_Cuts", ".gm1"))}
    holes = drills(f("PTH.drl")) + drills(f("NPTH.drl"))
    top = compose(L, "F", holes); top.save(os.path.join(OUT, "fab-top.png"))
    ImageOps.mirror(compose(L, "B", holes)).save(os.path.join(OUT, "fab-bottom.png"))
    for side in ("F", "B"):
        im = Image.new("RGB", (W, H), (235, 232, 222))
        im.paste((150, 70, 20), mask=L[f"{side}_Cu"])
        d = ImageDraw.Draw(im)
        for x, y, dia in holes:
            cx, cy = px(x, y); r = dia / 2 * DPMM
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255))
        d.bitmap((0, 0), L["Edge_Cuts"], fill=(0, 0, 0))
        (im if side == "F" else ImageOps.mirror(im)).save(os.path.join(OUT, f"fab-{side}_Cu.png"))
    cu = Image.open(os.path.join(OUT, "fab-F_Cu.png"))
    # pad centres from board/stimulus_b.kicad_pcb (KiCad mm): the three HV pads PR #117 S1 measured
    for name, x, y, text in (("D4", 115.25, 91.35, "D4 pad 1 (HV 345 V) to GND pour: 2.5 mm"),
                             ("Q4", 83.5, 85.66, "Q4 pad 3 (DMPD 345 V) to GND pour: 2.5 mm"),
                             ("D6", 112.7, 72.77, "D6 pad 1 (TVM 172 V) to GND pour: 1.25 mm")):
        closeup(cu, x, y, 5, text).save(os.path.join(OUT, f"hv-gap-{name}.png"))
    closeup(top, 94.4, 103.6, 7.5, "front DANGER label, inside the edge", zoom=2).save(os.path.join(OUT, "danger-label.png"))
    print("wrote renders/B: fab-top, fab-bottom, fab-F_Cu, fab-B_Cu, hv-gap-D4/Q4/D6, danger-label (from", os.path.relpath(ZIP, STIM) + ")")


if __name__ == "__main__":
    main()
