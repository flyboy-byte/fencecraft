"""Bounded per-source request budgets for public app actions."""
from collections import deque
from threading import Lock
import time

TRACKED_SOURCES = 4096


class WindowLimit:
    def __init__(self, seconds: int, capacity: int = TRACKED_SOURCES, clock=time.monotonic):
        self.seconds, self.capacity, self.clock = seconds, capacity, clock
        self.buckets: dict[str, deque] = {}
        self.next_prune = 0.0
        self.lock = Lock()

    def take(self, key: str, limit: int) -> bool:
        """Reject new sources while full so a fresh address never evicts an active bucket."""
        with self.lock:
            now = self.clock()
            cutoff = now - self.seconds
            if now >= self.next_prune:
                self.buckets = {k: q for k, q in self.buckets.items() if q and q[-1] > cutoff}
                self.next_prune = now + 5
            recent = self.buckets.get(key)
            if recent is None:
                if len(self.buckets) >= self.capacity:
                    return False
                self.buckets[key] = recent = deque()
            while recent and recent[0] <= cutoff:
                recent.popleft()
            if len(recent) >= limit:
                return False
            recent.append(now)
            return True
