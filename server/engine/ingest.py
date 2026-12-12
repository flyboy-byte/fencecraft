"""Messages from a base agent into the database. Each one is applied once, in the agent's order."""
from __future__ import annotations

import json
import logging
import struct
import time
from datetime import datetime, timezone

import psycopg

from opcodec import ACK_OK, DG_CONFIG, DG_FENCE, MT_EVENT, MT_STATUS, Event, Status

from . import alerts
from .db import get_meta, set_meta, set_ranch_clock

log = logging.getLogger("engine.ingest")

SF_GPS_VALID = 1
CONFIG_RETRY_KEY = "config_retry"  # {collar: attempt}: a rebooted collar lost a temporary setting (fences.py)
EARLIEST = 1_577_836_800  # 2020-01-01: anything older is a collar without a real clock
MAX_BASE_CLOCK = 4_102_444_800  # 2100


def when(unix_s: int) -> datetime:
    return datetime.fromtimestamp(unix_s, timezone.utc)


def plausible(t: int, rx: int) -> int:
    """The collar's time if it can be right, else when the base heard it."""
    return t if EARLIEST <= t <= rx + 86400 else rx


def collar_row(conn, collar: int) -> tuple[dict, bool]:
    """The collar's row, made if this is the first time it is heard (it holds the ranch key, so it's ours)."""
    new = conn.execute("INSERT INTO collar (id, name) VALUES (%s, %s) ON CONFLICT (id) DO NOTHING RETURNING id",
                       (collar, f"#{collar}")).fetchone() is not None
    return conn.execute("SELECT * FROM collar WHERE id=%s FOR UPDATE", (collar,)).fetchone(), new


def apply_status(conn, m: dict, s: Status):
    cid, rx = m["collar"], m["rx_time"]
    c, _ = collar_row(conn, cid)
    t = plausible(s.time_s, rx)
    valid = bool(s.flags & SF_GPS_VALID) and (s.lat_e7 or s.lon_e7)
    lat, lon = s.lat_e7 / 1e7, s.lon_e7 / 1e7
    batt = s.batt_pct if s.batt_pct <= 100 else None  # 255: the collar had no reading (Codex #90 F1)
    temp = s.temp_c if s.temp_c != -128 else None
    prev = conn.execute("SELECT extract(epoch FROM time)::bigint AS t, audio_today FROM report "
                        "WHERE collar_id=%s AND time<%s ORDER BY time DESC LIMIT 1", (cid, when(t))).fetchone()
    # The collar counts warnings since its UTC midnight. The first report heard only sets the baseline.
    warnings = 0
    if prev and prev["audio_today"] is not None:
        same_day = prev["t"] // 86400 == t // 86400
        warnings = max(0, s.audio_today - prev["audio_today"]) if same_day else s.audio_today
    added = conn.execute(
        "INSERT INTO report (time, collar_id, rx_time, geom, hdop, sats, speed, batt, solar_mv, temp, state, zone, "
        " fence_version, flags, audio_today, pulse_today, warnings, evq, rssi, snr, frame_counter) "
        "VALUES (%s,%s,%s, CASE WHEN %s THEN ST_SetSRID(ST_MakePoint(%s,%s),4326) END, "
        " %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING 1",
        (when(t), cid, when(rx), bool(valid), lon, lat, s.hdop_x10 / 10, s.sats, s.speed_dms / 10, batt,
         s.solar_mv, temp, s.state, s.zone, s.fence_version, s.flags, s.audio_today, s.pulse_today, warnings,
         s.evq_depth, m["rssi"], m["snr"], m["fc"])).fetchone()
    if added:
        # F16 (Codex #60 O2): a report that lands between two stored ones takes its warnings from the one before, so
        # the one after must now count from it, or the same warnings are counted twice.
        conn.execute(
            "UPDATE report n SET warnings = CASE WHEN extract(epoch FROM n.time)::bigint / 86400 = %(t)s / 86400 "
            " THEN greatest(0, n.audio_today - %(a)s) ELSE n.audio_today END "
            "WHERE n.collar_id=%(c)s AND n.time = (SELECT min(time) FROM report WHERE collar_id=%(c)s AND time > %(w)s) "
            "AND n.audio_today IS NOT NULL",
            {"t": t, "a": s.audio_today, "c": cid, "w": when(t)})
    if not added or (c["last_status"] and t < c["last_status"]):
        return
    conn.execute(
        "UPDATE collar SET last_status=%s, batt=%s, temp=%s, solar_mv=%s, state=%s, zone=%s, speed=%s, flags=%s, "
        "fence_running=CASE WHEN %s >= coalesce(fence_seen_at, 0) THEN %s ELSE fence_running END, "
        "fence_seen_at=greatest(coalesce(fence_seen_at, 0), %s), audio_today=%s, pulse_today=%s, "
        "no_fix_since=CASE WHEN %s THEN NULL ELSE coalesce(no_fix_since, %s) END WHERE id=%s",
        (t, batt, temp, s.solar_mv, s.state, s.zone, s.speed_dms / 10, s.flags, t, s.fence_version, t,
         s.audio_today, s.pulse_today, bool(valid), t, cid))
    if valid:
        conn.execute("UPDATE collar SET lat=%s, lon=%s, last_fix=%s WHERE id=%s", (lat, lon, t, cid))
    alerts.on_status(conn, cid, t, s, bool(valid))


def apply_event(conn, m: dict, e: Event):
    cid, rx = m["collar"], m["rx_time"]
    collar_row(conn, cid)
    # A resend after a lost ACK repeats collar, number, code and time: one event.
    if conn.execute("SELECT 1 FROM event WHERE collar_id=%s AND seq=%s AND code=%s AND collar_time=%s "
                    "AND rx_time > %s - interval '7 days'", (cid, e.seq, e.code, e.time_s, when(rx))).fetchone():
        return
    t = plausible(e.time_s, rx)
    has_pos = bool(e.lat_e7 or e.lon_e7)
    conn.execute(
        "INSERT INTO event (time, rx_time, collar_time, collar_id, code, name, value, seq, geom) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s, CASE WHEN %s THEN ST_SetSRID(ST_MakePoint(%s,%s),4326) END)",
        (when(t), when(rx), e.time_s, cid, e.code, e.name, e.value, e.seq, has_pos, e.lon_e7 / 1e7, e.lat_e7 / 1e7))
    if e.name == "FENCE_ACTIVE":
        # Sent the moment a collar switches: don't wait for its next report. The event carries the version's low byte.
        # Codex audit R3 (2026-12-02): only a fence sent to *this* collar counts, and only when the low byte names
        # one of them; 0 from a collar taken off fencing (#106) means no fence. Otherwise wait for the full STATUS.
        conn.execute(
            "UPDATE collar c SET fence_seen_at = %(t)s, fence_running = CASE WHEN %(v)s = 0 AND c.fence_off_at IS NOT NULL THEN 0 ELSE "
            " (SELECT min(d.version) FROM delivery d WHERE d.collar_id=c.id AND d.grp=0 AND d.version %% 256 = %(v)s) END "
            "WHERE c.id=%(c)s AND greatest(coalesce(c.last_status, 0), coalesce(c.fence_seen_at, 0)) <= %(t)s AND ((%(v)s = 0 AND c.fence_off_at IS NOT NULL) OR "
            " (SELECT count(DISTINCT d.version) FROM delivery d WHERE d.collar_id=c.id AND d.grp=0 "
            "  AND d.version %% 256 = %(v)s) = 1)", {"v": e.value, "c": cid, "t": t})
    if e.name == "BOOT":
        conn.execute("UPDATE collar SET firmware=%s, firmware_at=%s WHERE id=%s AND coalesce(firmware_at, 0) <= %s",
                     (e.value, t, cid, t))  # O33: the newest boot's build, whatever order boots arrive in
        temp = conn.execute(
            "SELECT 1 FROM config c WHERE (c.settings->>'ttl_q')::int > 0 AND c.version = coalesce("
            " (SELECT version FROM collar_config WHERE collar_id=%s), "
            " (SELECT version FROM config WHERE NOT private ORDER BY seq DESC LIMIT 1))", (cid,)).fetchone()
        if temp:  # its flash holds the lasting setting only: offer the temporary one again (fences.desired_downlinks)
            retry = get_meta(conn, CONFIG_RETRY_KEY) or {}
            set_meta(conn, CONFIG_RETRY_KEY, {**retry, str(cid): retry.get(str(cid), 0) + 1})
    alerts.on_event(conn, cid, t, e)


def apply_downlink_ack(conn, m: dict):
    if m["group"] not in (DG_FENCE, DG_CONFIG) or m["status"] == 0xFF:  # "radio full" is the agent's business
        return
    conn.execute("INSERT INTO delivery (collar_id, grp, version, status) VALUES (%s,%s,%s,%s) "
                 "ON CONFLICT (collar_id, grp, version) DO UPDATE SET status=EXCLUDED.status, at=now()",
                 (m["collar"], m["group"], m["tag"], m["status"]))
    if m["group"] == DG_CONFIG and m["status"] != ACK_OK:
        log.warning("collar %s rejected config %s", m["collar"], m["tag"])


def apply_one(conn, m: dict):
    if m["kind"] == "uplink":
        payload = bytes.fromhex(m["payload"])
        collar_row(conn, m["collar"])
        # Priority events can arrive ahead of the older reports still draining from the base.
        conn.execute("UPDATE collar SET last_rx=%s, rssi=%s, snr=%s WHERE id=%s "
                     "AND (last_rx IS NULL OR last_rx<=%s)",
                     (m["rx_time"], m["rssi"], m["snr"], m["collar"], m["rx_time"]))
        alerts.heard(conn, m["collar"], m["rx_time"])
        if m["type"] == MT_STATUS:
            apply_status(conn, m, Status.decode(payload))
        elif m["type"] == MT_EVENT:
            apply_event(conn, m, Event.decode(payload))
    elif m["kind"] == "downlink_acked":
        apply_downlink_ack(conn, m)


def report_times(items: list[dict]) -> set[int]:
    out = set()
    for it in items:
        m = it.get("msg", {})
        try:
            if m.get("kind") == "uplink" and m.get("type") == MT_STATUS:
                out.add(plausible(Status.decode(bytes.fromhex(m["payload"])).time_s, int(m["rx_time"])))
        except (ValueError, KeyError, TypeError, OverflowError, struct.error):
            pass  # apply_one reports it
    return {t for t in out if EARLIEST - 86400 * 365 * 60 < t < MAX_BASE_CLOCK}


def ingest(db, base_id: str, store_id: str, stats: dict, items: list[dict], *, sim_clock=None,
           wall_clock=False, early=()) -> int:
    """Apply a batch; returns the highest sequence number the agent may now delete.

    `early`: collar events queued behind the batch, sent ahead while a backlog drains (Codex #95). Each is applied once
    now (apply_event drops the in-order copy later) and never moves the acknowledged sequence, so no skipped record is
    lost. Alerts already go by collar time, so old reports arriving after it can't close a newer escape."""
    db.ensure_partitions(report_times(items))
    with db.connection() as conn:
        conn.execute("INSERT INTO base_station (id) VALUES (%s) ON CONFLICT DO NOTHING", (base_id,))
        b = conn.execute("SELECT * FROM base_station WHERE id=%s FOR UPDATE", (base_id,)).fetchone()
        done = b["last_seq"] if b["store_id"] == store_id else 0
        clock, heard = None, []
        for it in sorted(items, key=lambda i: i["seq"]):
            if it["seq"] <= done:
                continue
            m = it["msg"]
            try:
                with conn.transaction():  # one bad message is logged and skipped, not retried forever
                    apply_one(conn, m)
                t = m.get("rx_time") or m.get("time")
                if t and EARLIEST <= t <= MAX_BASE_CLOCK:
                    clock = t
                    if m["kind"] == "uplink":
                        heard.append(t)
            except psycopg.OperationalError:
                raise  # the database, not the message: fail the batch so the agent sends it again (audit R1)
            except Exception:
                log.exception("message %s from %s could not be applied: %s", it["seq"], base_id, json.dumps(m)[:300])
            done = it["seq"]
        for it in sorted(early, key=lambda i: i["seq"]):
            m = it["msg"]
            if it["seq"] <= done or m.get("kind") != "uplink" or m.get("type") != MT_EVENT:
                continue
            try:
                with conn.transaction():
                    apply_one(conn, m)
            except psycopg.OperationalError:
                raise
            except Exception:
                log.exception("early message %s from %s could not be applied", it["seq"], base_id)
        if sim_clock is not None:
            ranch_s, speed, paused = sim_clock
            set_ranch_clock(conn, ranch_s, speed=speed, paused=paused, sandbox=True, heartbeat=True)
        elif wall_clock:  # a real ranch: old records are stored as they were, the clock stays now (Codex #92 F2)
            set_ranch_clock(conn, int(time.time()))
        elif clock:
            set_ranch_clock(conn, clock)
        alerts.note_heard(conn, heard)
        # O9: the agent dropped old routine reports while its outbox was full; say so once per new loss.
        before = (b["stats"] or {}).get("dropped", 0) if b["store_id"] == store_id else 0
        if (stats or {}).get("dropped", 0) > before:
            alerts.raise_alert(conn, "base_dropped", f"The base dropped {stats['dropped'] - before} old collar reports "
                               "while the engine couldn't be reached (its store was full). Escapes, pulses and fence "
                               "confirmations were kept.")
        conn.execute("UPDATE base_station SET store_id=%s, last_seq=%s, last_seen=now(), stats=%s WHERE id=%s",
                     (store_id, done, json.dumps(stats), base_id))
    return done
