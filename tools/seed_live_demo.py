#!/usr/bin/env python3
"""F13 (PLAN §4b, owner 2026-12-02): give the public ranch 4 paddocks, a trough in each and a looping rotation of
2 days each, so a visitor sees paddocks and the herd being moved on. Safe to re-run: paddocks are found by name,
troughs by place, and a running rotation is left alone.

Run on the box after the deploy (the owner password comes from the env file and is never printed):
  sudo bash -c 'set -a; . /etc/open-pasture/env; /opt/open-pasture/.venv/bin/python \
      /opt/open-pasture/tools/seed_live_demo.py'

The field is the live ranch's 600 x 400 m (sim/ranches/live.toml, default size) split 2 x 2 at x 300 m, y 250 m, so
the scenario's own trough at (40, 200) sits 50 m inside South-west. A water mark the engine holds becomes a trough in
the simulator (opsim run.use_map_water), so the other three paddocks get theirs from the marks this adds.
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import math
import os
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
M_PER_DEG = 6371008.8 * math.pi / 180.0  # the simulator's and firmware's projection (opsim world.to_latlon_e7)
X_SPLIT, Y_SPLIT, DAYS = 300.0, 250.0, 2.0
EDGE = 5.0  # metres in from the field's edge, as the simulator's own paddocks are


def paddocks(width: float, height: float) -> dict[str, tuple[tuple[float, float, float, float], tuple[float, float]]]:
    """{name: (box x0, y0, x1, y1 in metres, trough x, y)}, in rotation order."""
    w, e, s, n = EDGE, width - EDGE, EDGE, height - EDGE
    return {
        "South-west": ((w, s, X_SPLIT, Y_SPLIT), (40.0, 200.0)),  # the scenario's own trough
        "North-west": ((w, Y_SPLIT, X_SPLIT, n), (150.0, (Y_SPLIT + n) / 2)),
        "North-east": ((X_SPLIT, Y_SPLIT, e, n), (450.0, (Y_SPLIT + n) / 2)),
        "South-east": ((X_SPLIT, s, e, Y_SPLIT), (450.0, (s + Y_SPLIT) / 2)),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--url", default=os.environ.get("OP_URL", "https://demo.fencecraft.flyboybyte.com"))
    ap.add_argument("--ranch", default=str(ROOT / "sim/ranches/live.toml"))
    a = ap.parse_args()
    ranch = tomllib.loads(Path(a.ranch).read_text())
    pasture = ranch.get("pasture", {})
    lat0, lon0 = pasture["origin"]
    width, height = pasture.get("width", 600.0), pasture.get("height", 400.0)
    kx = M_PER_DEG * math.cos(math.radians(lat0))
    lonlat = lambda x, y: [round(lon0 + x / kx, 7), round(lat0 + y / M_PER_DEG, 7)]  # noqa: E731

    jar = http.cookiejar.CookieJar()
    web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    def call(path, body=None):
        req = urllib.request.Request(f"{a.url}/api/{path}", method="GET" if body is None else "POST",
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with web.open(req, timeout=30) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")

    code, _ = call("login", {"password": os.environ["OP_PASSWORD"]})
    assert code == 200, f"login failed ({code})"
    have = {p["name"]: p["id"] for p in call("paddocks")[1]}
    water = [(m["lon"], m["lat"]) for m in call("state")[1].get("marks", []) if m["kind"] == "water"]
    ids = []
    for name, ((x0, y0, x1, y1), (tx, ty)) in paddocks(width, height).items():
        if name not in have:
            ring = [lonlat(x0, y0), lonlat(x1, y0), lonlat(x1, y1), lonlat(x0, y1)]
            code, out = call("paddocks", {"name": name, "inclusion": ring})
            assert code in (200, 201), f"{name}: {code} {out}"
            have[name] = out["id"]
            print(f"paddock {name} added")
        ids.append(have[name])
        lon, lat = lonlat(tx, ty)
        if not any(math.hypot((lon - wl) * kx, (lat - wt) * M_PER_DEG) < 20 for wl, wt in water):
            code, out = call("marks", {"kind": "water", "name": f"{name} trough", "lon": lon, "lat": lat})
            assert code in (200, 201), f"{name} trough: {code} {out}"
            print(f"trough marked in {name}")
    rot = call("rotation")[1]
    if rot and rot.get("state") == "running":
        print("rotation already running: left alone")
        return
    code, out = call("rotation", {"steps": [{"paddock_id": i, "days": DAYS} for i in ids], "loop": True,
                                  "accept_warnings": True})
    assert code in (200, 201), f"rotation: {code} {out}"
    print(f"rotation started: {', '.join(paddocks(width, height))}, {DAYS:g} days each, looping")


if __name__ == "__main__":
    main()
