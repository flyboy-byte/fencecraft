"""Preview grazing layouts inside one saved, physically accessible pasture: equal-area strips on two axes, and wedges
around one trough (each wedge takes in a shared circle round the water, so every paddock reaches it; only one paddock
is grazed at a time, so the overlap there is never two fences at once)."""
import hashlib
import json
import math

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient

from . import fences, marks, moves, paddocks, strips


class PlanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    days: int = Field(ge=1, le=365)
    rest: int = Field(ge=1, le=365)
    lanes: bool = False
    prefix: str = Field(default="", max_length=50)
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


def _sectors(area, count, centre):
    """Equal-area wedges of `area` round `centre`, before adding a shared hub. Cuts are rays from the centre."""
    cx, cy = centre
    far = 4 * max(area.bounds[2] - area.bounds[0], area.bounds[3] - area.bounds[1]) + 1

    def sector(a, b):
        steps = max(2, int((b - a) / 0.1) + 1)
        return Polygon([(cx, cy)] + [(cx + far * math.cos(a + (b - a) * k / steps),
                                       cy + far * math.sin(a + (b - a) * k / steps)) for k in range(steps + 1)])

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
        yield area.intersection(sector(a0, stop))
        a0 = stop


def _wedges(sectors, hub):
    for sector in sectors:
        part = sector.union(hub)
        if not isinstance(part, Polygon) or part.is_empty:
            raise fences.Invalid(["a wedge would be in pieces round the water. Split the pasture first"])
        yield orient(part.simplify(0.05))


def _water_inside(spec, points, area=None):
    # Use the collar's rounded geometry, including holes. Match the width margin in fences.check.
    area = moves.rounded_area(spec) if area is None else area
    interior = area.buffer(-(spec.zone_width_m + 2.5))
    frame = spec.frame()
    return any(interior.contains(Point(frame.to_local(lat * 1e7, lon * 1e7))) for lon, lat in points)


# OW-5: leave 110 m between warning zones. Do not shrink the lane to fit a small pasture.
LANE_PAD_M = 55.0


def _lane_layout(area, strips_in, axis, point, half):
    # Stop at the inner edges of the two end strips. Each already reaches its own
    # end of the pasture. Extend only as needed to leave room around the trough.
    along, across = point[axis], point[1 - axis]
    start = min(strips_in[0].bounds[axis + 2], along - half)
    end = max(strips_in[-1].bounds[axis], along + half)
    low, high = across - half, across + half
    lane = box(start, low, end, high) if axis == 0 else box(low, start, high, end)
    # Clipping could pinch the corridor or strand the trough behind a keep-out.
    if not area.covers(lane) or lane.area > area.area * 0.1:
        raise fences.Invalid(["no continuous lane within the shared area limit"])
    parts = []
    for strip in strips_in:
        part = strip.union(lane)
        if not isinstance(part, Polygon) or strip.difference(lane).area < 1:
            raise fences.Invalid(["the water lane misses or consumes a strip"])
        parts.append(orient(part))
    return parts, lane


def _edge_pct(area, zone):
    """Share of usable ground within two warning widths of a boundary, including keep-outs."""
    core = area.buffer(-2 * zone)
    return round(100 * (1 - core.area / area.area), 1)


def _cells(row, parts, label, points, back, audio, land, body, count, *, hub=None, shared=None, lane_width=None):
    cells, warnings, dry = [], [], []
    prefix = body.prefix.strip() or row["name"][:50]
    for i, part in enumerate(parts, 1):
        rings = [[back(p) for p in list(r.coords)[:-1]] for r in [part.exterior, *part.interiors]]
        if len(rings) > paddocks.MAX_EXCL + 1:
            raise fences.Invalid(["too many keep-outs"])
        spec, notes = fences.check(rings[0], rings[1:], row["zone_width_m"], audio, land=land)
        if cells:
            opened = moves.join(cells[-1]["rings"], rings, None)
            fences.check(opened[0], opened[1:], row["zone_width_m"], audio, land=land)
        area = moves.rounded_area(spec)
        moves.check_arrival_area(area, spec.zone_width_m)
        if not _water_inside(spec, points, area):
            dry.append(i)
        exclusive = part if shared is None else part.difference(shared)
        if exclusive.is_empty:
            raise fences.Invalid(["no exclusive grazing area remains"])
        cells.append(dict(name=f"{prefix} {i}", rings=rings, label_at=back(exclusive.representative_point().coords[0]),
                          edge_pct=_edge_pct(area, spec.zone_width_m),
                          acres=round(part.area / 4046.86, 2), exclusive_acres=round(exclusive.area / 4046.86, 2)))
        warnings.extend(f"{i}. {note}" for note in notes)
    draft = dict(label=label, cells=cells, warnings=warnings, dry=dry, water=points,
                 days=body.days, rest=(count - 1) * body.days, zone=row["zone_width_m"], source=row["id"])
    # Each stay lasts the same number of days, regardless of acreage.
    draft["edge_pct"] = round(sum(c["edge_pct"] for c in cells) / len(cells), 1)
    if shared is not None:
        draft["shared"] = [back(p) for p in list(shared.exterior.coords)[:-1]]
        draft["shared_acres"] = round(shared.area / 4046.86, 2)
    if lane_width:
        draft["lane_width_m"] = lane_width
    if hub:
        draft["hub"] = hub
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
    for label, parts in layouts:
        try:
            drafts.append(_cells(row, parts(), label, points, back, audio, land, body, count))
        except fences.Invalid as err:
            problems.append(f"{label}: {err}")
    if points:
        # Bound the search on small hosts. Reuse each trough's equal-area cuts across radii.
        zone = row["zone_width_m"]
        centres = sorted({tuple(p) for p in points}, key=lambda p: (Point(to(p)).distance(area.centroid), p))
        eligible = [p for p in centres if Point(to(p)).distance(area.boundary) > zone + 2.5]
        best = None
        reason = "no trough has room for a shared hub clear of the boundary and keep-outs"
        for point in eligible[:3]:
            centre = Point(to(point))
            limit = min(centre.distance(area.boundary), math.sqrt(area.area * 0.10 / math.pi))
            sectors = None
            for factor in (1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4):
                radius = (zone + HUB_PAD_M) * factor
                if radius > limit or (best and radius >= best["hub"]["radius_m"]):
                    break
                if sectors is None:
                    sectors = list(_sectors(area, count, to(point)))
                try:
                    hub = centre.buffer(radius, 8)
                    candidate = _cells(row, _wedges(sectors, hub), "Around the water",
                                       points, back, audio, land, body, count,
                                       hub=dict(point=list(point), radius_m=radius), shared=hub)
                except fences.Invalid as err:
                    reason = str(err)
                    continue
                if not candidate["dry"]:
                    best = candidate
                    break
        if best:
            drafts.append(best)
        else:
            problems.append(f"Around the water: {reason}")
        if body.lanes:
            half = zone + LANE_PAD_M
            for axis, (label, parts) in enumerate(layouts):
                if any(d["label"] == label and not d["dry"] for d in drafts):
                    continue
                options = []
                try:
                    strips_in = list(parts())
                except fences.Invalid:
                    continue
                for point in eligible[:3]:
                    try:
                        shapes, lane = _lane_layout(area, strips_in, axis, to(point), half)
                        option = _cells(row, shapes, label + " with water lane", points, back,
                                        audio, land, body, count, shared=lane, lane_width=2 * half)
                        if not option["dry"]:
                            options.append(option)
                    except fences.Invalid:
                        continue
                if options:
                    drafts.append(min(options, key=_rank))
                else:
                    problems.append(f"{label}: no {2 * half:g} m wide lane to water passed the fence checks "
                                    "within 10% of the pasture. Try fewer stays or mark another trough.")
    return dict(drafts=sorted(drafts, key=_rank), problems=problems, outline=row["rings"])


def _rank(draft):
    # A shared lane last among those with water: in four-day simulated stays herds lived on the lane and barely grazed the
    # new paddock (OW-5 piece 4, 2026-12-24).
    return len(draft["dry"]), "lane_width_m" in draft, draft["edge_pct"], len(draft["warnings"]), draft.get("shared_acres", 0)


def crossing_lines(row, barriers):
    # Ignore only the rounding sliver from a seven-decimal split along this same line.
    to, _ = strips._frame(row["rings"])
    interior = strips._paddock_area(row["rings"], to).buffer(-0.02)
    return [b for b in barriers if LineString([to(p) for p in b["line"]]).intersects(interior)]


def plan(conn, pid, body):
    if body.approve:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (paddocks.LOCK,))
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (marks.LOCK,))
        conn.execute("LOCK TABLE mark IN SHARE MODE")  # keep water stable through the save
    row = paddocks.get(conn, pid)
    blocked = crossing_lines(row, marks.barriers(conn))
    if blocked:
        if body.approve:
            raise HTTPException(409, "A physical fence crosses this pasture. Preview again before saving.")
        return dict(drafts=[], barriers=blocked, problems=[
            "Physical fencing crosses this pasture. Check the map and split it first. A gate mark does not open a route."])
    result = preview(row, body, marks.waters(conn), fences.audio_scale(conn), marks.land(conn))
    if result["drafts"]:
        # Every option has the same names. Check them again under the paddock lock on approval.
        names = [c["name"] for c in result["drafts"][0]["cells"]]
        active = conn.execute(
            "SELECT name, lower(name) IN (SELECT lower(x) FROM unnest(%s::text[]) AS x) AS taken "
            "FROM paddock WHERE NOT archived ORDER BY id", (names,)).fetchall()
        free = paddocks.MAX_PADDOCKS - len(active)
        conflict = next((r["name"] for r in active if r["taken"]), None)
        if free < len(names):
            result["save_problem"] = f"This plan needs {len(names)} new paddocks. Only {free} spaces remain."
        elif conflict:
            result["save_problem"] = f"Already saved a paddock called {conflict}. Choose a different prefix."
    if not body.approve:
        return result
    draft = next((d for d in result["drafts"] if d["key"] == body.approve), None)
    if not draft:
        raise HTTPException(409, "The draft changed. Preview it again before saving.")
    if draft["dry"]:
        raise fences.Invalid(["Every paddock needs water clear of its warning zone plus 2.5 m. Check the water marks."])
    if result.get("save_problem"):
        raise fences.Invalid([result["save_problem"]])
    steps = []
    for cell in draft["cells"]:
        rings = cell["rings"]
        saved = paddocks.add(conn, paddocks.PaddockIn(name=cell["name"], inclusion=rings[0],
                             exclusions=rings[1:], zone_width_m=draft["zone"]))
        steps.append(dict(paddock_id=saved["id"], days=body.days))
    return dict(steps=steps, loop=False)
