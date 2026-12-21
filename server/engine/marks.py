"""Marks on the map: water, gates and anything else worth knowing where it is (docs/history/scopes/app-gaps-scope.md §2).
They are notes for people and for fence warnings. Nothing here reaches a collar."""
from __future__ import annotations

import math
from uuid import uuid4
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from shapely.geometry import Polygon

from .db import get_meta, set_meta

MAX_MARKS = 200
SEEDED = "marks_seeded"
LOCK = 0x4F55  # one writer at a time, for the limit and the one-time seed
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
Latitude = Annotated[float, Field(ge=-85, le=85, allow_inf_nan=False)]


class MarkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["water", "gate", "other"]
    name: str = Field(default="", max_length=40)
    lat: Latitude
    lon: Longitude


class SeedIn(BaseModel):
    """Water the simulator knows about: [lon, lat] of each trough."""
    model_config = ConfigDict(extra="forbid")
    water: list[tuple[Longitude, Latitude]] = Field(max_length=20)
    land: list[tuple[Longitude, Latitude]] | None = Field(default=None, min_length=4, max_length=4)

    @field_validator("land")
    @classmethod
    def valid_land(cls, ring):
        if ring is not None and (not Polygon(ring).is_valid or Polygon(ring).area <= 0):
            raise ValueError("simulated land must be a valid perimeter")
        return ring


def land(conn):
    """Actual simulator perimeter, refreshed on every start; absent on ranches with no simulator."""
    return get_meta(conn, "sim_land")



def listed(conn) -> list[dict]:
    return conn.execute("SELECT id, kind, name, lat, lon FROM mark ORDER BY id").fetchall()


def waters(conn) -> list[dict]:
    return conn.execute("SELECT lat, lon FROM mark WHERE kind='water'").fetchall()


def _insert(conn, mark: MarkIn) -> dict:
    return conn.execute("INSERT INTO mark (kind, name, lat, lon) VALUES (%s,%s,%s,%s) "
                        "RETURNING id, kind, name, lat, lon",
                        (mark.kind, mark.name.strip(), mark.lat, mark.lon)).fetchone()


def add(conn, mark: MarkIn) -> dict:
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
    if conn.execute("SELECT count(*) AS n FROM mark").fetchone()["n"] >= MAX_MARKS:
        raise HTTPException(409, f"a ranch holds {MAX_MARKS} marks: delete one first")
    return _insert(conn, mark)


def remove(conn, mark_id: int):
    if not conn.execute("DELETE FROM mark WHERE id=%s RETURNING id", (mark_id,)).fetchone():
        raise HTTPException(404, "no such mark")


def seed(conn, water: list[tuple[float, float]], land=None) -> int:
    """Mark the simulator's troughs, once per ranch: a mark the owner deletes stays deleted. Returns how many were
    added."""
    marks = [MarkIn(kind="water", name="Trough" if len(water) == 1 else f"Trough {i}", lon=lon, lat=lat)
             for i, (lon, lat) in enumerate(water, 1)]
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
    if land is not None:
        set_meta(conn, "sim_land", land)  # unlike trough marks, the perimeter tracks the running simulator
    if get_meta(conn, SEEDED):
        return 0
    for mark in marks:
        _insert(conn, mark)
    set_meta(conn, SEEDED, True)
    return len(marks)

# Straight physical barriers for planning. A gate mark never authorizes crossing.
BARRIERS = "planner_barriers"


class BarrierIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=40)
    line: list[tuple[Longitude, Latitude]] = Field(min_length=2, max_length=2)

    @field_validator("line")
    @classmethod
    def distinct(cls, line):
        (x, y), (u, v) = line
        if 111320 * math.hypot((x - u) * math.cos(math.radians(y)), y - v) < 1:
            raise ValueError("Fence ends must be at least one metre apart")
        return line


def barriers(conn):
    return get_meta(conn, BARRIERS, [])


def change_barrier(conn, *, add=None, remove=None):
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
    rows = barriers(conn)
    if remove is not None:
        kept = [b for b in rows if b["id"] != remove]
        if len(rows) == len(kept):
            raise HTTPException(404, "No such physical fence")
        rows = kept
    else:
        name = add.name.strip()
        if not name or any(b["name"].casefold() == name.casefold() for b in rows):
            raise HTTPException(422, "Give this fence a unique name")
        if len(rows) >= MAX_MARKS:
            raise HTTPException(409, "Physical fence limit reached")
        rows = [*rows, dict(id=uuid4().hex, name=name, line=add.model_dump(mode="json")["line"])]
    set_meta(conn, BARRIERS, rows)
    return rows
