"""Groups with their own fence (app-gaps scope §6, PLAN §7 A4; commercial apps all have this).

A group is a named set of collars. Its fence is stored per collar (`collar_fence`), so the radio, firmware and delivery
need nothing new: a collar only ever knows its own fence. A herd fence goes to collars outside any group; grouped
collars keep their group's fence. Move herd still moves everyone (its last step makes the destination the herd fence
and ends every per-collar fence, groups included): per-group moves are later work.
"""
from __future__ import annotations

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import fences, moves, paddocks

COLORS = ["#2f7de1", "#d6336c", "#7048e8", "#0ca678", "#f08c00", "#1098ad", "#5c940d", "#c2255c"]
MAX_GROUPS = 12


class GroupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=40)
    collars: list[int] | None = Field(default=None, max_length=500)


def listed(conn) -> list[dict]:
    return conn.execute(
        "SELECT g.id, g.name, g.color, count(c.id)::int AS count, "
        "(SELECT a.version FROM collar_fence a JOIN collar m ON m.id=a.collar_id WHERE m.group_id=g.id "
        " ORDER BY a.since DESC LIMIT 1) AS fence_version "
        "FROM herd_group g LEFT JOIN collar c ON c.group_id=g.id AND NOT c.retired GROUP BY g.id ORDER BY g.id"
    ).fetchall()


def get(conn, group_id: int) -> dict:
    g = conn.execute("SELECT id, name, color FROM herd_group WHERE id=%s", (group_id,)).fetchone()
    if not g:
        raise HTTPException(404, "no such group")
    return g


def members(conn, group_id: int) -> list[int]:
    return [r["id"] for r in conn.execute(
        "SELECT id FROM collar WHERE group_id=%s AND NOT retired ORDER BY id", (group_id,))]


def add(conn, body: GroupIn) -> dict:
    moves.lock(conn)
    n = conn.execute("SELECT count(*) AS n FROM herd_group").fetchone()["n"]
    if n >= MAX_GROUPS:
        raise HTTPException(409, f"at most {MAX_GROUPS} groups")
    name = (body.name or f"Group {n + 1}").strip()
    g = conn.execute("INSERT INTO herd_group (name, color) VALUES (%s, %s) RETURNING id, name, color",
                     (name, COLORS[n % len(COLORS)])).fetchone()
    if body.collars is not None:
        set_members(conn, g["id"], body.collars)
    return g


def set_members(conn, group_id: int, collars: list[int]):
    """These collars, and only these, are in the group. A collar leaving goes back to the herd fence; one joining keeps
    whatever it runs until the group is sent a fence."""
    wanted = set(collars)
    known = {r["id"] for r in conn.execute("SELECT id FROM collar WHERE NOT retired AND NOT spare AND id = ANY(%s)", (list(wanted),))}
    if known != wanted:
        raise HTTPException(422, "choose animal collars on this ranch, not shelf spares")
    leaving = [r["id"] for r in conn.execute(
        "SELECT id FROM collar WHERE group_id=%s AND NOT (id = ANY(%s))", (group_id, list(wanted)))]
    conn.execute("UPDATE collar SET group_id=NULL WHERE id = ANY(%s)", (leaving,))
    conn.execute("DELETE FROM collar_fence WHERE collar_id = ANY(%s)", (leaving,))
    conn.execute("UPDATE collar SET group_id=%s WHERE id = ANY(%s)", (group_id, list(wanted)))


def change(conn, group_id: int, body: GroupIn) -> dict:
    moves.lock(conn)
    get(conn, group_id)
    if body.name is not None:
        conn.execute("UPDATE herd_group SET name=%s WHERE id=%s", (body.name.strip(), group_id))
    if body.collars is not None:
        set_members(conn, group_id, body.collars)
    return get(conn, group_id)


def remove(conn, group_id: int):
    """Members go back to the herd fence."""
    moves.lock(conn)
    get(conn, group_id)
    ids = members(conn, group_id)
    conn.execute("DELETE FROM collar_fence WHERE collar_id = ANY(%s)", (ids,))
    conn.execute("UPDATE collar SET group_id=NULL WHERE group_id=%s", (group_id,))
    conn.execute("DELETE FROM herd_group WHERE id=%s", (group_id,))


def send_paddock(conn, group_id: int, paddock_id: int, body: paddocks.SendIn) -> dict:
    """Put this group in a saved paddock: a fence of their own."""
    moves.lock(conn)
    g = get(conn, group_id)
    ids = members(conn, group_id)
    if not ids:
        raise HTTPException(422, "add animals to the group first")
    p = paddocks.get(conn, paddock_id)
    try:
        return fences.create(conn, p["rings"][0], p["rings"][1:], p["zone_width_m"], None, body.delay_s,
                             f"{p['name']} ({g['name']})", body.accept_warnings, collars=ids, paddock_id=paddock_id)
    except fences.Invalid as e:
        raise HTTPException(422, "; ".join(e.errors) if hasattr(e, "errors") else str(e)) from e
