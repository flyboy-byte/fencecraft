"""Strip grazing (A9, #99, PROPOSED by Claude 2026-12-01): give the herd a saved paddock one strip at a time. The
fence's front edge steps forward a set distance on a schedule until the whole paddock is open.

Commercial virtual-fence apps sell this (Nofence, Halter: "move the fence forward each day"); it rations grass without
a person moving tape. Only the front moves; nothing is closed behind the cows, so a step only ever makes the area
bigger and never puts a cow outside. A back fence (rationing regrowth) is a later option. Cows choose where to go
(#97): the engine only sends a bigger herd fence, as any rancher would.

One strip plan at a time, kept in the ranch's `meta` table like a move. It stops by itself when anyone sends a
different herd fence or starts a move.
"""
from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import MultiPolygon, Polygon, box
from shapely.geometry.polygon import orient

from opcodec import MAX_VERTS

from . import fences, moves, paddocks
from .db import get_meta, ranch_now, set_meta

KEY = "strip"
HEADINGS = {"N": (0, 1), "E": (1, 0), "S": (0, -1), "W": (-1, 0)}


class StripIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paddock_id: int
    heading: str = Field(pattern="^[NESW]$")              # the way the front moves
    step_m: float = Field(ge=5, le=1000)                   # how far each step opens
    every_h: float = Field(ge=1, le=24 * 14)               # how often
    first_m: float | None = Field(default=None, ge=5, le=5000)  # depth of the first strip; one step if not given
    accept_warnings: bool = False


def _frame(rings: list) -> tuple:
    """Local metres around the paddock's first corner (equirectangular: fine at paddock size)."""
    lon0, lat0 = rings[0][0]
    k = 111_320 * math.cos(math.radians(lat0))
    to = lambda p: ((p[0] - lon0) * k, (p[1] - lat0) * 111_320)  # noqa: E731
    back = lambda p: [round(lon0 + p[0] / k, 7), round(lat0 + p[1] / 111_320, 7)]  # noqa: E731
    return to, back


def _paddock_area(rings: list, to) -> Polygon:
    outer = Polygon([to(p) for p in rings[0]])
    for hole in rings[1:]:
        outer = outer.difference(Polygon([to(p) for p in hole]))
    return outer


def extent(rings: list, heading: str) -> float:
    """Depth of the paddock along the heading, m."""
    to, _ = _frame(rings)
    dx, dy = HEADINGS[heading]
    proj = [to(p)[0] * dx + to(p)[1] * dy for p in rings[0]]
    return max(proj) - min(proj)


def herd_depth(rings: list, heading: str, points: list[tuple[float, float]], margin_m: float) -> float:
    """How deep the first strip must be to hold every one of these (lon, lat) points with `margin_m` to spare."""
    to, _ = _frame(rings)
    dx, dy = HEADINGS[heading]
    lo = min(to(p)[0] * dx + to(p)[1] * dy for p in rings[0])
    return max((to(p)[0] * dx + to(p)[1] * dy - lo for p in points), default=0.0) + margin_m


def strip_rings(rings: list, heading: str, depth_m: float) -> list:
    """The part of the paddock within `depth_m` of its back edge (the edge the front moves away from), as fence rings
    [[lon, lat], ...]: the outline, then keep-outs. A concave paddock cut into pieces keeps its biggest piece."""
    to, back = _frame(rings)
    area = _paddock_area(rings, to)
    dx, dy = HEADINGS[heading]
    proj = [to(p)[0] * dx + to(p)[1] * dy for p in rings[0]]
    lo = min(proj)
    big = 1e6
    if dx:  # the kept half-plane: projection between lo and lo + depth
        a, b = sorted((lo * dx, (lo + depth_m) * dx))
        half = box(a, -big, b, big)
    else:
        a, b = sorted((lo * dy, (lo + depth_m) * dy))
        half = box(-big, a, big, b)
    part = area.intersection(half)
    if isinstance(part, MultiPolygon):
        part = max(part.geoms, key=lambda g: g.area)
    if part.is_empty or not isinstance(part, Polygon):
        raise fences.Invalid(["the first strip is empty: make it deeper"])
    tol = 0.5
    while len(part.exterior.coords) - 1 > MAX_VERTS and tol < 50:
        part = part.simplify(tol)
        tol *= 2
    part = orient(part)
    ring = lambda r: [back(p) for p in list(r.coords)[:-1]]  # noqa: E731
    return [ring(part.exterior)] + [ring(i) for i in part.interiors]


def running(conn) -> dict | None:
    plan = get_meta(conn, KEY)
    return plan if plan and plan.get("state") == "running" else None


def status(conn) -> dict | None:
    """The strip plan for the app (the last one, running or ended)."""
    plan = get_meta(conn, KEY)
    if not plan:
        return None
    return {k: plan[k] for k in ("paddock_id", "name", "heading", "step_m", "every_s", "depth_m", "length_m", "n",
                                 "next_at", "state", "reason", "version")}


def grows(rings: list, heading: str, old_depth: float, new_depth: float) -> bool:
    """A deeper strip must hold all of the last one: on a concave paddock the biggest piece can jump to another lobe
    and close the ground the herd is on (Codex #108 F2)."""
    to, _ = _frame(rings)
    old = _paddock_area(strip_rings(rings, heading, old_depth), to)
    new = _paddock_area(strip_rings(rings, heading, new_depth), to)
    return old.difference(new.buffer(1.0)).area < 1.0


def _send(conn, plan: dict, now: int, accept: bool) -> dict:
    saved = paddocks.get(conn, plan["paddock_id"])
    rings = strip_rings(saved["rings"], plan["heading"], plan["depth_m"]) if plan["depth_m"] < plan["length_m"] \
        else saved["rings"]
    whole = plan["depth_m"] >= plan["length_m"]
    name = f"{saved['name']}" if whole else f"{saved['name']} strip {plan['n']}"
    return fences.create(conn, rings[0], rings[1:], saved["zone_width_m"], None, 0, name, accept,
                         paddock_id=saved["id"])  # a strip of it still counts as being in that paddock


def start(conn, body: StripIn) -> dict:
    moves.lock(conn)
    fences.refuse_held(conn)
    if moves.running(conn):
        raise fences.Invalid(["a move is under way: finish or cancel it first"])
    saved = paddocks.get(conn, body.paddock_id)
    length = extent(saved["rings"], body.heading)
    now = ranch_now(conn)
    # Unless told otherwise, the first strip reaches past the herd (warning zone + 15 m), so nobody starts outside
    # it: a collar outside its fence gets no cues at all until it walks in.
    herd = [(c["lon"], c["lat"]) for c in fences.positions(conn)
            if c["id"] not in {r["id"] for r in conn.execute("SELECT id FROM collar WHERE group_id IS NOT NULL")}]
    first = body.first_m or max(body.step_m, herd_depth(saved["rings"], body.heading, herd,
                                                        saved["zone_width_m"] + 15))
    plan = {"paddock_id": saved["id"], "name": saved["name"], "heading": body.heading, "step_m": body.step_m,
            "every_s": int(body.every_h * 3600), "length_m": round(length, 1),
            "depth_m": round(min(first, length), 1), "n": 1, "state": "running", "reason": None}
    sent = _send(conn, plan, now, body.accept_warnings)
    if "needs_confirmation" in sent:
        return sent
    plan.update(version=sent["version"], next_at=sent["active_from"] + plan["every_s"])
    if plan["depth_m"] >= length:
        plan.update(state="complete", reason="The first strip is already the whole paddock.", next_at=None)
    set_meta(conn, KEY, plan)
    return {**status(conn), "warnings": sent["warnings"]}


def stop(conn, reason: str = "Stopped by hand.") -> dict | None:
    moves.lock(conn)  # the job's step holds the same lock, so a stop can't be written over (audit 2026-12-02 #5)
    plan = running(conn)
    if plan:
        plan.update(state="stopped", reason=reason, next_at=None)
        set_meta(conn, KEY, plan)
    return status(conn)


def advance(conn):
    """Step the front forward when it is time. Called with the ranch's other jobs."""
    plan = running(conn)
    if not plan:
        return
    herd = fences.herd_fence(conn)
    if herd is None or herd["version"] != plan["version"]:
        stop(conn, "A different fence was sent, so the strips stopped.")
        return
    now = ranch_now(conn)
    if now < plan["next_at"]:
        return
    moves.lock(conn)
    plan = running(conn)  # read again under the lock: a stop may have just landed
    if not plan:
        return
    old_depth = plan["depth_m"]
    plan["depth_m"] = min(plan["depth_m"] + plan["step_m"], plan["length_m"])
    plan["n"] += 1
    if plan["depth_m"] < plan["length_m"] and not grows(paddocks.get(conn, plan["paddock_id"])["rings"], plan["heading"],
                                                         old_depth, plan["depth_m"]):
        stop(conn, "The next strip would close part of the one she's on (this paddock splits into pieces at that "
                   "depth): stopped. Send the next fence by hand.")
        return
    try:
        sent = _send(conn, plan, now, True)  # bigger than the last: nobody ends up outside
    except fences.Invalid as e:
        stop(conn, f"Couldn't make the next strip: {e}")
        return
    plan.update(version=sent["version"], next_at=sent["active_from"] + plan["every_s"])
    if plan["depth_m"] >= plan["length_m"]:
        plan.update(state="complete", reason="The whole paddock is open.", next_at=None)
    set_meta(conn, KEY, plan)
