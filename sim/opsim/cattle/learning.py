"""The virtual fence as a cow meets it: a sound, sometimes a pulse, and places she remembers them. She knows nothing
about the line itself (OWN). Trained cows stop on the sound; on a pulse they just turn and walk off (OWN)."""
from __future__ import annotations

import math

import numpy as np

from . import herd as H
from ..fast import clip


def dread(h, idx, px, py):
    """0-1: how strongly each cow in idx remembers being warned near each of her candidate points (m, k)."""
    w = h.mem_w[idx]
    if not (w > 0.02).any():
        return np.zeros(px.shape)
    d = np.hypot(px[:, :, None] - h.mem_x[idx][:, None, :], py[:, :, None] - h.mem_y[idx][:, None, :])
    return (w[:, None, :] * clip(1 - d / h.par.memory_radius_m, 0, 1)).max(axis=2)


def remember(h, idx, weight, x=None, y=None):
    """Add places to memory: a spot near one she knows makes that one fresh, else the faintest is forgotten."""
    px = np.broadcast_to(h.x[idx] if x is None else x, idx.shape)
    py = np.broadcast_to(h.y[idx] if y is None else y, idx.shape)
    d = np.hypot(h.mem_x[idx] - px[:, None], h.mem_y[idx] - py[:, None])
    near = np.argmin(d, axis=1)
    known = d[np.arange(len(idx)), near] < H.SAME_SPOT_M
    k = np.where(known, near, np.argmin(h.mem_w[idx], axis=1))
    h.mem_x[idx, k], h.mem_y[idx, k] = px, py
    h.mem_w[idx, k] = np.maximum(np.where(known, h.mem_w[idx, k], 0.0), weight)


def fade(h, dt: float):
    par = h.par
    h.mem_w *= 0.5 ** (dt / (par.memory_half_life_d * 86400))
    # Passing a remembered place in silence teaches her that nothing happens there any more.
    quiet = ~h.heard
    near = np.hypot(h.mem_x - h.x[:, None], h.mem_y - h.y[:, None]) < 6.0
    h.mem_w = np.where(near & quiet[:, None] & (h.wary_left <= 0)[:, None], h.mem_w * 0.998 ** (dt / 2.0), h.mem_w)
    h.shade_fear *= 0.5 ** (dt / (par.memory_half_life_d * 86400))
    h.water_fear *= 0.5 ** (dt / (par.memory_half_life_d * 86400))
    # The link between sound and pulse weakens slowly without reminders.
    k = 1 - 0.5 ** (dt * h.forget / (par.forget_half_life_d * 86400))
    h.assoc -= (h.assoc - h.assoc_floor) * k


def motive(h, idx):
    """0-1: how much she wants to keep going the way she is going."""
    cos, sin = np.cos(h.h[idx]), np.sin(h.h[idx])
    hungry = clip(h.owed[idx] / 3.0, 0, 1)
    ax, ay = h.x[idx] + 20 * cos, h.y[idx] + 20 * sin
    better = clip(h.p.grass_at(ax, ay) - h.p.grass_at(h.x[idx], h.y[idx]), 0, 1)
    dx = h.x[None, :] - h.x[idx][:, None]
    dy = h.y[None, :] - h.y[idx][:, None]
    along = dx * cos[:, None] + dy * sin[:, None]
    company = ((along > 5) & (np.hypot(dx, dy) < 60)).sum(axis=1) / max(h.n - 1, 1)
    to_water = (h.goal[idx] == H.TO_WATER) * clip(h.water_owed[idx] / (2 * h.par.thirst_trip_l), 0, 1)
    apart, kx, ky = h.calf_apart()
    ahead = (kx[idx] * cos + ky[idx] * sin) / (apart[idx] + 1e-9)  # 1: her calf lies straight ahead
    calf = clip((apart[idx] - 10.0) / 30.0, 0, 1) * clip(ahead, 0, 1)
    return clip(0.4 * hungry + 1.5 * better + 1.0 * company + 0.8 * to_water + 1.5 * calf
                   + 0.3 * h.in_heat[idx], 0, 1)


def hear(h, mask: np.ndarray, scale_s: float, dt: float = 1.0):
    """Every second, with the collars' buzzers."""
    par, rng = h.par, h.rng
    start = mask & ~h.heard
    h.cue_age = np.where(mask, np.where(start, 0.0, h.cue_age + dt), 0.0)
    new = np.flatnonzero(start & ~h.busy_with_cue())
    if len(new):
        remember(h, new, h.assoc[new])
        why = np.where(h.activity[new] == H.GRAZE, 0,
                       np.where((h.activity[new] == H.WALK) & (h.goal[new] > 0), h.goal[new], len(H.PURPOSES) - 1))
        np.add.at(h.warned_why, why, 1)
        # Warned on the way somewhere: that place is part of what she remembers.
        for i in new[(h.goal[new] == H.TO_PATCH) & (h.activity[new] == H.WALK)]:
            remember(h, np.array([i]), 0.7 * h.assoc[i], h.tx[i], h.ty[i])
        # Warned on the way to a trough: that trough costs her more from now on (F7).
        thirsty = new[(h.goal[new] == H.TO_WATER) & (h.activity[new] == H.WALK)]
        if len(thirsty) and len(h.p.waters) > 1:
            k = h.water_slot_near(h.tx[thirsty], h.ty[thirsty])
            thirsty, k = thirsty[k >= 0], k[k >= 0]
            h.water_fear[thirsty, k] = np.minimum(h.water_fear[thirsty, k] + 0.6 * h.assoc[thirsty], 1.5)
            # and where: the fear holds only while that place is on her way there (herd.water_fear_of)
            h.water_fear_x[thirsty, k], h.water_fear_y[thirsty, k] = h.x[thirsty], h.y[thirsty]
        # Warned on the way to the trees: those trees lose their appeal.
        bound = new[(h.goal[new] == H.TO_SHADE) & (h.activity[new] == H.WALK)]
        if len(bound):
            spots = np.array(h.p.shade)
            s = np.argmin(np.hypot(h.tx[bound][:, None] - spots[:, 0], h.ty[bound][:, None] - spots[:, 1]), axis=1)
            np.add.at(h.shade_fear, (bound, s), 0.6 * h.assoc[bound])
        chance = h.assoc[new] * (1 - par.motive_weight * motive(h, new) * np.minimum(h.persist[new], 2.5))
        # A neighbour stopping or turning helps; so does a recent pulse.
        reacting = (h.stop_left > 0) | (h.away_left > 0)
        if reacting.any():
            helped = (h.dist[new][:, reacting] < par.social_m).any(axis=1)
            chance = np.where(helped, 1 - (1 - chance) * (1 - par.social_save), chance)
        chance = np.where(h.wary_left[new] > 0, 1 - (1 - chance) * 0.5, chance)
        chance = clip(chance, 0.0, 0.995)
        h.cue_chance[new] = chance
        h.cue_pulsed[new] = False
        ok = rng.random(len(new)) < chance
        _answer(h, new[ok])
        h.cue_open[new] = ~ok
    # The rising sound gets a second try with a cow that carried on.
    late = np.flatnonzero(mask & h.cue_open & (h.cue_age >= 0.55 * scale_s) & ~h.cue_pulsed & (h.cue_chance > 0))
    if len(late):
        ok = rng.random(len(late)) < par.second_chance * h.cue_chance[late]
        _answer(h, late[ok])
        h.cue_open[late[ok]] = False
        h.cue_chance[late[~ok]] = 0.0  # both tries missed: still open (no credit when the sound ends), no third try
    # Sound over without a pulse after she answered it: stopping works, and she knows it a little better.
    over = ~mask & h.heard
    worked = over & ~h.cue_pulsed & ~h.cue_open
    h.assoc[worked] += 0.01 * (1 - h.assoc[worked])
    h.cue_open[over] = False
    h.react_in[~mask] = -1.0
    h.heard = mask.copy()


def _answer(h, idx):
    if not len(idx):
        return
    # Head down in the grass she takes longer to notice.
    median = np.where(h.activity[idx] == H.GRAZE, 1.6, 0.9)
    h.react_in[idx] = clip(median * h.rng.lognormal(0, 0.45, len(idx)), 0.4, 6.0)


def react(h, dt: float):
    """Stops that are due, and walking off once a stop is over."""
    rng = h.rng
    h.wary_left = np.maximum(h.wary_left - dt, 0)
    pending = h.react_in >= 0
    due = pending & (h.react_in <= dt)
    h.react_in[pending] -= dt
    h.react_in[due] = -1.0
    if due.any():
        m = int(due.sum())
        short = rng.random(m) < 0.3  # some turn almost at once
        h.stop_left[due] = np.where(short, rng.uniform(1, 3, m), rng.uniform(3, 15, m))
        h.why[due] = H.WHY_ID["stopped by a collar beep"]
    standing = h.stop_left > 0
    h.stop_left = np.maximum(h.stop_left - dt, 0)
    go = standing & (h.stop_left <= 0)
    if go.any():
        m = int(go.sum())
        h.h[go] = H.wrap(h.h[go] + math.pi + rng.normal(0, 0.8, m))  # away from where she was going
        h.away_left[go] = rng.uniform(10, 30, m)
    off = (h.away_left > 0) & (h.stop_left <= 0) & ~go
    h.away_left[off] = np.maximum(h.away_left[off] - dt, 0)
    done = off & (h.away_left <= 0)
    if done.any():  # back to grazing, wherever she was headed
        h.activity[done] = H.GRAZE
        h.goal[done] = H.NOWHERE
        h.why[done] = H.WHY_ID["back to grazing after a cue"]
        h.step_left[done] = 0.0
        h.station_left[done] = rng.uniform(3, 12, int(done.sum()))
        h.bout_left[done] = rng.uniform(300, 1500, int(done.sum()))


def pulse(h, i: int):
    """A trained cow on a pulse just turns and walks off (OWN: they don't bolt or trot)."""
    rng, par = h.rng, h.par
    h.cue_pulsed[i] = True
    h.cue_open[i] = False
    h.react_in[i] = -1.0
    h.stop_left[i] = 0.0
    h.h[i] = H.wrap(h.h[i] + math.pi + rng.normal(0, 0.5))
    h.away_left[i] = rng.uniform(20, 40)
    h.activity[i] = H.WALK
    h.goal[i] = H.NOWHERE
    h.why[i] = H.WHY_ID["turned away by a collar pulse"]
    h.walk_left[i] = h.away_left[i]
    h.wary_left[i] = rng.uniform(600, 1800)
    h.assoc[i] += h.learn_rate[i] * (1.0 - h.assoc[i])
    h.assoc_floor[i] += 0.2 * h.learn_rate[i] * (h.assoc[i] - h.assoc_floor[i])
    remember(h, np.array([i]), 1.0)
    # Cows close by take notice: some pause, and learn a little about the place.
    d = np.hypot(h.x - h.x[i], h.y - h.y[i])
    near = np.flatnonzero((d < par.social_m) & (d > 0) & ~h.busy_with_cue() & (rng.random(h.n) < 0.5))
    if len(near):
        h.stop_left[near] = rng.uniform(2, 8, len(near))
        remember(h, near, 0.3)
