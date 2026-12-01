"""Guide the herd by shrinking the fence (#100, owner 2026-12-01: "area shrinking to guide cows"). A Move herd mode.

An ordinary move opens the way (current paddock + lane + new paddock) and waits for the cows to wander over. A guided
move starts the same, then closes the back of that opened fence in behind the herd, step by step, toward the new
paddock, until only the new paddock is left.

The rules that keep it humane (PROPOSED, Claude; firmware rules unchanged: audio first, a pulse only after the full
audio escalation and only while heading out):
- A step never puts a cow outside the fence: the back line stops BACK_MARGIN_M behind the rearmost cow's last fix.
  She is then inside, in the warning zone, hears the warning and can walk on. A cow outside a fence gets no cues at
  all, which would lose her.
- No step until every cow in the move has a fresh fix, and at most one step per two report intervals, so each step
  is judged on where the cows are now, not where they were.
- A step must gain at least MIN_STEP_M, or it waits (no fence churn for a few metres).
- If the herd had more than PULSE_HOLD pulses in the last report interval, it waits to let them settle.
- If nothing moves for STALL_S, an alert asks for a look.
Cows still choose their own way (#97): this changes the enclosure, never where a cow wants to go.

The direction is from the herd's middle to the new paddock's middle; the back line is perpendicular to it.
"""
from __future__ import annotations

import math

from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.polygon import orient

from opcodec import MAX_VERTS

from . import alerts, fences
from .ingest import when

BACK_MARGIN_M = 5.0
MIN_STEP_M = 10.0
STALL_S = 6 * 3600
PULSE_HOLD = 3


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


def setup(opened: list, destination: list, herd: list[dict]) -> dict:
    """What a guided move needs on top of a plain one: the axis and where the back line starts and ends."""
    lon0, lat0 = destination[0][0]
    to, _ = _frame(lon0, lat0)
    dest = _poly(destination, to)
    if herd:
        hx = sum(to((c["lon"], c["lat"]))[0] for c in herd) / len(herd)
        hy = sum(to((c["lon"], c["lat"]))[1] for c in herd) / len(herd)
    else:
        c = _poly(opened, to).centroid
        hx, hy = c.x, c.y
    dx, dy = dest.centroid.x - hx, dest.centroid.y - hy
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    proj = lambda pts: [x * ux + y * uy for x, y in pts]  # noqa: E731
    area = _poly(opened, to)
    back = min(proj(area.exterior.coords))
    return {"mode": "guide", "origin": [lon0, lat0], "axis": [ux, uy], "start_m": back,
            "back_m": back, "dest_m": min(proj(dest.exterior.coords)),
            "last_step": None, "steps": 0, "moved_at": None}


def _cut(plan: dict, line_m: float) -> list:
    """The opened fence with everything behind `line_m` cut away, the new paddock always whole. Fence rings."""
    to, back = _frame(*plan["origin"])
    ux, uy = plan["axis"]
    area, dest = _poly(plan["opened_rings"], to), _poly(plan["destination"], to)
    big = 1e6
    # Half-plane x*ux + y*uy >= line_m, as a huge rotated box.
    keep = Polygon([(line_m * ux - big * uy, line_m * uy + big * ux), (line_m * ux + big * uy, line_m * uy - big * ux),
                    ((line_m + big) * ux + big * uy, (line_m + big) * uy - big * ux),
                    ((line_m + big) * ux - big * uy, (line_m + big) * uy + big * ux)])
    part = area.intersection(keep).union(dest)
    if isinstance(part, MultiPolygon):
        part = max(part.geoms, key=lambda g: g.area)
    tol = 0.5
    while len(part.exterior.coords) - 1 > MAX_VERTS and tol < 50:
        part = part.simplify(tol)
        tol *= 2
    part = orient(part)
    ring = lambda r: [back(p) for p in list(r.coords)[:-1]]  # noqa: E731
    return [ring(part.exterior)] + [ring(i) for i in part.interiors]


def step(conn, plan: dict, now: int, cows: list[dict], interval: int) -> dict | None:
    """One look at a guided move. Returns {"final": True} when the next fence is the new paddock itself, {"rings"}
    for a smaller opened fence to send, or None to wait (plan["reason"] says why)."""
    if plan["last_step"] is not None and now - plan["last_step"] < 2 * interval:
        return None
    fresh = 3 * interval
    unknown = [c for c in cows if c["last_fix"] is None or c["lat"] is None or now - c["last_fix"] > fresh]
    if unknown:
        plan["reason"] = f"Waiting to hear where {len(unknown)} cow{'s are' if len(unknown) > 1 else ' is'} before " \
                         "closing in."
        return None
    pulses = conn.execute("SELECT count(*) AS n FROM event WHERE name='PULSE' AND time>%s",
                          (when(now - interval),)).fetchone()["n"]
    if pulses > PULSE_HOLD:
        plan["reason"] = f"{pulses} pulses in the last report: letting the herd settle before closing in."
        return None
    to, _ = _frame(*plan["origin"])
    ux, uy = plan["axis"]
    rear = min((to((c["lon"], c["lat"]))[0] * ux + to((c["lon"], c["lat"]))[1] * uy for c in cows), default=math.inf)
    target = min(rear - BACK_MARGIN_M, plan["dest_m"])
    if target >= plan["dest_m"] - 1:
        return {"final": True}
    if target - plan["back_m"] < MIN_STEP_M:
        since = plan["moved_at"] or plan["begin"]
        plan["reason"] = "Waiting for the back of the herd to walk on."
        if now - since > STALL_S:
            alerts.raise_alert(conn, "move_waiting", f"Move to {plan['name']}: the back of the herd hasn't moved on "
                               f"for {STALL_S // 3600} h. Have a look, or finish the move by hand.", t=now)
        return None
    plan["back_m"] = target
    return {"rings": _cut(plan, target)}


def fence_name(plan: dict) -> str:
    return f"Guiding to {plan['name']} ({plan['steps'] + 1})"

