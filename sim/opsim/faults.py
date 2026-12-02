"""Faults as parts with a timeline (ranch engine E3, sim/docs/faults.md). Each fault has a kind, a collar (or none, for
the base), and a start and end in ranch time (unix s; end None: until the run is reset). The runner asks what is
active each second; the checkpoint keeps the list, so a drill or a scheduled fault survives a restart (was F5).

Sources: a sandbox drill ("Break something"), `--fault` / a ranch file's [faults] fault list, and `--outage`."""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

KINDS = ("base_off", "gps_off", "pulse_fault", "muddy_panel", "failing_battery")
# A failing cell (INF, F6): it leaks, a little more each day, until it can't hold a night. The collar draws ~5-10 mA
# on average (firmware/docs/battery-estimate.md), so after a week the leak is about what the collar itself uses.
LEAK_MA_PER_DAY, LEAK_MA_MAX = 1.0, 30.0
MUD_SHARE = 0.1  # a caked or cracked panel charges at a tenth (INF)


@dataclass
class Fault:
    kind: str
    collar: int | None  # index; None for the base
    start: int
    end: int | None


class FaultBook:
    def __init__(self, n: int):
        self.n = n
        self.items: list[Fault] = []

    def add(self, kind: str, collar: int | None, start: int, end: int | None) -> Fault:
        if kind not in KINDS:
            raise ValueError(f"unknown fault {kind}: one of {', '.join(KINDS)}")
        if (kind == "base_off") != (collar is None) or (collar is not None and not 0 <= collar < self.n):
            raise ValueError(f"{kind}: {'no collar' if kind == 'base_off' else 'a collar on this ranch'}")
        if end is not None and end <= start:
            raise ValueError("a fault ends after it starts")
        f = Fault(kind, collar, int(start), None if end is None else int(end))
        self.items.append(f)
        return f

    def parse(self, text: str, t0: int) -> Fault:
        """`KIND:START_H[:HOURS[:COLLAR]]` from the run's start; HOURS 0 or missing: until reset."""
        parts = text.split(":")
        kind, start_h = parts[0], float(parts[1])
        hours = float(parts[2]) if len(parts) > 2 and parts[2] else 0.0
        collar = None if kind == "base_off" else int(parts[3]) if len(parts) > 3 else 0
        start = t0 + int(start_h * 3600)
        return self.add(kind, collar, start, start + int(hours * 3600) if hours > 0 else None)

    def active(self, kind: str, now: int) -> list[Fault]:
        return [f for f in self.items if f.kind == kind and f.start <= now and (f.end is None or now < f.end)]

    def base_down(self, now: int) -> bool:
        return bool(self.active("base_off", now))

    def collars(self, kind: str, now: int) -> np.ndarray:
        mask = np.zeros(self.n, dtype=bool)
        for f in self.active(kind, now):
            mask[f.collar] = True
        return mask

    def panel_share(self, now: int) -> np.ndarray:
        return np.where(self.collars("muddy_panel", now), MUD_SHARE, 1.0)

    def leak_ma(self, now: int) -> np.ndarray:
        leak = np.zeros(self.n, dtype=np.float32)
        for f in self.active("failing_battery", now):
            leak[f.collar] = max(leak[f.collar], min(LEAK_MA_MAX, LEAK_MA_PER_DAY * (now - f.start) / 86400))
        return leak

    def prune(self, now: int):
        self.items = [f for f in self.items if f.end is None or f.end > now]

    def save(self) -> list[dict]:
        return [asdict(f) for f in self.items]

    def load(self, saved: list[dict]):
        self.items = [Fault(**f) for f in saved]
