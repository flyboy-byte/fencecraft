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
from .db import ranch_now

MAX_PADDOCKS = 100
LOCK = 0x4F56


class PaddockIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=60)
    inclusion: list = Field(max_length=200)
    exclusions: list[list] = Field(default=[], max_length=MAX_EXCL)
    zone_width_m: float = 15.0
    herd_fence: bool = False  # "Save as paddock" for the fence the herd runs now: the herd is then in it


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


def _json(row: dict, herd_in: int | None, use: dict | None = None) -> dict:
    return {"id": row["id"], "name": row["name"], "rings": row["rings"], "zone_width_m": row["zone_width_m"],
            "size": fences.measure(row["rings"][0], row["rings"][1:]), "herd_here": row["id"] == herd_in,
            **(use or {"grazed_s_90d": 0, "since": None, "left": None})}


USE_WINDOW_S = 90 * 86400


def grazing(conn, now: int) -> dict[int, dict]:
    """Rotational-grazing facts per paddock (A10): seconds the herd spent in it over the last 90 days, when its
    latest stay began ("since"), and when the herd last left ("left"; None while it is there). From the herd fences in
    the order they switched on; a fence counts as the paddock's when it was sent from it (Move herd, Send, strips)."""
    rows = conn.execute("SELECT paddock_id, active_from FROM fence WHERE herd AND active_from<=%s "
                        "ORDER BY active_from, seq", (now,)).fetchall()
    out: dict[int, dict] = {}
    for i, r in enumerate(rows):
        end = rows[i + 1]["active_from"] if i + 1 < len(rows) else now
        pid = r["paddock_id"]
        if pid is None:
            continue
        u = out.setdefault(pid, {"grazed_s_90d": 0, "since": None, "left": None})
        u["grazed_s_90d"] += max(0, end - max(r["active_from"], now - USE_WINDOW_S))
        continuing = i > 0 and rows[i - 1]["paddock_id"] == pid  # a strip step or resend: the same stay
        if not continuing:
            u["since"] = r["active_from"]
        u["left"] = end if i + 1 < len(rows) else None
    return out


def herd_in(conn, now: int | None = None) -> int | None:
    """The paddock the herd is in: the one the running herd fence was sent from, if any."""
    f = fences.herd_fence(conn, ranch_now(conn) if now is None else now)
    return f["paddock_id"] if f else None


def listed(conn, now: int | None = None) -> list[dict]:
    now = ranch_now(conn) if now is None else now
    here, use = herd_in(conn, now), grazing(conn, now)
    return [_json(r, here, use.get(r["id"])) for r in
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
