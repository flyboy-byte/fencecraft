"""The fence pipeline: check a drawn fence in the collar's own coordinates, encode it, and work out what each collar
should be sent (server/docs/data-model.md "Fence validation"). A fence that fails here never reaches a collar."""
from __future__ import annotations

import json
import math

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from shapely.validation import explain_validity

from opcodec import (DG_CONFIG, DG_FENCE, MAX_EXCL, MAX_VERTS, MT_CONFIG, MT_FENCE_OFF, ZONE_MAX_DM, ZONE_MIN_DM, Config,
                     FenceSpec)

from . import marks
from .db import get_meta, ranch_now, set_meta
from .ingest import CONFIG_RETRY_KEY

MAX_FRAMES = 64       # what the base radio holds for one download (BaseRadio::kMaxGroupFrames)
WALK_MPS = 1.0        # audio_scale_s x this must fit inside the warning zone
MAX_SPAN_M = 20_000   # a ranch fence bigger than this is a drawing mistake
MAX_LEAD_S = 30 * 86400


class Invalid(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


def _ring(points, what: str, errors: list[str]) -> list[tuple[float, float]]:
    try:
        ring = [(float(lon), float(lat)) for lon, lat in points]
    except (TypeError, ValueError):
        errors.append(f"{what}: points must be [lon, lat] pairs")
        return []
    if len(ring) > 1 and ring[0] == ring[-1]:
        ring = ring[:-1]
    if not 3 <= len(ring) <= MAX_VERTS:
        errors.append(f"{what}: needs 3 to {MAX_VERTS} corners, has {len(ring)}")
        return []
    if not all(math.isfinite(a) and math.isfinite(b) and -180 <= a <= 180 and -85 <= b <= 85 for a, b in ring):
        errors.append(f"{what}: a point is off the map")
        return []
    return ring


def measure(inclusion, exclusions) -> dict | None:
    """What a paddock holds, for the app: the area animals may graze (keep-outs taken out) in m² and the length of
    the outer line in m, both in the collar's own metre frame. None while the outline isn't a usable shape. It does
    not judge the fence: check() does that."""
    errors: list[str] = []
    inc = _ring(inclusion, "fence", errors)
    if not inc:
        return None
    excl = [r for r in (_ring(r, "keep-out", errors) for r in exclusions[:MAX_EXCL]) if r]
    rings = [[(x / 10, y / 10) for x, y in r] for r in FenceSpec(1, inc, excl).rings_dm()]
    outer, *holes = [Polygon(r) for r in rings]
    if not outer.is_valid or outer.area < 1:
        return None
    holes = [h for h in holes if h.is_valid]
    area = outer.difference(unary_union(holes)) if holes else outer
    return {"area_m2": round(area.area), "length_m": round(outer.exterior.length)}


def check(inclusion, exclusions, zone_w: float, audio_scale_s: int, version: int = 1, active_from: int = 0,
          positions: list[dict] = (), waters: list[dict] = (), land=None) -> tuple[FenceSpec, list[str]]:
    """Returns (spec, warnings) or raises Invalid. `positions`: [{"id", "name", "lat", "lon"}] last known.
    `waters`: [{"lat", "lon"}] of the water marked on the map; with none marked, nothing is said about water."""
    errors: list[str] = []
    warnings: list[str] = []
    if not ZONE_MIN_DM / 10 <= zone_w <= ZONE_MAX_DM / 10:
        errors.append(f"warning zone must be {ZONE_MIN_DM / 10:g} to {ZONE_MAX_DM / 10:g} m")
    if len(exclusions) > MAX_EXCL:
        errors.append(f"at most {MAX_EXCL} keep-out areas")
    inc = _ring(inclusion, "fence", errors)
    excl = [_ring(r, f"keep-out {i + 1}", errors) for i, r in enumerate(exclusions[:MAX_EXCL])]
    if errors:
        raise Invalid(errors)
    if land is not None and not Polygon(land).covers(Polygon(inc)):
        raise Invalid(["this shape extends beyond the simulated land boundary: keep the paddock and lane inside the land outline"])
    spec = FenceSpec(version, inc, excl, zone_w, active_from)
    frame = spec.frame()
    far = max(math.hypot(*frame.to_local(lat * 1e7, lon * 1e7)) for r in [inc] + excl for lon, lat in r)
    if far > MAX_SPAN_M:
        raise Invalid([f"the fence is more than {MAX_SPAN_M / 1000:g} km across"])

    # Everything below is in metres exactly as the collar will see it (rounded to 0.1 m).
    rings = [[(x / 10, y / 10) for x, y in r] for r in spec.rings_dm()]
    polys = []
    for i, r in enumerate(rings):
        what = "fence" if i == 0 else f"keep-out {i}"
        if any(math.dist(a, b) < 0.15 for a, b in zip(r, r[1:] + r[:1])):
            errors.append(f"{what}: two corners are on the same spot")
        p = Polygon(r)
        if not p.is_valid or p.area < 1:
            why = explain_validity(p).split("[")[0].strip().lower()
            errors.append(f"{what}: the outline crosses itself or is flat ({why})")
        polys.append(p)
    if errors:
        raise Invalid(errors)
    outer, holes = polys[0], polys[1:]
    for i, h in enumerate(holes, 1):
        if not outer.contains(h):
            errors.append(f"keep-out {i} must be entirely inside the fence")
        for j, other in enumerate(holes[:i - 1], 1):
            if h.intersects(other):
                errors.append(f"keep-out {j} and {i} overlap")
    if errors:
        raise Invalid(errors)
    area = outer.difference(unary_union(holes)) if holes else outer
    # At least 2 x zone + 5 m wide: shrink by half of that and the safe middle must survive in one piece.
    half = zone_w + 2.5
    middle = area.buffer(-half)
    if middle.is_empty:
        errors.append(f"too narrow: with a {zone_w:g} m warning zone it needs to be at least {2 * half:g} m wide")
    elif middle.geom_type == "MultiPolygon" and sum(g.area > 25 for g in middle.geoms) > 1:
        errors.append(f"it pinches to under {2 * half:g} m: animals could not pass between the parts without a cue")
    for i, h in enumerate(holes, 1):
        if h.distance(outer.exterior) < 2 * half:
            warnings.append(f"keep-out {i} is within {2 * half:g} m of the fence: the gap is all warning zone")
    try:
        blob_frames = spec.downlink_frames()
    except ValueError as e:
        errors.append(str(e))
        blob_frames = []
    if len(blob_frames) > MAX_FRAMES:
        errors.append("too many corners to send: simplify the shape")
    if errors:
        raise Invalid(errors)
    if audio_scale_s * WALK_MPS > zone_w:
        warnings.append(f"a walking animal can cross the {zone_w:g} m zone before the {audio_scale_s} s sound ends")

    if waters and not any(area.covers(Point(frame.to_local(w["lat"] * 1e7, w["lon"] * 1e7))) for w in waters):
        warnings.append("no water inside this fence (going by the water marked on the map)")

    outside, near = [], []
    for c in positions:
        if c.get("lat") is None:
            continue
        pt = Point(frame.to_local(c["lat"] * 1e7, c["lon"] * 1e7))
        if not area.contains(pt):
            outside.append(c["name"])
        elif area.boundary.distance(pt) < zone_w:
            near.append(c["name"])
    if outside:
        warnings.append(f"{len(outside)} animal{'s' if len(outside) > 1 else ''} would be outside "
                        f"({', '.join(outside[:5])}{'…' if len(outside) > 5 else ''}). They are not cued until they walk in")
    if near:
        warnings.append(f"{len(near)} would start in the warning zone")
    return spec, warnings


def audio_scale(conn) -> int:
    cfg = current_config(conn)
    return cfg["settings"]["audio_scale_s"] if cfg else Config(1).audio_scale_s


def positions(conn) -> list[dict]:
    return conn.execute("SELECT id, name, lat, lon FROM collar WHERE NOT retired AND fence_off_at IS NULL "
                        "AND lat IS NOT NULL").fetchall()


def move_preview(conn, spec: FenceSpec, now: int, activate: int, *, details=False) -> dict:
    """Summarize the target fence against recent collar fixes in the collar's coordinate frame."""
    cfg = current_config(conn)
    interval = cfg["settings"]["report_interval_min"] if cfg else Config(1).report_interval_min
    rings = [[(x / 10, y / 10) for x, y in ring] for ring in spec.rings_dm()]
    target = Polygon(rings[0], rings[1:])
    frame = spec.frame()
    counts = dict(inside=0, outside=0, uncertain=0)
    checks = []
    boundary = target.boundary
    outline = Polygon(rings[0])
    for row in conn.execute("SELECT id, name, lat, lon, last_fix FROM collar "
                            "WHERE NOT retired AND fence_off_at IS NULL ORDER BY id"):
        fix = row["last_fix"]
        distance = None
        if fix is None or row["lat"] is None or row["lon"] is None or not 0 <= now - fix <= interval * 120:
            reason = "unknown"
            counts["uncertain"] += 1
        else:
            point = Point(frame.to_local(row["lat"] * 1e7, row["lon"] * 1e7))
            # Use the same strict containment as check(), including on a keep-out edge.
            inside = target.contains(point)
            counts["inside" if inside else "outside"] += 1
            if not details:
                continue
            distance = boundary.distance(point)
            if inside and distance >= spec.zone_width_m:
                continue
            reason = "near" if inside else "keepout" if outline.contains(point) else "outside"
        if details:
            checks.append(dict(id=row["id"], name=row["name"], reason=reason, fix=fix,
                               distance_m=None if distance is None else round(distance, 1)))
    if details:
        counts.update(checks=checks, checked_at=now)
    return {**counts, "activate_at": activate, "report_interval_min": interval, "lead_s": activate - now}


def herd_fence(conn, active_by: int | None = None) -> dict | None:
    """The newest fence made for the whole herd; with `active_by`, the newest of those switched on by that time."""
    return conn.execute("SELECT * FROM fence WHERE herd AND (%s::bigint IS NULL OR active_from<=%s::bigint) "
                        "ORDER BY seq DESC LIMIT 1", (active_by, active_by)).fetchone()


def assign(conn, version: int, collars: list[int], now: int | None = None):
    """Give these collars a stored fence of their own, until the next herd fence. The radio carries it to each at its
    next report."""
    now = ranch_now(conn) if now is None else now
    for collar in collars:
        changed = conn.execute(
            "INSERT INTO collar_fence (collar_id, version, since) VALUES (%s,%s,%s) ON CONFLICT (collar_id) "
            "DO UPDATE SET version=EXCLUDED.version, since=EXCLUDED.since "
            "WHERE collar_fence.version<>EXCLUDED.version RETURNING 1", (collar, version, now)).fetchone()
        if changed:  # an old "stored" answer no longer counts: the collar may have replaced that fence since
            conn.execute("DELETE FROM delivery WHERE collar_id=%s AND grp=%s AND version=%s",
                         (collar, DG_FENCE, version))


def promote(conn, version: int):
    """Make a fence some collars hold the herd fence. Whoever has it is sent nothing new; it must be newer than the
    herd fence it replaces."""
    conn.execute("UPDATE fence SET herd=true, herd_from=%s WHERE version=%s", (ranch_now(conn), version))
    conn.execute("DELETE FROM collar_fence WHERE collar_id NOT IN "  # groups keep their own fence (A4)
                 "(SELECT id FROM collar WHERE group_id IS NOT NULL)")


# After a restore (deploy/restore.sh, OW-37) the newest fence on record is as old as the backup, and the herd may have moved
# since. Sending it would leave cows outside their fence, where a collar gives no cue. So the engine sends collars nothing
# and no move runs by itself until the owner sends the herd a fence. Meanwhile the base goes on with what it already had.
RESTORED_KEY = "restored"   # {"at": when, "fence": held?, "config": number to skip?}
RESTORED_SKIP = 1000        # fence and setting numbers used after the backup are unknown: start well past them


def held(conn) -> dict | None:
    plan = get_meta(conn, RESTORED_KEY)
    return plan if plan and plan.get("fence") else None


def refuse_held(conn):
    if held(conn):
        raise Invalid(["this ranch was restored from a backup: first send the herd the fence it is in now"])


def _free_version(conn, last: int, now: int) -> int:
    """The next 16-bit fence number nothing still depends on (F20, Codex #62): not a collar's own or group fence, not
    one a collar says it is running, not one waiting to switch on, not the herd's current one."""
    held = {r["v"] for r in conn.execute(
        "SELECT version AS v FROM collar_fence UNION SELECT fence_running FROM collar WHERE NOT retired "
        # the fence each collar last said it stored: still in its flash, waiting to switch, even if it is offline
        "UNION SELECT v FROM (SELECT DISTINCT ON (d.collar_id) d.version AS v FROM delivery d JOIN collar c "
        "  ON c.id=d.collar_id AND NOT c.retired WHERE d.grp=0 AND d.status=0 ORDER BY d.collar_id, d.at DESC) s "
        "UNION SELECT version FROM fence WHERE active_from>%s "
        "UNION (SELECT version FROM fence WHERE herd ORDER BY seq DESC LIMIT 1)", (now,))}
    for k in range(65535):
        version = (last + k) % 65535 + 1
        if version not in held:
            return version
    raise Invalid(["every fence number is still in use: finish or clear old fences first"])


def _keepouts_survive_fallback(spec: FenceSpec, keepouts: list) -> None:
    """Refuse a step whose outline fallback would lose a keep-out: in outer mode the collar checks the opened outline
    against this fence's own keep-outs only (geofence.cpp fence_evaluate), so one cut away or notched is no longer there."""
    if not keepouts:
        return
    frame = spec.frame()
    local = lambda r: Polygon([frame.to_local(lat * 1e7, lon * 1e7) for lon, lat in r])  # noqa: E731
    kept = unary_union([local(r) for r in spec.exclusions]).buffer(1.0) if spec.exclusions else Polygon()
    for i, r in enumerate(keepouts, 1):
        if local(r).difference(kept).area > 1.0:
            raise Invalid([f"keep-out {i} would be lost if a collar fell back to the opened fence: not closing past it"])


def create(conn, inclusion, exclusions, zone_w: float, active_from: int | None, delay_s: int, name: str,
           accept_warnings: bool, collars: list[int] | None = None, paddock_id: int | None = None,
           outer: list | None = None) -> dict:
    # `outer`: the opened fence's rings (outline, then its keep-outs) for a guided step (#111): a collar that falls back
    # to the outline still has only this fence's keep-outs, so every opened keep-out must be among them (Codex #108 F1).
    """Validate and store a new fence. Returns {"version", "warnings"} or {"needs_confirmation": warnings}.

    Without `collars` it is the herd fence: every collar gets it, and any fence of their own ends. With `collars` it is
    only theirs; the herd fence stays as it was."""
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (0x4F51,))  # one version number at a time
    now = ranch_now(conn)
    if active_from is None:
        active_from = now + delay_s
    if not now - MAX_LEAD_S <= active_from <= now + MAX_LEAD_S:
        raise Invalid(["the start time must be within 30 days"])
    last = conn.execute("SELECT version FROM fence ORDER BY seq DESC LIMIT 1").fetchone()
    restored = held(conn)
    if restored and collars is not None:
        refuse_held(conn)
    version = _free_version(conn, (last["version"] if last else 0) + (RESTORED_SKIP if restored else 0), now)
    placed = positions(conn)
    if collars is not None:
        collars = sorted(set(collars))
        known = {r["id"] for r in conn.execute("SELECT id FROM collar WHERE NOT retired AND id = ANY(%s)", (collars,))}
        if not collars or len(known) != len(collars):
            raise Invalid(["choose collars that are on this ranch"])
        if not herd_fence(conn):
            raise Invalid(["send the herd a fence first"])
        placed = [p for p in placed if p["id"] in known]
    spec, warnings = check(inclusion, exclusions, zone_w, audio_scale(conn), version, active_from, placed,
                           marks.waters(conn), land=marks.land(conn))
    if warnings and not accept_warnings:
        return {"needs_confirmation": warnings}
    if outer:  # a moving fence (move v8): sent to the collars; the ranch records and draws the moving ring
        _keepouts_survive_fallback(spec, outer[1:])
        spec.outer = [tuple(p) for p in outer[0]]
    rings = [spec.inclusion] + spec.exclusions
    outer = [list(p) for p in spec.inclusion]
    holes = [[list(p) for p in r] for r in spec.exclusions]
    geojson = {"type": "Polygon", "coordinates": [r + [r[0]] for r in [outer] + holes]}
    frames = [[t, p.hex()] for t, p in spec.downlink_frames()]
    conn.execute("DELETE FROM delivery WHERE grp=%s AND version=%s", (DG_FENCE, version))  # a wrapped number
    conn.execute("DELETE FROM fence WHERE version=%s", (version,))
    conn.execute("DELETE FROM collar_fence WHERE version=%s", (version,))
    conn.execute(
        "INSERT INTO fence (version, name, zone_width_m, rings, geom, active_from, created_ranch, frames, warnings, "
        "herd, paddock_id) VALUES (%s,%s,%s,%s, ST_SetSRID(ST_GeomFromGeoJSON(%s),4326), %s,%s,%s,%s,%s,%s)",
        (version, name[:80], zone_w, json.dumps(rings), json.dumps(geojson), active_from, now, json.dumps(frames),
         json.dumps(warnings), collars is None, paddock_id))
    if collars is None:  # the herd fence: collars in a group keep their group's fence (groups.py, A4)
        conn.execute("DELETE FROM collar_fence WHERE collar_id NOT IN "
                     "(SELECT id FROM collar WHERE group_id IS NOT NULL)")
    else:
        assign(conn, version, collars, now)
    if restored:  # the owner has said where the herd is: carry on as usual
        set_meta(conn, RESTORED_KEY, {**restored, "fence": False})
    return {"version": version, "warnings": warnings, "active_from": active_from}


def set_off_fence(conn, collar: int, off: bool, now: int | None = None):
    """Off fence (#106): her collar drops its fence and goes quiet (trailer, barn, vet) until she is put back on, when
    she gets the fence she would have had: her group's, her own or the herd's."""
    now = ranch_now(conn) if now is None else now
    if off:
        conn.execute("UPDATE collar SET fence_off_at=coalesce(fence_off_at, %s) WHERE id=%s", (now, collar))
        conn.execute("UPDATE alert SET cleared_at=now() WHERE collar_id=%s AND cleared_at IS NULL AND type IN "
                     "('escape','outside_fence','not_moving')", (collar,))
    else:
        was = conn.execute("UPDATE collar SET fence_off_at=NULL, fence_on_at=%s WHERE id=%s AND fence_off_at IS NOT NULL "
                           "RETURNING 1", (now, collar)).fetchone()
        if was:  # old "stored" answers predate the drop: she needs the fence again
            conn.execute("DELETE FROM delivery WHERE collar_id=%s AND grp=%s", (collar, DG_FENCE))


# ---- configuration (cue settings within the collar's hard limits) ----
TEMP_TTL_Q = 120  # a temporary setting (a move's faster reports) lasts 30 h on the collar, then it goes back by itself


def current_config(conn) -> dict | None:
    return conn.execute("SELECT * FROM config WHERE NOT private ORDER BY seq DESC LIMIT 1").fetchone()


def set_collar_config(conn, collar: int, report_min: int):
    """One collar reports at its own interval (a cow behind the push fence) until its collar_config row is removed.
    The rest of the settings follow the ranch's. Stored as a private config version, which collars accept like any."""
    have = conn.execute("SELECT c.settings FROM collar_config a JOIN config c USING (version) WHERE a.collar_id=%s",
                        (collar,)).fetchone()
    if have and have["settings"]["report_interval_min"] == report_min:
        return
    cfg = current_config(conn)
    c = Config(1)
    base = cfg["settings"] if cfg else {k: getattr(c, k) for k in
                                        ("audio_scale_s", "level", "training", "report_interval_min", "fix_interval_min")}
    settings = {**base, "report_interval_min": report_min, "ttl_q": TEMP_TTL_Q}
    same = conn.execute("SELECT version FROM config WHERE private AND settings=%s::jsonb", (json.dumps(settings),)).fetchone()
    version = same["version"] if same else set_config(conn, settings, private=True)
    conn.execute("INSERT INTO collar_config (collar_id, version) VALUES (%s,%s) ON CONFLICT (collar_id) "
                 "DO UPDATE SET version=EXCLUDED.version", (collar, version))


def set_config(conn, settings: dict, private: bool = False) -> int:
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (0x4F52,))
    last = conn.execute("SELECT version FROM config ORDER BY seq DESC LIMIT 1").fetchone()
    version = last["version"] % 65535 + 1 if last else 2  # collars start on 1, the built-in defaults
    restored = get_meta(conn, RESTORED_KEY) or {}
    if restored.get("config"):
        version = (version + RESTORED_SKIP) % 65535 + 1
        set_meta(conn, RESTORED_KEY, {**restored, "config": False})
    cfg = Config(version, **{**settings, "training": int(settings["training"])})
    if not 0 <= cfg.ttl_q <= 255:
        raise Invalid(["ttl_q must be 0-255"])
    if errors := cfg.validate():
        raise Invalid(errors)
    conn.execute("DELETE FROM delivery WHERE grp=%s AND version=%s", (DG_CONFIG, version))
    conn.execute("DELETE FROM config WHERE version=%s", (version,))
    conn.execute("INSERT INTO config (version, settings, private) VALUES (%s,%s,%s)",
                 (version, json.dumps(settings), private))
    return version


# ---- what the base radio should be holding ----
def desired_downlinks(conn) -> dict:
    """The whole list, so a reconnecting agent needs nothing else:
    {"blobs": {key: frames}, "items": [{"collar", "group", "tag", "blob"}]}.

    Each collar is sent its own fence if it has one, else the newest herd fence. A collar that would be left waiting
    for a scheduled one gets the herd fence running now first: it should never wait without a fence for a move that is
    hours away. A collar already holding a fence of its own is not put back on an older herd fence that way.
    """
    blobs: dict[str, list] = {}
    items: list[dict] = []
    now = ranch_now(conn)
    newest = herd_fence(conn)
    active = herd_fence(conn, now)
    cfg = current_config(conn)
    collars = conn.execute("SELECT id, fence_running, fence_off_at FROM collar WHERE NOT retired ORDER BY id").fetchall()
    own = {r["collar_id"]: r for r in conn.execute(
        "SELECT a.collar_id, f.version, f.active_from, f.frames FROM collar_fence a JOIN fence f USING (version)")}
    private = {r["version"] for r in conn.execute("SELECT version FROM fence WHERE NOT herd")}
    retry = get_meta(conn, "fence_retry") or {}  # F4: alerts.retry_stored bumps an attempt to make the agent re-send
    stored: set[tuple[int, int]] = {
        (r["collar_id"], r["version"]) for r in
        conn.execute("SELECT collar_id, version FROM delivery WHERE grp=%s AND status=0", (DG_FENCE,)).fetchall()}
    if cfg:
        c = Config(cfg["version"], **{**cfg["settings"], "training": int(cfg["settings"]["training"])})
        blobs[f"c{cfg['version']}"] = [[MT_CONFIG, c.encode().hex()]]
    mine_cfg = {r["collar_id"]: r for r in conn.execute(
        "SELECT a.collar_id, c.version, c.settings FROM collar_config a JOIN config c USING (version)")}
    for r in mine_cfg.values():
        c = Config(r["version"], **{**r["settings"], "training": int(r["settings"]["training"])})
        blobs[f"c{r['version']}"] = [[MT_CONFIG, c.encode().hex()]]
    herd_cfg = cfg
    cfg_retry = get_meta(conn, CONFIG_RETRY_KEY) or {}
    for col in collars:
        cfg = mine_cfg.get(col["id"]) or herd_cfg
        if col["fence_off_at"] is not None:  # off fence (#106): the one thing she is sent is "drop your fence"
            blobs.setdefault("off", [[MT_FENCE_OFF, "0000"]])
            items.append({"collar": col["id"], "group": DG_FENCE, "tag": 0, "blob": "off"})
            if cfg:
                items.append({"collar": col["id"], "group": DG_CONFIG, "tag": cfg["version"], "blob": f"c{cfg['version']}"})
            continue
        mine = own.get(col["id"])
        target = mine or newest
        if target:
            f = target
            if active and active["version"] != target["version"] and target["active_from"] > now:
                has = lambda v: col["fence_running"] == v or (col["id"], v) in stored
                bare = col["fence_running"] == 0 if mine else col["fence_running"] not in private
                if bare and not has(active["version"]) and not has(target["version"]):
                    f = active
            key = f"f{f['version']}"
            blobs.setdefault(key, f["frames"])
            again = retry.get(str(col["id"]))
            items.append({"collar": col["id"], "group": DG_FENCE, "tag": f["version"], "blob": key,
                          "attempt": again[1] if again and again[0] == f["version"] else 0})
        if cfg:
            items.append({"collar": col["id"], "group": DG_CONFIG, "tag": cfg["version"], "blob": f"c{cfg['version']}",
                          "attempt": cfg_retry.get(str(col["id"]), 0) if cfg["settings"].get("ttl_q") else 0})
    return {"blobs": blobs, "items": items}


# The collars a fence is meant for: a herd fence, those without one of their own; any other, those given it.
FOR_FENCE = ("collar c LEFT JOIN collar_fence a ON a.collar_id=c.id WHERE NOT c.retired AND c.fence_off_at IS NULL AND "
             "CASE WHEN (SELECT herd FROM fence WHERE version=%(v)s) THEN a.version IS NULL ELSE a.version=%(v)s END")


def delivery_counts(conn, version: int) -> dict:
    """Per fence: target (the collars meant to hold it), stored (acked it) and running (says it is using it)."""
    r = conn.execute(
        "SELECT count(*) AS target, "
        " count(*) FILTER (WHERE c.fence_running=%(v)s) AS running, "
        " count(*) FILTER (WHERE c.fence_running<>%(v)s AND EXISTS (SELECT 1 FROM delivery d WHERE d.collar_id=c.id "
        "   AND d.grp=0 AND d.version=%(v)s AND d.status=0)) AS stored "
        "FROM " + FOR_FENCE, {"v": version}).fetchone()
    return {**r, "waiting": r["target"] - r["running"] - r["stored"]}
