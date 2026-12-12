"""Put a spare collar on a cow (Codex #74, G5): her record moves with her, both collars' histories stay.

A collar's id is its hardware serial, and until now it was also the animal: a replacement started as a blank "#id"
and the cow's name, tag, notes and group stayed on the dead collar. Here the spare takes the animal's record (name,
tag, class, birth date, notes, group and her own fence), the old collar is retired and marked `replaced_by`, the spare
`replaces` it, so the cow page can walk back through earlier collars. Reports keep the serial they came from: the old
collar's history stays its own and a late report from it can't move the cow on the map (it is retired).
"""
from __future__ import annotations

from fastapi import HTTPException

from . import fences, training
from .db import ranch_now

RECORD = ("name", "tag", "class", "born", "notes", "group_id")


def spares(conn) -> list[dict]:
    """Collars heard on this ranch that carry no animal record yet: default name, no tag, class, birth date or notes, no group, not
    replacing anyone. An unnamed collar on an unnamed cow looks the same, so the app asks the owner to pick by number;
    the one first heard most recently (a spare just switched on) comes first."""
    return conn.execute(
        "SELECT id, name, last_rx FROM collar WHERE NOT retired AND name = '#' || id AND tag IS NULL AND notes IS NULL "
        "AND class IS NULL AND born IS NULL AND replaces IS NULL AND group_id IS NULL "
        "ORDER BY first_seen DESC, id").fetchall()


def replace(conn, old: int, spare: int) -> dict:
    if old == spare:
        raise HTTPException(422, "pick a different collar")
    a = conn.execute("SELECT * FROM collar WHERE id=%s FOR UPDATE", (old,)).fetchone()
    b = conn.execute("SELECT * FROM collar WHERE id=%s FOR UPDATE", (spare,)).fetchone()
    if not a:
        raise HTTPException(404, "no such collar")
    if not b:
        raise HTTPException(404, f"collar #{spare} hasn't been heard on this ranch yet: switch it on near the base first")
    if a["replaced_by"]:
        raise HTTPException(409, f"{a['name']} already moved to collar #{a['replaced_by']}")
    if spare not in {r["id"] for r in spares(conn)}:
        raise HTTPException(409, f"collar #{spare} already carries an animal ({b['name']}): retire it first or pick another")
    now = ranch_now(conn)
    conn.execute(f"UPDATE collar SET ({', '.join(RECORD)}) = (SELECT {', '.join(RECORD)} FROM collar WHERE id=%s), "
                 "replaces=%s, fence_off_at=NULL, fence_on_at=NULL WHERE id=%s", (old, old, spare))
    own = conn.execute("SELECT version FROM collar_fence WHERE collar_id=%s", (old,)).fetchone()
    if own:  # her own fence (a group's, or one sent to her alone) goes to the spare at its next report
        fences.assign(conn, own["version"], [spare], now)
    conn.execute("DELETE FROM collar_fence WHERE collar_id=%s", (old,))
    if a["fence_off_at"] is not None:  # Codex #77: she was off fence (trailer, barn, vet): the spare stays off too
        fences.set_off_fence(conn, spare, True, now)
    conn.execute("UPDATE collar SET retired=true, replaced_by=%s, group_id=NULL WHERE id=%s", (spare, old))
    conn.execute("UPDATE alert SET cleared_at=now() WHERE collar_id=%s AND cleared_at IS NULL", (old,))
    training.swapped(conn, old, spare)
    return {"id": spare, "name": a["name"], "replaces": old, "at": now}


def chain(conn, cid: int) -> list[dict]:
    """The collars this animal wore before, newest first: [{id, until}] (until: ranch time the swap was recorded)."""
    out, seen = [], {cid}
    row = conn.execute("SELECT replaces FROM collar WHERE id=%s", (cid,)).fetchone()
    while row and row["replaces"] and row["replaces"] not in seen:
        prev = row["replaces"]
        seen.add(prev)
        last = conn.execute("SELECT last_rx FROM collar WHERE id=%s", (prev,)).fetchone()
        out.append({"id": prev, "last_heard": last["last_rx"] if last else None})
        row = conn.execute("SELECT replaces FROM collar WHERE id=%s", (prev,)).fetchone()
    return out
