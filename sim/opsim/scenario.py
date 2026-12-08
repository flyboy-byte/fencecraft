"""Fences, the fake owner's plan, and the metrics + safety invariants a run reports (sim/docs/simulator.md §5-§6)."""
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
# A way-home pulse (#112) may follow a short beep once she has been warned on RETURN_SOUND_TURNS earlier turns of the
# same escape (limits.hpp RETURN_TURN_MS); every other pulse needs the full rising tone.
RETURN_TURN_S = 3.0
CEILING_J = {0: 0.34, 1: 2.0}  # cattle 1-2 J (owner 2026-12-07, #113)  # stored-energy ceiling per species (0 sheep, 1 cattle)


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


def circle(cx, cy, r, n=24):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def l_shape(x0, y0, x1, y1, fx=0.5, fy=0.5):
    """Rectangle with the top-right quarter cut out."""
    xm, ym = x0 + (x1 - x0) * fx, y0 + (y1 - y0) * fy
    return [(x0, y0), (x1, y0), (x1, ym), (xm, ym), (xm, y1), (x0, y1)]


def triangle(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x0, y1)]


class FencePlan:
    """A fixed paddock (the learning baseline). Subclasses change it on a schedule; every change goes through
    `submit(rings_local, zone_w, active_from) -> version` like an owner using the app."""
    name = "static"

    def __init__(self, pasture, rng, move_days=2.0, zone_w=15.0, lead_s=1800, size=1.0, fence_y=200.0, **_):
        self.p, self.rng, self.fence_y = pasture, rng, fence_y
        self.move_s, self.zone_w, self.lead, self.size = move_days * 86400, zone_w, lead_s, size
        self.next_move = None
        self.log: list[dict] = []
        self.k = 0

    def box(self):
        """Paddock box scaled by size, on the west side where the water is."""
        w, h = 300 * self.size, 390 * self.size
        x0, y0 = 5.0, max(5.0, min(self.fence_y - h / 2, self.p.height - 5 - h))
        return x0, y0, min(x0 + w, self.p.width - 5), min(y0 + h, self.p.height - 5)

    def rings(self):
        return [rect(*self.box())]

    def initial(self, now_s, submit):
        self.next_move = now_s + self.move_s
        v = submit(self.rings(), self.zone_w, now_s)
        self.log.append({"t": now_s, "action": "initial", "version": v})

    def change(self):
        return None

    # What it must remember across a restart, or its next move starts again from the first paddock.
    SAVED = ("next_move", "k")

    def save_state(self) -> dict:
        return {k: getattr(self, k) for k in self.SAVED}

    def load_state(self, saved: dict):
        for k in self.SAVED:
            if k in saved:
                setattr(self, k, saved[k])

    def guess_state(self, rings, created_s: int, now_s: int):
        """A run saved before owners were saved: carry on from the newest fence it made."""
        self.next_move = max(created_s + self.move_s, now_s)

    def tick(self, now_s, herd_x, submit):
        if self.next_move is None or now_s < self.next_move:
            return
        self.next_move = now_s + self.move_s
        self.k += 1
        what = self.change()
        if what:
            v = submit(self.rings(), self.zone_w, now_s + self.lead)
            self.log.append({"t": now_s, "action": what, "version": v})


class ShiftPlan(FencePlan):
    """Same paddock, one edge moved in and out by shift_m each time: watch the herd relearn a line it knew."""
    name = "shift"

    def __init__(self, *a, shift_m=30.0, **kw):
        super().__init__(*a, **kw)
        self.shift_m, self.dx = shift_m, 0.0

    def rings(self):
        x0, y0, x1, y1 = self.box()
        return [rect(x0, y0, min(x1 + self.dx, self.p.width - 5), y1)]

    def change(self):
        self.dx = -self.shift_m if self.dx >= 0 else self.shift_m
        return f"edge {'in' if self.dx < 0 else 'out'} {self.shift_m:.0f} m"


class ShapesPlan(FencePlan):
    """A different paddock shape each time, about the same area."""
    name = "shapes"
    SHAPES = ["rectangle", "L", "circle", "triangle", "rectangle + shade exclusion"]

    def rings(self):
        x0, y0, x1, y1 = self.box()
        kind = self.SHAPES[self.k % len(self.SHAPES)]
        if kind == "L":
            return [l_shape(x0, y0, min(x0 + (x1 - x0) * 1.15, self.p.width - 5), y1)]
        if kind == "circle":
            r = min(math.sqrt((x1 - x0) * (y1 - y0) / math.pi), (y1 - y0) / 2)
            return [circle((x0 + x1) / 2 + 20, (y0 + y1) / 2, r)]
        if kind == "triangle":
            return [triangle(x0, y0, min(x0 + (x1 - x0) * 1.4, self.p.width - 5), y1)]
        rings = [rect(x0, y0, x1, y1)]
        if kind.endswith("exclusion"):
            inside = [s for s in self.p.shade if x0 + 30 < s[0] < x1 - 30 and y0 + 30 < s[1] < y1 - 30]
            if inside:
                sx, sy = inside[0]
                rings.append(rect(sx - 25, sy - 25, sx + 25, sy + 25))
        return rings

    def change(self):
        return "shape: " + self.SHAPES[self.k % len(self.SHAPES)]


class FakeOwner(FencePlan):
    """Strip-grazing: move the front fence forward every `move_days`, plus occasional random edits.

    Edits it makes on purpose: add an exclusion, shrink the paddock, and move a fence onto some animals (tests
    OUTSIDE_ON_ACTIVATION). It acts through `submit(rings_local, zone_w, active_from)` -> version.
    """
    name = "strip"

    def __init__(self, pasture, rng: np.random.Generator, move_days: float = 2.0, step_m: float = 40.0,
                 first_front: float = 200.0, lead_s: int = 1800, zone_w: float = 15.0, edits_per_week: float = 3.0,
                 **_):
        self.p, self.rng = pasture, rng
        self.move_s = move_days * 86400
        self.step_m, self.front, self.lead, self.zone_w = step_m, first_front, lead_s, zone_w
        self.edit_rate = edits_per_week / (7 * 86400)
        self.next_move = None
        self.exclusion = None
        self.last_tick = None
        self.log: list[dict] = []

    SAVED = ("next_move", "front", "exclusion")

    def guess_state(self, rings, created_s: int, now_s: int):
        super().guess_state(rings, created_s, now_s)
        self.front = max(x for x, _ in rings[0])
        self.exclusion = [tuple(p) for p in rings[1]] if len(rings) > 1 else None

    def rings(self):
        r = [rect(5, 5, self.front, self.p.height - 5)]
        if self.exclusion:
            r.append(self.exclusion)
        return r

    def tick(self, now_s: int, herd_x: np.ndarray, submit):
        if self.next_move and now_s >= self.next_move:
            self.next_move = now_s + self.move_s
            if self.front + self.step_m > self.p.width - 5:
                # End of the field. It used to jump back to 200 m, a fence pulled onto most of the herd. Until the
                # herd is walked to another paddock (PLAN §7 step 7) it keeps the whole field.
                return
            self.front += self.step_m
            v = submit(self.rings(), self.zone_w, now_s + self.lead)
            self.log.append({"t": now_s, "action": "move_front", "version": v, "front": self.front})
            return
        # Called about once a minute: the chance of an edit is for the time since the last call, not for one second.
        elapsed = 60.0 if self.last_tick is None else max(0.0, now_s - self.last_tick)
        self.last_tick = now_s
        if self.rng.random() < -math.expm1(-self.edit_rate * elapsed):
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
        # Against the warning length the collar was actually running: before the ranch config arrives it uses its
        # built-in default, and pulsing on defaults is fine (owner, 2026-12-08; lab audit A3).
        need_s = RETURN_TURN_S if p.homing else (p.audio_scale_s or self.scale_s)
        if p.audio_ms + 100 < need_s * 1000:
            self.violation("pulse_without_full_audio", collar=i, t=t_s, audio_ms=p.audio_ms, homing=bool(p.homing))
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


PLANS = {"static": FencePlan, "shift": ShiftPlan, "shapes": ShapesPlan, "strip": FakeOwner}


def relearn(hourly_warnings, changes_h, cows):
    """After each fence change: warning rate before, the peak after, and hours until it's back near the old rate."""
    out = []
    w = np.asarray(hourly_warnings, dtype=float) / max(cows, 1)
    for c in changes_h:
        k = int(math.ceil(c))
        before = w[max(0, k - 24):k]
        if len(before) < 6 or k >= len(w):
            continue
        base = max(float(np.median(before)), 0.05)
        after = w[k:]
        peak = int(np.argmax(after[:24])) if len(after) else 0  # cows may meet the new line hours later
        hours = next((peak + h for h in range(len(after) - peak - 5) if after[peak + h:peak + h + 6].mean() <= 1.5 * base),
                     None)
        out.append({"at_h": round(c, 1), "warnings_per_cow_h_before": round(base, 3),
                    "peak_after": round(float(after[:24].max()), 3), "peak_at_h": peak, "hours_to_settle": hours})
    return out
