"""Saved paddocks (decision #90, the owner's choice 2026-11-30): places on the map drawn once and kept. Saving one
sends nothing. The herd is in a paddock when its fence was sent from it, by "Put the herd here" or at the end of a
Move herd. A paddock's shape is checked by the collar's rules when it is saved, so any saved paddock can be sent.

Each fence keeps its own copy of the shape: editing or deleting a paddock never changes a fence already sent."""
from __future__ import annotations

import json

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from opcodec import MAX_EXCL

from . import fences, marks
from .db import get_meta, ranch_now, set_meta
from .ingest import when

MAX_PADDOCKS = 100
LOCK = 0x4F56


class PaddockIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=60)
    inclusion: list = Field(max_length=200)
    exclusions: list[list] = Field(default=[], max_length=MAX_EXCL)
    zone_width_m: float = 15.0
    herd_fence: bool = False  # "Save as paddock" for the fence the herd runs now: the herd is then in it


class RestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rest_ready_d: float = Field(ge=1, le=365)


class SplitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    line: list[list[float]] = Field(min_length=2, max_length=2)  # two [lon, lat] points; the cut runs through both
    names: list[str] = Field(min_length=2, max_length=2)


class NotesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    notes: str = Field(max_length=1000)


class SendIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    delay_s: int = Field(default=0, ge=0, le=30 * 86400)
    accept_warnings: bool = False
    group_id: int | None = None  # send to one group only (groups.py, A4); none = the whole herd


def check(conn, body: PaddockIn) -> tuple[list, list[str]]:
    """The paddock as stored ([outline, keep-out...]) and what to warn about, or raises fences.Invalid. The cows'
    positions are left out: where they are now says nothing about a paddock kept for later."""
    spec, warnings = fences.check(body.inclusion, body.exclusions, body.zone_width_m, fences.audio_scale(conn),
                                  waters=marks.waters(conn), land=marks.land(conn))
    rings = [[list(p) for p in r] for r in [spec.inclusion] + spec.exclusions]
    return rings, warnings


# A paddock is "ready" once it has rested this long (PROPOSED, Claude 2026-12-01: 30 days is a common rest for dry
# rangeland in growing season; a ranch setting later). Drives the map colours and the rotation plan.
REST_READY_D = 30


REST_KEY = "rest_ready_d"


def rest_days(conn) -> float:
    """The ranch's own rest target (meta), else the default."""
    return float(get_meta(conn, REST_KEY) or REST_READY_D)


def set_rest_days(conn, days: float) -> float:
    set_meta(conn, REST_KEY, days)
    return days


def _json(row: dict, herd_in: int | None, use: dict | None = None, now: int | None = None,
          rest: float = REST_READY_D) -> dict:
    use = use or {"grazed_s_90d": 0, "since": None, "left": None, "stays": 0}
    here = row["id"] == herd_in
    rested = (now - use["left"]) / 86400 if now is not None and use["left"] and not here else None
    status = ("herd" if here else "never" if not use["stays"] else
              "ready" if rested is not None and rested >= rest else "resting")
    return {"id": row["id"], "name": row["name"], "rings": row["rings"], "zone_width_m": row["zone_width_m"],
            "size": fences.measure(row["rings"][0], row["rings"][1:]), "herd_here": here,
            "notes": row.get("notes"), "archived": row.get("archived", False), "status": status, "rest_ready_d": rest, **use}


USE_WINDOW_S = 90 * 86400


def stays(conn, now: int) -> dict[int, list[dict]]:
    """Every stay of the herd in each paddock, oldest first: {"start", "end" (None while there), "s"}. From the herd
    fences in the order they switched on; a fence counts as the paddock's when it was sent from it (Move herd's last
    step, Send, strips). Back-to-back fences from one paddock (strip steps, a resend) are one stay."""
    rows = conn.execute("SELECT paddock_id, active_from, version FROM fence WHERE herd AND active_from<=%s "
                        "ORDER BY active_from, seq", (now,)).fetchall()
    out: dict[int, list[dict]] = {}
    for i, r in enumerate(rows):
        end = rows[i + 1]["active_from"] if i + 1 < len(rows) else None
        pid = r["paddock_id"]
        if pid is None:
            continue
        if i > 0 and rows[i - 1]["paddock_id"] == pid:
            out[pid][-1]["end"] = end
            out[pid][-1]["versions"].append(r["version"])
        else:
            out.setdefault(pid, []).append({"start": r["active_from"], "end": end, "versions": [r["version"]]})
    for list_ in out.values():
        for st in list_:
            st["s"] = (st["end"] if st["end"] is not None else now) - st["start"]
    return out


def grazing(conn, now: int) -> dict[int, dict]:
    """Rotational-grazing facts per paddock (A10): seconds grazed in the last 90 days, when the latest stay began
    ("since"), when the herd last left ("left"; None while there) and how many stays."""
    out = {}
    for pid, ss in stays(conn, now).items():
        last = ss[-1]
        out[pid] = {"grazed_s_90d": sum(max(0, (st["end"] or now) - max(st["start"], now - USE_WINDOW_S)) for st in ss),
                    "since": last["start"], "left": last["end"], "stays": len(ss)}
    return out


def detail(conn, paddock_id: int) -> dict:
    """The paddock page: the paddock, every stay with its pulses and warnings, and the water marks inside it."""
    now = ranch_now(conn)
    row = get(conn, paddock_id, include_archived=True)
    use = grazing(conn, now).get(paddock_id)
    history = []
    # F17 (Codex #61 G1): only the cows running this paddock's fence count, by the fence their own reports name. A
    # group on its own fence elsewhere, or an off-fence cow, isn't this paddock's. A pulse counts for the fence her
    # report just before it named.
    mine = "SELECT version FROM fence WHERE paddock_id=%(p)s"
    for st in reversed(stays(conn, now).get(paddock_id, [])):
        span = {"a": when(st["start"]), "b": when(st["end"] if st["end"] is not None else now), "p": paddock_id}
        pulses = conn.execute(
            "SELECT count(*) AS n FROM event e WHERE e.name='PULSE' AND e.time>=%(a)s AND e.time<%(b)s AND "
            f"(SELECT r.fence_version FROM report r WHERE r.collar_id=e.collar_id AND r.time<=e.time "
            f" ORDER BY r.time DESC LIMIT 1) IN ({mine})", span).fetchone()["n"]
        warn = conn.execute("SELECT coalesce(sum(warnings),0)::int AS n FROM report WHERE time>=%(a)s AND time<%(b)s "
                            f"AND fence_version IN ({mine})", span).fetchone()["n"]
        history.append({**{k: v for k, v in st.items() if k != "versions"}, "pulses": pulses, "warnings": warn})
    heights = [dict(r) for r in conn.execute(
        "SELECT id, height_cm, residual_cm, measured_at, notes FROM paddock_height WHERE paddock_id=%s "
        "ORDER BY measured_at DESC, id DESC LIMIT 10", (paddock_id,))]
    return {**_json(row, herd_in(conn, now), use, now, rest_days(conn)), "history": history, "heights": heights,
            "ranch_time": now}


# Codex #77: a row is a stretch with this paddock's fence as the herd fence (sent and due), not proof the herd walked
# in; "animals_reporting" counts animals whose collars reported running it (a cow and her spare once);
# "escape_events" counts the collars' ESCAPE events, which include cues stopped at the line (see Alerts).
RECORD_COLUMNS = ["paddock", "acres", "fence_on_utc", "fence_off_utc", "days", "rested_days_before",
                  "animals_reporting", "warnings", "pulses", "escape_events", "water_marked", "notes"]


def _stay_shape(conn, versions: list[int]):
    """The land a stay actually fenced (audit #123 F2): the union of the herd fences sent from the paddock during it,
    as they were sent, so editing the paddock today doesn't rewrite an old row. Strip steps add up to what was opened.
    Returns (shapely shape in lon/lat, area in m² or None)."""
    from shapely.geometry import Polygon  # noqa: PLC0415
    from shapely.ops import unary_union  # noqa: PLC0415
    fs = conn.execute("SELECT rings FROM fence WHERE version = ANY(%s)", (versions,)).fetchall()
    parts = [Polygon(f["rings"][0], f["rings"][1:]) for f in fs]
    if not parts:
        return None, None
    shape = unary_union(parts)
    area = 0.0
    for poly in getattr(shape, "geoms", [shape]):
        m = fences.measure([list(c) for c in poly.exterior.coords[:-1]],
                           [[list(c) for c in hole.coords[:-1]] for hole in poly.interiors])
        if not m:
            return shape, None
        area += m["area_m2"]
    return shape, area


def _animal_count(ids: set[int], replacements: dict[int, int]) -> int:
    """Count complete replacement chains, even when an intermediate collar never reported in the stay."""
    animals = set()
    for cid in ids:
        path = []
        while cid in replacements and cid not in path:
            path.append(cid)
            cid = replacements[cid]
        if cid in path:  # corrupt cyclic history must neither loop forever nor depend on which collar was seen first
            cid = min(path[path.index(cid):])
        animals.add(cid)
    return len(animals)


def record(conn, paddock_id: int | None = None) -> list[list]:
    """O13 (2026-12-05, #73's first step before any compliance form): a grazing record to share. One row per stay of
    the herd, oldest first: when in and out (UTC), days, days rested before it, head on that paddock's fence, and the
    warnings, pulses and escapes of cows running its fence (as `detail`). From collar reports, so a collar that
    didn't report isn't counted. Acres and water come from the fences sent during the stay (audit #123 F2); the water
    marks themselves are today's map, and notes are the paddock's current notes."""
    from datetime import datetime, timezone  # noqa: PLC0415
    from shapely.geometry import Point  # noqa: PLC0415
    now = ranch_now(conn)
    iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M") if t is not None else ""  # noqa: E731
    water = marks.waters(conn)
    rows = conn.execute("SELECT id, name, rings, notes FROM paddock WHERE %s::bigint IS NULL OR id=%s ORDER BY lower(name), id",
                        (paddock_id, paddock_id)).fetchall()
    out = []
    every = stays(conn, now)
    replacements = {r["id"]: r["replaced_by"] for r in conn.execute(
        "SELECT id, replaced_by FROM collar WHERE replaced_by IS NOT NULL")}
    for p in rows:
        mine = "SELECT version FROM fence WHERE paddock_id=%(p)s"
        prev_end = None
        for st in every.get(p["id"], []):
            span = {"a": when(st["start"]), "b": when(st["end"] if st["end"] is not None else now), "p": p["id"]}
            by_fence = (f"(SELECT r.fence_version FROM report r WHERE r.collar_id=e.collar_id AND r.time<=e.time "
                        f"ORDER BY r.time DESC LIMIT 1) IN ({mine})")
            ev = conn.execute(
                "SELECT count(*) FILTER (WHERE e.name='PULSE') AS pulses, count(*) FILTER (WHERE e.name='ESCAPE') AS esc "
                f"FROM event e WHERE e.name IN ('PULSE', 'ESCAPE') AND e.time>=%(a)s AND e.time<%(b)s AND {by_fence}",
                span).fetchone()
            rep = conn.execute("SELECT coalesce(sum(warnings),0)::int AS w, array_agg(DISTINCT collar_id) AS ids "
                               f"FROM report WHERE time>=%(a)s AND time<%(b)s AND fence_version IN ({mine})", span).fetchone()
            ids = set(rep["ids"] or [])
            rep = {"w": rep["w"], "head": _animal_count(ids, replacements)}
            shape, area = _stay_shape(conn, st["versions"])
            acres = round(area / 4046.86, 1) if area else ""
            wet = shape is not None and any(shape.covers(Point(w["lon"], w["lat"])) for w in water)
            out.append([p["name"], acres, iso(st["start"]), iso(st["end"]), round(st["s"] / 86400, 2),
                        round((st["start"] - prev_end) / 86400, 1) if prev_end is not None else "",
                        rep["head"], rep["w"], ev["pulses"], ev["esc"], "yes" if wet else "no", (p["notes"] or "").strip()])
            prev_end = st["end"]
    return out


def set_notes(conn, paddock_id: int, notes: str) -> dict:
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
    get(conn, paddock_id)
    conn.execute("UPDATE paddock SET notes=%s WHERE id=%s", (notes.strip() or None, paddock_id))
    return detail(conn, paddock_id)


def herd_in(conn, now: int | None = None) -> int | None:
    """The paddock the herd is in: the one the running herd fence was sent from, if any."""
    f = fences.herd_fence(conn, ranch_now(conn) if now is None else now)
    return f["paddock_id"] if f else None


def listed(conn, now: int | None = None, *, archived: bool = False) -> list[dict]:
    now = ranch_now(conn) if now is None else now
    here, use, rest = herd_in(conn, now), grazing(conn, now), rest_days(conn)
    return [_json(r, here, use.get(r["id"]), now, rest) for r in
            conn.execute("SELECT * FROM paddock WHERE archived=%s ORDER BY lower(name), id", (archived,)).fetchall()]


def get(conn, paddock_id: int, *, include_archived: bool = False) -> dict:
    row = conn.execute("SELECT * FROM paddock WHERE id=%s AND (%s OR NOT archived)",
                       (paddock_id, include_archived)).fetchone()
    if not row:
        raise HTTPException(404, "no such paddock" if include_archived else "no such active paddock")
    return row


def _named(conn, name: str, but: int | None = None):
    if conn.execute("SELECT 1 FROM paddock WHERE NOT archived AND lower(name)=lower(%s) AND id IS DISTINCT FROM %s",
                    (name, but)).fetchone():
        raise fences.Invalid([f"there is already a paddock called {name}"])


def add(conn, body: PaddockIn) -> dict:
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
    if conn.execute("SELECT count(*) AS n FROM paddock WHERE NOT archived").fetchone()["n"] >= MAX_PADDOCKS:
        raise HTTPException(409, f"a ranch holds {MAX_PADDOCKS} active paddocks: remove one first")
    name = body.name.strip()
    _named(conn, name)
    rings, warnings = check(conn, body)
    row = conn.execute("INSERT INTO paddock (name, rings, zone_width_m, created_ranch) VALUES (%s,%s,%s,%s) "
                       "RETURNING *", (name, json.dumps(rings), body.zone_width_m, ranch_now(conn))).fetchone()
    if body.herd_fence:  # the fence running now is this paddock
        current = fences.herd_fence(conn, ranch_now(conn))
        if current:
            conn.execute("UPDATE fence SET paddock_id=%s WHERE version=%s", (row["id"], current["version"]))
    return {**_json(row, herd_in(conn)), "warnings": warnings}


def change(conn, paddock_id: int, body: PaddockIn) -> dict:
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
    get(conn, paddock_id)
    name = body.name.strip()
    _named(conn, name, paddock_id)
    rings, warnings = check(conn, body)
    row = conn.execute("UPDATE paddock SET name=%s, rings=%s, zone_width_m=%s WHERE id=%s RETURNING *",
                       (name, json.dumps(rings), body.zone_width_m, paddock_id)).fetchone()
    note = []
    if herd_in(conn) == paddock_id:
        note = ["the herd's fence keeps the old shape until you put the herd here again"]
    return {**_json(row, herd_in(conn)), "warnings": warnings + note}


def remove(conn, paddock_id: int):
    """Archive a used paddock; only an unused draft is deleted. Sent fences and export history stay intact."""
    from . import moves, rotation, strips  # local: these planning modules use paddocks too
    moves.lock(conn)
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
    get(conn, paddock_id)
    move = moves.running(conn)
    move_versions = [move[k] for k in ("previous", "open", "dest") if move and move.get(k) is not None]
    move_uses = move and (move.get("paddock_id") == paddock_id or conn.execute(
        "SELECT 1 FROM fence WHERE version=ANY(%s) AND paddock_id=%s", (move_versions, paddock_id)).fetchone())
    strip = strips.running(conn)
    rotation_plan = rotation.current(conn) or {}
    remaining = rotation_plan.get("steps", [])
    if not rotation_plan.get("loop"):
        remaining = remaining[rotation_plan.get("i", 0):]
    rotation_uses = rotation_plan.get("state") == "running" and any(
        step["paddock_id"] == paddock_id for step in remaining)
    strip_uses = strip and strip.get("paddock_id") == paddock_id
    if move_uses or strip_uses or rotation_uses:
        raise HTTPException(409, "Stop or finish this paddock's move, strip or rotation plan before removing it")
    if conn.execute("SELECT 1 FROM fence WHERE paddock_id=%s LIMIT 1", (paddock_id,)).fetchone():
        conn.execute("UPDATE paddock SET archived=true WHERE id=%s", (paddock_id,))
    else:
        conn.execute("DELETE FROM paddock WHERE id=%s", (paddock_id,))


def send(conn, paddock_id: int, body: SendIn) -> dict:
    """Put the herd here at once: the paddock becomes the herd fence. Cows outside it are not cued until they walk
    in, which is why Move herd exists."""
    p = get(conn, paddock_id)
    return fences.create(conn, p["rings"][0], p["rings"][1:], p["zone_width_m"], None, body.delay_s, p["name"],
                         body.accept_warnings, paddock_id=paddock_id)


def split(conn, paddock_id: int, body: SplitIn) -> dict:
    """Cut a paddock in two along the straight line through two points (#100). The first piece keeps the paddock's
    id, history and notes under names[0]; the other becomes a new paddock. Keep-outs go with the piece they fall in
    (one cut through gets cut too). Each piece is checked by the collar's rules like any saved paddock. The herd's
    fence keeps its old shape until the herd is put in one of the pieces."""
    import math

    from shapely.geometry import LineString, MultiPolygon, Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import split as cut

    conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
    row = get(conn, paddock_id)
    names = [n.strip() for n in body.names]
    if not all(names) or names[0].lower() == names[1].lower():
        raise fences.Invalid(["give the two pieces two different names"])
    _named(conn, names[0], paddock_id)
    _named(conn, names[1])
    lon0, lat0 = row["rings"][0][0]
    k = 111_320 * math.cos(math.radians(lat0))
    to = lambda p: ((p[0] - lon0) * k, (p[1] - lat0) * 111_320)  # noqa: E731
    back = lambda p: [round(lon0 + p[0] / k, 7), round(lat0 + p[1] / 111_320, 7)]  # noqa: E731
    area = Polygon([to(p) for p in row["rings"][0]], [[to(p) for p in r] for r in row["rings"][1:]])
    if not area.is_valid:
        area = area.buffer(0)
    (x1, y1), (x2, y2) = to(body.line[0]), to(body.line[1])
    d = math.hypot(x2 - x1, y2 - y1)
    if d < 1:
        raise fences.Invalid(["draw the line with two points apart"])
    ux, uy, far = (x2 - x1) / d, (y2 - y1) / d, 1e5
    knife = LineString([(x1 - ux * far, y1 - uy * far), (x2 + ux * far, y2 + uy * far)])
    parts = sorted(cut(area, knife).geoms, key=lambda g: -g.area)
    if len(parts) < 2:
        raise fences.Invalid(["the line doesn't cross the paddock"])
    if len(parts) > 2:  # a concave paddock: two names can't hold three pieces, and dropping one loses ground (Codex #108 F3)
        raise fences.Invalid([f"this line cuts the paddock into {len(parts)} pieces: draw one that makes two"])
    # Each side of the line: its piece.
    side = lambda g: (g.representative_point().x - x1) * uy - (g.representative_point().y - y1) * ux  # noqa: E731
    a = next(g for g in parts if side(g) > 0)
    b = next((g for g in parts if side(g) < 0), None)
    if b is None:
        raise fences.Invalid(["the line doesn't cross the paddock"])
    if min(a.area, b.area) < 0.02 * area.area:
        raise fences.Invalid(["one piece would be tiny: move the line"])

    def rings(g):
        g = orient(g.simplify(0.3) if isinstance(g, Polygon) else g)
        ring = lambda r: [back(p) for p in list(r.coords)[:-1]]  # noqa: E731
        return ring(g.exterior), [ring(i) for i in g.interiors]

    first, second = rings(a), rings(b)
    zone = row["zone_width_m"]
    pa = PaddockIn(name=names[0], inclusion=first[0], exclusions=first[1], zone_width_m=zone)
    pb = PaddockIn(name=names[1], inclusion=second[0], exclusions=second[1], zone_width_m=zone)
    try:
        ra, wa = check(conn, pa)
    except fences.Invalid as e:
        raise fences.Invalid([f"{names[0]}: {t}" for t in e.errors]) from None
    try:
        rb, wb = check(conn, pb)
    except fences.Invalid as e:
        raise fences.Invalid([f"{names[1]}: {t}" for t in e.errors]) from None
    if conn.execute("SELECT count(*) AS n FROM paddock WHERE NOT archived").fetchone()["n"] >= MAX_PADDOCKS:
        raise HTTPException(409, f"a ranch holds {MAX_PADDOCKS} active paddocks: remove one first")
    conn.execute("UPDATE paddock SET name=%s, rings=%s WHERE id=%s", (names[0], json.dumps(ra), paddock_id))
    new = conn.execute("INSERT INTO paddock (name, rings, zone_width_m, created_ranch) VALUES (%s,%s,%s,%s) "
                       "RETURNING id", (names[1], json.dumps(rb), zone, ranch_now(conn))).fetchone()["id"]
    note = (["the herd's fence keeps the old shape until you put the herd in one of the pieces"]
            if herd_in(conn) == paddock_id else [])
    return {"ids": [paddock_id, new], "warnings": [f"{names[0]}: {w}" for w in wa] + [f"{names[1]}: {w}" for w in wb]
            + note}
