"""Paddocks from a file (decision #141, OpenPasture parity): a Google Earth KML or KMZ, or GeoJSON. Ranchers often
have their pastures drawn already; this turns each polygon into a paddock draft instead of drawing it again.

The preview reads the file and checks every polygon by the same rules as a drawn paddock (paddocks.check). Nothing is
stored until the owner picks which to keep (`commit`). The collar takes at most MAX_VERTS corners per outline and
MAX_EXCL keep-outs, so a finer outline is simplified in metres (the smallest tolerance that fits) and the preview says
how far the simplified line moved and how much the area changed. Holes in a polygon become keep-outs.
"""
from __future__ import annotations

import io
import json
import math
import re
import zipfile
from xml.etree import ElementTree

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import Polygon
from shapely.validation import make_valid

from opcodec import MAX_EXCL, MAX_VERTS

from . import fences, paddocks
from .paddocks import MAX_PADDOCKS, PaddockIn

MAX_FILE = 10 * 1024 * 1024        # bytes uploaded
MAX_UNZIPPED = 30 * 1024 * 1024    # bytes of KML inside a KMZ (a zip bomb stops here)
MAX_SHAPES = 200                   # polygons read from one file
EARTH_M = 6_371_000.0


class ImportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paddocks: list[PaddockIn] = Field(min_length=1, max_length=MAX_PADDOCKS)


# ---- reading the file ----

def _local(rings_ll):
    """Rings in metres on a flat frame through their middle: close enough to simplify a paddock-sized shape."""
    pts = [p for r in rings_ll for p in r]
    lon0 = sum(p[0] for p in pts) / len(pts)
    lat0 = sum(p[1] for p in pts) / len(pts)
    kx = math.radians(1) * EARTH_M * math.cos(math.radians(lat0))
    ky = math.radians(1) * EARTH_M
    fwd = lambda r: [((lon - lon0) * kx, (lat - lat0) * ky) for lon, lat in r]
    back = lambda r: [[round(x / kx + lon0, 7), round(y / ky + lat0, 7)] for x, y in r]
    return fwd, back


def _clean(ring) -> list[tuple[float, float]]:
    out = []
    for p in ring:
        try:
            lon, lat = float(p[0]), float(p[1])
        except (TypeError, ValueError, IndexError):
            continue
        if math.isfinite(lon) and math.isfinite(lat) and (not out or out[-1] != (lon, lat)):
            out.append((lon, lat))
    if len(out) > 1 and out[0] == out[-1]:
        out.pop()
    return out


def _kml_coords(text: str | None):
    out = []
    for tup in (text or "").split():
        parts = tup.split(",")
        if len(parts) >= 2:
            out.append((parts[0], parts[1]))
    return out


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _kml(data: bytes) -> list[dict]:
    if b"<!ENTITY" in data[:4096].upper() or b"<!DOCTYPE" in data[:4096].upper():
        raise HTTPException(422, "this KML declares entities: export it again from Google Earth")
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError as e:
        raise HTTPException(422, f"not a readable KML file ({e})") from None
    shapes = []

    def walk(node, name):
        tag = _local_name(node.tag)
        if tag == "Placemark":
            name = next((c.text for c in node if _local_name(c.tag) == "name" and c.text), name)
        if tag == "Polygon":
            outer, holes = [], []
            for part in node:
                which = _local_name(part.tag)
                coords = [c for c in part.iter() if _local_name(c.tag) == "coordinates"]
                if not coords:
                    continue
                ring = _kml_coords(coords[0].text)
                if which == "outerBoundaryIs":
                    outer = ring
                elif which == "innerBoundaryIs":
                    holes.append(ring)
            if outer:
                shapes.append({"name": name, "rings": [outer] + holes})
            return
        for child in node:
            walk(child, name)

    walk(root, None)
    return shapes


def _kmz(data: bytes) -> list[dict]:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise HTTPException(422, "not a readable KMZ file") from None
    kmls = [i for i in z.infolist() if i.filename.lower().endswith(".kml")]
    if not kmls:
        raise HTTPException(422, "this KMZ holds no KML")
    main = next((i for i in kmls if i.filename.lower() == "doc.kml"), kmls[0])
    if main.file_size > MAX_UNZIPPED:
        raise HTTPException(413, "the KML inside this KMZ is too large")
    with z.open(main) as f:
        body = f.read(MAX_UNZIPPED + 1)
    if len(body) > MAX_UNZIPPED:
        raise HTTPException(413, "the KML inside this KMZ is too large")
    return _kml(body)


def _geojson(data: bytes) -> list[dict]:
    try:
        doc = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise HTTPException(422, f"not a readable GeoJSON file ({e})") from None
    shapes = []

    def name_of(props):
        if not isinstance(props, dict):
            return None
        for k in ("name", "Name", "NAME", "title", "label", "pasture", "Pasture", "PASTURE", "paddock", "Paddock"):
            if isinstance(props.get(k), (str, int, float)) and str(props[k]).strip():
                return str(props[k]).strip()
        return None

    def geom(g, name):
        if not isinstance(g, dict):
            return
        t = g.get("type")
        if t == "Polygon":
            rings = g.get("coordinates") or []
            if rings:
                shapes.append({"name": name, "rings": rings})
        elif t == "MultiPolygon":
            for i, poly in enumerate(g.get("coordinates") or []):
                if poly:
                    shapes.append({"name": f"{name} {i + 1}" if name else None, "rings": poly})
        elif t == "GeometryCollection":
            for sub in g.get("geometries") or []:
                geom(sub, name)

    def node(n):
        if not isinstance(n, dict):
            return
        t = n.get("type")
        if t == "FeatureCollection":
            for f in n.get("features") or []:
                node(f)
        elif t == "Feature":
            geom(n.get("geometry"), name_of(n.get("properties")))
        else:
            geom(n, None)

    node(doc)
    return shapes


def read(data: bytes) -> list[dict]:
    """[{"name", "rings": [[lon, lat], ...]}] from KML, KMZ or GeoJSON bytes, sniffed from the content."""
    if len(data) > MAX_FILE:
        raise HTTPException(413, f"files up to {MAX_FILE // (1024 * 1024)} MB")
    head = data.lstrip()[:64]
    if data[:2] == b"PK":
        shapes = _kmz(data)
    elif head[:1] in (b"{", b"["):
        shapes = _geojson(data)
    elif head[:1] == b"<" or head[:3] == b"\xef\xbb\xbf":
        shapes = _kml(data.lstrip(b"\xef\xbb\xbf"))
    else:
        raise HTTPException(422, "use a KML or KMZ (Google Earth) or a GeoJSON file")
    if not shapes:
        raise HTTPException(422, "no polygons in this file: lines and points can't become paddocks")
    if len(shapes) > MAX_SHAPES:
        raise HTTPException(422, f"this file has {len(shapes)} polygons; import at most {MAX_SHAPES} at a time")
    return shapes


# ---- fitting each shape to the collar ----

def _simplify(ring_m: list, limit: int) -> tuple[list, float]:
    """The ring with at most `limit` corners, by the smallest tolerance (metres) that gets there."""
    if len(ring_m) <= limit:
        return ring_m, 0.0
    poly = Polygon(ring_m)
    lo, hi = 0.0, 1.0
    while len(Polygon(poly.exterior.simplify(hi, preserve_topology=True)).exterior.coords) - 1 > limit and hi < 1e5:
        hi *= 2
    for _ in range(30):
        mid = (lo + hi) / 2
        if len(poly.exterior.simplify(mid, preserve_topology=True).coords) - 1 > limit:
            lo = mid
        else:
            hi = mid
    coords = list(poly.exterior.simplify(hi, preserve_topology=True).coords)[:-1]
    return coords, hi


def fit(shape: dict) -> dict:
    """One file polygon as paddock rings within the collar's limits, with what was changed to get there."""
    rings = [r for r in (_clean(r) for r in shape["rings"]) if len(r) >= 3]
    notes = []
    if not rings:
        return {"rings": None, "notes": ["fewer than 3 usable corners"]}
    fwd, back = _local(rings)
    outer_m = fwd(rings[0])
    before = Polygon(outer_m)
    if not before.is_valid:
        fixed = make_valid(before)
        polys = [g for g in getattr(fixed, "geoms", [fixed]) if g.geom_type == "Polygon"]
        if not polys:
            return {"rings": None, "notes": ["the outline crosses itself"]}
        outer_m = list(max(polys, key=lambda g: g.area).exterior.coords)[:-1]
        notes.append("the outline crossed itself: kept its largest part")
        before = Polygon(outer_m)
    holes_m = [fwd(r) for r in rings[1:]]
    if len(holes_m) > MAX_EXCL:
        holes_m = sorted(holes_m, key=lambda r: Polygon(r).area, reverse=True)
        notes.append(f"{len(holes_m) - MAX_EXCL} smallest of {len(holes_m)} holes left out (a fence holds {MAX_EXCL} keep-outs)")
        holes_m = holes_m[:MAX_EXCL]
    n0 = len(outer_m)
    outer_s, tol = _simplify(outer_m, MAX_VERTS)
    if tol:
        after = Polygon(outer_s)
        change = (after.area - before.area) / before.area * 100 if before.area else 0
        notes.append(f"simplified from {n0} to {len(outer_s)} corners: the line moves up to {tol:.1f} m, "
                     f"area {change:+.1f} %")
    holes_s = []
    for h in holes_m:
        hs, t = _simplify(h, MAX_VERTS)
        holes_s.append(hs)
        if t:
            notes.append(f"a keep-out simplified to {len(hs)} corners (up to {t:.1f} m)")
    area_m2 = before.area - sum(Polygon(h).area for h in holes_m)
    return {"rings": [back(outer_s)] + [back(h) for h in holes_s], "notes": notes, "file_acres": area_m2 / 4046.86}


def preview(conn, data: bytes) -> dict:
    """Every polygon in the file, fitted and checked, with a unique suggested name. Stores nothing."""
    shapes = read(data)
    taken = {r["name"].lower() for r in conn.execute("SELECT name FROM paddock WHERE NOT archived")}
    out = []
    for i, s in enumerate(shapes, 1):
        base = re.sub(r"\s+", " ", (s["name"] or f"Imported {i}")).strip()[:56] or f"Imported {i}"
        name, k = base, 2
        while name.lower() in taken:
            name, k = f"{base} ({k})", k + 1
        taken.add(name.lower())
        f = fit(s)
        item = {"index": i - 1, "name": name, "file_name": s["name"], "notes": f["notes"], "inclusion": None,
                "exclusions": [], "errors": [], "warnings": [], "size": None}
        if f["rings"] is None:
            item["errors"] = f["notes"]
            item["notes"] = []
        else:
            item["inclusion"], item["exclusions"] = f["rings"][0], f["rings"][1:]
            try:
                _, item["warnings"] = paddocks.check(conn, paddocks.PaddockIn(
                    name=name, inclusion=item["inclusion"], exclusions=item["exclusions"]))
            except fences.Invalid as e:
                item["errors"] = e.errors
            item["size"] = fences.measure(item["inclusion"], item["exclusions"])
        out.append(item)
    room = paddocks.MAX_PADDOCKS - conn.execute("SELECT count(*) AS n FROM paddock WHERE NOT archived").fetchone()["n"]
    return {"shapes": out, "room": room}


def commit(conn, body: ImportIn) -> list[dict]:
    """Save the chosen paddocks together: all of them, or none if one fails its check."""
    saved = []
    for p in body.paddocks:
        try:
            saved.append(paddocks.add(conn, p))
        except fences.Invalid as e:
            raise HTTPException(422, f"{p.name}: {'; '.join(e.errors)}") from None
        except HTTPException as e:
            raise HTTPException(e.status_code, f"{p.name}: {e.detail}") from None
    return saved
