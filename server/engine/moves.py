"""Move herd: walk the herd to a new paddock (server/docs/engine.md "Move herd"; the design and why it is this way:
docs/history/scopes/herd-move-scope.md, decision #87, PROPOSED).

1. Open: the herd fence becomes the current paddock, the new one and any lane between them, as one shape.
2. Wait: until 9 in 10 of the cows heard lately are across: their last two reports inside the new paddock by the
   warning zone plus 5 m. Two, because the fence reaches a collar only at her next report, and a cow seen once just
   inside can have wandered back by then (audit 2026-11-30 M3). Never within one report interval of the switch, so
   every collar has been heard on the opened fence first (M1).
3. Close: each cow that is across gets the new paddock as a fence of her own; later ones as they arrive.
4. Done: when every collar runs it, it becomes the herd fence. No new download.

Cows in a group (groups.py) are not part of a move: they keep their group's fence and are not counted or waited for.
Nothing here cues an animal or asks anything new of a collar: the engine only chooses which fence each one is sent.
One move at a time. It lives in the ranch's `meta` table, so it needs no table of its own."""
import math

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from opcodec import MAX_EXCL, MAX_VERTS, Config, FenceSpec

from . import alerts, fences, guide, marks, paddocks
from .db import get_meta, ranch_now, set_meta

KEY = "herd_move"
LOG_KEY = "herd_move_log"    # finished moves, for playback
LOG_KEPT = 20
CLOSE_AT = 0.9               # start closing when this share of the cows heard lately are across
ACROSS_PAD_M = 5.0           # across: inside the new paddock by the warning zone plus this
FRESH_INTERVALS = 3          # a position older than this many report intervals says nothing about where a cow is
LATE_S = 24 * 3600           # then an alert names those still to go
JOIN_M = 0.5                 # drawn shapes this close together count as touching
SIMPLIFY_M = (0.2, 0.5, 1.0)  # how far the joined line may be straightened to fit a collar's corners
SLIVER_M2 = 4.0              # a smaller gap left between the shapes is filled


class MoveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paddock_id: int | None = None                                # a saved paddock to go to (#90); or draw one:
    inclusion: list = Field(default=[], max_length=200)          # the new paddock
    exclusions: list[list] = Field(default=[], max_length=20)    # its keep-outs
    lane: list | None = Field(default=None, max_length=200)      # joins the paddocks if they don't touch
    zone_width_m: float | None = None                            # of both fences; the current one's if not given
    name: str = Field(default="", max_length=60)
    delay_s: int = Field(default=0, ge=0, le=30 * 86400)         # never sooner than two report intervals
    close_at: float = Field(default=CLOSE_AT, ge=0.5, le=1)
    accept_warnings: bool = False
    mode: str = Field(default="open", pattern="^(open|guide)$")  # guide: close in behind the herd (guide.py, #100)
    guide_version: int = Field(default=6, ge=6, le=8)  # 7: push (push.py), 8: wrap (wrap.py): trials, private only
    report_min: int | None = Field(default=None, ge=1, le=60)    # report interval during the move (#108: a setting)
    lag_report_min: int | None = Field(default=None, ge=1, le=60)  # v7: and for a cow behind the push fence


LANES_KEY = "lanes"  # {"from>to": lane ring}: the lane last used between two paddocks


def lock(conn):
    # Serialize with fence creation so an operator edit never races a move.
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (0x4F51,))


def running(conn) -> dict | None:
    plan = get_meta(conn, KEY)
    return plan if plan and plan["state"] == "running" else None


def _interval(conn) -> int:
    cfg = fences.current_config(conn)
    return (cfg["settings"]["report_interval_min"] if cfg else Config(1).report_interval_min) * 60


def _shape(rings: list) -> tuple[FenceSpec, Polygon]:
    """A fence's usable area in the collar's own metre frame (keep-outs cut out)."""
    spec = FenceSpec(1, rings[0], rings[1:])
    return spec, rounded_area(spec)


def rounded_area(spec: FenceSpec):
    outer, *holes = [[(x / 10, y / 10) for x, y in r] for r in spec.rings_dm()]
    area = Polygon(outer)
    return area.difference(unary_union([Polygon(h) for h in holes])) if holes else area


def _inside(spec: FenceSpec, area, collar: dict) -> bool:
    return area.covers(Point(spec.frame().to_local(collar["lat"] * 1e7, collar["lon"] * 1e7)))


# ---- the opened fence ----
def join(current: list, destination: list, lane: list | None = None) -> list:
    """The current paddock, the lane and the new paddock as one fence: [outline, keep-out...] in [lon, lat].
    Keep-outs of both paddocks stay keep-outs. Raises fences.Invalid if the result isn't one fence a collar holds."""
    errors: list[str] = []
    lane_ring = fences._ring(lane, "lane", errors) if lane else None
    if errors:
        raise fences.Invalid(errors)
    lon0, lat0 = current[0][0]
    kx, ky = 111320 * math.cos(math.radians(lat0)), 111195

    def metres(ring):
        return Polygon([((lon - lon0) * kx, (lat - lat0) * ky) for lon, lat in ring])

    outlines = [metres(current[0]), metres(destination[0])] + ([metres(lane_ring)] if lane_ring else [])
    if not all(p.is_valid and p.area >= 1 for p in outlines):
        raise fences.Invalid(["an outline crosses itself or is flat"])
    mitre = {"join_style": "mitre"}
    merged = unary_union(outlines).buffer(JOIN_M, **mitre).buffer(-JOIN_M, **mitre)
    if merged.geom_type != "Polygon":
        raise fences.Invalid(["the lane doesn't reach both paddocks" if lane_ring else
                              "the two paddocks don't touch: draw a lane between them"])
    merged = Polygon(merged.exterior, [r for r in merged.interiors if Polygon(r).area >= SLIVER_M2])
    keep_outs = [metres(r) for r in current[1:] + destination[1:]]
    if keep_outs:
        merged = merged.difference(unary_union(keep_outs))
        if merged.geom_type != "Polygon":
            raise fences.Invalid(["a keep-out cuts the opened fence in two"])
    for tolerance in SIMPLIFY_M:
        simple = merged.simplify(tolerance, preserve_topology=True)
        rings = [list(r.coords)[:-1] for r in [simple.exterior, *simple.interiors]]
        if all(len(r) <= MAX_VERTS for r in rings):
            break
    else:
        raise fences.Invalid([f"the opened fence needs more than {MAX_VERTS} corners: draw simpler shapes"])
    if len(rings) - 1 > MAX_EXCL:
        raise fences.Invalid([f"the opened fence would have more than {MAX_EXCL} keep-out areas"])
    return [[[round(lon0 + x / kx, 7), round(lat0 + y / ky, 7)] for x, y in r] for r in rings]


class LaneIn(BaseModel):
    """O17: a lane between two saved paddocks, drawn for a rotation plan without moving anyone."""
    from_id: int
    to_id: int
    lane: list = Field(min_length=3, max_length=64)


def check_lane(conn, body: LaneIn) -> tuple[list, list[str]]:
    """The opened fence the lane makes (current paddock + lane + next) and its warnings, or raises Invalid. Same checks
    as a move's opened fence: it must reach both paddocks and leave room for the warning zone."""
    if body.from_id == body.to_id:
        raise fences.Invalid(["a lane joins two different paddocks"])
    a, b = paddocks.get(conn, body.from_id), paddocks.get(conn, body.to_id)
    zone = max(a["zone_width_m"], b["zone_width_m"])
    opened = join(a["rings"], b["rings"], body.lane)
    try:
        _, warnings = fences.check(opened[0], opened[1:], zone, fences.audio_scale(conn), land=marks.land(conn))
    except fences.Invalid as e:
        raise fences.Invalid([f"opened fence (a lane needs {2 * zone + 5:g} m of width): {text}"
                              for text in e.errors]) from None
    return opened, warnings


def save_lane(conn, body: LaneIn) -> dict:
    lock(conn)
    _, warnings = check_lane(conn, body)
    lanes = get_meta(conn, LANES_KEY) or {}
    set_meta(conn, LANES_KEY, {**lanes, f"{body.from_id}>{body.to_id}": body.lane, f"{body.to_id}>{body.from_id}": body.lane})
    return {"from_id": body.from_id, "to_id": body.to_id, "warnings": warnings}


def listed_lanes(conn) -> list[dict]:
    """O51: saved lanes, once per pair of paddocks that still exist: [{from_id, to_id, ring}]."""
    lanes = get_meta(conn, LANES_KEY) or {}
    ids = {r["id"] for r in conn.execute("SELECT id FROM paddock WHERE NOT archived")}
    out = []
    for key, ring in lanes.items():
        a, b = (int(x) for x in key.split(">"))
        if a < b and a in ids and b in ids:
            out.append({"from_id": a, "to_id": b, "ring": ring})
    return out


def delete_lane(conn, a: int, b: int):
    lanes = get_meta(conn, LANES_KEY) or {}
    set_meta(conn, LANES_KEY, {k: v for k, v in lanes.items() if k not in (f"{a}>{b}", f"{b}>{a}")})


def check_arrival_area(area, zone):
    """Planner and Move herd must agree on room to confirm arrival in the rounded fence."""
    if area.buffer(-(zone + ACROSS_PAD_M)).area < 100:
        raise fences.Invalid([f"new paddock: too narrow to tell who has arrived: it needs to be at least "
                              f"{2 * (zone + ACROSS_PAD_M):g} m wide with 100 m² left inside the arrival margin"])


def prepare(conn, body: MoveIn) -> dict:
    """Check a move without storing anything. Returns the shapes to send and what to warn about, or raises."""
    now = ranch_now(conn)
    current = fences.herd_fence(conn)
    if current is None:
        raise fences.Invalid(["send the herd a fence first"])
    if current["active_from"] > now:
        raise HTTPException(409, "wait for the scheduled fence to switch on first")
    if body.paddock_id is not None:  # a saved paddock: its shape, zone and name
        saved = paddocks.get(conn, body.paddock_id)
        if current.get("paddock_id") == body.paddock_id:
            raise fences.Invalid(["the herd is already in that paddock"])
        body = body.model_copy(update={"inclusion": saved["rings"][0], "exclusions": saved["rings"][1:],
                                       "name": body.name or saved["name"], "zone_width_m": body.zone_width_m
                                       if body.zone_width_m is not None else saved["zone_width_m"]})
    elif not body.inclusion:
        raise fences.Invalid(["choose the paddock to move to"])
    zone = body.zone_width_m if body.zone_width_m is not None else current["zone_width_m"]
    grouped = {r["id"] for r in conn.execute("SELECT id FROM collar WHERE group_id IS NOT NULL")}
    scale, water = fences.audio_scale(conn), marks.waters(conn)
    collars = [c for c in fences.positions(conn) if c["id"] not in grouped]  # a move leaves groups on their fence
    try:
        spec, _ = fences.check(body.inclusion, body.exclusions, zone, scale, land=marks.land(conn))
    except fences.Invalid as e:
        raise fences.Invalid([f"new paddock: {text}" for text in e.errors]) from None
    destination = [[list(p) for p in r] for r in [spec.inclusion] + spec.exclusions]
    local, area = _shape(destination)
    check_arrival_area(area, zone)
    opened = join(current["rings"], destination, body.lane)
    try:
        _, warnings = fences.check(opened[0], opened[1:], zone, scale, positions=collars, land=marks.land(conn))
    except fences.Invalid as e:
        raise fences.Invalid([f"opened fence (a lane needs {2 * zone + 5:g} m of width): {text}"
                              for text in e.errors]) from None
    if water and not any(area.covers(Point(local.frame().to_local(w["lat"] * 1e7, w["lon"] * 1e7))) for w in water):
        warnings.append("no water in the new paddock (going by the water marked on the map): once the fence closes "
                        "behind a cow she is cut off from the old water")
    fresh = FRESH_INTERVALS * _interval(conn)
    seen = {"inside": 0, "elsewhere": 0, "unknown": 0}
    for c in conn.execute("SELECT lat, lon, last_fix FROM collar "
                          "WHERE NOT retired AND group_id IS NULL AND fence_off_at IS NULL"):
        if c["last_fix"] is None or c["lat"] is None or now - c["last_fix"] > fresh:
            seen["unknown"] += 1
        else:
            seen["inside" if _inside(local, area, c) else "elsewhere"] += 1
    return {"current": current, "zone": zone, "destination": destination, "open": opened, "warnings": warnings,
            "name": body.name,
            "preview": seen, "begin": now + max(body.delay_s, 2 * _interval(conn))}


# ---- where everyone is ----
def tally(conn, plan: dict, now: int) -> dict:
    """Each active collar: "closed" (given the new fence), "across" (arrived, not yet given it), "waiting" (still to
    go) or "unknown" (no recent position). Positions from before the opened fence switched on don't count; "across"
    needs her last two positions inside. "silent": given the new fence a while ago, not running it, not heard since."""
    local, area = _shape(plan["destination"])
    core = area.buffer(-(plan["zone_width_m"] + ACROSS_PAD_M))
    fresh = FRESH_INTERVALS * _interval(conn)
    # Each collar's last two positions since the switch.
    fixes: dict[int, list[dict]] = {}
    for r in conn.execute(
            "SELECT collar_id, lat, lon FROM (SELECT collar_id, ST_Y(geom) AS lat, ST_X(geom) AS lon, row_number() "
            "OVER (PARTITION BY collar_id ORDER BY time DESC) AS k FROM report WHERE time>=to_timestamp(%s) "
            "AND geom IS NOT NULL) r WHERE k<=2", (plan["begin"],)).fetchall():
        fixes.setdefault(r["collar_id"], []).append(r)
    cows, loose = [], 0
    for c in conn.execute("SELECT c.id, c.name, c.lat, c.lon, c.last_fix, c.last_rx, c.last_status, c.fence_running, "
                          "a.version AS own, a.since FROM collar c LEFT JOIN collar_fence a ON a.collar_id=c.id "
                          "WHERE NOT c.retired AND c.group_id IS NULL AND c.fence_off_at IS NULL ORDER BY c.id").fetchall():  # groups, off fence: stay put
        known = c["last_fix"] is not None and c["lat"] is not None and now - c["last_fix"] <= fresh
        two = fixes.get(c["id"], [])
        position = ("unknown" if not known or c["last_fix"] < plan["begin"] else
                    "across" if len(two) == 2 and all(_inside(local, core, f) for f in two) else "waiting")
        report_fresh = c["last_rx"] is not None and now - c["last_rx"] <= fresh
        silent = False
        if plan["dest"] is not None and (c["own"] == plan["dest"] or plan.get("mode") == "guide"):
            where = "closed"
            since = c["since"] if c["own"] == plan["dest"] else plan["final_sent_at"]
            silent = c["fence_running"] != plan["dest"] and now - since > fresh and not report_fresh
        else:
            where = position
        inside = known and _inside(local, area, c)
        if not inside:
            loose += 1  # outside or location unknown if the fence closed now
        # A fence ACK can arrive without a position. Require a valid position report
        # after the final send, including if the latest status lost GPS.
        arrival = "unknown"
        if (known and plan.get("final_sent_at") is not None
                and plan["final_sent_at"] < c["last_fix"] <= now and c["last_fix"] == c["last_status"]):
            arrival = "inside" if inside else "outside"
        cows.append({"id": c["id"], "name": c["name"], "where": where, "arrival": arrival, "running": c["fence_running"],
                     "silent": silent, "position": position, "last_rx": c["last_rx"], "last_fix": c["last_fix"],
                     "report_fresh": report_fresh,
                     "status_fresh": c["last_status"] is not None and now - c["last_status"] <= fresh})
    count = {k: sum(c["where"] == k for c in cows) for k in ("closed", "across", "waiting", "unknown")}
    heard = len(cows) - count["unknown"]
    return {"cows": cows, "total": len(cows), "heard": heard,
            "needed": max(1, math.ceil(plan["close_at"] * heard - 1e-9)), "loose_if_closed": loose, **count,
            "running_new": sum(plan["dest"] is not None and c["running"] == plan["dest"] for c in cows),
            "across": count["closed"] + count["across"]}  # arrived, whether or not given the new fence yet


def status(conn) -> dict | None:
    """The move for the app: the plan and, while it runs, where everyone is."""
    plan = get_meta(conn, KEY)
    if not plan:
        return None
    if plan["state"] != "running":
        return plan
    return {**plan, **tally(conn, plan, ranch_now(conn))}


def history(conn, since: int) -> list[dict]:
    """Moves under way at any time since `since`, for playback."""
    past = get_meta(conn, LOG_KEY, [])
    now = running(conn)
    return [{k: m.get(k) for k in ("name", "destination", "open", "begin", "ended", "state")}
            for m in past + ([now] if now else []) if (m.get("ended") or since) >= since]


# ---- the rancher's actions ----
def start(conn, body: MoveIn) -> dict:
    """Send the opened fence. Returns the move, or {"needs_confirmation": warnings}."""
    lock(conn)
    fences.refuse_held(conn)
    if running(conn):
        raise HTTPException(409, "finish or cancel the current move first")
    if body.report_min or body.lag_report_min:
        from . import training
        if training.active(conn):
            raise HTTPException(409, "Stop the training week before using faster collar reports")
    p = prepare(conn, body)
    if p["warnings"] and not body.accept_warnings:
        return {"needs_confirmation": p["warnings"]}
    now = ranch_now(conn)
    name = p["name"].strip() or "New paddock"
    sent = fences.create(conn, p["open"][0], p["open"][1:], p["zone"], p["begin"], 0, f"Opened for {name}", True)
    plan = {"state": "running", "stage": "opening", "name": name, "zone_width_m": p["zone"],
            "destination": p["destination"], "previous": p["current"]["version"], "open": sent["version"], "dest": None,
            "started": now, "begin": p["begin"], "close_at": body.close_at, "ended": None, "reason": None,
            "paddock_id": body.paddock_id,
            "warnings": p["warnings"]}
    if body.mode == "guide":
        grouped = {r["id"] for r in conn.execute("SELECT id FROM collar WHERE group_id IS NOT NULL")}
        herd = [c for c in fences.positions(conn) if c["id"] not in grouped]
        plan.update(guide.setup(p["open"], p["destination"], herd, marks.waters(conn), p["current"]["rings"]), opened_rings=p["open"],
                    v=body.guide_version, lag_report_min=body.lag_report_min)
    cfg = fences.current_config(conn)
    if body.report_min:  # move mode: faster reports for this move only, restored by _end
        usual = dict(cfg["settings"]) if cfg else _default_settings()
        plan["usual_settings"] = usual
        fences.set_config(conn, {**usual, "report_interval_min": body.report_min, "ttl_q": fences.TEMP_TTL_Q})
        plan["fast_config_seq"] = fences.current_config(conn)["seq"]
        plan["fast_until"] = now + fences.TEMP_TTL_Q * 900  # the collars go back by themselves then; so does the engine
    set_meta(conn, KEY, plan)
    if body.lane and body.paddock_id is not None:  # remembered for the rotation plan (rotation.py)
        frm = paddocks.herd_in(conn, now)
        if frm is not None:
            lanes = get_meta(conn, LANES_KEY) or {}
            set_meta(conn, LANES_KEY, {**lanes, f"{frm}>{body.paddock_id}": body.lane, f"{body.paddock_id}>{frm}": body.lane})
    return status(conn)


def _default_settings() -> dict:
    c = Config(1)
    return {k: getattr(c, k) for k in ("audio_scale_s", "level", "training", "report_interval_min", "fix_interval_min")}


def _slow_down(conn, plan: dict):
    """Back to the usual report rate (and every collar's own faster rate ended)."""
    if plan.get("usual_settings"):
        usual = plan.pop("usual_settings")
        cfg = fences.current_config(conn)
        seq = plan.pop("fast_config_seq", None)
        # A later owner save supersedes the move's temporary settings. Use the database sequence,
        # not its wrapping wire version. Older running moves lack the sequence; a lasting save
        # still unambiguously supersedes their temporary configuration.
        if cfg and cfg["settings"].get("ttl_q") and (seq is None or cfg["seq"] == seq):
            fences.set_config(conn, usual)
    conn.execute("DELETE FROM collar_config")
    set_meta(conn, fences.CONFIG_RETRY_KEY, {})


def _end(conn, plan: dict, state: str, reason: str | None):
    _slow_down(conn, plan)
    plan.update(state=state, reason=reason, ended=ranch_now(conn))
    set_meta(conn, KEY, plan)
    set_meta(conn, LOG_KEY, (get_meta(conn, LOG_KEY, []) + [plan])[-LOG_KEPT:])
    alerts.clear(conn, "move_waiting")


def _current(conn) -> dict:
    lock(conn)
    advance(conn)  # a fence sent a moment ago has already ended the move
    plan = running(conn)
    if not plan:
        raise HTTPException(409, "no move is running")
    return plan


def close_now(conn) -> dict:
    """Give everyone the new paddock at once. Whoever isn't in it is not cued until she walks in."""
    plan = _current(conn)
    loose = tally(conn, plan, ranch_now(conn))["loose_if_closed"]
    if plan["dest"] is None:
        plan["dest"] = fences.create(conn, plan["destination"][0], plan["destination"][1:], plan["zone_width_m"],
                                     None, 0, plan["name"], True, paddock_id=plan.get("paddock_id"))["version"]
    else:
        fences.promote(conn, plan["dest"])
    _end(conn, plan, "complete", f"Closed by hand with {loose} not seen inside." if loose else "Closed by hand.")
    return status(conn)


def cancel(conn) -> dict:
    """Stop the move without leaving anyone outside a fence. Before the opened fence is due, everyone is sent the old
    one again; after that the opened one. Always as a new version: a collar answers "already have it" to the fence it
    is running and keeps any later one it has stored, so only a new fence is sure to replace what it holds."""
    plan = _current(conn)
    now = ranch_now(conn)
    # One report interval is enough for every collar to be offered the old fence again before the switch.
    early = now < plan["begin"] - _interval(conn)
    keep = conn.execute("SELECT * FROM fence WHERE version=%s", (plan["previous"] if early else plan["open"],)).fetchone()
    if keep is None:  # its number has been used again since
        raise HTTPException(409, "that fence is gone: send the herd a fence instead")
    fences.create(conn, keep["rings"][0], keep["rings"][1:], keep["zone_width_m"], None, 0, keep["name"], True,
                  paddock_id=keep.get("paddock_id"))  # still the same paddock
    target = "old fence" if early else (
        "fence reached by the guided move" if plan.get("mode") == "guide" else "opened fence")
    _end(conn, plan, "cancelled", f"Cancelled. The {target} was requested again. "
         "Check collar delivery before relying on it." + ("" if early else " Send a fence to change it."))
    return status(conn)


HERD_CONFIRM = 2 / 3  # share of the move's collars running a guided step before the next: "the herd", not every one
# (owner chose waiting for the herd, 2026-12-11; two thirds PROPOSED, Claude: one lost radio in three doesn't stall it)


def _arrival_note(conn, plan, cows, reports):
    """After confirmation only, say which destination fixes were also in the previous fence."""
    if plan.get("previous") is None:
        return ""
    # The guide and tally take separate snapshots. Don't describe a different set of fixes.
    if {c["id"]: c["last_fix"] for c in cows} != {r["id"]: r["last_fix"] for r in reports}:
        return ""
    old = conn.execute("SELECT rings FROM fence WHERE version=%s", (plan["previous"],)).fetchone()
    if not old:
        return ""
    spec, area = _shape(old["rings"])
    shared = sum(_inside(spec, area, c) for c in cows)
    if not shared:
        return ""
    return (f" {shared} of {len(cows)} reported positions fell on ground shared with the previous paddock."
            " Check whether the herd reached fresh grass.")


def _guide(conn, plan: dict, now: int) -> bool:
    """One look at a guided move (guide.py). True when it finished."""
    # ORDER BY id: the push fence's choices must not depend on where rows sit on disk (2026-12-12: a new collar column
    # changed the order and moved a lag decision by one report).
    cows = conn.execute("SELECT id, lat, lon, last_fix FROM collar WHERE NOT retired AND group_id IS NULL "
                        "AND fence_off_at IS NULL ORDER BY id").fetchall()
    t = tally(conn, plan, now)
    if plan.get("dest") is not None:
        if not t["cows"]:
            plan["reason"] = "No active collars to confirm arrival."
            return False
        left = t["total"] - t["running_new"]
        if not left and not plan.get("lagging"):
            missing = []
            for state, label in (("outside", "outside"), ("unknown", "without a current position")):
                names = [c["name"] for c in t["cows"] if c["arrival"] == state]
                if names:
                    missing.append(f"{len(names)} {label} ({_names(names)})")
            if missing:
                plan["reason"] = "Final fence running. Waiting for the herd: " + "; ".join(missing) + "."
                return False
            steps = plan["steps"] + 1
            reason = (f"Guided in after {steps} {'step' if steps == 1 else 'steps'}. "
                      "Every collar runs the new fence and reported inside.")
            _end(conn, plan, "complete", reason + _arrival_note(conn, plan, cows, t["cows"]))
            return True
        plan["reason"] = (f"Final fence sent: waiting for {left} collar{'s' if left != 1 else ''} to run it."
                          if left else "Waiting for the remaining cattle to catch up.")
        if plan.get("lagging"):  # v7: those still behind keep closing in on their own
            out = guide.step(conn, plan, now, cows, _interval(conn))
            if out and out.get("v7"):
                _push(conn, plan, now, out)
        return False
    out = guide.step(conn, plan, now, cows, _interval(conn))
    if out is None:
        return False
    if out.get("v7"):
        return _push(conn, plan, now, out)
    # Shrink again only once most of the herd runs the last fence sent (owner, 2026-12-11, Codex #108 F4): no collar is
    # left two fences behind. Giving up (the whole opened fence again) never waits; v7 keeps its per-cow pace above.
    if not out.get("give_up") and plan.get("open") is not None and t["cows"]:
        ran = sum(c["running"] == plan["open"] for c in t["cows"])
        if ran < math.ceil(HERD_CONFIRM * len(t["cows"])):
            plan["reason"] = (f"Waiting for the herd to run the last fence before closing in further: {ran} of "
                              f"{len(t['cows'])} collars have it.")
            return False
    if out.get("give_up"):  # back to the whole opened fence; the ordinary move takes it from here
        sent = fences.create(conn, plan["opened_rings"][0], plan["opened_rings"][1:], plan["zone_width_m"], None, 0,
                             f"Opened for {plan['name']}", True)
        plan.pop("lagging", None)
        conn.execute("DELETE FROM collar_config")
        plan.update(mode="open", open=sent["version"], gave_up_at=now, give_ups=plan.get("give_ups", 0) + 1, reason=f"Guiding stopped ({out['give_up']}): the way is open "
                    "again. It tries again once the herd has settled.")
        alerts.clear(conn, "move_waiting")  # this news replaces any older wait
        alerts.raise_alert(conn, "move_waiting", f"Move to {plan['name']}: {plan['reason']}", t=now)
        plan["guide_alert"] = True  # stays open until the move ends; the late/silent check below must not clear it
        return False
    if out.get("final"):
        plan["dest"] = fences.create(conn, plan["destination"][0], plan["destination"][1:], plan["zone_width_m"],
                                     None, 0, plan["name"], True, paddock_id=plan.get("paddock_id"))["version"]
        plan.update(open=plan["dest"], stage="closing", final_sent_at=now,
                    reason="Final fence sent: waiting for every collar to run it.")
        return False
    try:
        sent = fences.create(conn, out["rings"][0], out["rings"][1:], out.get("zone_width_m", plan["zone_width_m"]),
                             None, 0, guide.fence_name(plan), True, outer=plan["opened_rings"])  # #111: every step
    except fences.Invalid as e:
        plan.update(reason=f"Couldn't make the next smaller fence ({'; '.join(e.errors)}): waiting.", last_step=now)
        return False
    if out.get("wrap"):
        plan["wrap_rings"] = out["rings"]
    plan.update(open=sent["version"], back_m=out["back_m"], steps=plan["steps"] + 1, last_step=now, moved_at=now,
                reason=f"Closing in behind the herd: step {plan['steps'] + 1}.")
    if plan.pop("guide_alert", False):  # walking on again: the stall is over
        alerts.clear(conn, "move_waiting")
    return False


def _guide_again(conn, plan: dict, now: int) -> bool:
    """A guided move that gave up (v6 only) starts guiding again once the herd has settled. True when it does."""
    if plan.get("v") != 6 or not plan.get("opened_rings") or plan["dest"] is not None:
        return False
    if plan.get("gave_up_at") is None:  # gave up before 2026-12-22, when nothing tried again
        plan["gave_up_at"] = plan["last_step"] or plan["begin"]
    cows = conn.execute("SELECT id, lat, lon, last_fix, fence_running FROM collar WHERE NOT retired AND group_id IS NULL "
                        "AND fence_off_at IS NULL ORDER BY id").fetchall()
    if not guide.quiet_again(conn, plan, now, cows, _interval(conn)):
        return False
    old = conn.execute("SELECT rings FROM fence WHERE version=%s", (plan["previous"],)).fetchone()
    steps = plan["steps"]
    plan.update(guide.setup(plan["opened_rings"], plan["destination"], cows, marks.waters(conn), old and old["rings"]))
    plan.update(steps=steps, moved_at=now, guide_since=now, stage="guiding",
                reason="The herd has settled: guiding again.")
    # Its "guiding stopped" alert is no longer true, and it was hiding the late and silent ones (OW-20 F3).
    plan.pop("guide_alert", None)
    alerts.clear(conn, "move_waiting")
    return True


def _push(conn, plan: dict, now: int, out: dict) -> bool:
    """Send what the push fence (push.py) chose: the herd's next fence, then each lagging cow her own (a new herd fence
    ends own fences, so they go after it, in the same transaction: she is never sent the herd's)."""
    v, zone = out["v7"], out["zone_width_m"]
    if v["herd"] and plan.get("dest") is None:
        if v["final"]:
            plan["dest"] = fences.create(conn, plan["destination"][0], plan["destination"][1:], plan["zone_width_m"],
                                         None, 0, plan["name"], True, paddock_id=plan.get("paddock_id"))["version"]
            plan.update(open=plan["dest"], stage="closing", final_sent_at=now, herd_rings=plan["destination"],
                        back_m=v["back_m"])
        else:
            try:
                sent = fences.create(conn, v["herd"][0], v["herd"][1:], zone, None, 0, guide.fence_name(plan), True,
                                     outer=plan["opened_rings"])
            except fences.Invalid as e:  # e.g. a keep-out the outline fallback would lose (#108 F1): wait
                plan.update(reason=f"Couldn't make the next smaller fence ({'; '.join(e.errors)}): waiting.", last_step=now)
                return False
            plan.update(open=sent["version"], back_m=v["back_m"], steps=plan["steps"] + 1, last_step=now, moved_at=now,
                        herd_rings=v["herd"])
    sent_versions = plan.setdefault("own_versions", {})
    for cid, rings in v["own"].items():
        have = conn.execute("SELECT f.rings FROM collar_fence a JOIN fence f USING (version) WHERE a.collar_id=%s",
                            (cid,)).fetchone()
        if not have or have["rings"] != rings:
            for shape in (rings, plan["opened_rings"]):  # a shape a collar refuses: she gets the whole opened ground
                try:
                    sent_versions[str(cid)] = fences.create(conn, shape[0], shape[1:], zone, None, 0,
                                                            f"Catching up ({cid})", True, [cid],
                                                            outer=plan["opened_rings"])["version"]
                    break
                except fences.Invalid:
                    continue
        if plan.get("lag_report_min"):
            fences.set_collar_config(conn, cid, plan["lag_report_min"])
    for cid in v["rejoin"]:
        conn.execute("DELETE FROM collar_fence WHERE collar_id=%s", (cid,))
        conn.execute("DELETE FROM collar_config WHERE collar_id=%s", (cid,))
        sent_versions.pop(str(cid), None)
    behind = len(plan.get("lagging") or {})
    plan["reason"] = v["reason"] or (f"Pushing: step {plan['steps']}." if plan.get("dest") is None else
                                     "Final fence sent: waiting for the collars.")
    if behind:
        plan["reason"] += f" {behind} behind, closing in on {'their' if behind > 1 else 'her'} own."
    return False


def _names(names: list[str]) -> str:
    return ", ".join(names[:5]) + ("…" if len(names) > 5 else "")


# ---- the engine's turn ----
def advance(conn):
    """Take the next step if it is time. Called every few seconds by whoever runs the ranch's jobs."""
    if not running(conn):
        return
    lock(conn)
    plan = running(conn)
    if not plan:
        return
    now = ranch_now(conn)
    herd = fences.herd_fence(conn)
    if herd is None or herd["version"] != plan["open"]:
        _end(conn, plan, "stopped", "A different fence was sent. The move stopped.")
        return
    before = dict(plan)
    if plan.get("fast_until") and now >= plan["fast_until"] and (plan.get("usual_settings") or plan.get("lag_report_min")):
        # The collars' faster reports have lapsed (fences.TEMP_TTL_Q): expect the usual rate from here on.
        _slow_down(conn, plan)
        plan["lag_report_min"] = None
    if now < plan["begin"]:
        plan["reason"] = "Waiting for the opened fence to switch on."
    else:
        t = tally(conn, plan, now)
        if plan.get("mode") == "guide":
            plan["stage"] = "closing" if plan["dest"] is not None else "guiding"
            if _guide(conn, plan, now):
                return
        elif plan["dest"] is None and _guide_again(conn, plan, now):
            pass
        elif plan["dest"] is None:
            plan["stage"] = "waiting"
            # With most of the herd unheard (the base or radio down, say) "9 in 10" of the rest says nothing.
            if now < plan["begin"] + _interval(conn):
                plan["reason"] = "Waiting for every collar to report on the opened fence."
            elif t["heard"] * 2 < t["total"] or not t["heard"]:
                plan["reason"] = "Waiting to hear from the herd."
            elif t["across"] < t["needed"]:
                plan["reason"] = f"Waiting for {t['needed']} to be across before closing."
            else:
                arrived = [c["id"] for c in t["cows"] if c["where"] == "across"]
                try:
                    plan["dest"] = fences.create(conn, plan["destination"][0], plan["destination"][1:],
                                                 plan["zone_width_m"], None, 0, plan["name"], True, arrived,
                                                 paddock_id=plan.get("paddock_id"))["version"]
                except fences.Invalid as e:
                    _end(conn, plan, "stopped", str(e))
                    return
                plan.update(stage="closing", reason="Closing behind each cow as she arrives.")
        else:
            arrived = [c["id"] for c in t["cows"] if c["where"] == "across"]
            if arrived:
                fences.assign(conn, plan["dest"], arrived, now)
            elif t["cows"] and all(c["where"] == "closed" and c["running"] == plan["dest"] for c in t["cows"]):
                fences.promote(conn, plan["dest"])
                _end(conn, plan, "complete", None)
                return
        late = [c["name"] for c in t["cows"] if c["where"] not in ("closed", "across") or (
            plan.get("mode") == "guide" and plan["dest"] is not None and c["arrival"] != "inside")] if (
            now - plan["begin"] >= LATE_S) else []
        silent = [c["name"] for c in t["cows"] if c["silent"]]
        if plan.get("guide_alert"):  # the guided move's own alert (stalled, or gave up) is open: leave it be
            late = silent = None
        parts = [late and f"{len(late)} not across after {LATE_S // 3600} h ({_names(late)})",
                 silent and f"{len(silent)} given the new paddock but not heard lately ({_names(silent)})"]
        if late or silent:
            message = f"Move to {plan['name']}: " + "; ".join(p for p in parts if p)
            if not alerts.raise_alert(conn, "move_waiting", message, t=now):  # already open: keep it current
                conn.execute("UPDATE alert SET message=%s WHERE type='move_waiting' AND cleared_at IS NULL "
                             "AND message<>%s", (message, message))
        elif not plan.get("guide_alert"):
            alerts.clear(conn, "move_waiting")
    if plan != before:
        set_meta(conn, KEY, plan)
