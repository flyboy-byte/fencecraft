"""Paddocks from a file (decision #141): KML, KMZ or GeoJSON polygons become paddocks the owner picks."""
from __future__ import annotations

import io
import json
import math
import zipfile

from conftest import fresh_db, postgres  # noqa: F401
from test_engine import app, login  # noqa: F401
from test_herd_move import LAT, LON, box

from engine import importer
from opcodec import MAX_VERTS


def kml(*placemarks: str) -> bytes:
    return ('<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
            + "".join(placemarks) + "</Document></kml>").encode()


def placemark(name: str, outer, *holes) -> str:
    ring = lambda r: " ".join(f"{lon},{lat},0" for lon, lat in r + r[:1])
    inner = "".join(f"<innerBoundaryIs><LinearRing><coordinates>{ring(h)}</coordinates></LinearRing></innerBoundaryIs>"
                    for h in holes)
    return (f"<Placemark><name>{name}</name><Polygon><outerBoundaryIs><LinearRing><coordinates>{ring(outer)}"
            f"</coordinates></LinearRing></outerBoundaryIs>{inner}</Polygon></Placemark>")


def circle(n: int, r_deg=.0015, cx=.0015, cy=.0015):
    return [[LON + cx + r_deg * math.cos(2 * math.pi * i / n) / math.cos(math.radians(LAT)),
             LAT + cy + r_deg * math.sin(2 * math.pi * i / n)] for i in range(n)]


def preview(app, h, data: bytes):
    return app.post("/api/paddocks/import/preview", content=data,
                    headers={**h, "Content-Type": "application/octet-stream"})


def test_a_google_earth_kml_previews_each_named_polygon_and_saves_only_the_chosen(app):
    h = login(app)
    hole = [[LON + .001, LAT + .001], [LON + .002, LAT + .001], [LON + .002, LAT + .002], [LON + .001, LAT + .002]]
    data = kml(placemark("North trap", box(0, .003), hole), placemark("Creek", box(.004, .007)),
               placemark("Sliver", box(.008, .00805)))
    r = preview(app, h, data)
    assert r.status_code == 200, r.text
    shapes = r.json()["shapes"]
    assert [s["name"] for s in shapes] == ["North trap", "Creek", "Sliver"]
    assert len(shapes[0]["exclusions"]) == 1 and not shapes[0]["errors"]  # the hole is a keep-out
    assert shapes[0]["size"]["area_m2"] > 0
    assert "too narrow" in shapes[2]["errors"][0]
    assert app.get("/api/paddocks", headers=h).json() == []  # a preview stores nothing
    keep = [{"name": s["name"], "inclusion": s["inclusion"], "exclusions": s["exclusions"]} for s in shapes[:2]]
    saved = app.post("/api/paddocks/import", json={"paddocks": keep}, headers=h)
    assert saved.status_code == 201, saved.text
    assert sorted(p["name"] for p in app.get("/api/paddocks", headers=h).json()) == ["Creek", "North trap"]
    # Importing the same file again suggests names that don't clash.
    again = preview(app, h, data).json()["shapes"]
    assert [s["name"] for s in again[:2]] == ["North trap (2)", "Creek (2)"]


def test_a_fine_outline_is_simplified_to_what_a_collar_holds_and_says_how_much(app):
    h = login(app)
    [s] = preview(app, h, kml(placemark("Round", circle(300)))).json()["shapes"]
    assert not s["errors"] and len(s["inclusion"]) <= MAX_VERTS
    assert any("simplified from 300 to" in n for n in s["notes"])
    assert app.post("/api/paddocks/import", json={"paddocks": [
        {"name": s["name"], "inclusion": s["inclusion"]}]}, headers=h).status_code == 201


def test_kmz_and_geojson_multipolygons_are_read(app):
    h = login(app)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("doc.kml", kml(placemark("Zipped", box(0, .003))))
    assert [s["name"] for s in preview(app, h, buf.getvalue()).json()["shapes"]] == ["Zipped"]
    gj = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"NAME": "Pair"},
         "geometry": {"type": "MultiPolygon", "coordinates": [[box(0, .003) + box(0, .003)[:1]], [box(.004, .007)]]}},
        {"type": "Feature", "properties": {}, "geometry": {"type": "Point", "coordinates": [LON, LAT]}}]}
    shapes = preview(app, h, json.dumps(gj).encode()).json()["shapes"]
    assert [s["name"] for s in shapes] == ["Pair 1", "Pair 2"] and not any(s["errors"] for s in shapes)


def test_one_bad_paddock_saves_none_of_the_batch(app):
    h = login(app)
    r = app.post("/api/paddocks/import", json={"paddocks": [
        {"name": "Good", "inclusion": box(0, .003)}, {"name": "Thin", "inclusion": box(.004, .00405)}]}, headers=h)
    assert r.status_code == 422 and r.json()["detail"].startswith("Thin:")
    assert app.get("/api/paddocks", headers=h).json() == []


def test_files_that_are_not_paddocks_are_refused_plainly(app):
    h = login(app)
    assert preview(app, h, b"hello").status_code == 422
    lines = kml("<Placemark><name>Road</name><LineString><coordinates>1,2 3,4</coordinates></LineString></Placemark>")
    r = preview(app, h, lines)
    assert r.status_code == 422 and "no polygons" in r.json()["detail"]
    bomb = b'<?xml version="1.0"?><!DOCTYPE k [<!ENTITY a "aaaa">]><kml>&a;</kml>'
    assert preview(app, h, bomb).status_code == 422
    assert preview(app, h, b"{" + b" " * (importer.MAX_FILE + 1)).status_code == 413
    # Visitors without the password can't import.
    assert app.post("/api/paddocks/import/preview", content=kml(placemark("X", box(0, .003)))).status_code == 401


def test_a_self_crossing_outline_keeps_its_largest_part():
    bowtie = [[0, 0], [2, 2], [2, 0], [0, 2]]
    f = importer.fit({"name": "x", "rings": [[[LON + x * .001, LAT + y * .001] for x, y in bowtie]]})
    assert f["rings"] and "crossed itself" in f["notes"][0]
