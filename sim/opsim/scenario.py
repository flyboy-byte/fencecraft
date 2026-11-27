"""Fences, the fake owner's plan, and the metrics + safety invariants a run reports (docs/simulator.md §5-§6)."""
from __future__ import annotations

import json
import math
from collections import defaultdict, deque
from dataclasses import dataclass, field

import numpy as np
import shapely
from shapely.geometry import Polygon

from opcodec import FenceSpec

STATE_PULSING, STATE_ESCAPED = 2, 3
CEILING_J = {0: 0.34, 1: 0.45}  # stored-energy ceiling per species (0 sheep, 1 cattle)


@dataclass
class FenceRecord:
    version: int
    rings_local: list[list[tuple[float, float]]]
    active_from: int
    created_at: int
    poly: Polygon = field(init=False)

    def __post_init__(self):
        inc = self.rings_local[0]
        holes = self.rings_local[1:]
        self.poly = Polygon(inc).difference(shapely.union_all([Polygon(h) for h in holes])) if holes else Polygon(inc)
        shapely.prepare(self.poly)


class FenceBook:
    """Every fence the owner made, in local metres, for containment and delivery metrics."""

    def __init__(self):
        self.by_version: dict[int, FenceRecord] = {}

    def add(self, rec: FenceRecord):
        self.by_version[rec.version] = rec

    def inside(self, versions: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        res = np.zeros(len(x), dtype=bool)
        for v in np.unique(versions):
            rec = self.by_version.get(int(v))
            if rec is None:
                continue
            m = versions == v
            res[m] = shapely.contains_xy(rec.poly, x[m], y[m])
        return res


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


class FakeOwner:
    """Strip-grazing: move the front fence forward every `move_days`, plus occasional random edits.

    Edits it makes on purpose: add an exclusion, shrink the paddock, and move a fence onto some animals (tests
    OUTSIDE_ON_ACTIVATION). It acts through `submit(rings_local, zone_w, active_from)` -> version.
    """

    def __init__(self, pasture, rng: np.random.Generator, move_days: float = 2.0, step_m: float = 40.0,
                 first_front: float = 200.0, lead_s: int = 1800, zone_w: float = 15.0, edits_per_week: float = 3.0):
        self.p, self.rng = pasture, rng
        self.move_s = move_days * 86400
        self.step_m, self.front, self.lead, self.zone_w = step_m, first_front, lead_s, zone_w
        self.edit_rate = edits_per_week / (7 * 86400)
        self.next_move = None
        self.exclusion = None
        self.log: list[dict] = []

    def rings(self):
        r = [rect(5, 5, self.front, self.p.height - 5)]
        if self.exclusion:
            r.append(self.exclusion)
        return r

    def initial(self, now_s: int, submit):
        self.next_move = now_s + self.move_s
        v = submit(self.rings(), self.zone_w, now_s)
        self.log.append({"t": now_s, "action": "initial", "version": v, "front": self.front})

    def tick(self, now_s: int, herd_x: np.ndarray, submit):
        if self.next_move and now_s >= self.next_move:
            self.next_move = now_s + self.move_s
            if self.front + self.step_m <= self.p.width - 5:
                self.front += self.step_m
            else:  # end of the paddock: back to the start (a new rotation)
                self.front = 200.0
            v = submit(self.rings(), self.zone_w, now_s + self.lead)
            self.log.append({"t": now_s, "action": "move_front", "version": v, "front": self.front})
            return
        if self.rng.random() < self.edit_rate:
            kind = self.rng.choice(["exclusion", "shrink_onto_animals", "clear_exclusion"])
            if kind == "exclusion" and self.exclusion is None:
                cx = self.rng.uniform(80, max(90, self.front - 60))
                cy = self.rng.uniform(60, self.p.height - 60)
                self.exclusion = rect(cx - 20, cy - 20, cx + 20, cy + 20)
            elif kind == "clear_exclusion" and self.exclusion is not None:
                self.exclusion = None
            elif kind == "shrink_onto_animals":
                # Pull the front back behind the leading 10 % of the herd, so some animals end up outside.
                lead_x = float(np.quantile(herd_x, 0.9))
                self.front = max(150.0, lead_x - 10.0)
            else:
                return
            v = submit(self.rings(), self.zone_w, now_s + self.lead)
            self.log.append({"t": now_s, "action": str(kind), "version": v, "front": self.front})


class Metrics:
    """Running counters, the safety invariants, and the hourly JSONL lines."""

    def __init__(self, n: int, species: np.ndarray, scale_s: int, out_path: str | None, stop_on_violation: bool):
        self.n, self.species, self.scale_s = n, species, scale_s
        self.out = open(out_path, "a") if out_path else None
        self.stop_on_violation = stop_on_violation
        self.violations: list[dict] = []
        self.pulse_times: dict[int, deque] = defaultdict(deque)
        self.event_pulses: dict[tuple[int, int], int] = defaultdict(int)
        self.last_pulse: dict[int, float] = {}
        self.pulses = 0
        self.uncommanded = 0
        self.expected_uncommanded = 0
        self.soft = defaultdict(int)
        self.inside_s = 0.0
        self.cow_s = 0.0
        self.day_inside = 0.0
        self.day_cow_s = 0.0
        self.escapes = 0
        self.silent_out_s = 0.0
        self.prev_state = np.zeros(n, dtype=np.uint8)
        self.daily: list[dict] = []
        self.delivery: dict[int, dict] = {}
        self.energies: list[float] = []
        self.boots = np.zeros(n, dtype=int)  # event ids restart at a collar reset

    def emit(self, rec: dict):
        if self.out:
            self.out.write(json.dumps(rec) + "\n")
            self.out.flush()

    def violation(self, kind: str, **kw):
        v = {"kind": kind, **kw}
        self.violations.append(v)
        self.emit({"violation": v})
        print("SAFETY VIOLATION:", v, flush=True)

    def on_pulse(self, p, t_s: float, herd, outputs):
        i = p.collar
        if not p.commanded:
            self.uncommanded += 1
            if self.expected_uncommanded > 0:
                self.expected_uncommanded -= 1
            else:
                self.violation("uncommanded_discharge", collar=i, t=t_s)
            return
        self.pulses += 1
        self.energies.append(p.energy_j)
        if p.audio_ms + 100 < self.scale_s * 1000:
            self.violation("pulse_without_full_audio", collar=i, t=t_s, audio_ms=p.audio_ms)
        if p.state != STATE_PULSING:
            self.violation("pulse_outside_pulsing_state", collar=i, t=t_s, state=p.state)
        key = (i, int(self.boots[i]), p.event_id)
        self.event_pulses[key] += 1
        if self.event_pulses[key] > 2:
            self.violation("over_event_cap", collar=i, t=t_s, event=p.event_id, n=self.event_pulses[key])
        dq = self.pulse_times[i]
        dq.append(t_s)
        while dq and dq[0] <= t_s - 86400:
            dq.popleft()
        if len(dq) > 20:
            self.violation("over_daily_cap", collar=i, t=t_s, n=len(dq))
        if i in self.last_pulse and t_s - self.last_pulse[i] < 5:
            self.violation("under_min_interval", collar=i, t=t_s, gap=t_s - self.last_pulse[i])
        self.last_pulse[i] = t_s
        if herd.truly_standing()[i]:
            self.violation("pulse_on_standing_animal", collar=i, t=t_s)
        if p.energy_j > CEILING_J[int(self.species[i])] + 1e-6:
            self.violation("over_energy_ceiling", collar=i, t=t_s, energy_j=p.energy_j)
        # Soft checks (GPS error can cause these; they are measured, not violations).
        vx = herd.speed[i] * math.cos(herd.h[i])
        vy = herd.speed[i] * math.sin(herd.h[i])
        if vx * outputs["out_x"][i] + vy * outputs["out_y"][i] < 0:
            self.soft["pulse_while_truly_heading_in"] += 1

    def on_step(self, dt: float, inside: np.ndarray, states: np.ndarray, valid_fence: np.ndarray):
        m = valid_fence
        self.inside_s += float(inside[m].sum()) * dt
        self.cow_s += float(m.sum()) * dt
        self.day_inside += float(inside[m].sum()) * dt
        self.day_cow_s += float(m.sum()) * dt
        newly = (states == STATE_ESCAPED) & (self.prev_state != STATE_ESCAPED)
        self.escapes += int(newly.sum())
        self.prev_state = states.copy()

    def containment(self) -> float:
        return self.inside_s / self.cow_s if self.cow_s else float("nan")
