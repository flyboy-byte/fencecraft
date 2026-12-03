"""Calves at foot. They wear no collar, so the fence is nothing to them. A calf nurses, lies with the other calves
while the cows graze, follows when her mother gets far, and wanders further as she gets older. Her mother goes to her
if they are apart, which is how a calf can draw a cow over a line."""
from __future__ import annotations

import math
import json

import numpy as np

from . import herd as H
from ..fast import clip

C_LIE, C_STAND, C_FOLLOW, C_NURSE, C_ROAM, C_SEEK = range(6)
CALF_ACTIVITIES = ["lying", "standing", "following", "nursing", "wandering", "looking for her mother"]


class Calves:
    def __init__(self, dams: np.ndarray, herd, rng: np.random.Generator):
        m = len(dams)
        self.rng, self.m = rng, m
        self.dam = np.asarray(dams, dtype=int)
        self.x = herd.x[self.dam] + rng.normal(0, 3, m)
        self.y = herd.y[self.dam] + rng.normal(0, 3, m)
        self.h = rng.uniform(-math.pi, math.pi, m)
        self.speed = np.zeros(m)
        self.age_d = rng.uniform(40, 180, m)
        self.activity = np.full(m, C_STAND)
        self.left = rng.uniform(60, 1200, m)
        self.tx, self.ty = self.x.copy(), self.y.copy()
        self.hungry = rng.uniform(0, 1, m)     # 1 = time to nurse
        self.bouts = np.zeros(m)               # suckling bouts so far

    def per_day(self) -> np.ndarray:
        """Suckling bouts a day: fewer as she grows (REP-s)."""
        return clip(9.0 - self.age_d / 35.0, 4.0, 8.5)

    def leash(self) -> np.ndarray:
        """How far from her mother she is happy, metres."""
        return 15.0 + 0.4 * self.age_d

    def step(self, herd, dt: float, env):
        rng, m = self.rng, self.m
        if not m:
            return
        d = self.dam
        dx, dy = herd.x[d] - self.x, herd.y[d] - self.y
        apart = np.hypot(dx, dy)
        self.age_d += dt / 86400.0
        self.hungry += self.per_day() * dt / 86400.0 * np.where(env.night, 0.6, 1.2)
        self.left -= dt
        # Hungry: go to her. Too far: catch up.
        free = self.activity != C_NURSE
        self.activity[free & (self.hungry >= 1.0)] = C_SEEK
        self.activity[free & (self.hungry < 1.0) & (apart > self.leash()) & (self.activity != C_SEEK)] = C_FOLLOW
        # Reached her while hungry: nurse, if she is standing still for it (a walking or lying cow waits).
        ready = (self.activity == C_SEEK) & (apart < 2.5) & ~herd.busy_with_cue()[d] & (herd.activity[d] != H.WALK)
        if ready.any():
            self.activity[ready] = C_NURSE
            self.left[ready] = rng.uniform(300, 720, int(ready.sum()))
            self.bouts[ready] += 1
            cows = d[ready]
            herd.activity[cows] = H.STAND
            herd.goal[cows] = H.NOWHERE
            herd.why[cows] = H.WHY_ID["her calf is nursing"]
            herd.bout_left[cows] = self.left[ready]
        nursing = self.activity == C_NURSE
        broke = nursing & ((apart > 4) | (self.left <= 0))
        self.hungry[broke & (self.left < 200)] = 0.0
        caught = (self.activity == C_FOLLOW) & (apart < 0.4 * self.leash())
        ended = broke | caught | ((self.left <= 0) & ~nursing & (self.activity != C_SEEK) & (self.activity != C_FOLLOW))
        if ended.any():
            self._choose(np.flatnonzero(ended), herd, env)

        sp = np.zeros(m)
        to_dam = (self.activity == C_SEEK) | (self.activity == C_FOLLOW)
        self.h[to_dam] = np.arctan2(dy, dx)[to_dam] + rng.normal(0, 0.15, int(to_dam.sum()))
        sp[to_dam & (apart > 1.5)] = 0.9
        roam = self.activity == C_ROAM
        if roam.any():
            aim = np.arctan2(self.ty - self.y, self.tx - self.x)
            self.h[roam] = (aim + rng.normal(0, 0.5, m))[roam]
            there = np.hypot(self.tx - self.x, self.ty - self.y) < 3
            sp[roam & ~there] = 0.45
            sp[roam & there & (rng.random(m) < 0.1)] = 0.3
        # Going to lie down by the others first.
        settling = (self.activity == C_LIE) & (np.hypot(self.tx - self.x, self.ty - self.y) > 3)
        self.h[settling] = np.arctan2(self.ty - self.y, self.tx - self.x)[settling]
        sp[settling] = 0.5
        self.speed = sp
        p = herd.p
        x0, y0 = self.x.copy(), self.y.copy()
        self.x = clip(self.x + sp * np.cos(self.h) * dt, p.x_min + 2.0, p.x_max - 2.0)
        self.y = clip(self.y + sp * np.sin(self.h) * dt, p.y_min + 2.0, p.y_max - 2.0)
        if p.fences:  # real wire stops a calf as it stops her mother (Codex audit C1, 2026-12-02); no virtual fence
            hit = p.crossing(x0, y0, self.x, self.y, p.walls())
            stopped = hit >= 0
            self.x[stopped], self.y[stopped] = x0[stopped], y0[stopped]

    def _choose(self, idx, herd, env):
        rng, k = self.rng, len(idx)
        r = rng.random(k)
        lie_share = 0.6 if env.night else 0.22
        pick = np.where(r < lie_share, C_LIE, np.where(r < lie_share + (0.08 if env.night else 0.35), C_ROAM, C_STAND))
        self.activity[idx] = pick
        mean_s = np.where(pick == C_LIE, 2400.0, np.where(pick == C_ROAM, 900.0, 480.0))
        self.left[idx] = rng.gamma(2.0, mean_s / 2.0)
        for j, i in enumerate(idx):
            if pick[j] == C_LIE:
                # With the other calves if some are lying within reach of her mother, else where she is.
                lying = np.flatnonzero((self.activity == C_LIE) & (np.arange(self.m) != i)
                                       & (np.hypot(self.x - self.x[i], self.y - self.y[i]) < self.leash()[i]))
                if len(lying):
                    o = rng.choice(lying)
                    self.tx[i], self.ty[i] = self.x[o] + rng.normal(0, 2), self.y[o] + rng.normal(0, 2)
                else:
                    self.tx[i], self.ty[i] = self.x[i], self.y[i]
            elif pick[j] == C_ROAM:
                # Somewhere around her mother; older calves go further, toward whatever grass looks good.
                reach = self.leash()[i]
                ang = rng.uniform(-math.pi, math.pi, 6)
                gx = herd.x[self.dam[i]] + reach * np.cos(ang)
                gy = herd.y[self.dam[i]] + reach * np.sin(ang)
                score = herd.p.grass_at(gx, gy) * min(1.0, self.age_d[i] / 120) + rng.random(6) * 0.6
                b = int(np.argmax(score))
                self.tx[i], self.ty[i] = gx[b], gy[b]

    def lying(self) -> np.ndarray:
        return (self.activity == C_LIE) & (self.speed <= 0)

    def save(self) -> dict:
        data = {k: v for k, v in vars(self).items() if isinstance(v, np.ndarray)}
        data["rng_state"] = np.frombuffer(json.dumps(self.rng.bit_generator.state).encode(), dtype=np.uint8)
        return data

    def load(self, data: dict):
        if "rng_state" in data:
            self.rng.bit_generator.state = json.loads(data["rng_state"].tobytes())
        for key, value in data.items():
            if key == "rng_state":
                continue
            if getattr(self, key, None) is not None and getattr(self, key).shape == value.shape:
                setattr(self, key, value.copy())
