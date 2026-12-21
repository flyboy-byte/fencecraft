"""Browser-owned ranch registry and transactional schema lifecycle."""
from __future__ import annotations

import hashlib
import json
import re
import secrets

from fastapi import HTTPException, Request, Response
from psycopg import sql
from psycopg.errors import LockNotAvailable
from pydantic import BaseModel, ConfigDict, Field

from . import research
from .db import LOCK_ID, Database, SandboxDatabase, create_schema, get_meta, sandbox_clock, select_schema, set_meta
from .sandbox_settings import catalogue, scenario_data, validate, validate_run
from .public import Visitors

COOKIE = "op_sandbox"
COOKIE_DAYS = 14
PRESETS = ("demo", "nm-dry-cows", "cper-yearlings", "big-rangeland", "empty")
DAILY_CREATES = 5
MAX_SPEED = 240  # a day in 6 minutes: about what the server sustains with two ranches awake (#91, measured 2026-11-30)
MAX_SANDBOXES = 32
EXPIRY_BATCH = 4
SCHEMA_NAME = re.compile(r"sbx_[0-9a-f]{16}")
ACTIVE_STATES = ("running", "paused", "fast_forwarding")
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
PUBLIC_FIELDS = "preset, created_at, expires_at, runner_state, speed, paused, skip_to, overrides, research_opt_in"


class SandboxIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preset: str = "demo"
    research_opt_in: bool = False


class ResetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preset: str | None = None
    overrides: dict | None = None


class ResearchConsent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    research_opt_in: bool


class ClockIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speed: int | None = Field(default=None, ge=1, le=MAX_SPEED)
    paused: bool | None = None
    skip_s: int | None = Field(default=None, ge=0, le=86400)


def browser_hash(request: Request) -> bytes:
    token = request.cookies.get(COOKIE, "")
    if not TOKEN.fullmatch(token):
        raise HTTPException(404, "no sandbox")
    return hashlib.sha256(token.encode()).digest()


def checked_preset(preset: str) -> str:
    if preset not in PRESETS:
        raise HTTPException(422, "unknown ranch preset")
    return preset


def find(conn, key: bytes, *, lock: bool = False) -> dict:
    query = f"SELECT schema_name, {PUBLIC_FIELDS} FROM public.sandbox WHERE browser_hash=%s AND expires_at > now()"
    row = conn.execute(query + (" FOR UPDATE" if lock else ""), (key,)).fetchone()
    if row is None:
        raise HTTPException(404, "no sandbox")
    return row


def describe(row: dict) -> dict:
    return {**{k: row[k] for k in ("preset", "created_at", "expires_at", "speed", "paused", "skip_to", "research_opt_in")},
            "state": row["runner_state"]}


def new_schema(conn) -> str:
    schema = "sbx_" + secrets.token_hex(8)
    create_schema(conn, schema)
    return schema


def drop_schema(conn, schema: str):
    if not SCHEMA_NAME.fullmatch(schema):
        raise ValueError("invalid sandbox schema name")
    conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def resolve(db: Database, request: Request) -> SandboxDatabase:
    key = browser_hash(request)
    with db.connection() as conn:
        row = find(conn, key)
    return SandboxDatabase(db, row["schema_name"], key)


def clock_status(conn, runner_state: str) -> dict:
    clock = sandbox_clock(conn)
    if runner_state not in ACTIVE_STATES:
        clock["status"] = "waiting"
    return clock


def require_clock(conn, *, allow_empty: bool = False, row: dict | None = None) -> dict:
    if row is None:
        row = conn.execute("SELECT preset, runner_state FROM public.sandbox "
                           "WHERE schema_name=current_schema()").fetchone()
    if row["runner_state"] == "finished":
        raise HTTPException(409, "This run has ended. Start over to keep going")
    clock = clock_status(conn, row["runner_state"])
    if clock["status"] != "ready" and not (allow_empty and row["preset"] == "empty"):
        raise HTTPException(409, "Wait for a fresh simulator report before sending this command")
    return clock


def keep_cookie(request: Request, response: Response, token: str):
    response.set_cookie(COOKIE, token, max_age=COOKIE_DAYS * 86400, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https")


def status(db: Database, request: Request, response: Response) -> dict:
    """The app's poll. A visit keeps the ranch and its cookie for another COOKIE_DAYS."""
    key = browser_hash(request)
    with db.connection() as conn:
        row = find(conn, key)
        kept = conn.execute(
            "UPDATE public.sandbox SET last_seen=now(), expires_at=now() + make_interval(days => %s) "
            "WHERE browser_hash=%s AND schema_name=%s AND (last_seen < now()-interval '10 seconds' "
            "OR expires_at < now() + make_interval(days => %s)) RETURNING expires_at",
            (COOKIE_DAYS, key, row["schema_name"], COOKIE_DAYS - 1)).fetchone()
        if kept:
            row["expires_at"] = kept["expires_at"]
    keep_cookie(request, response, request.cookies[COOKIE])
    with SandboxDatabase(db, row["schema_name"], key).connection() as conn:
        # Its first moment: the app counts "Day 1, Day 2…" from it, on the ranch's own clock (#91).
        return {**describe(row), "clock": clock_status(conn, row["runner_state"]), "day_one": get_meta(conn, "sandbox_start")}


def change_clock(db: Database, request: Request, body: ClockIn, *, collect: bool = False) -> dict:
    key = browser_hash(request)
    with db.connection() as conn:
        current = find(conn, key, lock=True)
        target = current["skip_to"]
        if body.skip_s:
            select_schema(conn, current["schema_name"])
            target = require_clock(conn, row=current)["last_ranch_time"] + body.skip_s
        elif body.skip_s == 0:
            target = None
        row = conn.execute(
            f"UPDATE public.sandbox SET speed=coalesce(%s,speed), paused=coalesce(%s,paused), "
            f"skip_to=%s, last_seen=now() WHERE browser_hash=%s RETURNING {PUBLIC_FIELDS}",
            (body.speed, body.paused, target, key),
        ).fetchone()
        if collect and body.skip_s and row["research_opt_in"]:
            research.usage(conn, row["preset"], "fast_forward")
        return describe(row)


def consent(db: Database, request: Request, opt_in: bool) -> dict:
    key = browser_hash(request)
    with db.connection() as conn:
        find(conn, key, lock=True)
        conn.execute("UPDATE public.sandbox SET research_opt_in=%s WHERE browser_hash=%s", (opt_in, key))
        return {"research_opt_in": opt_in}


def capacity_status(conn) -> dict:
    report = conn.execute(
        "SELECT checked_at, CASE WHEN checked_at <= now()-interval '60 seconds' THEN 'stale' "
        "WHEN limited THEN 'limited' ELSE 'available' END AS state FROM public.sandbox_capacity"
    ).fetchone()
    return report or {"checked_at": None, "state": "no_report"}


def operations(db: Database) -> dict:
    with db.connection() as conn:
        capacity = capacity_status(conn)
        states = {row["runner_state"]: row["ranches"] for row in conn.execute(
            "SELECT runner_state, count(*) AS ranches FROM public.sandbox "
            "WHERE expires_at > now() GROUP BY runner_state"
        )}
    return {"capacity": capacity, "ranches_by_state": states, "registered": sum(states.values()),
            "registry_limit": MAX_SANDBOXES}


def admission(conn):
    if capacity_status(conn)["state"] == "limited":
        raise HTTPException(503, "Sandbox capacity is temporarily limited", headers={"Retry-After": "30"})


def prune_expired(conn):
    expired = conn.execute(
        "DELETE FROM public.sandbox WHERE browser_hash IN ("
        "SELECT browser_hash FROM public.sandbox WHERE expires_at <= now() "
        "ORDER BY expires_at, browser_hash LIMIT %s FOR UPDATE SKIP LOCKED) RETURNING schema_name",
        (EXPIRY_BATCH,),
    ).fetchall()
    for row in expired:
        drop_schema(conn, row["schema_name"])


def reap_expired(db: Database):
    # This is maintenance. Yield to an in-flight allocation or live schema work.
    try:
        with db.connection() as conn:
            row = conn.execute("SELECT pg_try_advisory_xact_lock(%s) AS acquired", (LOCK_ID,)).fetchone()
            if row["acquired"]:
                conn.execute("SET LOCAL lock_timeout = '500ms'")
                prune_expired(conn)
    except LockNotAvailable:
        pass  # the next maintenance pass retries the transaction


def initial_state(preset: str) -> str:
    return "empty" if preset == "empty" else "awaiting_runner"


def create(db: Database, request: Request, response: Response, preset: str, *, opt_in: bool = False) -> dict:
    preset = checked_preset(preset)
    previous = request.cookies.get(COOKIE, "")
    token = secrets.token_urlsafe(32)
    key = hashlib.sha256(token.encode()).digest()
    with db.connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
        admission(conn)
        prune_expired(conn)
        if TOKEN.fullmatch(previous) and conn.execute(
            "SELECT 1 FROM public.sandbox WHERE browser_hash=%s", (hashlib.sha256(previous.encode()).digest(),)
        ).fetchone():
            raise HTTPException(409, "this browser already has a sandbox")
        if conn.execute("SELECT count(*) AS n FROM public.sandbox").fetchone()["n"] >= MAX_SANDBOXES:
            raise HTTPException(503, "sandbox capacity reached")
        conn.execute("DELETE FROM public.sandbox_creation WHERE day < current_date")
        used = conn.execute(
            "INSERT INTO public.sandbox_creation VALUES (%s, current_date, 1) "
            "ON CONFLICT (ip, day) DO UPDATE SET count=public.sandbox_creation.count+1 RETURNING count",
            (Visitors.ip(request),),
        ).fetchone()
        if used["count"] > DAILY_CREATES:
            raise HTTPException(429, "daily sandbox creation limit reached")
        row = conn.execute(
            f"INSERT INTO public.sandbox (browser_hash, schema_name, preset, expires_at, research_opt_in, runner_state) "
            f"VALUES (%s, %s, %s, now() + make_interval(days => %s), %s, %s) RETURNING {PUBLIC_FIELDS}",
            (key, new_schema(conn), preset, COOKIE_DAYS, opt_in, initial_state(preset)),
        ).fetchone()
        if opt_in:
            research.usage(conn, row["preset"], "sandbox_created")
    keep_cookie(request, response, token)
    return describe(row)


def settings(db: Database, request: Request, presets) -> dict:
    with db.connection() as conn:
        row = find(conn, browser_hash(request))
    return {"sections": catalogue(), "preset": row["preset"],
            "preset_values": scenario_data(presets, row["preset"], {}),
            "values": scenario_data(presets, row["preset"], row["overrides"]),
            "overrides": row["overrides"]}



DRILLS = ("base_off", "gps_off", "reset", "pulse_fault", "muddy_panel", "failing_battery", "collar_off", "refit", "dead",
          "spare")


class DrillIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(pattern="^(base_off|gps_off|reset|pulse_fault|muddy_panel|failing_battery|collar_off|refit|dead|spare)$")
    collar_id: int | None = None  # for the collar drills; a random one if not given


PICK_NOW = {"gps_off", "reset", "pulse_fault", "muddy_panel", "failing_battery", "collar_off", "dead"}
DRILL_LOCK = 0x4F53  # the drill queue (meta "drills"). Advisory keys in use: 0x4F51 fences and moves, 0x4F52 config, 0x4F53 drills


def drill(db: Database, request: Request, body: DrillIn) -> dict:
    """Queue a fault drill (F4) for the sandbox worker to apply on its next sync: the visitor breaks something on
    purpose and watches the app cope. Kept in the ranch's meta; the worker empties the queue."""
    with resolve(db, request).connection() as conn:
        require_clock(conn)
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (DRILL_LOCK,))  # the worker empties it under the same lock
        queue = get_meta(conn, "drills") or []
        if len(queue) >= 10:
            raise HTTPException(429, "Too many drills waiting; give the ranch a moment")
        target = body.collar_id
        if body.kind == "base_off" and target is not None:
            raise HTTPException(422, "The base radio drill affects the whole sandbox")
        if target is not None or body.kind in PICK_NOW:
            snapshot = get_meta(conn, "model_movement") or {}
            modeled = {int(cid) for cid in snapshot.get("cows", {})}
            retired = {row["id"] for row in conn.execute("SELECT id FROM collar WHERE retired")}
            available = modeled - retired
            if target is not None and target not in available:
                raise HTTPException(404, "That cow is not available in this sandbox")
            if target is None:
                if not available:
                    raise HTTPException(409, "Wait for the sandbox herd to be ready")
                target = secrets.choice(sorted(available))  # save the choice so a retry hits the same cow
        # The id lets the worker apply it once, even if its database write rolls back after the checkpoint.
        action = {"id": secrets.token_hex(8), "kind": body.kind, "collar_id": target}
        set_meta(conn, "drills", queue + [action])
    return {"queued": body.kind, **action}


def movement(db: Database, request: Request):
    with resolve(db, request).connection() as conn:
        snapshot = get_meta(conn, "model_movement")
        if snapshot is None:
            return None
        return {**snapshot, "drills_pending": get_meta(conn, "drills") or [],
                "drills_recent": get_meta(conn, "drills_done") or []}


def resume(db: Database, request: Request) -> dict:
    """Put a ranch the runner stopped after repeated failures back in the queue, herd and history kept. The runner
    tries it once more; another failure stops it again."""
    key = browser_hash(request)
    with db.connection() as conn:
        row = find(conn, key, lock=True)
        if row["runner_state"] != "error":
            raise HTTPException(409, "This ranch is not stopped")
        conn.execute("UPDATE public.sandbox SET runner_state='resting', last_seen=now() WHERE browser_hash=%s", (key,))
        return describe({**row, "runner_state": "resting"})


def reset(db: Database, request: Request, body: ResetIn, presets, *, collect: bool = False) -> dict:
    key = browser_hash(request)
    with db.connection() as conn:
        row = find(conn, key, lock=True)
        admission(conn)
        too_soon = conn.execute("SELECT 1 FROM public.sandbox WHERE browser_hash=%s "
                                "AND last_reset_at > now()-interval '15 seconds'", (key,)).fetchone()
        if too_soon:
            raise HTTPException(429, "Wait before resetting this ranch again", headers={"Retry-After": "15"})
        chosen = checked_preset(row["preset"] if body.preset is None else body.preset)
        overrides = body.overrides if body.overrides is not None else (
            row["overrides"] if chosen == row["preset"] else {})
        try:
            validate(overrides)
            validate_run(scenario_data(presets, chosen, overrides))
        except (ValueError, OverflowError) as e:
            raise HTTPException(422, str(e)) from e
        schema = new_schema(conn)
        speed = overrides.get("run", {}).get("speed", row["speed"])
        state = initial_state(chosen)
        conn.execute("UPDATE public.sandbox SET schema_name=%s, preset=%s, overrides=%s, speed=%s, "
                     "skip_to=NULL, last_seen=now(), last_reset_at=now(), runner_state=%s WHERE browser_hash=%s",
                     (schema, chosen, json.dumps(overrides), speed, state, key))
        drop_schema(conn, row["schema_name"])
        if collect and row["research_opt_in"]:
            research.usage(conn, chosen, "sandbox_reset")
        return describe({**row, "preset": chosen, "speed": speed, "skip_to": None, "runner_state": state})


def delete(db: Database, request: Request, response: Response):
    key = browser_hash(request)
    with db.connection() as conn:
        row = find(conn, key, lock=True)
        conn.execute("DELETE FROM public.sandbox WHERE browser_hash=%s", (key,))
        drop_schema(conn, row["schema_name"])
    response.delete_cookie(COOKIE)
