"""Guide the herd by shrinking the fence (#100, owner 2026-12-01: "area shrinking to guide cows"). A Move herd mode.

An ordinary move opens the way (current paddock + lane + new paddock) and waits for the cows to wander over. A guided
move starts the same, then closes the back of that opened fence in behind the herd, step by step, toward the new
paddock, until only the new paddock is left.

The rules that keep it humane (PROPOSED, Claude; firmware rules unchanged: audio first, a pulse only after the full
audio escalation and only while heading out):
- A step never puts a cow outside the fence: the back line stops the warning zone plus BACK_MARGIN_M behind the
  rearmost cow's last fix, because that fix is up to a report old and the new fence reaches her a report later. A cow
  outside a fence gets no cues at all, which would lose her. Tried 2026-12-01 with 5 m: in the simulator cows walked
  back past the line before the fence landed (2 outside, 1 escape, 11 pulses in one report near the old trough).
  So the back follows the herd and stops it turning back, rather than pressing on the last cow.
- Each cow's trend (v6, the owner's idea merged with Claude's, sim/docs/guided-move.md): her speed toward or away from
  the new paddock from her last few fixes. The back line stays behind her *predicted* worst case by the time the fence
  lands, not her last fix: a cow walking back gets room for where she's heading, a cow whose latest report was missed
  gets more room the older her fix is. So a step no longer waits for a fresh fix from every cow (v4 spent most of a move
  "waiting to hear where 3 cows are"); it waits only for a cow unheard for LOST_REPORTS reports. While cows trend back
  toward the line, the closing fence's warning zone is ZONE_EXTRA_M wider, so their collars warn earlier.
- At most one step per two report intervals.
- A step must gain at least MIN_STEP_M, or it waits (no fence churn for a few metres).
- If the herd had more than PULSE_HOLD pulses, or WARN_HOLD_PER_COW warnings a cow, in the last report interval, it
  waits to let them settle (the close rate follows the herd); more than
  PULSE_GIVE_UP, or any escape since it began guiding, and it gives up: the opened fence goes back and the move carries
  on as an ordinary one.
- No water hold (owner LEANING, 2026-12-09): the back closes past the old water like any other ground. A rancher
  doesn't move cattle to a paddock without water, and cows follow each other; the move screen warns when the new
  paddock has no water marked. The hold it replaces waited for 9 in 10 across, a head count real GPS can't give, and
  it stranded a sandbox move for days (it re-armed after the back had already passed the trough).
- Giving up isn't the end (2026-12-22: the demo's herd sat 25 h behind one escape). After RETRY_S with every cow heard inside
  the opened fence, no escape in that time and no run of pulses in the last reports, it guides again from the whole opened ground; each further give-up
  doubles the wait, up to RETRY_MAX_S. (PROPOSED, Claude)
- Paddocks can share ground (a water lane). The back line then closes up to the new paddock's own ground, not to the
  shared part, which reaches back to the start and left nothing to close (Codex #195). A cow on the shared part is
  already in the new paddock, so she doesn't hold the line back; the fence sent always keeps the whole new paddock.
- If nothing moves for STALL_S, an alert asks for a look.
Cows still choose their own way (#97): this changes the enclosure, never where a cow wants to go.

The way is the shortest walk inside the opened fence from the herd's middle to the new paddock's middle (a straight
line when nothing is in the way; round the corners of a lane when there is one). Progress is measured along that walk,
and the back line crosses it at right angles, so in an L- or U-shaped lane the back closes up the lane, never along it.
"""
from __future__ import annotations

import math

import heapq

import shapely
from shapely.geometry import LineString, MultiPoint, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import nearest_points, unary_union

from opcodec import MAX_VERTS, FenceSpec

from . import alerts
from .ingest import when

BACK_MARGIN_M = 15.0  # plus the warning zone: a report is up to an interval old and the fence lands a report later
MIN_STEP_M = 10.0
STALL_S = 6 * 3600
SETTLED_REPORTS = 3  # no more than PULSE_HOLD pulses in this many reports before guiding again
RETRY_S, RETRY_MAX_S = 2 * 3600, 24 * 3600  # settle this long after giving up before guiding again (PROPOSED, Claude)
SHARED_MARGIN_M = 2.0   # room between a cow on shared ground and the ground the final fence takes away. 5 m missed
                        # chances to finish on a 40 m lane, and one herd in six then didn't (2026-12-23)
SHARED_MARGIN_WAIT_S = 1200  # how long to hold out for that room
SHARED_MIN_M2 = 100.0  # overlap of the old and new paddock that counts as shared ground, not a drawn edge
PULSE_HOLD = 3
PULSE_GIVE_UP = 8  # this many in one report, or any escape: open the way again and finish as an ordinary move
# v6, trends (PROPOSED, Claude, from the owner's idea; INF values, set by the 3-seed trial):
TREND_REPORTS = 4        # a cow's trend is read from her fixes over this many report intervals
LOST_REPORTS = 3         # unheard this many reports: her trend is too old to trust, wait for her
SPREAD_MPS = 0.1         # how far a cow whose fix is late may have walked back, a second (60 m a 10-minute report)
TREND_MAX_MPS = 0.5      # a trend faster than a brisk walk is GPS error
BACK_TREND_MPS = 0.03    # walking back toward the line faster than this (grazing drifts slower)
ZONE_EXTRA_M = 15.0      # wider warning zone on the closing fence while cows trend back at it
WARN_HOLD_PER_COW = 0.5  # warnings in the last report, per cow in the move: hold
ARROW_MAX_M = 150.0     # longest trend arrow the map draws


def _frame(lon0: float, lat0: float):
    k = 111_320 * math.cos(math.radians(lat0))
    to = lambda p: ((p[0] - lon0) * k, (p[1] - lat0) * 111_320)  # noqa: E731
    back = lambda p: [round(lon0 + p[0] / k, 7), round(lat0 + p[1] / 111_320, 7)]  # noqa: E731
    return to, back


def _poly(rings: list, to) -> Polygon:
    out = Polygon([to(p) for p in rings[0]])
    for hole in rings[1:]:
        out = out.difference(Polygon([to(p) for p in hole]))
    return out


# ---- the way from the herd to the new paddock ----
def _walk(area: Polygon, start: tuple, end: tuple) -> list[tuple]:
    """The shortest way from start to end inside area: straight if it can be, else round its corners."""
    if area.buffer(0.5).covers(LineString([start, end])):
        return [start, end]
    room = area.buffer(0.5)
    corners = [c for r in [area.exterior, *area.interiors] for c in list(r.coords)[:-1]]
    nodes = [start, end] + corners
    sees = lambda a, b: room.covers(LineString([a, b]))  # noqa: E731
    dist, prev, todo = {0: 0.0}, {}, [(0.0, 0)]
    while todo:
        d, i = heapq.heappop(todo)
        if i == 1:
            break
        if d > dist.get(i, math.inf):
            continue
        for j in range(1, len(nodes)):
            if j != i and sees(nodes[i], nodes[j]):
                nd = d + math.dist(nodes[i], nodes[j])
                if nd < dist.get(j, math.inf):
                    dist[j], prev[j] = nd, i
                    heapq.heappush(todo, (nd, j))
    if 1 not in prev:
        return [start, end]
    out, k = [end], 1
    while k:
        k = prev[k]
        out.append(nodes[k])
    return out[::-1]


class Way:
    """Progress along the way, in metres. For a straight way it is x*ux + y*uy, as before lanes were followed."""

    def __init__(self, pts: list):
        self.pts = [tuple(p) for p in pts]
        self.line = LineString(self.pts)
        (x0, y0), (x1, y1) = self.pts[0], self.pts[1]
        n = math.dist(self.pts[0], self.pts[1]) or 1.0
        self.u0 = ((x1 - x0) / n, (y1 - y0) / n)
        (a, b), (c, d) = self.pts[-2], self.pts[-1]
        n = math.dist(self.pts[-2], self.pts[-1]) or 1.0
        self.u1 = ((c - a) / n, (d - b) / n)
        self.off = x0 * self.u0[0] + y0 * self.u0[1]
        self._cells = None

    def along(self, x: float, y: float) -> float:
        if len(self.pts) == 2:
            return x * self.u0[0] + y * self.u0[1]
        t = self.line.project(Point(x, y))
        if t <= 1e-6:  # behind the start: carry on backwards
            t = (x - self.pts[0][0]) * self.u0[0] + (y - self.pts[0][1]) * self.u0[1]
        elif t >= self.line.length - 1e-6:
            t = self.line.length + (x - self.pts[-1][0]) * self.u1[0] + (y - self.pts[-1][1]) * self.u1[1]
        return self.off + t

    def behind(self, line_m: float, bounds) -> Polygon:
        """Everything whose progress is under line_m, within bounds (minx, miny, maxx, maxy)."""
        if len(self.pts) == 2:
            ux, uy = self.u0
            big = 1e6  # the half-plane x*ux + y*uy < line_m, as a huge rotated box
            return Polygon([(line_m * ux - big * uy, line_m * uy + big * ux),
                            (line_m * ux + big * uy, line_m * uy - big * ux),
                            ((line_m - big) * ux + big * uy, (line_m - big) * uy - big * ux),
                            ((line_m - big) * ux - big * uy, (line_m - big) * uy + big * ux)])
        if self._cells is None:  # each sample point of the way owns the ground nearest it
            n = max(2, int(self.line.length / max(1.0, self.line.length / 1500)))
            samples = [self.line.interpolate(k / n, normalized=True) for k in range(n + 1)]
            x0, y0, x1, y1 = bounds
            frame = Polygon([(x0 - 1e4, y0 - 1e4), (x1 + 1e4, y0 - 1e4), (x1 + 1e4, y1 + 1e4), (x0 - 1e4, y1 + 1e4)])
            cells = shapely.voronoi_polygons(MultiPoint(samples), extend_to=frame, ordered=True)  # cell k: sample k
            self._cells = [(self.off + self.line.project(p), cell.intersection(frame))
                           for p, cell in zip(samples, cells.geoms)]
        return unary_union([c for a, c in self._cells if a < line_m])


_WAYS: dict = {}


def way(plan: dict) -> Way:
    """The plan's way (a move set up before lanes were followed has only its axis: a straight way)."""
    pts = plan.get("way") or [[0.0, 0.0], plan["axis"]]
    key = tuple(map(tuple, pts))
    if key not in _WAYS:
        if len(_WAYS) > 64:
            _WAYS.clear()
        _WAYS[key] = Way(pts)
    return _WAYS[key]


def _densify(poly: Polygon) -> list[tuple]:
    return [c for r in [poly.exterior, *poly.interiors] for c in r.segmentize(2.0).coords]


def setup(opened: list, destination: list, herd: list[dict], waters: list[dict] | None = None,
          current: list | None = None) -> dict:
    """What a guided move needs on top of a plain one: the axis and where the back line starts and ends. `current` is
    the paddock being left."""
    lon0, lat0 = destination[0][0]
    to, _ = _frame(lon0, lat0)
    dest = _poly(destination, to)
    # The way starts at the cows still to go. Counting those already there can turn it round: with 11 of 12 across, the
    # middle of the herd was past the goal and the way pointed back (OW-20 F1).
    to_go = [c for c in herd if not dest.covers(Point(to((c["lon"], c["lat"]))))] or herd
    if to_go:
        hx = sum(to((c["lon"], c["lat"]))[0] for c in to_go) / len(to_go)
        hy = sum(to((c["lon"], c["lat"]))[1] for c in to_go) / len(to_go)
    else:
        c = _poly(opened, to).centroid
        hx, hy = c.x, c.y
    area = _poly(opened, to)
    if not area.covers(Point(hx, hy)):
        hx, hy = nearest_points(area, Point(hx, hy))[0].coords[0]
    fresh = dest  # the ground to reach: the new paddock without what it shares with the old one
    if current:
        own = dest.difference(_poly(current, to))
        if dest.area - own.area > SHARED_MIN_M2 and own.area > SHARED_MIN_M2:
            fresh = own
    # A lane can split the new ground in two. Its middle is then on the lane: still the better goal. Aiming at a point in one
    # half was quicker on a first move and then stalled the second: 2 of 6 herds finished a rotation, 5 of 6 with the
    # middle (2026-12-23, tools/planner_move_trial.py --loop --after-min 600).
    middle = fresh.centroid
    goal = middle if dest.covers(middle) else fresh.representative_point()
    pts = _walk(area, (hx, hy), (goal.x, goal.y))
    w = Way(pts)
    proj = lambda pts: [w.along(x, y) for x, y in pts]  # noqa: E731
    back = min(proj(_densify(area)))
    # Water in the opened fence but not in the new paddock: the back may not pass it until most of the herd is across
    # (2026-12-01 trial, seed 1: closing past the old trough on a hot afternoon gave escapes and 482 pulses).
    old_water = []
    for mark in waters or []:
        x, y = to((mark["lon"], mark["lat"]))
        if area.covers(Point(x, y)) and not dest.covers(Point(x, y)):
            old_water.append(w.along(x, y))
    return {"mode": "guide", "origin": [lon0, lat0], "axis": list(w.u0), "way": [list(p) for p in pts], "start_m": back,
            "water_m": max(old_water) if old_water else None,
            "waters_xy": [list(to((w["lon"], w["lat"]))) for w in waters or []],  # v7 (push.py): the forecast, thirst
            "back_m": back, "dest_m": min(p for part in getattr(fresh, "geoms", [fresh]) for p in proj(_densify(part))),
            "shared": fresh is not dest,
            "last_step": None, "steps": 0, "moved_at": None}


def _cut(plan: dict, line_m: float) -> list | None:
    """The opened fence with everything behind `line_m` cut away, the new paddock always whole. Fence rings."""
    to, back = _frame(*plan["origin"])
    area, dest = _poly(plan["opened_rings"], to), _poly(plan["destination"], to)
    part = area.difference(way(plan).behind(line_m, area.bounds)).union(dest)
    if not isinstance(part, Polygon) or not part.is_valid:
        return None  # never throw away occupied ground or the route to the destination
    return _rings(part, back)


def _rings(part: Polygon, back) -> list:
    """A polygon in local metres as fence rings a collar will take."""
    tol = 0.5
    while len(part.exterior.coords) - 1 > MAX_VERTS and tol < 50:
        part = part.simplify(tol)
        tol *= 2
    part = orient(part.simplify(0.3))  # cutting leaves slivers and near-duplicate corners the collar refuses

    def ring(r):
        out = []
        for q in (back(p) for p in list(r.coords)[:-1]):
            if not out or q != out[-1]:
                out.append(q)
        return out[:-1] if len(out) > 1 and out[0] == out[-1] else out
    rings = [ring(part.exterior)] + [ring(i) for i in part.interiors]
    return [r for r in rings if len(r) >= 3]


def _contains(rings: list, cows: list[dict], trend: dict, now: int, interval: int,
              to, back, margin: float = 0, previous: list | None = None) -> bool:
    """Check the actual decimetre fence, after cutting/simplifying, not just its progress along the axis.
    Protect both the last fix and the predicted position when the fence lands, with extra room for late fixes.
    This is an observation-based guard, not a guarantee about unobserved animal movement."""
    spec = FenceSpec(1, rings[0], rings[1:])
    outer, *holes = [[(x / 10, y / 10) for x, y in r] for r in spec.rings_dm()]
    area = Polygon(outer, holes)
    if not area.is_valid:
        return False
    frame = spec.frame()
    removed = None
    if previous is not None:
        old = [list(frame.to_local(lat * 1e7, lon * 1e7) for lon, lat in r) for r in previous]
        # Common edges can differ by a decimetre after re-encoding in a new collar frame. Always check current
        # membership exactly; ignore only those encoding slivers when predicting which ground the move removes.
        removed = Polygon(old[0], old[1:]).difference(area.buffer(0.2))
    for c in cows:
        x, y = to((c["lon"], c["lat"]))
        _, _, vx, vy = trend[c["id"]]
        age = max(0, now - c["last_fix"])
        room = margin + SPREAD_MPS * max(0, age - interval - 60)
        current = frame.to_local(c["lat"] * 1e7, c["lon"] * 1e7)
        lon, lat = back((x + vx * (age + interval), y + vy * (age + interval)))
        predicted = frame.to_local(lat * 1e7, lon * 1e7)
        if not area.covers(Point(current)):
            return False
        if removed is not None:
            # A trend past an unchanged outer edge is the existing collar's job, not a reason to stall this move.
            path = LineString([current, predicted]) if current != predicted else Point(current)
            if not removed.is_empty and removed.buffer(room).intersects(path):
                return False
        else:
            safe = area.buffer(-room) if room else area
            if not all(safe.covers(Point(p)) for p in (current, predicted)):
                return False
    return bool(cows)


def trends(conn, cows: list[dict], now: int, interval: int, to, plan: dict) -> dict[int, tuple]:
    """Per cow: (where she was last along the axis, m; her speed along it, m/s, + toward the new paddock; her velocity
    east and north, m/s), from her fixes over the last TREND_REPORTS reports. No speed from a single fix."""
    w = way(plan)
    rows = conn.execute(
        "SELECT collar_id, extract(epoch FROM time)::bigint AS t, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM report "
        "WHERE geom IS NOT NULL AND time > %s AND collar_id = ANY(%s) ORDER BY collar_id, time",
        (when(now - TREND_REPORTS * interval - 60), [c["id"] for c in cows])).fetchall()
    fixes: dict[int, list] = {}
    for r in rows:
        fixes.setdefault(r["collar_id"], []).append((r["t"], to((r["lon"], r["lat"]))))
    out = {}
    for c in cows:
        px, py = to((c["lon"], c["lat"]))
        pts = fixes.get(c["id"], [])
        vx = vy = v = 0.0
        if len(pts) >= 2 and pts[-1][0] - pts[0][0] >= interval / 2:
            dt = pts[-1][0] - pts[0][0]
            vx, vy = (pts[-1][1][0] - pts[0][1][0]) / dt, (pts[-1][1][1] - pts[0][1][1]) / dt
            v = (w.along(*pts[-1][1]) - w.along(*pts[0][1])) / dt  # along the way, round any corner
        speed = math.hypot(vx, vy)
        if speed > TREND_MAX_MPS:  # GPS error, not a walk
            k = TREND_MAX_MPS / speed
            vx, vy, v = vx * k, vy * k, v * k
        out[c["id"]] = (w.along(px, py), v, vx, vy)
    return out


def _across(plan: dict, line_m: float):
    """The line x*ux + y*uy = line_m across the opened fence, as two lon/lat points (None if it misses)."""
    to, back = _frame(*plan["origin"])
    area = _poly(plan["opened_rings"], to)
    behind = way(plan).behind(line_m, area.bounds)
    if behind.is_empty:  # a way with a bend, its line still at the start: nothing is behind it yet
        return None
    # Where the line crosses the ground, its ends included: at the start the line is the fence's own back edge, which
    # is drawn too (a buffered area would drop it). The rest of behind's outline lies outside the ground.
    seg = behind.boundary.intersection(area)
    parts = [g for g in getattr(seg, "geoms", [seg]) if isinstance(g, LineString) and g.length > 0]
    if not parts:
        return None
    longest = max(parts, key=lambda g: g.length)
    return [back(longest.coords[0]), back(longest.coords[-1])]


def _view(plan: dict, cows: list[dict], trend: dict, now: int, interval: int, back_ids: set) -> dict:
    """What the map draws during a guided move (#100, owner 2026-12-01: "the sim should be able to visualize it working"):
    each cow's trend as an arrow to where she could be when the next fence lands (red: walking back at the line), the
    back of the fence now, and (set by step) where it would go next."""
    _, back = _frame(*plan["origin"])
    to, _ = _frame(*plan["origin"])
    arrows = []
    for c in cows:
        if c["id"] not in trend:
            continue
        _, _, vx, vy = trend[c["id"]]
        x, y = to((c["lon"], c["lat"]))
        ahead = (now - c["last_fix"]) + interval
        dx, dy = vx * ahead, vy * ahead
        reach = math.hypot(dx, dy)
        if reach > ARROW_MAX_M:  # drawn shorter so the map stays readable; the line's room uses the full reach
            dx, dy = dx * ARROW_MAX_M / reach, dy * ARROW_MAX_M / reach
        arrows.append([c["id"], back((x, y)), back((x + dx, y + dy)), c["id"] in back_ids])
    return {"t": now, "arrows": arrows, "line_now": _across(plan, plan["back_m"]), "line_next": None}


def step(conn, plan: dict, now: int, cows: list[dict], interval: int) -> dict | None:
    """One look at a guided move. Returns {"final": True} when the next fence is the new paddock itself, {"rings",
    "back_m", "zone_width_m"} for a smaller opened fence to send, or None to wait (plan["reason"] says why)."""
    fresh = interval + 60  # a fix from the latest report
    lost = [c for c in cows if c["last_fix"] is None or c["lat"] is None or now - c["last_fix"] > LOST_REPORTS * interval]
    heard = [c for c in cows if c not in lost]
    to, _ = _frame(*plan["origin"])
    zone = plan["zone_width_m"]
    if now - (plan.get("view") or {}).get("t", -10**9) >= 60 or plan["last_step"] is None or \
            now - plan["last_step"] >= 2 * interval:
        trend = trends(conn, heard, now, interval, to, plan)
        last = min((t[0] for t in trend.values()), default=math.inf)  # the rearmost last-heard position
        back_ids = {i for i, t in trend.items() if t[1] < -BACK_TREND_MPS and t[0] - last < 3 * zone + BACK_MARGIN_M}
        plan["view"] = _view(plan, heard, trend, now, interval, back_ids)
    if plan.get("v") != 7 and plan["last_step"] is not None and now - plan["last_step"] < 2 * interval:
        return None
    if plan.get("v") == 7:  # laggers' fences move between herd steps too: look once a report interval
        if now - plan.get("looked", -10**9) < interval:
            return None
        plan["looked"] = now
        trend = trends(conn, heard, now, interval, to, plan)
        last = min((t[0] for t in trend.values()), default=math.inf)
        back_ids = {i for i, t in trend.items() if t[1] < -BACK_TREND_MPS and t[0] - last < 3 * zone + BACK_MARGIN_M}
    if lost:
        plan["reason"] = f"Waiting to hear where {len(lost)} cow{'s are' if len(lost) > 1 else ' is'} before " \
                         "closing in."
        return None
    ids = [c["id"] for c in cows]  # only the move's own cows: a grouped cow's escape is her own fence's news
    pulses = conn.execute("SELECT count(*) AS n FROM event WHERE name='PULSE' AND time>%s AND collar_id = ANY(%s)",
                          (when(now - interval), ids)).fetchone()["n"]
    escapes = conn.execute("SELECT count(*) AS n FROM event WHERE name='ESCAPE' AND time>%s AND collar_id = ANY(%s)",
                           (when(plan.get("guide_since") or plan["begin"]), ids)).fetchone()["n"]
    if escapes or pulses > PULSE_GIVE_UP:
        return {"give_up": f"{escapes} escape{'s' if escapes != 1 else ''}" if escapes else f"{pulses} pulses in one report"}
    if pulses > PULSE_HOLD:
        plan["reason"] = f"{pulses} pulses in the last report: letting the herd settle before closing in."
        return None
    warnings = conn.execute("SELECT coalesce(sum(warnings), 0) AS n FROM report WHERE time > %s AND collar_id = ANY(%s)",
                            (when(now - interval), [c["id"] for c in cows])).fetchone()["n"]
    if cows and warnings > WARN_HOLD_PER_COW * len(cows):
        plan["reason"] = f"{warnings} warnings in the last report: letting the herd settle before closing in."
        return None
    if plan.get("v") == 7:  # the push fence (push.py): its own step rule; the holds and give-up above still apply
        from . import push  # noqa: PLC0415 (push imports this module)
        if back_ids:
            zone = min(zone + ZONE_EXTRA_M, 50.0)
        plan["view"]["zone_m"] = zone
        out = push.step(conn, plan, now, cows, trend, interval, zone)
        plan["view"]["line_next"] = _across(plan, out["back_m"]) if out["herd"] and not out["final"] else None
        return {"v7": out, "zone_width_m": zone}
    if plan.get("v") == 8:  # the wrapping fence (wrap.py): its own shape; the holds and give-up above still apply
        from . import wrap  # noqa: PLC0415 (wrap imports this module)
        if back_ids:
            zone = min(zone + ZONE_EXTRA_M, 50.0)
        plan["view"].update(zone_m=zone, line_now=None, line_next=None)  # no straight back line to draw
        return wrap.step(conn, plan, now, cows, trend, interval, zone)
    # Where each cow could be, at worst, by the time this fence reaches her (a report from now): back along her trend,
    # and back by SPREAD_MPS for every second her fix is older than the latest report.
    def worst(c):
        x, v = trend[c["id"]][:2]
        age = now - c["last_fix"]
        return x + min(v, 0.0) * (age + interval) - SPREAD_MPS * max(0, age - fresh)
    arrived = _poly(plan["destination"], to) if plan.get("shared") else None
    rear = min((worst(c) for c in cows if arrived is None or not arrived.covers(Point(to((c["lon"], c["lat"]))))),
               default=math.inf)
    if back_ids and arrived is None:
        # someone at the back of the herd is walking back at the line: warn earlier on the next fence (never with a
        # shared lane: it is too narrow for a wider warning zone)
        zone = min(zone + ZONE_EXTRA_M, 50.0)
    plan["view"]["zone_m"] = zone
    target = min(rear - BACK_MARGIN_M - zone, plan["dest_m"])
    if target >= plan["dest_m"] - 1:
        _, back = _frame(*plan["origin"])
        # The target/rear calculation already reserves zone + BACK_MARGIN_M along the moving line. This guard
        # adds polygon membership/path safety, not a second clearance requirement in a different direction.
        # On shared ground nothing above kept room between a cow and the ground about to go (OW-20 F4). Not for ever: a
        # lane is so narrow that cows standing on it can always be near its edge.
        roomy = arrived is not None and now - (plan["moved_at"] or plan["begin"]) < SHARED_MARGIN_WAIT_S
        if _contains(plan["destination"], cows, trend, now, interval, to, back,
                     margin=SHARED_MARGIN_M if roomy else 0, previous=plan["opened_rings"]):
            return {"final": True}
        plan["reason"] = "Waiting for every cow to be safely inside the new paddock before the final fence."
        _stalled(conn, plan, now)
        return None
    plan["view"]["line_next"] = _across(plan, target) if target > plan["back_m"] else None
    if target - plan["back_m"] < MIN_STEP_M:
        plan["reason"] = "Waiting for the back of the herd to walk on."
        _stalled(conn, plan, now)
        return None
    rings = _cut(plan, target)
    if rings is None:
        plan["reason"] = "Waiting: this step would disconnect the ground or the route to the new paddock."
        return None
    _, back = _frame(*plan["origin"])
    if not _contains(rings, cows, trend, now, interval, to, back, previous=plan["opened_rings"]):
        plan["reason"] = "Waiting: the next fence would leave a cow or her predicted position outside."
        return None
    return {"rings": rings, "back_m": target, "zone_width_m": zone}  # moves._guide records them once sent


def _stalled(conn, plan: dict, now: int):
    if now - (plan["moved_at"] or plan["begin"]) > STALL_S:
        alerts.raise_alert(conn, "move_waiting", f"Move to {plan['name']}: the back of the herd hasn't moved on "
                           f"for {STALL_S // 3600} h. Have a look, or finish the move by hand.", t=now)
        plan["guide_alert"] = True  # moves.advance leaves it open until the next step


def quiet_again(conn, plan: dict, now: int, cows: list[dict], interval: int) -> bool:
    """After giving up: has the herd settled inside the opened fence for long enough to guide it again?"""
    since = plan["gave_up_at"]
    wait = min(RETRY_S * 2 ** (plan.get("give_ups", 1) - 1), RETRY_MAX_S)
    if now - since < wait or not cows:
        return False
    if any(c["lat"] is None or c["last_fix"] is None or now - c["last_fix"] > LOST_REPORTS * interval for c in cows):
        return False
    to, _ = _frame(*plan["origin"])
    area = _poly(plan["opened_rings"], to)
    if not all(area.covers(Point(to((c["lon"], c["lat"])))) for c in cows):
        return False
    ids = [c["id"] for c in cows]
    if sum(c["fence_running"] == plan["open"] for c in cows) < math.ceil(2 / 3 * len(cows)):
        return False  # some may still run a smaller fence from before it gave up (OW-20 F5)
    # No escape in the whole wait. Pulses over SETTLED_REPORTS reports: 30 cows inside a fence have a few in any two
    # hours, and counting those kept the live demo waiting (2026-12-22); one report alone let a herd pulsed three times
    # in every report pass as settled (OW-20 F5).
    n = conn.execute("SELECT count(*) FILTER (WHERE name='ESCAPE') AS out, "
                     "count(*) FILTER (WHERE name='PULSE' AND time>%s) AS pulses "
                     "FROM event WHERE time>%s AND collar_id = ANY(%s)",
                     (when(now - SETTLED_REPORTS * interval), when(max(since, now - wait)), ids)).fetchone()
    return not n["out"] and n["pulses"] <= PULSE_HOLD


def fence_name(plan: dict) -> str:
    return f"Guiding to {plan['name']} ({plan['steps'] + 1})"

