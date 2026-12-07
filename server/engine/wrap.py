"""Move system v8, the wrapping fence (owner, 2026-12-07: "needs to be more dynamic, shrinking in more areas"; the
shape is PROPOSED, Claude). A trial, private ranches only, until it beats v6 on the same herds.

v6 closes one straight line behind the rearmost cow. v8 keeps, for each cow, room around where she is and could be,
and a way from there to the new paddock (and to the old water while that is held). Everything no cow needs closes: the
back, the empty sides, the corners. The fence only ever shrinks. The idea of a back edge that follows the animals is
also how openpasture sweeps a herd; this is our own code.

Each smaller fence goes out with the opened ground as its outer ring (owner, 2026-12-07: a cow that gets out must
still be inside the larger fence): through the moving line her collar holds her on the outer ring, without waiting for
the radio, so a slow cow is never fenceless and no longer stops the move.

Nothing here cues a cow or sends her anywhere (#97). The holds, the give-up and the collar's pulse rules are the
guided move's own (guide.py).
"""
from __future__ import annotations

from shapely.geometry import MultiPoint, Point, Polygon
from shapely.ops import unary_union

from . import alerts, guide

MIN_GAIN_M2 = 2000.0    # a step must close at least this much ground (or 3 % of the fence, up to 2 ha)
SMOOTH_M = 2.0          # the kept ground is grown by this before its corners are thinned


def _room(point, radius: float):
    return point.buffer(radius, quad_segs=3)


def kept(plan: dict, cows: list[dict], trend: dict, now: int, interval: int, zone: float, held: bool):
    """The ground the herd still needs, as one polygon inside the current fence (None if it would come apart)."""
    to, _ = guide._frame(*plan["origin"])
    area, dest = guide._poly(plan["opened_rings"], to), guide._poly(plan["destination"], to)
    current = guide._poly(plan.get("wrap_rings") or plan["opened_rings"], to)
    way = guide.way(plan)
    radius = zone + guide.BACK_MARGIN_M
    waters = [Point(w) for w in plan.get("waters_xy", [])]
    old_water = [w for w in waters if area.covers(w) and not dest.covers(w)] if held else []
    parts = [dest]
    for c in cows:
        x, y = to((c["lon"], c["lat"]))
        _, _, vx, vy = trend[c["id"]]
        age = max(0, now - c["last_fix"])
        late = guide.SPREAD_MPS * max(0, age - interval - 60)
        mine = _room(MultiPoint([(x, y), (x + vx * (age + interval), y + vy * (age + interval))]).convex_hull,
                     radius + late)
        at = way.along(x, y)
        stops = [mine] + [_room(Point(p), radius) for p in way.pts[1:-1] if way.along(*p) > at] + [dest]
        parts += [unary_union([a, b]).convex_hull for a, b in zip(stops, stops[1:])]
        parts += [unary_union([mine, _room(w, radius)]).convex_hull for w in old_water]
    part = unary_union(parts).intersection(current).union(dest)
    if not isinstance(part, Polygon):
        return None
    part = Polygon(part.exterior)  # gaps between cows' ways stay open: no islands of closed ground
    part = part.buffer(SMOOTH_M, join_style="mitre").intersection(area).simplify(SMOOTH_M / 2)
    return part if isinstance(part, Polygon) and part.is_valid else None


def step(conn, plan: dict, now: int, cows: list[dict], trend: dict, interval: int, zone: float,
         most_across: bool) -> dict | None:
    """The v8 answer to one look: {"final": True}, a smaller fence, or None (plan["reason"] says why)."""
    to, back = guide._frame(*plan["origin"])
    if guide._contains(plan["destination"], cows, trend, now, interval, to, back, previous=plan["opened_rings"]):
        return {"final": True}
    # A cow already through the line is held by the outer ring (the opened ground, on her collar): she doesn't stop the
    # herd's fence. She is free to walk back in, and the final fence still waits for her.
    current = guide._poly(plan.get("wrap_rings") or plan["opened_rings"], to)
    cows = [c for c in cows if current.buffer(0.5).covers(Point(to((c["lon"], c["lat"]))))]
    if not cows:
        plan["reason"] = "Waiting for cows behind the line to walk back in."
        return None
    part = kept(plan, cows, trend, now, interval, zone, held=not most_across)
    if part is None:
        plan["reason"] = "Waiting: this step would disconnect the ground or the route to the new paddock."
        return None
    if current.area - part.area < max(MIN_GAIN_M2, min(0.03 * current.area, 20_000.0)):
        plan["reason"] = ("Holding the way to the old water until the herd is across." if not most_across else
                          "Waiting for the back of the herd to walk on.")
        if now - (plan["moved_at"] or plan["begin"]) > guide.STALL_S:
            alerts.raise_alert(conn, "move_waiting", f"Move to {plan['name']}: the fence hasn't closed any further for "
                               f"{guide.STALL_S // 3600} h. Have a look, or finish the move by hand.", t=now)
            plan["guide_alert"] = True
        return None
    rings = guide._rings(part, back)
    if not guide._contains(rings, cows, trend, now, interval, to, back, previous=plan["opened_rings"]):
        plan["reason"] = "Waiting: the next fence would leave a cow or her predicted position outside."
        return None
    return {"rings": rings, "back_m": plan["back_m"], "zone_width_m": zone, "wrap": True}
