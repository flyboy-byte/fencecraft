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
- No step until every cow in the move has a fresh fix (one cow in ten may be one report late, with 60 m more room behind her), and at most one step per two report intervals, so each step
  is judged on where the cows are now, not where they were.
- A step must gain at least MIN_STEP_M, or it waits (no fence churn for a few metres).
- If the herd had more than PULSE_HOLD pulses in the last report interval, it waits to let them settle; more than
  PULSE_GIVE_UP, or any escape since the move began, and it gives up: the opened fence goes back and the move carries
  on as an ordinary one.
- The back never passes water that is in the old ground but not the new paddock until the move's share of the herd
  (normally 9 in 10) is across.
- If nothing moves for STALL_S, an alert asks for a look.
Cows still choose their own way (#97): this changes the enclosure, never where a cow wants to go.

The direction is from the herd's middle to the new paddock's middle; the back line is perpendicular to it.
"""
from __future__ import annotations

import math

from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.geometry.polygon import orient

from opcodec import MAX_VERTS

from . import alerts, fences
from .ingest import when

BACK_MARGIN_M = 15.0  # plus the warning zone: a report is up to an interval old and the fence lands a report later
MIN_STEP_M = 10.0
STALL_S = 6 * 3600
STALE_EXTRA_M = 60.0  # extra room behind a cow whose last fix is one report late
PULSE_HOLD = 3
PULSE_GIVE_UP = 8  # this many in one report, or any escape: open the way again and finish as an ordinary move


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


def setup(opened: list, destination: list, herd: list[dict], waters: list[dict] | None = None) -> dict:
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
    # Water in the opened fence but not in the new paddock: the back may not pass it until most of the herd is across
    # (2026-12-01 trial, seed 1: closing past the old trough on a hot afternoon gave escapes and 482 pulses).
    old_water = []
    for w in waters or []:
        x, y = to((w["lon"], w["lat"]))

        if area.covers(Point(x, y)) and not dest.covers(Point(x, y)):
            old_water.append(x * ux + y * uy)
    return {"mode": "guide", "origin": [lon0, lat0], "axis": [ux, uy], "start_m": back,
            "water_m": max(old_water) if old_water else None,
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
    part = orient(part.simplify(0.3))  # cutting leaves slivers and near-duplicate corners the collar refuses

    def ring(r):
        out = []
        for q in (back(p) for p in list(r.coords)[:-1]):
            if not out or q != out[-1]:
                out.append(q)
        return out[:-1] if len(out) > 1 and out[0] == out[-1] else out
    rings = [ring(part.exterior)] + [ring(i) for i in part.interiors]
    return [r for r in rings if len(r) >= 3]


def step(conn, plan: dict, now: int, cows: list[dict], interval: int, most_across: bool = False) -> dict | None:
    """One look at a guided move. Returns {"final": True} when the next fence is the new paddock itself, {"rings"}
    for a smaller opened fence to send, or None to wait (plan["reason"] says why)."""
    if plan["last_step"] is not None and now - plan["last_step"] < 2 * interval:
        return None
    # Judge each step on the latest report. With real radio loss some collar nearly always missed the last report
    # (2026-12-01 sandbox: "waiting to hear where 6 cows are" for hours after step 1), so up to one cow in ten may be
    # one report late; her older fix counts with STALE_EXTRA_M more room behind her. Older than that, or more of them: wait.
    fresh, late_ok = interval + 60, 2 * interval + 60
    known = [c for c in cows if c["last_fix"] is not None and c["lat"] is not None]
    unknown = [c for c in cows if c not in known or now - c["last_fix"] > late_ok]
    late = [c for c in known if fresh < now - c["last_fix"] <= late_ok]
    if not unknown and len(late) > max(1, len(cows) // 10):
        unknown = late
    if unknown:
        plan["reason"] = f"Waiting to hear where {len(unknown)} cow{'s are' if len(unknown) > 1 else ' is'} before " \
                         "closing in."
        return None
    pulses = conn.execute("SELECT count(*) AS n FROM event WHERE name='PULSE' AND time>%s",
                          (when(now - interval),)).fetchone()["n"]
    escapes = conn.execute("SELECT count(*) AS n FROM event WHERE name='ESCAPE' AND time>%s",
                           (when(plan["begin"]),)).fetchone()["n"]
    if escapes or pulses > PULSE_GIVE_UP:
        return {"give_up": f"{escapes} escape{'s' if escapes != 1 else ''}" if escapes else f"{pulses} pulses in one report"}
    if pulses > PULSE_HOLD:
        plan["reason"] = f"{pulses} pulses in the last report: letting the herd settle before closing in."
        return None
    to, _ = _frame(*plan["origin"])
    ux, uy = plan["axis"]
    def along(c):
        x, y = to((c["lon"], c["lat"]))
        return x * ux + y * uy - (STALE_EXTRA_M if now - c["last_fix"] > fresh else 0.0)
    rear = min((along(c) for c in cows), default=math.inf)
    target = min(rear - BACK_MARGIN_M - plan["zone_width_m"], plan["dest_m"])
    if plan.get("water_m") is not None and not most_across:  # keep the old water in reach, with room around it
        target = min(target, plan["water_m"] - plan["zone_width_m"] - BACK_MARGIN_M)
    if target >= plan["dest_m"] - 1:
        return {"final": True}
    if target - plan["back_m"] < MIN_STEP_M:
        since = plan["moved_at"] or plan["begin"]
        plan["reason"] = "Waiting for the back of the herd to walk on."
        if now - since > STALL_S:
            alerts.raise_alert(conn, "move_waiting", f"Move to {plan['name']}: the back of the herd hasn't moved on "
                               f"for {STALL_S // 3600} h. Have a look, or finish the move by hand.", t=now)
        return None
    return {"rings": _cut(plan, target), "back_m": target}  # moves._guide records back_m once the fence is sent


def fence_name(plan: dict) -> str:
    return f"Guiding to {plan['name']} ({plan['steps'] + 1})"

