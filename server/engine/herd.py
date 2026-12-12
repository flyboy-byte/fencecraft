"""Herd records (decision #141, OpenPasture parity): why an animal left the herd, and the herd list as a CSV both ways.

An animal's record lives on her collar row (A11). Retiring now keeps a reason and a date (sold, died, culled, moved
off the ranch, or the collar taken out of use), shown in the herd list and the herd CSV. Bringing her back clears it.

The import reads a ranch's own list (comma, semicolon or tab; UTF-8, UTF-16 or Windows-1252) and matches rows to
collars by collar number. A blank cell leaves that field as it is. The preview stores nothing; the import applies
every row or none.
"""
from __future__ import annotations

import csv
import datetime
import io
import re

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

REASONS = {"sold": "sold", "died": "died", "culled": "culled", "moved_off": "moved off the ranch",
           "collar": "collar out of use"}
CLASSES = ("cow", "heifer", "steer", "bull", "calf", "ewe", "ram", "lamb", "other")
FIELDS = ("name", "tag", "class", "born", "notes")
LIMITS = {"name": 40, "tag": 20, "notes": 500}
MAX_ROWS = 2000
MAX_FILE = 2 * 1024 * 1024

# Header words people use, lower-cased with spaces and punctuation dropped.
ALIASES = {
    "collar": ("collar", "collarid", "collarno", "collarnumber", "collar#", "device", "deviceid", "id"),
    "name": ("name", "animal", "animalname", "cowname"),
    "tag": ("tag", "eartag", "tagno", "tagnumber", "visualtag", "vid", "eid"),
    "class": ("class", "type", "animalclass", "kind", "category"),
    "born": ("born", "birth", "birthdate", "dateofbirth", "dob", "birthday", "birthyear"),
    "notes": ("notes", "note", "comment", "comments", "remarks"),
}
CLASS_WORDS = {"cows": "cow", "heifers": "heifer", "steers": "steer", "bulls": "bull", "calves": "calf",
               "ewes": "ewe", "rams": "ram", "lambs": "lamb"}


class RowIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    collar: int
    name: str | None = Field(default=None, max_length=40)
    tag: str | None = Field(default=None, max_length=20)
    animal_class: str | None = Field(default=None, alias="class")
    born: str | None = None
    notes: str | None = Field(default=None, max_length=500)


class ImportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rows: list[RowIn] = Field(min_length=1, max_length=MAX_ROWS)


# ---- one animal's record ----

def born_date(text: str) -> str:
    """ISO date from 2021-03-14, 3/14/2021, 14.03.2021 (day first with dots) or a bare year (taken as Jan 1)."""
    t = text.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d.%m.%Y", "%Y/%m/%d"):
        try:
            d = datetime.datetime.strptime(t, fmt).date()
            break
        except ValueError:
            continue
    else:
        if re.fullmatch(r"(19|20)\d\d", t):
            d = datetime.date(int(t), 1, 1)
        else:
            raise ValueError(f"born: \"{t}\" is not a date (use 2021-03-14)")
    if d > datetime.date.today() or d.year < 1980:
        raise ValueError(f"born: {d} is out of range")
    return d.isoformat()


def animal_class(text: str) -> str:
    t = text.strip().lower()
    t = CLASS_WORDS.get(t, t)
    if t not in CLASSES:
        raise ValueError(f"class: \"{text.strip()}\" is not one of {', '.join(CLASSES)}")
    return t


def apply_record(conn, cid: int, values: dict):
    """Write name/tag/class/born/notes (None leaves a field; "" clears it, except name, which falls back to #id).
    Any record makes the collar an animal, not a shelf spare."""
    for col in FIELDS:
        v = values.get(col)
        if v is None:
            continue
        v = v.strip()
        if col == "name":
            conn.execute("UPDATE collar SET name=%s WHERE id=%s", (v or f"#{cid}", cid))
            continue
        if col == "born" and v:
            try:
                v = born_date(v)
            except ValueError as e:
                raise HTTPException(422, str(e)) from None
        if col == "class" and v:
            try:
                v = animal_class(v)
            except ValueError as e:
                raise HTTPException(422, str(e)) from None
        conn.execute(f"UPDATE collar SET {col}=%s WHERE id=%s", (v or None, cid))  # fixed column names
    if any((values.get(c) or "").strip() for c in FIELDS):
        conn.execute("UPDATE collar SET spare=false WHERE id=%s", (cid,))


def retire(conn, cid: int, on: bool, reason: str | None, day: str | None, now: int):
    if on:
        reason = reason or "collar"
        if reason not in REASONS:
            raise HTTPException(422, f"reason must be one of {', '.join(REASONS)}")
        if day:
            try:
                day = datetime.date.fromisoformat(day).isoformat()
            except ValueError:
                raise HTTPException(422, "date: not a real date") from None
        else:
            day = datetime.datetime.fromtimestamp(now, datetime.UTC).date().isoformat()
        conn.execute("UPDATE collar SET retired=true, retired_reason=%s, retired_on=%s WHERE id=%s", (reason, day, cid))
        conn.execute("UPDATE alert SET cleared_at=now() WHERE collar_id=%s AND cleared_at IS NULL", (cid,))
    else:
        conn.execute("UPDATE collar SET retired=false, retired_reason=NULL, retired_on=NULL WHERE id=%s", (cid,))


# ---- the herd list in and out ----

def _decode(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _key(word: str) -> str:
    return re.sub(r"[^a-z0-9#]", "", word.lower())


def read(data: bytes) -> tuple[dict, list[tuple[int, dict]]]:
    """Column mapping and [(line, {field: text})] from CSV bytes."""
    if len(data) > MAX_FILE:
        raise HTTPException(413, f"files up to {MAX_FILE // (1024 * 1024)} MB")
    text = _decode(data)
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        raise HTTPException(422, "the file is empty")
    header = [_key(c) for c in rows[0]]
    mapping = {}
    for field, words in ALIASES.items():
        for i, h in enumerate(header):
            if h in words and i not in mapping.values():
                mapping[field] = i
                break
    if "collar" not in mapping:
        raise HTTPException(422, "no collar column: the first row must name the columns, one of them \"collar\"")
    if len(mapping) == 1:
        raise HTTPException(422, "nothing to import besides the collar: add a name, tag, class, born or notes column")
    body = rows[1:]
    if len(body) > MAX_ROWS:
        raise HTTPException(422, f"at most {MAX_ROWS} rows at a time")
    out = []
    for n, r in enumerate(body, 2):
        out.append((n, {f: (r[i] if i < len(r) else "") for f, i in mapping.items()}))
    return {f: rows[0][i] for f, i in mapping.items()}, out


def _collar_number(text: str) -> int:
    t = text.strip().lstrip("#")
    if not t.isdigit():
        raise ValueError(f"collar: \"{text.strip()}\" is not a collar number")
    return int(t)


def preview(conn, data: bytes) -> dict:
    """Each row as the change it would make, or why it can't. Stores nothing."""
    columns, rows = read(data)
    collars = {r["id"]: r for r in conn.execute(
        "SELECT id, name, tag, class, born::text AS born, notes, retired, spare, replaced_by FROM collar")}
    seen: dict[int, int] = {}
    out = []
    for line, cells in rows:
        item = {"line": line, "collar": None, "values": {}, "changes": {}, "errors": [], "notes": []}
        try:
            cid = _collar_number(cells["collar"])
        except ValueError as e:
            item["errors"].append(str(e))
            out.append(item)
            continue
        item["collar"] = cid
        c = collars.get(cid)
        if c is None:
            item["errors"].append(f"no collar #{cid} on this ranch")
        elif c["retired"]:
            item["errors"].append(f"collar #{cid} is retired" + (
                f": the animal moved to #{c['replaced_by']}" if c["replaced_by"] else ""))
        if cid in seen:
            item["errors"].append(f"collar #{cid} is also on line {seen[cid]}")
        seen.setdefault(cid, line)
        for f in FIELDS:
            raw = (cells.get(f) or "").strip()
            if not raw:
                continue  # blank leaves the field as it is
            try:
                v = born_date(raw) if f == "born" else animal_class(raw) if f == "class" else raw
            except ValueError as e:
                item["errors"].append(str(e))
                continue
            if f in LIMITS and len(v) > LIMITS[f]:
                item["errors"].append(f"{f}: longer than {LIMITS[f]} characters")
                continue
            item["values"][f] = v
            old = (c or {}).get(f) or ""
            if f == "name" and old == f"#{cid}":
                old = ""
            if c is not None and v != old:
                item["changes"][f] = [old, v]
        if c is not None and c["spare"] and item["values"]:
            item["notes"].append("a shelf spare now: it becomes an animal on the fence")
        out.append(item)
    return {"columns": columns, "rows": out,
            "changed": sum(1 for r in out if r["changes"] and not r["errors"]),
            "unchanged": sum(1 for r in out if not r["changes"] and not r["errors"]),
            "errors": sum(1 for r in out if r["errors"])}


def commit(conn, body: ImportIn) -> dict:
    """Apply every row, or none if one is wrong."""
    ids = [r.collar for r in body.rows]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "a collar appears twice")
    known = {r["id"]: r for r in conn.execute("SELECT id, retired FROM collar WHERE id = ANY(%s)", (ids,))}
    for r in body.rows:
        if r.collar not in known:
            raise HTTPException(422, f"no collar #{r.collar} on this ranch")
        if known[r.collar]["retired"]:
            raise HTTPException(409, f"collar #{r.collar} is retired")
    for r in body.rows:
        values = {"name": r.name, "tag": r.tag, "class": r.animal_class, "born": r.born, "notes": r.notes}
        try:
            apply_record(conn, r.collar, values)
        except HTTPException as e:
            raise HTTPException(e.status_code, f"collar #{r.collar}: {e.detail}") from None
    return {"updated": len(body.rows)}


HERD_COLUMNS = ["collar", "name", "tag", "class", "born", "notes", "status", "left_reason", "left_on",
                "group", "replaced_by", "replaces"]


def herd_rows(conn) -> list[list]:
    """One row per collar the ranch has had: animals, spares and retired, with why and when an animal left."""
    out = []
    for r in conn.execute(
            "SELECT c.id, c.name, c.tag, c.class, c.born::text AS born, c.notes, c.retired, c.spare, c.retired_reason, "
            "c.retired_on::text AS retired_on, g.name AS grp, c.replaced_by, c.replaces "
            "FROM collar c LEFT JOIN herd_group g ON g.id=c.group_id ORDER BY c.retired, c.spare, c.id"):
        status = "replaced" if r["replaced_by"] else "retired" if r["retired"] else "spare" if r["spare"] else "active"
        out.append([r["id"], "" if r["name"] == f"#{r['id']}" else r["name"], r["tag"] or "", r["class"] or "",
                    r["born"] or "", r["notes"] or "", status,
                    REASONS.get(r["retired_reason"], "") if r["retired"] and not r["replaced_by"] else "",
                    (r["retired_on"] or "") if r["retired"] else "", r["grp"] or "", r["replaced_by"] or "",
                    r["replaces"] or ""])
    return out
