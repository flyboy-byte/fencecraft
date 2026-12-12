"""Database pool, schema and monthly partitions."""
from __future__ import annotations

import json
import logging
import time
from collections import OrderedDict
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

LOG = logging.getLogger(__name__)
SCHEMA = Path(__file__).with_name("schema.sql")
PUBLIC_SCHEMA = Path(__file__).with_name("public.sql")
LIVE_SCHEMA = "ranch_live"
VISITOR_FENCED = "visitor_fenced"  # a sandbox visitor has fenced the herd: the simulated rotation stops
RANCH_TABLES = ("meta", "base_station", "collar", "report", "event", "fence", "config", "delivery", "alert", "mark",
                "collar_fence", "paddock", "herd_group", "collar_config", "fit_check", "paddock_height", "push_subscription")
SANDBOX_HEARTBEAT_S = 5
PARTITION_CACHE_LIMIT = 256
UPGRADE_WAIT = "1s"  # how long a sandbox upgrade waits for a lock before it is left for the next try
LOCK_ID = 0x4F50  # one engine applies the schema at a time


class RanchMissing(LookupError):
    pass


class LayoutConflict(RuntimeError):
    """Both the old and the new live ranch layouts hold tables with data."""


def select_schema(conn, schema: str):
    conn.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(sql.Identifier(schema)))


def create_schema(conn, schema: str):
    conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema)))
    select_schema(conn, schema)
    conn.execute(SCHEMA.read_text())


def drop_empty_leftovers(conn, names: list[str]):
    """An older engine started after the move creates empty ranch tables in `public`. Remove them, but never a row:
    if any of them holds data, stop and leave both layouts for a person to choose between."""
    used = [name for name in names if conn.execute(
        sql.SQL("SELECT EXISTS (SELECT 1 FROM public.{})").format(sql.Identifier(name))).fetchone()[0]]
    if used:
        raise LayoutConflict(
            f"Not starting: the live ranch is in schema {LIVE_SCHEMA}, but public.{', public.'.join(sorted(used))} "
            "also hold data (an older engine ran after the move). Nothing was changed. "
            "See deploy/vps/README.md, 'Rolling back'.")
    for name in names:  # dropping the partitioned `report` drops its partitions
        conn.execute(sql.SQL("DROP TABLE public.{}").format(sql.Identifier(name)))


def migrate_live(conn):
    """Move the previous single-ranch layout without copying or dropping any data."""
    conn.execute(PUBLIC_SCHEMA.read_text())
    conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(LIVE_SCHEMA)))
    partitions = conn.execute(
        "SELECT child.relname FROM pg_inherits i JOIN pg_class child ON child.oid=i.inhrelid "
        "WHERE i.inhparent=to_regclass('public.report') AND child.relnamespace='public'::regnamespace"
    ).fetchall()
    existing = conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename=ANY(%s)", (list(RANCH_TABLES),)
    ).fetchall()
    if existing and conn.execute("SELECT to_regclass(%s) IS NOT NULL", (f"{LIVE_SCHEMA}.meta",)).fetchone()[0]:
        drop_empty_leftovers(conn, [name for (name,) in existing])
        existing = partitions = []
    for (name,) in [*existing, *partitions]:
        conn.execute(sql.SQL("ALTER TABLE public.{} SET SCHEMA {}").format(
            sql.Identifier(name), sql.Identifier(LIVE_SCHEMA)))
    create_schema(conn, LIVE_SCHEMA)


def upgrade_sandboxes(conn, only: set[str] | None = None) -> set[str]:
    """Apply schema.sql again to every sandbox (or those in `only`), so one made by an older engine takes the changes
    since. One transaction each: a sandbox that can't take them is stopped, and the others and the live ranch still
    run. Returns those something else is using just now: they are still behind, to be tried again."""
    with conn.transaction():
        names = [name for (name,) in conn.execute(
            "SELECT schema_name FROM public.sandbox WHERE expires_at > now() ORDER BY schema_name")]
    behind = set()
    for name in names:
        if only is not None and name not in only:
            continue
        try:
            with conn.transaction():
                conn.execute("SELECT set_config('lock_timeout', %s, true)", (UPGRADE_WAIT,))
                conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
                # The row lock holds off a reset or delete, so a dropped sandbox is never created again.
                if conn.execute("SELECT 1 FROM public.sandbox WHERE schema_name=%s FOR SHARE", (name,)).fetchone():
                    create_schema(conn, name)
        except psycopg.errors.LockNotAvailable:
            LOG.warning("sandbox %s is busy: its database changes will be tried again", name)
            behind.add(name)
        except psycopg.OperationalError:
            raise
        except psycopg.Error:
            LOG.exception("sandbox %s could not take the database changes; a reset gives it a new ranch", name)
            with conn.transaction():
                conn.execute("UPDATE public.sandbox SET runner_state='error' WHERE schema_name=%s", (name,))
    return behind


class Database:
    def __init__(self, dsn: str, wait_s: float = 60.0):
        deadline = time.monotonic() + wait_s
        while True:  # Postgres may still be starting
            try:
                with psycopg.connect(dsn, connect_timeout=5) as c:
                    c.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
                    migrate_live(c)
                    c.commit()  # the live ranch is ready whatever happens to a sandbox
                    behind = upgrade_sandboxes(c)
                break
            except psycopg.OperationalError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(1)
        self.dsn = dsn
        self.behind: set[str] = behind  # sandboxes not yet brought up to this schema: leave them alone until they are
        # Checked before use, so a database that restarted doesn't turn into failed requests.
        self.pool = ConnectionPool(dsn, min_size=1, max_size=8, kwargs={"row_factory": dict_row}, open=True,
                                   check=ConnectionPool.check_connection)
        self.partitions: OrderedDict[tuple[str, int, int], None] = OrderedDict()
        self.partition_lock = Lock()

    def close(self):
        self.pool.close()

    def upgrade_behind(self):
        """Try again the sandboxes that were busy when this process started."""
        if not self.behind:
            return
        with psycopg.connect(self.dsn, connect_timeout=5) as c:
            self.behind = upgrade_sandboxes(c, self.behind)

    @contextmanager
    def connection(self, schema: str = LIVE_SCHEMA, *, browser_hash: bytes | None = None):
        """Commit or roll back one transaction, restoring the pool connection's search path on exit."""
        with self.pool.connection() as conn:
            if browser_hash is not None:
                row = conn.execute("SELECT 1 FROM public.sandbox WHERE browser_hash=%s AND schema_name=%s AND expires_at > now() FOR SHARE",
                                   (browser_hash, schema)).fetchone()
                if row is None:
                    raise RanchMissing()
            select_schema(conn, schema)
            yield conn

    def ensure_partitions(self, times: set[int], schema: str = LIVE_SCHEMA, *, browser_hash: bytes | None = None):
        """Create monthly report partitions before ingesting rows."""
        months = {(schema, d.year, d.month) for d in (datetime.fromtimestamp(t, timezone.utc) for t in times)}
        with self.partition_lock:
            missing = []
            for month in sorted(months):
                if month in self.partitions:
                    self.partitions.move_to_end(month)
                else:
                    missing.append(month)
        if not missing:
            return
        with self.connection(schema, browser_hash=browser_hash) as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID if schema == LIVE_SCHEMA else 0x4F53,))
            for _, y, m in missing:
                y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
                conn.execute(f"CREATE TABLE IF NOT EXISTS report_{y}_{m:02d} PARTITION OF report "
                             f"FOR VALUES FROM ('{y}-{m:02d}-01 00:00+00') TO ('{y2}-{m2:02d}-01 00:00+00')")
        with self.partition_lock:
            for month in missing:
                self.partitions[month] = None
                self.partitions.move_to_end(month)
            while len(self.partitions) > PARTITION_CACHE_LIMIT:
                self.partitions.popitem(last=False)


class SandboxDatabase:
    """A pool view bound to a ranch authorized by the browser's cookie."""

    def __init__(self, db: Database, schema: str, browser_hash: bytes):
        self.db = db
        self.schema = schema
        self.browser_hash = browser_hash

    def connection(self):
        return self.db.connection(self.schema, browser_hash=self.browser_hash)

    def ensure_partitions(self, times: set[int]):
        self.db.ensure_partitions(times, self.schema, browser_hash=self.browser_hash)


def get_meta(conn, key: str, default=None):
    row = conn.execute("SELECT value FROM meta WHERE key=%s", (key,)).fetchone()
    return row["value"] if row else default


def set_meta(conn, key: str, value):
    conn.execute("INSERT INTO meta VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                 (key, json.dumps(value)))


def ranch_now(conn) -> int:
    """The ranch's clock: the base radio's time from the newest message, moved on by the time since it arrived.
    Hosted sandbox time is the last completed simulator step. The live ranch still interpolates its clock."""
    a = get_meta(conn, "ranch_clock")
    if not a:
        return int(time.time())
    if a.get("sandbox") or a.get("paused"):
        return a["ranch"]
    return int(a["ranch"] + a.get("speed", 1) * max(0.0, time.time() - a["wall"]))


def set_ranch_clock(conn, ranch_s: int, *, speed: float = 1, paused: bool = False,
                    sandbox: bool = False, heartbeat: bool = False):
    sample = {"ranch": ranch_s, "wall": time.time(), "speed": speed, "paused": paused}
    if sandbox:
        sample.update(sandbox=True, heartbeat=heartbeat)
    set_meta(conn, "ranch_clock", sample)


def sandbox_clock(conn) -> dict:
    clock = get_meta(conn, "ranch_clock")
    state = "waiting"
    if clock and clock.get("heartbeat"):
        state = "stale" if time.time() - clock["wall"] > SANDBOX_HEARTBEAT_S else "ready"
    return {"status": state, "last_ranch_time": clock["ranch"] if clock else None}
