"""One look at every ranch on this server (#99 Q7): the live ranch and each sandbox, as JSON.

Run ON THE SERVER as the service user, with the engine's environment (tools/fleet.py does this over ssh):
    python -m engine.fleet --live-run /var/lib/open-pasture/sim/run --sandbox-runs /var/lib/open-pasture-sandbox/runs

Reads only: ranch tables, move state and each sim's hourly log (metrics.jsonl). Prints no visitor addresses, browser
hashes or secrets; a sandbox is named by its schema (random). Missing pieces are reported, never fatal.
"""
from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .db import LIVE_SCHEMA, get_meta, ranch_now, select_schema
from .moves import KEY as MOVE_KEY


def hourly(run: Path, hours: int) -> dict:
    """The last `hours` hourly lines of a sim's log, summed into one digest."""
    path = run / "metrics.jsonl"
    if not path.exists():
        return {"log": "missing"}
    with path.open("rb") as f:  # read the tail only: these logs grow for months
        f.seek(0, os.SEEK_END)
        start = max(0, f.tell() - 400_000)
        f.seek(start)
        lines = f.read().decode(errors="replace").splitlines()[1 if start else 0:]
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if "sim_h" in row:
            rows.append(row)
    rows = rows[-hours:]
    if not rows:
        return {"log": "empty"}
    last = rows[-1]
    doing, why = Counter(), Counter()
    for r in rows:
        doing.update(r.get("doing", {}))
        why.update(r.get("why", {}))
    return {
        "hours": len(rows), "sim_h": last.get("sim_h"), "t": last.get("t"),
        "containment": last.get("containment"), "escapes": last.get("escapes"), "violations": last.get("violations"),
        "audio": sum(r.get("hour_audio", 0) for r in rows), "pulses": sum(r.get("hour_pulses", 0) for r in rows),
        "fence": last.get("fence"), "on_latest": last.get("on_latest"), "soc_min": last.get("soc_min"),
        "doing": dict(doing.most_common()), "why": dict(why.most_common(8)),
        "thirst_l": last.get("thirst_l"), "heat": last.get("heat"), "spread_m": last.get("spread_m"),
        "temp_c": last.get("temp_c"), "troughs": last.get("troughs"),
    }


def ranch(conn, schema: str) -> dict:
    with conn.transaction():
        select_schema(conn, schema)
        q = lambda sql, *a: conn.execute(sql, a).fetchall()  # noqa: E731
        now = ranch_now(conn)
        collars = q("SELECT count(*) AS n, max(last_rx) AS last_rx FROM collar WHERE NOT retired")[0]
        fence = q("SELECT version, name FROM fence ORDER BY seq DESC LIMIT 1")
        on = q("SELECT version, count(*) AS n FROM collar_fence GROUP BY version ORDER BY version")
        alerts = q("SELECT type, message FROM alert WHERE cleared_at IS NULL ORDER BY id DESC LIMIT 10")
        move = get_meta(conn, MOVE_KEY)
        # Geometry for the digest's maps: the fence in force, saved paddocks, marks, where each collar last was.
        shapes = {
            "fence": fence_rings[0]["rings"] if (fence_rings := q(
                "SELECT rings FROM fence ORDER BY seq DESC LIMIT 1")) else None,
            "paddocks": [r["rings"] for r in q("SELECT rings FROM paddock WHERE NOT archived ORDER BY id")],
            "marks": [[m["kind"], m["lon"], m["lat"]] for m in q("SELECT kind, lon, lat FROM mark")],
            "collars": [[c["lon"], c["lat"]] for c in q(
                "SELECT lon, lat FROM collar WHERE NOT retired AND lat IS NOT NULL")],
        }
        return {
            "map": shapes,
            "ranch_now": now,
            "collars": collars["n"],
            "quiet_s": (now - collars["last_rx"]) if collars["last_rx"] else None,
            "fence": fence[0] if fence else None,
            "collars_on": {str(r["version"]): r["n"] for r in on},
            "alerts": alerts,
            "move": {k: move.get(k) for k in ("state", "stage", "name", "started", "ended", "reason") if k in move} if move else None,
            "paddocks": q("SELECT count(*) AS n FROM paddock WHERE NOT archived")[0]["n"],
            "water_marks": q("SELECT count(*) AS n FROM mark WHERE kind='water'")[0]["n"],
        }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--live-run", type=Path, default=Path("/var/lib/open-pasture/sim/run"))
    ap.add_argument("--sandbox-runs", type=Path, default=Path("/var/lib/open-pasture-sandbox/runs"))
    ap.add_argument("--hours", type=int, default=24, help="hourly log lines to digest per ranch")
    a = ap.parse_args(argv)
    out = {"ranches": []}
    with psycopg.connect(os.environ["OP_DB"], row_factory=dict_row, autocommit=True) as conn:
        boxes = conn.execute("SELECT schema_name, preset, runner_state, speed, paused, created_at::text, "
                             "last_seen::text, expires_at::text FROM public.sandbox ORDER BY last_seen DESC").fetchall()
        for name, info, run in [("live", {}, a.live_run)] + [
                (b["schema_name"], {k: b[k] for k in b if k != "schema_name"}, a.sandbox_runs / b["schema_name"])
                for b in boxes]:
            entry = {"name": name, **info}
            try:
                entry |= ranch(conn, LIVE_SCHEMA if name == "live" else name)
            except Exception as e:  # one broken ranch must not hide the others
                entry["error"] = f"{type(e).__name__}: {e}"[:300]
            try:
                entry["sim"] = hourly(run, a.hours)
            except OSError as e:
                entry["sim"] = {"log": f"unreadable: {e}"[:200]}
            out["ranches"].append(entry)
    print(json.dumps(out, default=str))


if __name__ == "__main__":
    main()
