"""Database pool, schema and monthly partitions."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

SCHEMA = Path(__file__).with_name("schema.sql")
LOCK_ID = 0x4F50  # one engine applies the schema at a time


class Database:
    def __init__(self, dsn: str, wait_s: float = 60.0):
        deadline = time.monotonic() + wait_s
        while True:  # Postgres may still be starting
            try:
                with psycopg.connect(dsn, connect_timeout=5) as c:
                    c.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
                    c.execute(SCHEMA.read_text())
                break
            except psycopg.OperationalError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(1)
        # Checked before use, so a database that restarted doesn't turn into failed requests.
        self.pool = ConnectionPool(dsn, min_size=1, max_size=8, kwargs={"row_factory": dict_row}, open=True,
                                   check=ConnectionPool.check_connection)
        self.partitions: set[tuple[int, int]] = set()

    def close(self):
        self.pool.close()

    def connection(self):
        """A transaction: committed on a clean exit, rolled back on an error."""
        return self.pool.connection()

    def ensure_partitions(self, times: set[int]):
        """Monthly partitions of `report` for these times. Done in its own transaction, before the rows go in."""
        months = {(d.year, d.month) for d in (datetime.fromtimestamp(t, timezone.utc) for t in times)}
        missing = sorted(months - self.partitions)
        if not missing:
            return
        with self.pool.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
            for y, m in missing:
                y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
                # Names and bounds come from two integers, so building the statement is safe.
                conn.execute(f"CREATE TABLE IF NOT EXISTS report_{y}_{m:02d} PARTITION OF report "
                             f"FOR VALUES FROM ('{y}-{m:02d}-01 00:00+00') TO ('{y2}-{m2:02d}-01 00:00+00')")
        self.partitions.update(missing)


def get_meta(conn, key: str, default=None):
    row = conn.execute("SELECT value FROM meta WHERE key=%s", (key,)).fetchone()
    return row["value"] if row else default


def set_meta(conn, key: str, value):
    conn.execute("INSERT INTO meta VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                 (key, json.dumps(value)))


def ranch_now(conn) -> int:
    """The ranch's clock: the base radio's time from the newest message, moved on by the time since it arrived.
    With real hardware this is wall time; with the simulator it is the simulated time."""
    a = get_meta(conn, "ranch_clock")
    if not a:
        return int(time.time())
    return int(a["ranch"] + max(0.0, time.time() - a["wall"]))


def set_ranch_clock(conn, ranch_s: int):
    set_meta(conn, "ranch_clock", {"ranch": ranch_s, "wall": time.time()})
