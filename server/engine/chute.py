"""Chute day records (decision #141, OpenPasture parity): collar fit checks and grass heights.

A collar that slips or rubs is the first thing to look at when the animals are through the chute. Each check is kept
with its date and a note; a collar is "due" once its last check is older than the ranch's fit-check interval (30
days by default, a setting). Many collars can be checked at once (a chute day). Nothing here changes a fence or cue.

Grass heights are what someone measured in a paddock (a grazing stick, before and after), kept as dated readings on
the paddock's page. An archived paddock's readings stay readable and can't be added to.
"""
from __future__ import annotations

import datetime

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import paddocks
from .db import get_meta, ranch_now, set_meta

FIT_DAYS_KEY = "fit_check_days"
FIT_DAYS = 30  # PROPOSED (Claude 2026-12-12), OpenPasture's default; a setting
D = 86400


class FitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    collars: list[int] = Field(min_length=1, max_length=2000)
    checked_on: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    notes: str = Field(default="", max_length=300)


class FitDaysIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fit_check_days: int = Field(ge=1, le=365)


class HeightIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    height_cm: float = Field(gt=0, le=300)
    residual_cm: float | None = Field(default=None, ge=0, le=300)  # what was left after grazing, if measured
    measured_on: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    notes: str = Field(default="", max_length=300)


def fit_days(conn) -> int:
    return int(get_meta(conn, FIT_DAYS_KEY) or FIT_DAYS)


def set_fit_days(conn, days: int) -> int:
    set_meta(conn, FIT_DAYS_KEY, days)
    return days


def _day(text: str | None, now: int) -> int:
    """Noon UTC of the given date (the ranch's today when none), as ranch seconds; never in the future."""
    if text is None:
        return now
    try:
        d = datetime.date.fromisoformat(text)
    except ValueError:
        raise HTTPException(422, "date: not a real date") from None
    t = int(datetime.datetime(d.year, d.month, d.day, 12, tzinfo=datetime.UTC).timestamp())
    if t > now + D:
        raise HTTPException(422, "date: that is in the future")
    return min(t, now)


def record_fit(conn, body: FitIn) -> list[dict]:
    ids = sorted(set(body.collars))
    known = {r["id"]: r for r in conn.execute("SELECT id, retired FROM collar WHERE id = ANY(%s)", (ids,))}
    missing = [c for c in ids if c not in known]
    if missing:
        raise HTTPException(404, f"no collar #{missing[0]} on this ranch")
    if any(known[c]["retired"] for c in ids):
        raise HTTPException(409, f"collar #{next(c for c in ids if known[c]['retired'])} is retired")
    now = ranch_now(conn)
    at = _day(body.checked_on, now)
    rows = conn.execute(
        "INSERT INTO fit_check (collar_id, checked_at, notes) SELECT unnest(%s::bigint[]), %s, %s RETURNING *",
        (ids, at, body.notes.strip() or None)).fetchall()
    return [dict(r) for r in rows]


def fit_history(conn, cid: int) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT id, collar_id, checked_at, notes FROM fit_check WHERE collar_id=%s ORDER BY checked_at DESC, id DESC "
        "LIMIT 50", (cid,))]


def fit_status(conn) -> dict:
    """{"days": interval, "due": [collar ids due or never checked], "last": {id: checked_at}} for animals on the ranch."""
    days = fit_days(conn)
    now = ranch_now(conn)
    last = {r["collar_id"]: r["t"] for r in conn.execute(
        "SELECT collar_id, max(checked_at) AS t FROM fit_check GROUP BY collar_id")}
    animals = [r["id"] for r in conn.execute("SELECT id FROM collar WHERE NOT retired AND NOT spare ORDER BY id")]
    due = [c for c in animals if last.get(c) is None or now - last[c] >= days * D]
    return {"days": days, "due": due, "checked": len(animals) - len(due), "animals": len(animals)}


def add_height(conn, paddock_id: int, body: HeightIn) -> dict:
    paddocks.get(conn, paddock_id)  # 404 for an archived paddock: its record is read-only
    if body.residual_cm is not None and body.residual_cm > body.height_cm:
        raise HTTPException(422, "what was left can't be taller than the grass before")
    now = ranch_now(conn)
    row = conn.execute(
        "INSERT INTO paddock_height (paddock_id, height_cm, residual_cm, measured_at, notes) VALUES (%s,%s,%s,%s,%s) "
        "RETURNING *", (paddock_id, body.height_cm, body.residual_cm, _day(body.measured_on, now),
                        body.notes.strip() or None)).fetchone()
    return dict(row)


def heights(conn, paddock_id: int, limit: int = 50) -> list[dict]:
    paddocks.get(conn, paddock_id, include_archived=True)
    return [dict(r) for r in conn.execute(
        "SELECT id, paddock_id, height_cm, residual_cm, measured_at, notes FROM paddock_height WHERE paddock_id=%s "
        "ORDER BY measured_at DESC, id DESC LIMIT %s", (paddock_id, limit))]


def remove_height(conn, paddock_id: int, height_id: int):
    paddocks.get(conn, paddock_id)
    if conn.execute("DELETE FROM paddock_height WHERE id=%s AND paddock_id=%s RETURNING id",
                    (height_id, paddock_id)).fetchone() is None:
        raise HTTPException(404, "no such reading")
