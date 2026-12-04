"""How a cow gets around. Grazing is a chain of feeding stations: bite for some seconds, take a few steps to the next
spot, choose that spot by grass, company and memory. Walking is a fairly straight line to somewhere. Resting cows stay
put apart from the odd shuffle."""
from __future__ import annotations

import math

import numpy as np

from . import herd as H
from . import learning
from ..fast import clip

ANGLES = np.linspace(-math.pi, math.pi, 12, endpoint=False)
NEAR_M, FAR_M = 6.0, 25.0


def worth(h, x, y):
    """What a patch is worth to her: grass times quality, or (forage_by_intake) the intake rate it gives on the same
    0-1 scale, which flattens in tall grass: 15 % more grass at 0.75 is 4 % faster eating (herd.py's intake curve).
    Trial for B2/G1 (F8, 2026-12-04): raw grass made the untouched strip by the line pull harder each day."""
    g, q = h.p.grass_at(x, y), h.p.quality_at(x, y)
    if not h.par.forage_by_intake:
        return g * q
    k = h.par.intake_half_biomass
    return g / (g + k) * (1 + k) * q


def look_around(h, idx, env):
    """Pick the direction of the next move for the grazing cows in idx."""
    par, rng, m = h.par, h.rng, len(idx)
    cos, sin = np.cos(ANGLES), np.sin(ANGLES)
    score = np.zeros((m, len(ANGLES)))
    here = worth(h, h.x[idx], h.y[idx])
    for radius, weight in ((NEAR_M, 0.6), (FAR_M, 0.4)):
        gx = h.x[idx][:, None] + radius * cos[None, :]
        gy = h.y[idx][:, None] + radius * sin[None, :]
        g = worth(h, gx.ravel(), gy.ravel()).reshape(m, -1)
        score += weight * (g - here[:, None])
        score -= weight * par.memory_avoid / par.forage_pull * learning.dread(h, idx, gx, gy)
    score = par.forage_pull * score * (1.0 + 0.25 * clip(h.bold[idx], -1.5, 1.5))[:, None]
    if h.p.fences:  # a fence ahead: grass on the far side is out of reach
        bx = h.x[idx][:, None] + NEAR_M * cos[None, :]
        by = h.y[idx][:, None] + NEAR_M * sin[None, :]
        score -= 50.0 * (h.p.crossing(h.x[idx][:, None], h.y[idx][:, None], bx, by) >= 0)
    # Keep going roughly the same way.
    score += par.keep_going * np.cos(ANGLES[None, :] - h.h[idx][:, None])
    # Company: stay with the near ones and the herd, but not on top of each other.
    pull_x, pull_y = np.zeros(m), np.zeros(m)
    if h.near.shape[1]:
        nx, ny = h.x[h.near[idx]].mean(axis=1) - h.x[idx], h.y[h.near[idx]].mean(axis=1) - h.y[idx]
        d = np.hypot(nx, ny) + 1e-9
        w = clip((d - 1.5 * par.spacing_graze_m * h.sociable[idx]) / 15.0, 0, 2.5)
        pull_x, pull_y = w * nx / d, w * ny / d
        first = h.near[idx, 0]
        fx, fy = h.x[idx] - h.x[first], h.y[idx] - h.y[first]
        fd = np.hypot(fx, fy) + 1e-9
        close = clip(1 - h.nn[idx] / (0.6 * par.spacing_graze_m * h.sociable[idx]), 0, 1)
        pull_x += 1.5 * close * fx / fd
        pull_y += 1.5 * close * fy / fd
    cx, cy = h.cx - h.x[idx], h.cy - h.y[idx]
    dc = np.hypot(cx, cy) + 1e-9
    free_range = clip(35.0 * h.sociable[idx] + 15.0 * h.ranging[idx], 15, 90) + 2.0 * math.sqrt(h.n)
    w = clip((dc - free_range) / 50.0, 0, 2.0) * (dc < par.far_from_herd_m)  # past this she can't tell where they are
    # Far from water, thirsty-ish cows drift back that way.
    nwx, nwy = h.water_for(idx)
    wx, wy = nwx - h.x[idx], nwy - h.y[idx]
    dw = np.hypot(wx, wy) + 1e-9
    ww = clip((dw - par.water_range_m - 90.0 * h.ranging[idx]) / 150.0, 0, 1.0) * clip(
        h.water_owed[idx] / par.thirst_trip_l, 0.2, 1.0)
    pull_x += w * cx / dc + ww * wx / dw
    pull_y += w * cy / dc + ww * wy / dw
    if h.calves.m:  # keeping an eye on her calf
        apart, kx, ky = h.calf_apart()
        cw = clip((apart[idx] - 40.0) / 40.0, 0, 1.0) / (apart[idx] + 1e-9)
        pull_x += cw * kx[idx]
        pull_y += cw * ky[idx]
    if h.p.shade:  # a hot cow doesn't stray far from the trees
        spots = np.array(h.p.shade)
        sdx = spots[None, :, 0] - h.x[idx][:, None]
        sdy = spots[None, :, 1] - h.y[idx][:, None]
        sd = np.hypot(sdx, sdy) + 1e-9
        j, rows = np.argmin(sd + 500.0 * h.shade_fear[idx], axis=1), np.arange(m)
        sw = clip(h.heat[idx] - 0.6, 0, 1) * clip((sd[rows, j] - 20) / 30, 0, 1.5) * (sd[rows, j] < 150)
        sw *= clip(1 - 2 * h.shade_fear[idx, j], 0, 1)
        pull_x += sw * sdx[rows, j] / sd[rows, j]
        pull_y += sw * sdy[rows, j] / sd[rows, j]
    score += par.cohesion * (pull_x[:, None] * cos[None, :] + pull_y[:, None] * sin[None, :])
    score += rng.gumbel(0, 0.45, score.shape)
    h.h[idx] = H.wrap(ANGLES[np.argmax(score, axis=1)] + rng.normal(0, 0.2, m))


def find_patch(h, idx):
    """Poor grass here: walk to the best of a handful of places some way off."""
    par, rng, m, k = h.par, h.rng, len(idx), 10
    ang = rng.uniform(-math.pi, math.pi, (m, k))
    r = rng.uniform(25, 90, (m, k))
    gx = clip(h.x[idx][:, None] + r * np.cos(ang), h.p.x_min + 3, h.p.x_max - 3)
    gy = clip(h.y[idx][:, None] + r * np.sin(ang), h.p.y_min + 3, h.p.y_max - 3)
    grass = worth(h, gx.ravel(), gy.ravel()).reshape(m, k)
    from_herd = np.hypot(gx - h.cx, gy - h.cy)
    # Anywhere along the way that she remembers being warned counts against the place.
    worry = np.max([learning.dread(h, idx, h.x[idx][:, None] + f * (gx - h.x[idx][:, None]),
                                   h.y[idx][:, None] + f * (gy - h.y[idx][:, None])) for f in (0.35, 0.7, 1.0)], axis=0)
    # Nearer the herd is better, if she can tell where the herd is (owner: far out, she can't).
    knows = (np.hypot(h.x[idx] - h.cx, h.y[idx] - h.cy) < par.far_from_herd_m)[:, None]
    score = grass - r / 600.0 - knows * from_herd / 500.0 - 0.4 * par.memory_avoid * worry
    if h.p.fences:  # she looks for grass on her own side
        score = score - 10.0 * (h.p.crossing(h.x[idx][:, None], h.y[idx][:, None], gx, gy) >= 0)
    best = np.argmax(score, axis=1)
    rows = np.arange(m)
    gain = (grass[rows, best] - 0.4 * par.memory_avoid * worry[rows, best]
            - worth(h, h.x[idx], h.y[idx]))
    go = idx[gain > 0.08]
    if len(go):
        h.activity[go] = H.WALK
        h.goal[go] = H.TO_PATCH
        h.why[go] = H.WHY_ID["looking for better grass"]
        h.tx[go], h.ty[go] = gx[rows, best][gain > 0.08], gy[rows, best][gain > 0.08]
        h.walk_left[go] = 600.0


def gate_way(h, walk):
    """Each walking cow's next point: her target, or the gate she must go through first (kept until she reaches it)."""
    p = h.p
    for i in np.flatnonzero(walk):
        wx, wy = h.wx[i], h.wy[i]
        key = round(h.tx[i] / 10) * 100_000 + round(h.ty[i] / 10)  # the herd target drifts: 10 m is the same place
        if np.isinf(wx) or math.hypot(wx - h.x[i], wy - h.y[i]) < 4.0 or h.way_for[i] != key:
            h.wx[i], h.wy[i] = p.route(h.x[i], h.y[i], h.tx[i], h.ty[i])
            h.way_for[i] = key
    return np.where(walk, h.wx, h.tx), np.where(walk, h.wy, h.ty)


def update(h, dt: float, env):
    par, rng, n = h.par, h.rng, h.n
    cued = (h.stop_left > 0) | (h.away_left > 0)
    sp = np.zeros(n)

    # ---- grazing: stations and steps ----
    graze = (h.activity == H.GRAZE) & ~cued
    biting = graze & (h.step_left <= 0)
    h.station_left[biting] -= dt
    leave = np.flatnonzero(biting & (h.station_left <= 0))
    if len(leave):
        look_around(h, leave, env)
        far = rng.random(len(leave)) < 0.08  # now and then a longer move
        h.step_left[leave] = np.where(far, rng.uniform(8, 25, len(leave)), rng.uniform(1.5, 5, len(leave)))
        grass = h.p.grass_at(h.x[leave], h.y[leave])
        h.station_left[leave] = rng.gamma(2.0, par.station_s / 2.0, len(leave)) * (0.4 + grass) * h.station_mult[leave]
        # Is it worth moving on to a better patch?
        around = np.stack([h.p.grass_at(h.x[leave] + dx, h.y[leave] + dy)
                           for dx, dy in ((40, 0), (-40, 0), (0, 40), (0, -40))]).max(axis=0)
        poor = leave[(grass < par.patch_leave * around) & (rng.random(len(leave)) < par.patch_try)]
        if len(poor):
            find_patch(h, poor)
    graze = (h.activity == H.GRAZE) & ~cued
    stepping = graze & (h.step_left > 0)
    # A step shorter than the sim step only moves for its share of it.
    sp[stepping] = (clip(rng.normal(par.step_mps, 0.08, int(stepping.sum())), 0.1, 0.7) * h.pace[stepping]
                    * np.minimum(1.0, h.step_left[stepping] / dt))
    h.step_left[stepping] -= dt

    # ---- walking somewhere ----
    walk = (h.activity == H.WALK) & ~cued
    if walk.any():
        to_herd = walk & (h.goal == H.TO_HERD)
        # Owner: a cow far out doesn't find her own way back, even one that had set off for the herd.
        lost = to_herd & (np.hypot(h.cx - h.x, h.cy - h.y) > par.far_from_herd_m)
        if lost.any():
            h.activity[lost], h.goal[lost], h.bout_left[lost] = H.STAND, H.NOWHERE, 0.0
            h.why[lost] = H.WHY_ID["lost: too far out to find the herd"]
            to_herd &= ~lost
            walk &= ~lost
        h.tx[to_herd] = h.cx + (h.tx[to_herd] - h.cx) * 0.99
        h.ty[to_herd] = h.cy + (h.ty[to_herd] - h.cy) * 0.99
        dx, dy = h.tx - h.x, h.ty - h.y
        d = np.hypot(dx, dy)
        if h.p.fences:
            way_x, way_y = gate_way(h, walk)
            aim = np.arctan2(way_y - h.y, way_x - h.x)
        else:
            aim = np.arctan2(dy, dx)
        turn = clip(H.wrap(aim - h.h), -0.5 * dt, 0.5 * dt)
        # Heading wobble is a random walk: its spread over a second is the same whatever the step (F6).
        h.h[walk] = H.wrap(h.h + turn + rng.normal(0, 0.12 * math.sqrt(dt), n))[walk]
        # A spot she was warned at lies ahead: she bears away from it unless she badly wants to get there.
        idx = np.flatnonzero(walk)
        ahead_x = (h.x[idx] + 12 * np.cos(h.h[idx]))[:, None]
        ahead_y = (h.y[idx] + 12 * np.sin(h.h[idx]))[:, None]
        scared = idx[learning.dread(h, idx, ahead_x, ahead_y)[:, 0] > 0.35]
        if len(scared):
            urge = clip(h.water_owed[scared] / (3 * par.thirst_trip_l), 0, 0.6)
            veer = scared[rng.random(len(scared)) > urge]
            h.h[veer] = H.wrap(h.h[veer] + rng.choice([-1.0, 1.0], len(veer)) * 0.35 * dt)
        pause = rng.random(n) < 0.06  # cows stop and look about on the way (a share of the time, so any step)
        sp[walk] = np.where(pause, 0.0, clip(rng.normal(par.walk_mps, 0.12, n), 0.25, 1.1) * h.pace)[walk]
        h.walk_left[walk] -= dt
        h.bout_left[walk] = np.maximum(h.bout_left[walk], 1.0)
        arrive_at = np.where(h.goal == H.TO_SHADE, 10.0, np.where(h.goal == H.TO_HERD, 14.0, 6.0))
        near_herd = (h.goal == H.TO_HERD) & (h.third < 12)
        near_calf = (h.goal == H.TO_CALF) & (h.calf_apart()[0] < 8) if h.calves.m else False
        arrived = walk & (h.goal != H.TO_WATER) & ((d < arrive_at) | near_herd | near_calf | (h.walk_left <= 0))
        gave_up = walk & (h.goal == H.TO_WATER) & (h.walk_left <= 0)
        done = arrived | gave_up
        if done.any():
            patch = done & (h.goal == H.TO_PATCH)
            h.activity[patch] = H.GRAZE
            h.bout_left[patch] = rng.gamma(2.0, par.graze_bout_min * 30.0, int(patch.sum()))
            rest = done & ~patch
            h.activity[rest] = H.STAND
            h.bout_left[rest] = rng.uniform(20, 120, int(rest.sum()))
            h.why[done & (h.goal != H.TO_WATER)] = H.WHY_ID["arrived"]
            h.goal[done] = H.NOWHERE

    # ---- resting: the odd shuffle; tail to a wet wind ----
    still = (h.activity <= H.STAND_CHEW) & ~cued
    shuffle = still & ~h.lying() & (rng.random(n) < dt / 900)
    sp[shuffle] = 0.25
    if env.raining and env.wind_mps > 4:
        turning = still & ~h.lying()
        h.h[turning] = H.wrap(h.h + 0.02 * H.wrap(env.wind_to - h.h))[turning]

    # ---- after a cue: stand, then walk off (never a trot) ----
    sp[h.stop_left > 0] = 0.0
    off = (h.away_left > 0) & (h.stop_left <= 0)
    if off.any():
        h.h[off] = H.wrap(h.h + rng.normal(0, 0.1 * math.sqrt(dt), n))[off]
        sp[off] = clip(rng.normal(0.4, 0.08, n), 0.15, 0.8)[off] * h.pace[off]

    h.speed = sp
    x0, y0 = h.x.copy(), h.y.copy()
    h.x += sp * np.cos(h.h) * dt
    h.y += sp * np.sin(h.h) * dt
    if h.p.fences:  # a real fence stops her: she stays put and turns along it
        walls = h.p.walls()
        hit = h.p.crossing(x0, y0, h.x, h.y, walls)
        stopped = hit >= 0
        if stopped.any():
            h.x[stopped], h.y[stopped] = x0[stopped], y0[stopped]
            w = walls[hit[stopped]]
            along = np.arctan2(w[:, 3] - w[:, 1], w[:, 2] - w[:, 0])
            h.h[stopped] = H.wrap(2 * along - h.h[stopped])  # reflect off the wire
    # The land's outer boundary is a real fence (the virtual fence is inside it): the field's edge, or `margin` beyond.
    wall, p = 2.0, h.p
    bx = (h.x < p.x_min + wall) | (h.x > p.x_max - wall)
    by = (h.y < p.y_min + wall) | (h.y > p.y_max - wall)
    h.x = clip(h.x, p.x_min + wall, p.x_max - wall)
    h.y = clip(h.y, p.y_min + wall, p.y_max - wall)
    h.h[bx] = H.wrap(math.pi - h.h[bx])
    h.h[by] = H.wrap(-h.h[by])
