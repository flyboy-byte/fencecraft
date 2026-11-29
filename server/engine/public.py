"""Public demo mode (owner, #59: one ranch anyone can edit, visitors logged by IP).

With OP_PUBLIC=1 anyone can watch the ranch and edit fences and names without logging in. Edits are limited per
visitor (OP_PUBLIC_EDITS per 10 minutes). Collar settings stay with the owner, who still logs in. Each visitor is
counted per day by IP (with the browser's name) and the rows are deleted after OP_VISITOR_DAYS (PROPOSED by Claude:
30; the owner has not chosen). Off by default: a real ranch never runs this.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from threading import Lock

from .limits import TRACKED_SOURCES, WindowLimit

WINDOW_S = 600


class Visitors:
    def __init__(self, settings):
        self.settings = settings
        self.edits = WindowLimit(WINDOW_S)
        self.pending_lock = Lock()
        self.pending: dict[tuple[str, str], list] = {}  # (ip, day) -> [hits, edits, browser]
        self.last_purge = 0.0

    @staticmethod
    def ip(request) -> str:
        """The visitor's address. Behind our nginx, uvicorn has already taken it from X-Forwarded-For (only from the
        proxies in OP_PROXY_IPS; engine/main.py)."""
        return request.client.host[:64] if request.client else "?"

    def seen(self, request, edit: bool = False):
        day = datetime.now(timezone.utc).date().isoformat()
        key = (self.ip(request), day)
        with self.pending_lock:
            if key not in self.pending and len(self.pending) >= TRACKED_SOURCES:
                return
            row = self.pending.setdefault(key, [0, 0, ""])
            row[0] += 1
            row[1] += edit
            row[2] = request.headers.get("user-agent", "")[:200]

    def allow_edit(self, request) -> bool:
        return self.edits.take(self.ip(request), self.settings.public_edits)

    def flush(self, conn):
        """Write the counts gathered since the last call; drop rows past the keep time (hourly)."""
        with self.pending_lock:
            rows, self.pending = self.pending, {}
        for (ip, day), (hits, edits, browser) in rows.items():
            conn.execute(
                "INSERT INTO visitor (ip, day, hits, edits, browser, last_seen) VALUES (%s, %s, %s, %s, %s, now()) "
                "ON CONFLICT (ip, day) DO UPDATE SET hits = visitor.hits + EXCLUDED.hits, "
                "edits = visitor.edits + EXCLUDED.edits, browser = EXCLUDED.browser, last_seen = now()",
                (ip, day, hits, edits, browser))
        if time.time() - self.last_purge > 3600:
            self.last_purge = time.time()
            conn.execute("DELETE FROM visitor WHERE day < current_date - %s::int", (self.settings.visitor_days,))

    def summary(self, conn, days: int = 30) -> dict:
        rows = conn.execute(
            "SELECT day, count(*) AS visitors, sum(hits) AS hits, sum(edits) AS edits FROM visitor "
            "WHERE day >= current_date - %s::int GROUP BY day ORDER BY day DESC", (days,)).fetchall()
        recent = conn.execute(
            "SELECT ip, day, hits, edits, browser, last_seen FROM visitor ORDER BY last_seen DESC LIMIT 200").fetchall()
        return {"keep_days": self.settings.visitor_days, "by_day": [{**r, "day": str(r["day"])} for r in rows],
                "recent": [{**r, "day": str(r["day"]), "last_seen": r["last_seen"].isoformat()} for r in recent]}
