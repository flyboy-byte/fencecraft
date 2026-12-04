"""The herd: every cow's traits, body and senses, and the order things happen in each second.

State is kept as numpy arrays, one entry per cow, so a hundred cows cost little more than one. What a cow does is in
behaviour.py, how she moves in movement.py, how she takes the virtual fence in learning.py.
"""
from __future__ import annotations

import math
import json

import numpy as np

from . import behaviour, classes, learning, movement
from .calves import Calves
from .params import Params
from .weather import Env
from ..fast import clip

# What a cow is doing.
LIE, LIE_CHEW, STAND, STAND_CHEW, GRAZE, WALK, DRINK = range(7)
ACTIVITIES = ["lie", "lie_chew", "stand", "stand_chew", "graze", "walk", "drink"]
# Where a walking cow is headed.
NOWHERE, TO_WATER, TO_SHADE, TO_HERD, TO_PATCH, TO_CALF = range(6)
# Why a cow is doing what she is doing: the last decision that set it (diagnostics only; never read by the model).
WHY = ["settling in", "her own choice", "thirsty", "very thirsty", "hot: heading for shade", "cut off from the herd",
       "going to her calf", "in heat, restless", "following others to water", "following others to shade",
       "joining the herd to lie down", "waiting for room at the trough", "drinking", "done drinking",
       "looking for better grass", "lost: too far out to find the herd", "stopped by a collar beep",
       "turned away by a collar pulse", "back to grazing after a cue", "her calf is nursing", "arrived"]
WHY_ID = {w: i for i, w in enumerate(WHY)}

PURPOSES = ["grazing", "to water", "to shade", "to the herd", "to a patch", "to her calf", "other"]
MEMORY_SPOTS = 48          # places remembered for a warning or pulse
WATER_SPOTS = 12      # troughs a cow can tell apart
WATER_FEAR_M = 500.0  # a trough she was fully put off is worth this much extra walking
WATER_WAY_M = 50.0      # a warning place this near her straight way to a trough is "on the way" to it
WATER_PAST_M = 25.0     # ...unless she is more than this past it
SAME_SPOT_M = 8.0          # a warning this close to a remembered one refreshes it
SHADE_RADIUS_M = 25.0
TROUGH_M = 5.0
SOCIAL_EVERY_S = 2
MODEL = 2


class Herd:
    def __init__(self, n: int, pasture, rng: np.random.Generator, start_box: tuple[float, float, float, float],
                 response: str = "normal", params: Params | None = None, cattle: str = "dry"):
        self.n, self.p, self.rng = n, pasture, rng
        self.par = par = params or Params()
        x0, y0, x1, y1 = start_box
        self.x = rng.uniform(x0 + 10, x1 - 10, n)
        self.y = rng.uniform(y0 + 10, y1 - 10, n)
        self.h = rng.uniform(-np.pi, np.pi, n)       # heading, 0 = east, counter-clockwise
        self.speed = np.zeros(n)

        # ---- who she is ----
        self.kind = kind = classes.parse(cattle, n, rng)
        of = lambda field: classes.table(kind, field)  # noqa: E731
        self.mass = of("mass") + clip(rng.normal(0, 1, n), -2.4, 2.6) * of("mass_sd")
        lo = np.array([k.ages[0] for k in classes.KINDS])[kind]
        hi = np.array([k.ages[1] for k in classes.KINDS])[kind]
        self.age = rng.integers(lo, hi + 1).astype(float)
        self.need_frac = of("need_frac") * (par.need_frac / 0.022)  # --cow need_frac scales every kind
        self.intake = of("intake")
        self.fill_max = par.fill_max_kg * of("gut")
        self.milk_water = of("milk_water_l")
        score = 0.5 * (self.age - 6) / 2.6 + 0.4 * (self.mass - 545) / 50 + rng.normal(0, 0.7, n)
        self.rank = np.argsort(np.argsort(score)) / max(n - 1, 1)   # 0 lowest, 1 boss
        self.bold = rng.normal(0, 1, n) + of("bold")
        self.sociable = rng.lognormal(0, 0.25, n) * of("spacing")  # low = stays close
        self.ranging = rng.normal(0, 1, n)           # how far from water and herd she likes to graze
        self.pace = clip(rng.normal(1.0, par.pace_sd, n), 0.6, 1.5) * of("pace")
        self.heat_tol = rng.normal(0, 1.5, n)
        self.thirsty_kind = rng.lognormal(0, 0.12, n)
        self.appetite = rng.lognormal(0, 0.07, n)
        self.clock = rng.normal(0, 0.4, n)           # early or late riser, hours
        self.station_mult = np.exp(rng.normal(0, par.station_sd, n)) if par.station_sd else np.ones(n)
        order = rng.permutation(n)                   # friends: kin and old pen mates, groups of 2-5
        group, i, g = np.zeros(n, dtype=int), 0, 0
        while i < n:
            size = int(rng.integers(2, 6))
            group[order[i:i + size]] = g
            i, g = i + size, g + 1
        self.group = group

        # ---- health ----
        self.lame = rng.random(n) < par.lame_share
        self.pace[self.lame] *= 0.55
        self.cycling = (rng.random(n) < par.cycling_share) & ~self.lame
        self.cycle_h = rng.uniform(0, 21 * 24, n)    # hours into her 21-day cycle
        self.in_heat = np.zeros(n, dtype=bool)

        # ---- body ----
        self.fill = rng.normal(9, 1, n) * of("gut")  # kg dry matter in the gut
        self.owed = rng.uniform(0, 2, n)             # kg of today's appetite not yet eaten
        self.unchewed = rng.uniform(0, 3, n)         # kg waiting to be chewed
        self.water_owed = rng.uniform(0, par.thirst_trip_l, n)
        self.heat = np.zeros(n)                      # 0 comfortable, 1 hot, 2+ very hot
        self.heat_load = np.zeros(n)                 # the day's heat, remembered over about 8 h (night make-up, R)
        self.lie_need = rng.uniform(0, 2, n)         # hours

        # ---- doing ----
        self.activity = rng.choice([LIE_CHEW, STAND, GRAZE], n, p=[0.3, 0.1, 0.6])
        self.bout_left = rng.uniform(60, 1800, n)
        self.goal = np.zeros(n, dtype=int)
        self.why = np.zeros(n, dtype=int)            # index into WHY
        self.choice_p = np.zeros((n, 5))             # her odds at the last free choice: lie, lie chew, stand, stand chew, graze
        self.tx, self.ty = np.zeros(n), np.zeros(n)  # where she is walking to
        self.wx, self.wy = np.full(n, np.inf), np.full(n, np.inf)  # the gate on the way there (inf: none worked out)
        self.way_for = np.full(n, np.inf)            # which target that gate was worked out for (inf: none)
        self.walk_left = np.zeros(n)
        self.station_left = rng.uniform(0, 10, n)    # grazing: time left biting here
        self.step_left = np.zeros(n)                 # grazing: time left stepping to the next spot
        self.set_off = np.full(n, 1e9)               # seconds since she set off for water or shade
        self.departed = np.zeros(n, dtype=int)       # what she set off for

        # ---- virtual fence ----
        self.assoc = clip(rng.normal(par.assoc_mean, par.assoc_sd, n) + of("assoc"), 0.4, 0.99)
        weak = rng.random(n) < par.weak_share
        self.assoc[weak] = rng.uniform(0.4, 0.7, int(weak.sum()))
        if response == "poor":                       # pessimistic herd for sensitivity runs
            self.assoc *= 0.7
        self.assoc_floor = 0.6 * self.assoc
        self.learn_rate = rng.uniform(0.1, 0.3, n) * of("learn")
        self.forget = of("forget")
        self.persist = rng.lognormal(0, 0.5, n) * of("persist")  # how much she tests a line she wants to cross
        self.mem_x = np.full((n, MEMORY_SPOTS), 1e9)
        self.mem_y = np.full((n, MEMORY_SPOTS), 1e9)
        self.mem_w = np.zeros((n, MEMORY_SPOTS))
        self.heard = np.zeros(n, dtype=bool)
        self.cue_age = np.zeros(n)
        self.cue_open = np.zeros(n, dtype=bool)      # sound on, not yet answered: a later chance remains
        self.cue_pulsed = np.zeros(n, dtype=bool)
        self.cue_chance = np.zeros(n)
        self.react_in = np.full(n, -1.0)             # seconds until she stops for the sound; -1 none
        self.stop_left = np.zeros(n)                 # standing, head up
        self.away_left = np.zeros(n)                 # walking off after a stop or a pulse
        self.wary_left = np.zeros(n)
        self.shade_fear = np.zeros((n, len(pasture.shade)))  # trees she was warned on the way to
        self.water_fear = np.zeros((n, WATER_SPOTS))  # troughs she was warned on the way to (F7), one column a slot
        # Where she was last warned on the way to that trough (1e9: not known, the fear holds anywhere).
        self.water_fear_x = np.full((n, WATER_SPOTS), 1e9)
        self.water_fear_y = np.full((n, WATER_SPOTS), 1e9)
        self.water_slot = np.full((WATER_SPOTS, 2), 1e9)  # 1e9: empty  # where each slot's trough is: memory follows the place
        self.warned_why = np.zeros(len(PURPOSES))            # warnings counted by what the cow was doing

        # ---- senses ----
        self.shake_left = np.zeros(n)
        self.drunk_l = np.zeros(n)                   # water drunk since the start
        self.v_hist = np.zeros((n, 10))              # true body speed, last 10 s
        self.moved = np.zeros(n, dtype=bool)         # what the motion sensor would say
        self.k = 0
        self.t_s = 0.0                               # simulated seconds; timers below run on this, not steps
        self._last: dict[str, float] = {}
        self._social()
        self.calves = Calves(np.flatnonzero(kind == classes.PAIR), self, np.random.default_rng(rng.integers(2**63)))

    # ---------------------------------------------------------------- helpers the other modules share
    def lying(self) -> np.ndarray:
        return (self.activity == LIE) | (self.activity == LIE_CHEW)

    def busy_with_cue(self) -> np.ndarray:
        return (self.stop_left > 0) | (self.away_left > 0) | (self.react_in >= 0)

    def shaded(self) -> np.ndarray:
        s = np.zeros(self.n, dtype=bool)
        for sx, sy in self.p.shade:
            s |= np.hypot(self.x - sx, self.y - sy) < SHADE_RADIUS_M
        return s

    def _social(self):
        """Who is near whom (every couple of seconds is plenty at a walk)."""
        n = self.n
        d = np.hypot(self.x[:, None] - self.x[None, :], self.y[:, None] - self.y[None, :])
        np.fill_diagonal(d, np.inf)
        self.dist = d
        k = min(5, n - 1)
        if k < 1:
            self.nn, self.third = np.full(n, np.inf), np.zeros(n)
            self.near = np.zeros((n, 0), dtype=int)
        else:
            near = np.argpartition(d, k - 1, axis=1)[:, :k]
            nd = np.take_along_axis(d, near, axis=1)
            order = np.argsort(nd, axis=1)
            self.near = np.take_along_axis(near, order, axis=1)
            nd = np.take_along_axis(nd, order, axis=1)
            self.nn, self.third = nd[:, 0], nd[:, min(2, k - 1)]
        self.cx, self.cy = float(np.median(self.x)), float(np.median(self.y))

    # ---------------------------------------------------------------- one second
    def due(self, name: str, period: float) -> float:
        """Seconds since this timer last fired, if at least `period` has passed (it fires now), else 0. Chances that
        run on a timer scale with the seconds returned, so the step size doesn't change what a cow does."""
        last = self._last.get(name, self.t_s - period)
        if self.t_s - last >= period - 1e-9:
            self._last[name] = self.t_s
            return self.t_s - last
        return 0.0

    def step(self, dt: float, env: Env):
        social = self.due("herd_social", SOCIAL_EVERY_S)
        if social:
            self._social()
            learning.fade(self, social)
        self._body(dt, env)
        learning.react(self, dt)
        behaviour.update(self, dt, env)
        movement.update(self, dt, env)
        self.calves.step(self, dt, env)
        self._senses(dt, env)
        self.k += 1
        self.t_s += dt

    def _body(self, dt: float, env: Env):
        par, a = self.par, self.activity
        size = (self.mass / 545.0) ** 0.75
        # Eating: how fast depends on the grass where she stands.
        grazing = (a == GRAZE) & (self.stop_left <= 0) & (self.away_left <= 0)
        grass = self.p.grass_at(self.x, self.y)
        quality = self.p.quality_at(self.x, self.y)
        rate = par.intake_max_kg_h * self.intake * size * grass / (grass + par.intake_half_biomass) * quality / 3600.0
        eaten = np.where(grazing, rate * dt, 0.0)
        self.p.graze(self.x, self.y, eaten / self.p.cell_kg)
        need = self.need_frac * self.mass * self.appetite / 86400.0
        self.owed = clip(self.owed + need * dt - eaten, -1.5, 6.0)
        self.fill = np.maximum(self.fill + eaten - self.fill * par.passage_per_h * dt / 3600.0, 0.0)
        self.unchewed = clip(self.unchewed + par.chew_share * eaten, 0.0, 8.0)
        chewing = (a == LIE_CHEW) | (a == STAND_CHEW)
        self.unchewed = np.maximum(self.unchewed - np.where(chewing, par.chew_kg_h * dt / 3600.0, 0.0), 0.0)
        # Water.
        per_day = ((par.water_base_l_day + par.water_per_degree_l * max(0.0, env.temp_c - 15)) * size
                   + self.milk_water) * self.thirsty_kind
        walking = np.where(a == WALK, 1.3, 1.0)
        self.water_owed = np.minimum(self.water_owed + per_day * walking * dt / 86400.0, 80.0)
        # Heat: humidity and sun add, wind and shade take away.
        felt = env.thi + 7.0 * env.sun * (1 - 0.7 * env.cloud) * ~self.shaded() - 0.6 * env.wind_mps - self.heat_tol
        target = clip((felt - par.heat_thi) / 7.0, 0.0, 3.0)
        self.heat += (target - self.heat) * min(1.0, dt / 2400.0)
        self.heat_load += (self.heat - self.heat_load) * min(1.0, dt / 28800.0)
        # The need to lie builds while she is up.
        up = par.lie_h_day / (24.0 - par.lie_h_day) * np.where(self.lame, 1.35, 1.0)
        if env.raining:
            up = up * par.wet_lie_need
        self.lie_need = clip(self.lie_need + np.where(self.lying(), -1.0, up) * dt / 3600.0, -1.5, 8.0)
        # Heat (oestrus): about 18 hours every 21 days.
        self.cycle_h = (self.cycle_h + dt / 3600.0) % (21 * 24)
        self.in_heat = self.cycling & (self.cycle_h < 18)

    # ---------------------------------------------------------------- the virtual fence
    def hear_audio(self, mask: np.ndarray, scale_s: float):
        learning.hear(self, mask, scale_s)

    def feel_pulse(self, i: int):
        learning.pulse(self, i)

    # ---------------------------------------------------------------- what the collar and GPS see
    def _senses(self, dt: float, env: Env):
        n, rng, a = self.n, self.rng, self.activity
        # Head shakes and flies: more in warm weather, none lying asleep.
        flies = self.par.fly_per_h * min(1.5, max(0.1, (env.temp_c - 10) / 18)) * dt / 3600.0
        start = (self.shake_left <= 0) & (rng.random(n) < flies) & (self.stop_left <= 0)
        self.shake_left[start] = rng.uniform(1, 4, int(start.sum()))
        self.shake_left = np.maximum(self.shake_left - dt, 0.0)
        chance = np.choose(a, [0.02, 0.35, 0.15, 0.35, 0.85, 1.0, 0.7])
        moved = (self.speed > 0.03) | (self.shake_left > 0) | (rng.random(n) < chance)
        self.moved = moved & (self.stop_left <= 0)  # stopped for the sound: head up, still
        self.v_hist[:, self.k % 10] = self.speed

    def imu_moving(self) -> np.ndarray:
        return self.moved

    def head_jitter(self) -> np.ndarray:
        """Speed of the collar's antenna that isn't the cow going anywhere, m/s."""
        par = self.par
        j = np.where((self.activity == GRAZE) | (self.activity == DRINK), par.head_jitter_graze, 0.01)
        j = np.where(self.shake_left > 0, par.head_jitter_shake, j)
        return np.where(self.stop_left > 0, 0.0, j)

    def gps_penalty(self) -> np.ndarray:
        """How much worse than open sky the receiver does: lying covers the antenna, trees block the sky."""
        return np.where(self.lying(), self.par.lying_gps_penalty, 1.0) * np.where(
            self.shaded(), self.par.shade_gps_penalty, 1.0)

    def truly_standing(self) -> np.ndarray:
        # No body movement at all for 10 s (sim/docs/cow-model.md §8).
        return self.v_hist.max(axis=1) < 0.03

    # ---------------------------------------------------------------- saving
    def _slots(self) -> tuple[np.ndarray, np.ndarray]:
        """The troughs now and each one's memory slot (-1: more troughs than a cow tells apart). A slot belongs to a
        place, so adding or removing another trough never moves what she remembers; a trough taken away frees its slot
        and the memory of it."""
        w = self.p.waters
        key = w.tobytes()
        if getattr(self, "_slot_key", None) == key:
            return w, self._slot_of
        slot = np.full(len(w), -1)
        used = np.zeros(WATER_SPOTS, dtype=bool)
        for i, (x, y) in enumerate(w):
            near = np.flatnonzero(np.hypot(self.water_slot[:, 0] - x, self.water_slot[:, 1] - y) < SAME_SPOT_M)
            if len(near) and not used[near[0]]:
                slot[i] = near[0]
                used[near[0]] = True
        for s in np.flatnonzero(~used & (self.water_slot[:, 0] < 1e8)):  # its trough is gone
            self.water_slot[s] = 1e9
            self.water_fear[:, s] = 0.0
            self.water_fear_x[:, s] = self.water_fear_y[:, s] = 1e9
        for i in np.flatnonzero(slot < 0):
            free = np.flatnonzero(self.water_slot[:, 0] >= 1e8)
            if not len(free):
                break
            slot[i] = free[0]
            self.water_slot[free[0]] = w[i]
        self._slot_key, self._slot_of = key, slot
        return w, slot

    def water_fear_of(self, idx) -> np.ndarray:
        """(cows in idx, troughs now): how much each has learned to keep away from each trough. The fear holds only
        while the place she was warned on the way to it lies on her way there now (ahead of her or under WATER_PAST_M
        behind, within WATER_WAY_M of the straight walk): once she is past it, or comes at the trough from another side, it doesn't stand between
        them. The live-layout trial (2026-12-04) showed why: warned at a fence that later opened, a herd that had
        crossed still walked back to the old trough."""
        w, slot = self._slots()
        idx = np.asarray(idx)
        fear = np.zeros((len(idx), len(w)))
        has = slot >= 0
        if not has.any():
            return fear
        cols = slot[has][None, :]
        mx, my = self.x[idx][:, None], self.y[idx][:, None]
        tx, ty = w[has][None, :, 0] - mx, w[has][None, :, 1] - my  # her straight walk to each trough
        px, py = self.water_fear_x[idx[:, None], cols] - mx, self.water_fear_y[idx[:, None], cols] - my
        walk = np.maximum(np.hypot(tx, ty), 1e-6)
        ahead = (px * tx + py * ty) / walk  # metres along her walk to the warning place (negative: behind her)
        off = np.abs(px * ty - py * tx) / walk  # metres the warning place is to the side
        known = self.water_fear_x[idx[:, None], cols] < 1e8
        on_way = ~known | ((ahead > -WATER_PAST_M) & (ahead < walk) & (off < WATER_WAY_M))
        fear[:, has] = np.where(on_way, self.water_fear[idx[:, None], cols], 0.0)
        return fear

    def water_slot_near(self, x, y) -> np.ndarray:
        """The memory slot of the trough nearest each point (-1 if it has none)."""
        w, slot = self._slots()
        return slot[np.argmin(np.hypot(np.asarray(x)[:, None] - w[:, 0], np.asarray(y)[:, None] - w[:, 1]), axis=1)]

    def water_for(self, idx) -> tuple[np.ndarray, np.ndarray]:
        """The trough each cow in idx would head for: near, and not one she has learned to keep away from. Her own
        memory only; she knows nothing about where the line is (#97)."""
        w = self.p.waters
        d = np.hypot(self.x[idx][:, None] - w[None, :, 0], self.y[idx][:, None] - w[None, :, 1])
        j = np.argmin(d + WATER_FEAR_M * self.water_fear_of(idx), axis=1)
        return w[j, 0], w[j, 1]

    def calf_apart(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Per cow: metres to her calf (0 without one) and the direction to it."""
        d, dx, dy = np.zeros(self.n), np.zeros(self.n), np.zeros(self.n)
        c = self.calves
        if c.m:
            dx[c.dam], dy[c.dam] = c.x - self.x[c.dam], c.y - self.y[c.dam]
            d[c.dam] = np.hypot(dx[c.dam], dy[c.dam])
        return d, dx, dy

    def save(self) -> dict:
        data = {k: v for k, v in vars(self).items() if isinstance(v, np.ndarray) and not k.startswith("_")}  # _: caches
        data["k"] = np.array(self.k)
        data["model"] = np.array(MODEL)
        continuation = {"version": 1, "t_s": self.t_s, "last": self._last, "cx": self.cx, "cy": self.cy,
                        "rng": self.rng.bit_generator.state}
        data["continuation"] = np.frombuffer(json.dumps(continuation).encode(), dtype=np.uint8)
        data |= {f"calf.{k}": v for k, v in self.calves.save().items()}
        return data

    def load(self, data: dict) -> bool:
        """Carry on from saved arrays. From an older model only the positions carry over (returns False)."""
        same = int(data.get("model", 0)) == MODEL
        for key, value in data.items():
            if key in ("model", "continuation") or key.startswith("calf.") or (not same and key not in ("x", "y", "h")):
                continue
            if key == "k":
                self.k = int(value)
            elif getattr(self, key, None) is not None and getattr(self, key).shape == value.shape:
                setattr(self, key, value.copy())
            elif getattr(self, key, None) is not None:  # say so rather than drop it quietly (audit 2026-12-02)
                print(f"restore: {key} saved as {value.shape}, the world now has {getattr(self, key).shape}: starts fresh")
        self._slot_key = None  # trough slots come from the saved water_slot
        if same:
            self.calves.load({k[5:]: v for k, v in data.items() if k.startswith("calf.")})
        if same and "continuation" in data:
            saved = json.loads(data["continuation"].tobytes())
            if saved["version"] != 1:
                raise ValueError("unsupported herd continuation version")
            self.t_s, self._last = saved["t_s"], saved["last"]
            self.cx, self.cy = saved["cx"], saved["cy"]
            self.rng.bit_generator.state = saved["rng"]
            # Keep the cached neighbour arrays too: recomputing them between social ticks changes decisions.
        else:
            self._social()
        return same


def bearing(dx, dy):
    return np.arctan2(dy, dx)


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi
