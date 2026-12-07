"""Golden fences shared with the firmware (audit finding 14): a fence drawn on the map must mean the same to the collar.

The engine's own pipeline checks and encodes each fence; shapely says how far inside or outside some points are; the C++
test (firmware/common/tests/test_fixtures.cpp) decodes the same bytes with the collar's code and must agree.

    OP_WRITE_FIXTURES=1 .venv/bin/python -m pytest tests/test_fence_fixtures.py     # after a deliberate change
"""
from __future__ import annotations

import math
import os
import random
from pathlib import Path

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from engine.fences import check
from opcodec import MT_FENCE_CHUNK, decode_fence_blob

FILE = Path(__file__).resolve().parents[1] / "firmware/common/tests/fixtures/fences.txt"


def at(lat0, lon0, x, y):
    """Roughly x m east and y m north of an origin: how someone's taps on a map would come out."""
    return [lon0 + x / (111195.0 * math.cos(math.radians(lat0))), lat0 + y / 111195.0]


def box(lat0, lon0, x0, y0, x1, y1):
    return [at(lat0, lon0, *p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def circle(lat0, lon0, r, n, cx=0.0, cy=0.0):
    return [at(lat0, lon0, cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n))
            for k in range(n)]


def cases():
    nm, au = (34.05, -106.9), (-31.9, 141.4)
    yield "square", nm, box(*nm, 0, 0, 300, 300), [], 15
    yield "l_shape_with_keep_out", nm, [at(*nm, *p) for p in ((0, 0), (400, 0), (400, 150), (150, 150), (150, 400),
                                                           (0, 400))], [box(*nm, 40, 40, 90, 90)], 10
    yield "two_km", (31.0, -100.0), box(31.0, -100.0, 0, 0, 2000, 1500), [], 50
    yield "south_east", au, [at(*au, *p) for p in ((0, 0), (250, 40), (200, 260), (-30, 220))], [], 5
    yield "largest", nm, circle(*nm, 900, 64), [circle(*nm, 40, 64, 500 * math.cos(k * math.pi / 4),
                                                       500 * math.sin(k * math.pi / 4)) for k in range(8)], 20


def build() -> str:
    lines = []
    rng = random.Random(14)
    for version, (name, _, inclusion, exclusions, zone) in enumerate(cases(), 1):
        spec, _ = check(inclusion, exclusions, zone, audio_scale_s=5, version=version, active_from=1_780_000_000)
        blob = b"".join(p[4:] for t, p in spec.downlink_frames() if t == MT_FENCE_CHUNK)
        assert decode_fence_blob(version, blob).blob() == blob
        frame = spec.frame()
        rings = [[(x / 10, y / 10) for x, y in r] for r in spec.rings_dm()]
        holes = [Polygon(r) for r in rings[1:]]
        area = Polygon(rings[0]).difference(unary_union(holes)) if holes else Polygon(rings[0])
        lines.append(f"fence {name} {version} {round(zone * 10)} {len(rings)} {blob.hex()}")
        x0, y0, x1, y1 = Polygon(rings[0]).bounds
        for _ in range(60):
            # Half the points anywhere around the fence, half close to a line, where a mistake would matter.
            if rng.random() < 0.5:
                x, y = rng.uniform(x0 - 60, x1 + 60), rng.uniform(y0 - 60, y1 + 60)
            else:
                ring = rng.choice(rings)
                i = rng.randrange(len(ring))
                (ax, ay), (bx, by), f = ring[i], ring[(i + 1) % len(ring)], rng.random()
                x, y = ax + (bx - ax) * f + rng.uniform(-8, 8), ay + (by - ay) * f + rng.uniform(-8, 8)
            lat, lon = frame.to_global(x, y)
            lx, ly = frame.to_local(lat, lon)
            d = area.boundary.distance(Point(lx, ly))
            lines.append(f"pt {lat} {lon} {d if area.contains(Point(lx, ly)) else -d:.3f}")
    return "\n".join(lines) + "\n"


def test_fixtures_match_the_engine():
    made = build()
    if os.environ.get("OP_WRITE_FIXTURES"):
        FILE.write_text(made)
    assert FILE.read_text() == made, "the engine now encodes fences differently: check why, then rewrite the fixtures"


def test_malformed_fence_blob_raises_value_error():
    """O65 (lab fuzz, 2026-12-07): a blob with no rings raised a bare IndexError; a short one a struct.error."""
    import struct

    import pytest

    for blob in (bytes.fromhex("2cae77bc6c32e66698c25ee0e20a00"), b"", b"\x01\x02", struct.pack("<IiiHB", 0, 0, 0, 10, 1)):
        with pytest.raises(ValueError):
            decode_fence_blob(1, blob)
