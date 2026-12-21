"""Preview grazing layouts inside one saved, physically accessible pasture: equal-area strips on two axes, and wedges
around one trough (each wedge takes in a shared circle round the water, so every paddock reaches it; only one paddock
is grazed at a time, so the overlap there is never two fences at once)."""
import hashlib
import json
import math

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient

from . import fences, marks, moves, paddocks, strips


class PlanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    days: int = Field(ge=1, le=365)
    rest: int = Field(ge=1, le=365)
    approve: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")


def pieces(area, count, axis):
    """Bisect cumulative area. One shared cut per boundary, including around holes."""
    x, y, right, top = area.bounds
    low, high = (x, right) if axis == 0 else (y, top)

    def band(a, b):
        return box(a, y - 1, b, top + 1) if axis == 0 else box(x - 1, a, right + 1, b)

    start = low - 1
    for i in range(1, count + 1):
        stop = high + 1
        if i < count:
            a, b = low, high
            for _ in range(30):
                mid = (a + b) / 2
                if area.intersection(band(low - 1, mid)).area < area.area * i / count:
                    a = mid
                else:
                    b = mid
            stop = (a + b) / 2
        part = area.intersection(band(start, stop))
        if not isinstance(part, Polygon) or part.is_empty:
            raise fences.Invalid(["a cut disconnects grazing ground. Split the pasture first"])
        yield orient(part)
        start = stop


# The shared ground round the trough in the wedge layout: the warning zone plus this much, so a cow at the water is
# never in her warning zone (PROPOSED, Claude 2026-12-21; ranchers call it the hub or sacrifice area).
HUB_PAD_M = 20.0


def wedges(area, count, centre, hub_m):
    """Equal-area wedges of `area` round `centre`, each with the hub circle added. Cuts are rays from the centre."""
    cx, cy = centre
    far = 4 * max(area.bounds[2] - area.bounds[0], area.bounds[3] - area.bounds[1]) + 1

    def sector(a, b):
        steps = max(2, int((b - a) / 0.1) + 1)
        return Polygon([(cx, cy)] + [(cx + far * math.cos(a + (b - a) * k / steps),
                                       cy + far * math.sin(a + (b - a) * k / steps)) for k in range(steps + 1)])

    hub = Point(cx, cy).buffer(hub_m, 8).intersection(area)
    start = math.atan2(area.centroid.y - cy, area.centroid.x - cx) + math.pi  # first cut away from the bulk
    a0 = start
    for i in range(1, count + 1):
        stop = start + 2 * math.pi
        if i < count:
            lo, hi = a0, start + 2 * math.pi
            for _ in range(40):
                mid = (lo + hi) / 2
                if area.intersection(sector(start, mid)).area < area.area * i / count:
                    lo = mid
                else:
                    hi = mid
            stop = (lo + hi) / 2
        part = area.intersection(sector(a0, stop)).union(hub)
        if not isinstance(part, Polygon) or part.is_empty:
            raise fences.Invalid(["a wedge would be in pieces round the water. Split the pasture first"])
        yield orient(part.simplify(0.05))
        a0 = stop


def _cells(row, parts, label, points, to, back, audio, land, body, count):
    cells, warnings, dry = [], [], []
    for i, part in enumerate(parts, 1):
        rings = [[back(p) for p in list(r.coords)[:-1]] for r in [part.exterior, *part.interiors]]
        if len(rings) > paddocks.MAX_EXCL + 1:
            raise fences.Invalid(["too many keep-outs"])
        _, notes = fences.check(rings[0], rings[1:], row["zone_width_m"], audio, land=land)
        if cells:
            moves.join(cells[-1]["rings"], rings, None)
        if not any(part.buffer(-0.15).contains(Point(to(p))) for p in points):
            dry.append(i)
        cells.append(dict(name=f"{row['name'][:50]} {i}", rings=rings, label_at=back(part.representative_point().coords[0]),
                          acres=round(part.area / 4046.86, 2)))
        warnings.extend(f"{i}. {note}" for note in notes)
    draft = dict(label=label, cells=cells, warnings=warnings, dry=dry, water=points,
                 days=body.days, rest=(count - 1) * body.days, zone=row["zone_width_m"], source=row["id"])
    draft["key"] = hashlib.sha256(json.dumps(draft, sort_keys=True).encode()).hexdigest()
    return draft


def preview(row, body, water, audio, land):
    count = math.ceil(body.rest / body.days) + 1
    if count > 24:
        raise fences.Invalid(["This draft needs over 24 paddocks. Increase days per stay or shorten the rest target."])
    to, back = strips._frame(row["rings"])
    area = strips._paddock_area(row["rings"], to)
    points = [[w["lon"], w["lat"]] for w in water if area.covers(Point(to([w["lon"], w["lat"]])))]
    points.sort()
    drafts, problems = [], []
    layouts = [(label, lambda axis=axis: pieces(area, count, axis))
               for axis, label in enumerate(["West to east", "South to north"])]
    if points:  # wedges round the trough nearest the middle of the pasture
        hub_at = min(points, key=lambda p: Point(to(p)).distance(area.centroid))
        layouts.append(("Around the water", lambda: wedges(area, count, to(hub_at), row["zone_width_m"] + HUB_PAD_M)))
    for label, parts in layouts:
        try:
            drafts.append(_cells(row, parts(), label, points, to, back, audio, land, body, count))
        except fences.Invalid as err:
            problems.append(f"{label}: {err}")
    return dict(drafts=sorted(drafts, key=lambda d: (len(d["dry"]), len(d["warnings"]))), problems=problems)


def plan(conn, pid, body):
    if body.approve:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (paddocks.LOCK,))
        conn.execute("LOCK TABLE mark IN SHARE MODE")  # keep water stable through the save
    row = paddocks.get(conn, pid)
    result = preview(row, body, marks.waters(conn), fences.audio_scale(conn), marks.land(conn))
    if not body.approve:
        return result
    draft = next((d for d in result["drafts"] if d["key"] == body.approve), None)
    if not draft:
        raise HTTPException(409, "The draft changed. Preview it again before saving.")
    if draft["dry"]:
        raise fences.Invalid(["Every proposed paddock needs water inside. Check the marked water points."])
    steps = []
    for cell in draft["cells"]:
        rings = cell["rings"]
        saved = paddocks.add(conn, paddocks.PaddockIn(name=cell["name"], inclusion=rings[0],
                             exclusions=rings[1:], zone_width_m=draft["zone"]))
        steps.append(dict(paddock_id=saved["id"], days=body.days))
    return dict(steps=steps, loop=False)
