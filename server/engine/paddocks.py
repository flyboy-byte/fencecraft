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
            "notes": row.get("notes"), "status": status, "rest_ready_d": rest, **use}


USE_WINDOW_S = 90 * 86400


def stays(conn, now: int) -> dict[int, list[dict]]:
    """Every stay of the herd in each paddock, oldest first: {"start", "end" (None while there), "s"}. From the herd
    fences in the order they switched on; a fence counts as the paddock's when it was sent from it (Move herd's last
    step, Send, strips). Back-to-back fences from one paddock (strip steps, a resend) are one stay."""
    rows = conn.execute("SELECT paddock_id, active_from FROM fence WHERE herd AND active_from<=%s "
                        "ORDER BY active_from, seq", (now,)).fetchall()
    out: dict[int, list[dict]] = {}
    for i, r in enumerate(rows):
        end = rows[i + 1]["active_from"] if i + 1 < len(rows) else None
        pid = r["paddock_id"]
        if pid is None:
            continue
        if i > 0 and rows[i - 1]["paddock_id"] == pid:
            out[pid][-1]["end"] = end
        else:
            out.setdefault(pid, []).append({"start": r["active_from"], "end": end})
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
    row = get(conn, paddock_id)
    use = grazing(conn, now).get(paddock_id)
    history = []
    for st in reversed(stays(conn, now).get(paddock_id, [])):
        span = (when(st["start"]), when(st["end"] if st["end"] is not None else now))
        pulses = conn.execute("SELECT count(*) AS n FROM event WHERE name='PULSE' AND time>=%s AND time<%s",
                              span).fetchone()["n"]
        warn = conn.execute("SELECT coalesce(sum(warnings),0)::int AS n FROM report WHERE time>=%s AND time<%s",
                            span).fetchone()["n"]
        history.append({**st, "pulses": pulses, "warnings": warn})
    return {**_json(row, herd_in(conn, now), use, now, rest_days(conn)), "history": history, "ranch_time": now}


def set_notes(conn, paddock_id: int, notes: str) -> dict:
    get(conn, paddock_id)
    conn.execute("UPDATE paddock SET notes=%s WHERE id=%s", (notes.strip() or None, paddock_id))
    return detail(conn, paddock_id)


def herd_in(conn, now: int | None = None) -> int | None:
    """The paddock the herd is in: the one the running herd fence was sent from, if any."""
    f = fences.herd_fence(conn, ranch_now(conn) if now is None else now)
    return f["paddock_id"] if f else None


def listed(conn, now: int | None = None) -> list[dict]:
    now = ranch_now(conn) if now is None else now
    here, use, rest = herd_in(conn, now), grazing(conn, now), rest_days(conn)
    return [_json(r, here, use.get(r["id"]), now, rest) for r in
            conn.execute("SELECT * FROM paddock ORDER BY lower(name), id").fetchall()]


def get(conn, paddock_id: int) -> dict:
    row = conn.execute("SELECT * FROM paddock WHERE id=%s", (paddock_id,)).fetchone()
    if not row:
        raise HTTPException(404, "no such paddock")
    return row


def _named(conn, name: str, but: int | None = None):
    if conn.execute("SELECT 1 FROM paddock WHERE lower(name)=lower(%s) AND id IS DISTINCT FROM %s",
                    (name, but)).fetchone():
        raise fences.Invalid([f"there is already a paddock called {name}"])


def add(conn, body: PaddockIn) -> dict:
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
    if conn.execute("SELECT count(*) AS n FROM paddock").fetchone()["n"] >= MAX_PADDOCKS:
        raise HTTPException(409, f"a ranch holds {MAX_PADDOCKS} paddocks: delete one first")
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
    get(conn, paddock_id)
    conn.execute("UPDATE fence SET paddock_id=NULL WHERE paddock_id=%s", (paddock_id,))
    conn.execute("DELETE FROM paddock WHERE id=%s", (paddock_id,))


def send(conn, paddock_id: int, body: SendIn) -> dict:
    """Put the herd here at once: the paddock becomes the herd fence. Cows outside it are not cued until they walk
    in, which is why Move herd exists."""
    p = get(conn, paddock_id)
    return fences.create(conn, p["rings"][0], p["rings"][1:], p["zone_width_m"], None, body.delay_s, p["name"],
                         body.accept_warnings, paddock_id=paddock_id)
