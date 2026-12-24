"""Alert rules. One open alert per collar and type; ntfy and web push (webpush.py, #141) send them to phones.

The thresholds and the list itself are PROPOSED (Claude): see server/docs/engine.md.
"""
from __future__ import annotations

import logging
import math
import re

import httpx

from .db import get_meta, ranch_now, set_meta

log = logging.getLogger("engine.alerts")

ESCAPED, OUTSIDE_ON_ACTIVATION = 3, 4
SF_STIM_FAULT = 8

# type -> (title, ntfy priority 1-5)
KINDS = {
    "escape": ("Animal escaped", 5), "escape_at_line": ("Cues stopped at the line", 4),
    "outside_fence": ("Outside the new fence", 4),
    "stim_fault": ("Pulse board fault", 4), "misfire": ("Pulse misfire", 3), "collar_off": ("Check collar fit", 4),
    "overtemp": ("Collar too hot", 3), "low_battery": ("Low battery", 3), "gps_lost": ("No GPS", 2),
    "many_pulses": ("Many pulses today", 4), "collar_silent": ("Collar not heard", 3),
    "base_offline": ("Base station offline", 5), "base_dropped": ("Base dropped old reports", 3), "radio_offline": ("Base radio unplugged", 5),
    "herd_silent": ("No collar heard", 5),
    "fence_behind": ("Fence not on every collar", 3), "move_waiting": ("Not everyone has moved", 3),
    "not_moving": ("Hasn't moved", 4), "rotation_waiting": ("Rotation needs you", 3),
}
# The owner chooses which types reach the phone (all stay listed in the app). Welfare ones can't be switched off
# (app-gaps §4, PROPOSED). Stored in meta as a list of the types switched off.
PUSH_OFF_KEY = "alert_push_off"
ALWAYS_PUSHED = {"escape", "many_pulses", "base_offline"}
# "Hasn't moved": every position over this long within this radius while the rest of the herd moved (app-gaps §4).
STILL_S, STILL_M, HERD_MOVED_M, STILL_CHECK_S = 8 * 3600, 25.0, 100.0, 600
HERD_SHARE = 0.85  # this share of the herd must have moved HERD_MOVED_M+ for a still cow to stand out


def push_off(conn) -> set[str]:
    return set(get_meta(conn, PUSH_OFF_KEY) or []) - ALWAYS_PUSHED


def set_push_off(conn, types: list[str]):
    unknown = set(types) - set(KINDS)
    if unknown:
        raise ValueError(f"unknown alert types: {', '.join(sorted(unknown))}")
    on_again = push_off(conn) - set(types)
    set_meta(conn, PUSH_OFF_KEY, sorted(set(types) - ALWAYS_PUSHED))
    if on_again:  # Codex #77: switched back on: the ones still open and never sent go to phones now
        conn.execute("UPDATE alert SET muted=false WHERE muted AND sent_at IS NULL AND cleared_at IS NULL "
                     "AND type = ANY(%s)", (sorted(on_again),))


def not_moving(conn, now: int):
    """A cow whose every fix in the last 8 h is within 25 m of the others, while 85 % of the herd moved 100 m+:
    down, stuck or caught. A resting night doesn't fire it: then everyone is still."""
    last = get_meta(conn, "still_checked") or 0
    if 0 <= now - last < STILL_CHECK_S:
        return
    set_meta(conn, "still_checked", now)
    rows = conn.execute(
        "SELECT collar_id, ST_Y(geom) AS lat, ST_X(geom) AS lon, extract(epoch FROM time)::bigint AS t FROM report "
        "WHERE geom IS NOT NULL AND time > to_timestamp(%s) AND collar_id NOT IN "
        "(SELECT id FROM collar WHERE fence_off_at IS NOT NULL) ORDER BY collar_id, time",  # off fence: barn, trailer
        (now - STILL_S,)).fetchall()
    by = {}
    for r in rows:
        by.setdefault(r["collar_id"], []).append(r)
    spread = {}
    for cid, pts in by.items():
        if len(pts) < 4 or pts[-1]["t"] - pts[0]["t"] < 0.85 * STILL_S:
            continue  # not enough of the window to judge
        lat0 = sum(p["lat"] for p in pts) / len(pts)
        lon0 = sum(p["lon"] for p in pts) / len(pts)
        k = 111_320 * math.cos(math.radians(lat0))
        spread[cid] = max(math.hypot((p["lon"] - lon0) * k, (p["lat"] - lat0) * 111_320) for p in pts)
    if len(spread) < 3:
        return
    # Most of the herd must have moved, not just half: on 2026-12-01 8 of 30 live cows rested through the evening and
    # all fired against a median rule. A cow down or caught is an outlier; a quarter of the herd resting is not.
    moved = sum(m > HERD_MOVED_M for m in spread.values())
    for cid, m in spread.items():
        if m < STILL_M and moved >= HERD_SHARE * (len(spread) - 1):  # of the others
            raise_alert(conn, "not_moving", f"{name_of(conn, cid)} has stayed within {m:.0f} m for 8 h while the "
                        "herd moved. Check on her", cid, now)
        elif m > 2 * STILL_M:
            clear(conn, "not_moving", cid)


def in_feet(text: str) -> str:
    """The phone reads feet and miles, like the app (app/web/ui.js inFeet); the ranch keeps metres."""
    def say(m):
        feet = float(m[1].replace(",", "")) * 3.280839895
        return f"{feet / 5280:.1f} mi" if feet >= 2640 else f"{round(feet) if feet < 100 else round(feet / 10) * 10:,} ft"
    return re.sub(r"(\d[\d,]*(?:\.\d+)?) m\b(?![²\w/])", say, text)


def raise_alert(conn, kind: str, message: str, collar: int | None = None, t: int | None = None) -> bool:
    if collar is not None and conn.execute("SELECT 1 FROM collar WHERE id=%s AND retired", (collar,)).fetchone():
        return False  # a retired collar (one swapped off a cow, say) still reports into history, never into alerts
    row = conn.execute(
        "INSERT INTO alert (collar_id, type, message, raised_ranch) VALUES (%s,%s,%s,%s) "
        "ON CONFLICT (coalesce(collar_id, 0), type) WHERE cleared_at IS NULL DO NOTHING RETURNING id",
        (collar, kind, message, t if t is not None else ranch_now(conn))).fetchone()
    return row is not None


def clear(conn, kind: str, collar: int | None = None, before: int | None = None):
    """Close an open alert. `before`: only if it was raised before this ranch time (old reports can't clear new news)."""
    conn.execute(
        "UPDATE alert SET cleared_at=now() WHERE type=%s AND coalesce(collar_id,0)=coalesce(%s::bigint,0) "
        "AND cleared_at IS NULL AND (%s::bigint IS NULL OR raised_ranch < %s::bigint)", (kind, collar, before, before))


def name_of(conn, collar: int) -> str:
    row = conn.execute("SELECT name FROM collar WHERE id=%s", (collar,)).fetchone()
    return row["name"] if row else f"#{collar}"


def where(conn, collar: int, lat_e7: int, lon_e7: int, version: int | None = None) -> tuple[bool, float] | None:
    """(inside, metres to the line) for this fix against `version` (default: the fence her collar runs now); None if
    the fix or the fence is unknown."""
    if not (lat_e7 or lon_e7):
        return None
    row = conn.execute(
        "SELECT ST_Covers(f.geom, p) AS inside, ST_Distance(ST_Boundary(f.geom)::geography, p::geography) AS m "
        "FROM collar c JOIN fence f ON f.version = coalesce(%s, c.fence_running), "
        " ST_SetSRID(ST_MakePoint(%s, %s), 4326) AS p WHERE c.id = %s",
        (version, lon_e7 / 1e7, lat_e7 / 1e7, collar)).fetchone()
    return (bool(row["inside"]), float(row["m"])) if row else None


def fence_at(conn, collar: int, t: int) -> int | None:
    """The fence her collar reported running at collar time t (Codex #76: not the one running when the news arrives)."""
    row = conn.execute("SELECT fence_version FROM report WHERE collar_id=%s AND time <= to_timestamp(%s) "
                       "ORDER BY time DESC LIMIT 1", (collar, t)).fetchone()
    return row["fence_version"] if row and row["fence_version"] else None


UNCONFIRMED = "Where she is isn't confirmed"


def escape_alert(conn, collar: int, at: tuple[bool, float] | None) -> tuple[str, str]:
    """O14 (2026-12-04): the collar also gives up after three warning rounds (firmware-spec §5), and GPS is a few metres
    off at the line, so a fix inside her fence is not called an escape until a report shows her outside it."""
    n = name_of(conn, collar)
    if at and at[0]:
        return ("escape_at_line", f"{n}'s collar stopped cueing after three warning rounds, but her fix was "
                f"{at[1]:.0f} m inside the fence. GPS is a few metres off near the line, so she may still be in. "
                "It clears when her collar is back to normal, and becomes an escape if a report shows her outside.")
    if at is None:
        return ("escape", f"{n}'s collar stopped cueing (escaped). {UNCONFIRMED}: no fix or fence to check.")
    return ("escape", f"{n} went past the fence, {at[1]:.0f} m out")


def on_event(conn, collar: int, t: int, e):
    n = name_of(conn, collar)
    simple = {"ESCAPE": ("escape", f"{n} went past the fence"),
              "OUTSIDE_ON_ACTIVATION": ("outside_fence", f"{n} was outside when the fence switched on (not cued)"),
              "FAULT": ("stim_fault", f"{n}: pulse board fault {e.value}; its pulse is off"),
              "MISFIRE": ("misfire", f"{n}: a pulse did not fire properly"),
              "COLLAR_OFF": ("collar_off", f"{n}: no collar motion for {e.value} min. Check the animal and strap."
                             if e.value else f"{n}: collar off or strap broken"),
              "OVERTEMP": ("overtemp", f"{n}: collar at {e.value} C"),
              "LOW_BATT": ("low_battery", f"{n}: battery {e.value} %"),
              # Firmware 3 (#111): through the moving line of a guided move, held by its outer ring. Not an escape:
              # her collar keeps cueing her on the outer line, and a RETURN clears it when she is back inside.
              "BEHIND": ("behind_line", f"{n} slipped behind the moving line; the outer fence is holding her")}
    if e.name == "RETURN":
        for kind in ("escape", "escape_at_line", "behind_line"):
            clear(conn, kind, collar, before=t + 1)  # an old RETURN arriving late can't close a newer escape
    elif e.name in simple:
        kind, msg = simple[e.name]
        if kind == "escape":
            kind, msg = escape_alert(conn, collar, where(conn, collar, e.lat_e7, e.lon_e7, fence_at(conn, collar, t)))
        # F15 (Codex #60 O1): by collar time, not arrival order. An old ESCAPE that arrives after a newer report
        # showing her inside is history, not news. One after a newer report still escaped is history too: that report
        # already decided the alert from a newer fix (Codex #76).
        # A RETURN after it is newer news too (Codex #77: RETURN at T+200, then the ESCAPE of T+100 reopened it).
        if kind in ("escape", "escape_at_line") and conn.execute(
                "SELECT 1 FROM report WHERE collar_id=%s AND time > to_timestamp(%s) "
                "UNION ALL SELECT 1 FROM event WHERE collar_id=%s AND name='RETURN' AND time > to_timestamp(%s) LIMIT 1",
                (collar, t, collar, t)).fetchone():
            return
        if kind == "behind_line" and conn.execute(
                "SELECT 1 FROM event WHERE collar_id=%s AND name='RETURN' AND time > to_timestamp(%s) LIMIT 1",
                (collar, t)).fetchone():
            return  # back inside already: a late BEHIND is history
        if kind == "outside_fence" and conn.execute(
                "SELECT 1 FROM report WHERE collar_id=%s AND time > to_timestamp(%s) AND state NOT IN (%s, %s) LIMIT 1",
                (collar, t, ESCAPED, OUTSIDE_ON_ACTIVATION)).fetchone():
            return
        raise_alert(conn, kind, msg, collar, t)


def on_status(conn, collar: int, t: int, s, valid: bool):
    """State seen in a report: closes alerts that are over, and catches an escape whose event hasn't arrived."""
    if s.state != ESCAPED:
        for kind in ("escape", "escape_at_line"):
            clear(conn, kind, collar, before=t - 60)
    else:  # her newest report says escaped: it decides the alert, with or without the ESCAPE event (Codex #76)
        open_now = {r["type"] for r in conn.execute(
            "SELECT type FROM alert WHERE collar_id=%s AND type IN ('escape', 'escape_at_line') AND cleared_at IS NULL",
            (collar,))}
        at = where(conn, collar, s.lat_e7, s.lon_e7, s.fence_version or None) if valid else None
        kind, msg = escape_alert(conn, collar, at)
        if at is not None and "escape" in open_now and conn.execute(  # Codex #77: it said "where isn't confirmed";
                "SELECT 1 FROM alert WHERE collar_id=%s AND type='escape' AND cleared_at IS NULL AND message LIKE %s",
                (collar, f"%{UNCONFIRMED}%")).fetchone():  # this fix says where she is
            clear(conn, "escape", collar)
            raise_alert(conn, kind, msg, collar, t)
        elif at is None and "escape_at_line" in open_now:
            pass  # no fix now: nothing new to say, she was last placed inside the line
        elif kind == "escape" and "escape" not in open_now:  # outside (or can't tell): an escape, even after "at the line"
            clear(conn, "escape_at_line", collar)
            raise_alert(conn, kind, msg, collar, t)
        elif kind == "escape_at_line" and not open_now:
            raise_alert(conn, kind, msg, collar, t)
    if s.state != OUTSIDE_ON_ACTIVATION:
        clear(conn, "outside_fence", collar, before=t - 60)
    else:  # Codex #77: the report alone says so, with or without its event
        raise_alert(conn, "outside_fence", f"{name_of(conn, collar)} was outside when the fence switched on (not cued)",
                    collar, t)
    if 20 <= s.batt_pct <= 100:  # 255 = the collar had no reading (Codex #90 F1): not proof of recovery
        clear(conn, "low_battery", collar, before=t)
    if -128 < s.temp_c < 55:  # -128 = no reading
        clear(conn, "overtemp", collar, before=t - 600)
    if valid:
        clear(conn, "gps_lost", collar)


def heard(conn, collar: int, rx_time: int):
    # Upload time is not reception time: an offline backlog cannot resolve a later silence.
    clear(conn, "collar_silent", collar, before=rx_time)


def report_interval_min(conn) -> int:
    cfg = conn.execute("SELECT settings FROM config WHERE NOT private ORDER BY seq DESC LIMIT 1").fetchone()
    return cfg["settings"]["report_interval_min"] if cfg else 10


def note_heard(conn, times: list[int]):
    """Keep track of since when the base has been hearing the herd without a break (ranch time). After a gap (agent
    or radio down) a collar's silence only counts from when listening started again."""
    if not times:
        return
    gap = (2 * report_interval_min(conn) + 5) * 60
    h = get_meta(conn, "listening")
    for t in sorted(times):
        if not h or t - h["last"] > gap:
            h = {"since": t, "last": t}
        h["last"] = max(h["last"], t)
    set_meta(conn, "listening", h)


def tick(conn, settings, wall_now: float, *, station_ids=None, routes=None):
    """Rules about things that did not happen. Run every few seconds."""
    if (get_meta(conn, "ranch_clock") or {}).get("paused"):
        return
    now = ranch_now(conn)
    rows = conn.execute("SELECT id, extract(epoch FROM last_seen) AS seen, stats FROM base_station").fetchall()
    by_id = {r["id"]: r for r in rows}
    expected = station_ids or list(by_id)
    missing = [name for name in expected if by_id.get(name, {}).get("seen") is None
               or wall_now - float(by_id[name]["seen"]) > settings.base_offline_s]
    if not missing:
        clear(conn, "base_offline")
    elif station_ids or any(r["seen"] is not None for r in rows):
        message = ("Bases offline: " + ", ".join(missing) if station_ids else
                   "The base station has stopped reporting: no new positions or alerts")
        if not raise_alert(conn, "base_offline", message):
            conn.execute("UPDATE alert SET message=%s WHERE type='base_offline' AND cleared_at IS NULL AND message<>%s",
                         (message, message))
    connected = [by_id[name]["stats"].get("radio_connected") for name in expected if name not in missing]
    if False in connected:
        since = get_meta(conn, "radio_down_since")
        if since is None:
            set_meta(conn, "radio_down_since", wall_now)
        elif wall_now - since >= settings.base_offline_s:
            raise_alert(conn, "radio_offline", "A base station can't reach its radio. Check Base stations.")
    elif any(connected):
        set_meta(conn, "radio_down_since", None)
        clear(conn, "radio_offline")
    interval = report_interval_min(conn)
    silent_s = max(settings.silent_min, 4 * interval + 5) * 60
    hearing = get_meta(conn, "listening")
    base_ok = bool(connected)  # at least one station has checked in recently
    if base_ok and hearing:  # with the base down every collar is silent: one alert says that
        quiet = now - hearing["last"]
        if quiet > silent_s:  # nothing at all: one alert about the radio, not one per animal
            raise_alert(conn, "herd_silent", f"No collar heard for {quiet // 60} min: check the radio and antenna")
        else:
            clear(conn, "herd_silent")
            for c in conn.execute("SELECT id, name, last_rx FROM collar WHERE NOT retired AND fence_off_at IS NULL "
                                  "AND last_rx < %s AND %s < %s",  # off fence (#106): in the barn or a trailer
                                  (now - silent_s, hearing["since"], now - silent_s)).fetchall():
                if routes and routes.get(c["id"], "base1") in missing:
                    continue
                raise_alert(conn, "collar_silent",
                            f"{c['name']} not heard for {(now - c['last_rx']) // 60} min", c["id"])
    # Reports without a position over more than one report interval (a collar reports at once after a restart,
    # before its receiver has a fix, so counting reports alone would cry wolf).
    for c in conn.execute("SELECT id, name, last_status - no_fix_since AS s FROM collar WHERE NOT retired "
                          "AND fence_off_at IS NULL AND last_status - no_fix_since >= %s", (interval * 90,)).fetchall():
        raise_alert(conn, "gps_lost", f"{c['name']}: no GPS position for {c['s'] // 60} min", c["id"])
    for c in conn.execute("SELECT id, name, pulse_today, last_status FROM collar WHERE NOT retired").fetchall():
        if c["last_status"] is None:
            continue
        if c["pulse_today"] >= settings.pulses_per_day and c["last_status"] // 86400 == now // 86400:
            raise_alert(conn, "many_pulses", f"{c['name']}: {c['pulse_today']} pulses today. Check on it", c["id"])
        else:
            clear(conn, "many_pulses", c["id"], before=now // 86400 * 86400)
    fence_behind(conn, now, 2 * interval * 60, base_ok, interval * 60)
    not_moving(conn, now)


RETRY_KEY, MAX_RETRIES = "fence_retry", 3


def retry_stored(conn, now: int, grace: int, interval_s: int) -> list[str]:
    """F4: a collar that stored a fence but still runs the old one past its start + grace is sent it again (a new
    `attempt` in fences.desired_downlinks, which makes the agent re-send), at most once a report interval and
    MAX_RETRIES times. If she acks a re-send as "already have" and still hasn't switched, re-sending won't help:
    returns those, named, for the alert. Kept in meta fence_retry: {collar: [version, attempt, ranch_at, db_wall_at]}."""
    rows = conn.execute(
        "SELECT c.id, c.name, f.version, extract(epoch FROM d.at) AS acked, extract(epoch FROM now()) AS wall "
        "FROM collar c LEFT JOIN collar_fence a ON a.collar_id=c.id JOIN fence f ON f.version=coalesce(a.version, "
        " (SELECT version FROM fence WHERE herd ORDER BY seq DESC LIMIT 1)) "
        "JOIN delivery d ON d.collar_id=c.id AND d.grp=0 AND d.version=f.version AND d.status=0 "
        "WHERE NOT c.retired AND c.fence_off_at IS NULL AND c.fence_running<>f.version AND %s >= f.active_from + %s",
        (now, grace)).fetchall()
    old, new, stuck = get_meta(conn, RETRY_KEY) or {}, {}, []
    for r in rows:
        k, was = str(r["id"]), old.get(str(r["id"]))
        if not was or was[0] != r["version"]:
            new[k] = [r["version"], 1, now, float(r["wall"])]
        elif was[1] >= 1 and float(r["acked"]) > was[3]:  # acked again after the re-send, still not running it
            new[k] = was
            stuck.append(f"{r['name']} holds fence {r['version']} but hasn't switched: check her GPS/clock")
        elif now - was[2] >= interval_s and was[1] < MAX_RETRIES:
            new[k] = [r["version"], was[1] + 1, now, float(r["wall"])]
        else:
            new[k] = was
    if new != old:
        set_meta(conn, RETRY_KEY, new)
    return stuck


def fence_behind(conn, now: int, grace: int, base_ok: bool, interval_s: int = 600):
    """A fence that should be running, or is about to, but isn't on every collar meant to hold it (their own fence, or
    the newest herd fence)."""
    stuck = retry_stored(conn, now, grace, interval_s) if base_ok else []
    rows = conn.execute(
        "SELECT f.version, f.active_from, greatest(coalesce(a.since, f.created_ranch), coalesce(c.fence_on_at, 0)) AS since, "
        "count(*) AS n "
        "FROM collar c LEFT JOIN collar_fence a ON a.collar_id=c.id JOIN fence f ON f.version=coalesce(a.version, "
        " (SELECT version FROM fence WHERE herd ORDER BY seq DESC LIMIT 1)) "
        "WHERE NOT c.retired AND c.fence_off_at IS NULL AND c.fence_running<>f.version AND NOT EXISTS (SELECT 1 FROM delivery d WHERE "
        " d.collar_id=c.id AND d.grp=0 AND d.version=f.version AND d.status=0 AND %s < f.active_from + %s) "
        "GROUP BY 1,2,3", (now, grace)).fetchall()
    # Stored (acked) counts as on its way only until the fence is due plus the grace: a collar that stored it and
    # still runs the old one after that is behind (audit 2026-12-02 #6).
    if not rows:
        clear(conn, "fence_behind")
        return
    due = [r for r in rows if now >= max(r["active_from"] - grace, r["since"] + grace)]
    if due and base_ok:
        n, versions = sum(r["n"] for r in due), {r["version"] for r in due}
        where = f"fence {versions.pop()}" if len(versions) == 1 else "their fences"
        text = f"{n} collar{'s' if n != 1 else ''} not yet on {where}" + (f". {'; '.join(stuck)}" if stuck else "")
        if not raise_alert(conn, "fence_behind", text):  # already open: keep its words current
            conn.execute("UPDATE alert SET message=%s WHERE type='fence_behind' AND cleared_at IS NULL", (text,))


def bundle(rows: list[dict]) -> list[tuple[list[int], str, int, str]]:
    """[(alert ids, title, priority, body)] for the phone. Up to 5 alerts go one by one. More is a herd-wide problem:
    the most urgent (priority 5, at most 5) still go one by one, and the rest go as one message that lists the most
    urgent first and names every other one by kind, so nothing is marked sent without being said (Codex #76: an escape
    used to be marked sent behind eight low-battery lines)."""
    prio = lambda r: KINDS.get(r["type"], (r["type"], 3))[1]  # noqa: E731
    one = lambda r: ([r["id"]], *KINDS.get(r["type"], (r["type"], 3)), r["message"])  # noqa: E731
    if len(rows) <= 5:
        return [one(r) for r in rows]
    rows = sorted(rows, key=lambda r: (-prio(r), r["id"]))
    alone = [r for r in rows if prio(r) >= 5][:5]
    rest = [r for r in rows if r not in alone]
    out = [one(r) for r in alone]
    if rest:
        shown, more = rest[:8], rest[8:]
        body = "\n".join(r["message"] for r in shown)
        if more:
            kinds: dict[str, int] = {}
            for r in more:
                title = KINDS.get(r["type"], (r["type"], 3))[0]
                kinds[title] = kinds.get(title, 0) + 1
            body += f"\n…and {len(more)} more: " + ", ".join(f"{n} {k.lower()}" for k, n in kinds.items())
        out.append(([r["id"] for r in rest], f"{len(rest)} alerts", prio(rest[0]), body))
    return out


def phones(conn, settings) -> bool:
    """Whether any phone gets alerts: ntfy set up, or a phone subscribed to web push."""
    return bool(settings.ntfy_url) or conn.execute("SELECT EXISTS (SELECT 1 FROM push_subscription) AS x").fetchone()["x"]


def send_pending(db, settings, client: httpx.Client | None = None, push_client: httpx.Client | None = None):
    """Push new alerts to ntfy and to phones subscribed to web push. A message holds names and numbers, never
    positions. An alert counts as sent once one channel took it (a second phone failing doesn't send it twice)."""
    from . import webpush  # noqa: PLC0415  (local: webpush needs the crypto library only when phones subscribe)
    with db.connection() as conn:
        subscribed = conn.execute("SELECT EXISTS (SELECT 1 FROM push_subscription) AS x").fetchone()["x"]
    if not settings.ntfy_url and not subscribed:
        return
    with db.connection() as conn:
        off = list(push_off(conn))
        if off:  # switched off for the phone: listed in the app, never pushed
            conn.execute("UPDATE alert SET muted=true WHERE sent_at IS NULL AND NOT muted AND type = ANY(%s)", (off,))
        # Most urgent first, then oldest (Codex #77: an escape behind 200 old battery alerts waited a pass, and behind
        # a failing publisher it waited for good).
        urgency = "CASE type " + " ".join(f"WHEN '{k}' THEN {p}" for k, (_, p) in KINDS.items()) + " ELSE 3 END"
        rows = conn.execute("SELECT id, type, message FROM alert WHERE sent_at IS NULL AND NOT muted AND send_tries < 20 "
                            f"AND cleared_at IS NULL ORDER BY {urgency} DESC, id LIMIT 200").fetchall()
    if not rows:
        return
    batches = bundle(rows)
    headers = {"Authorization": f"Bearer {settings.ntfy_token}"} if settings.ntfy_token else {}
    http = client or httpx.Client(timeout=10)
    try:
        for ids, title, priority, message in batches:
            ok = False
            if settings.ntfy_url:
                try:
                    http.post(settings.ntfy_url, content=in_feet(message).encode(),
                              headers={**headers, "Title": title, "Priority": str(priority)}).raise_for_status()
                    ok = True
                except httpx.HTTPError as e:
                    log.warning("ntfy: %s", e)
            if subscribed:
                out = webpush.deliver(db, settings, {"title": title, "body": in_feet(message)[:1500], "tag": f"alert-{ids[0]}",
                                                     "url": "./#alerts"},
                                      urgency="high" if priority >= 5 else "normal", http=push_client)
                ok = ok or out["sent"] > 0
            with db.connection() as conn:
                conn.execute("UPDATE alert SET send_tries=send_tries+1, sent_at=CASE WHEN %s THEN now() END "
                             "WHERE id = ANY(%s)", (ok, ids))
            if not ok:
                break
    finally:
        if not client:
            http.close()
