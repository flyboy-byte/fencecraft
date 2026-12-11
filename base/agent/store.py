"""What the base agent keeps on disk. It is the durable side of the radio link: an event is only confirmed to the radio
after it's committed here, and the radio's counters are kept so it can be restored after a restart."""
from __future__ import annotations

import json
import sqlite3
import uuid

from opcodec import MT_EVENT

# O9 (2026-12-04): the outbox is capped, so an engine down for weeks can't fill the Pi's card. A message is ~200 bytes,
# so 200,000 is ~40 MB: about two weeks of 100 collars reporting every 10 minutes. Over the cap the oldest routine
# messages go first (collar reports, base status); collar events (escapes, pulses: the welfare record) and fence
# acknowledgements are kept. What was dropped is counted and reported.
OUTBOX_CAP = 200_000
CHECK_EVERY = 1000


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")  # a commit survives a power cut
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            -- AUTOINCREMENT: a sequence number is never reused, so the engine can drop repeats.
            CREATE TABLE IF NOT EXISTS outbox (seq INTEGER PRIMARY KEY AUTOINCREMENT, msg TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS collar (id INTEGER PRIMARY KEY, last_fc INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS downlink (collar INTEGER, grp INTEGER, tag INTEGER NOT NULL,
                frames TEXT NOT NULL, acked INTEGER NOT NULL DEFAULT 0, full INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (collar, grp));
        """)
        if "attempt" not in [r[1] for r in self.db.execute("PRAGMA table_info(downlink)")]:  # F4, 2026-12-02
            self.db.execute("ALTER TABLE downlink ADD COLUMN attempt INTEGER NOT NULL DEFAULT 0")
        if self.get("store_id") is None:
            self.set("store_id", uuid.uuid4().hex)
        self.cap, self.pushes = OUTBOX_CAP, 0
        self.trim()

    def close(self):
        self.db.close()

    def __enter__(self):
        self.db.execute("BEGIN IMMEDIATE")
        return self

    def __exit__(self, exc_type, *_):
        self.db.execute("ROLLBACK" if exc_type else "COMMIT")

    def get(self, key: str, default=None):
        row = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, key: str, value):
        self.db.execute("INSERT INTO meta VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (key, json.dumps(value)))

    # ---- uplinks waiting for the engine ----
    def push(self, msg: dict):
        self.db.execute("INSERT INTO outbox(msg) VALUES(?)", (json.dumps(msg, separators=(",", ":")),))
        self.pushes += 1
        if self.pushes % CHECK_EVERY == 0:
            self.trim()

    def trim(self) -> int:
        """Over the cap: drop the oldest routine messages down to 90 % of it. Returns how many went."""
        over = self.backlog() - self.cap
        if over <= 0:
            return 0
        n = over + self.cap // 10
        gone = self.db.execute(
            "DELETE FROM outbox WHERE seq IN (SELECT seq FROM outbox WHERE NOT (json_extract(msg, '$.kind') = 'uplink' "
            "AND json_extract(msg, '$.type') = ?) AND json_extract(msg, '$.kind') <> 'downlink_acked' "
            "ORDER BY seq LIMIT ?)", (MT_EVENT, n)).rowcount
        self.set("outbox_dropped", self.get("outbox_dropped", 0) + gone)
        return gone

    def dropped(self) -> int:
        return self.get("outbox_dropped", 0)

    def peek(self, limit: int = 500) -> list[tuple[int, dict]]:
        return [(s, json.loads(m)) for s, m in
                self.db.execute("SELECT seq, msg FROM outbox ORDER BY seq LIMIT ?", (limit,))]

    def events_after(self, seq: int, limit: int = 50) -> list[tuple[int, dict]]:
        """Collar events (escapes, pulses) queued behind `seq`, newest first: sent early while a backlog drains (Codex
        #95). They stay in the outbox and go again in order; the engine counts an event once."""
        return [(s, json.loads(m)) for s, m in self.db.execute(
            "SELECT seq, msg FROM outbox WHERE seq > ? AND json_extract(msg, '$.kind') = 'uplink' "
            "AND json_extract(msg, '$.type') = ? ORDER BY seq DESC LIMIT ?", (seq, MT_EVENT, limit))]

    def delete_through(self, seq: int):
        self.db.execute("DELETE FROM outbox WHERE seq<=?", (seq,))

    def backlog(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM outbox").fetchone()[0]

    # ---- radio counters ----
    def saw_collar(self, collar: int, fc: int):
        # The newest counter wins even if it's lower: a collar that was reflashed starts again.
        self.db.execute("INSERT INTO collar VALUES(?,?) ON CONFLICT(id) DO UPDATE SET last_fc=excluded.last_fc",
                        (collar, fc))

    def collar_counters(self) -> list[tuple[int, int]]:
        return list(self.db.execute("SELECT id, last_fc FROM collar ORDER BY id"))

    # ---- downlinks the engine wants delivered ----
    def downlinks(self) -> dict[tuple[int, int], dict]:
        return {(c, g): {"tag": t, "frames": json.loads(f), "acked": bool(a), "full": bool(u), "attempt": n}
                for c, g, t, f, a, u, n in self.db.execute(
                    "SELECT collar, grp, tag, frames, acked, full, attempt FROM downlink")}

    def put_downlink(self, collar: int, grp: int, tag: int, frames: list, attempt: int = 0):
        self.db.execute("INSERT OR REPLACE INTO downlink (collar, grp, tag, frames, acked, full, attempt) "
                        "VALUES(?,?,?,?,0,0,?)", (collar, grp, tag, json.dumps(frames), attempt))

    def mark_downlink(self, collar: int, grp: int, tag: int, acked: bool = False, full: bool = False):
        self.db.execute("UPDATE downlink SET acked=?, full=? WHERE collar=? AND grp=? AND tag=?",
                        (int(acked), int(full), collar, grp, tag))

    def drop_downlink(self, collar: int, grp: int):
        self.db.execute("DELETE FROM downlink WHERE collar=? AND grp=?", (collar, grp))
