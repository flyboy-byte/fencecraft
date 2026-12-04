"""What each cow does next. There is no herd controller: a cow picks from what her body wants, the time of day, the
weather and what the cows around her are doing, sticks with it for a bout, and can be interrupted by thirst, heat or
finding herself cut off. Cows that set off for water or shade can draw others after them."""
from __future__ import annotations

import numpy as np

from . import herd as H
from ..fast import clip

CHECK_EVERY_S = 10
CLASS = np.array([0, 0, 1, 1, 2, 3, 3])  # lie, stand, graze, on the move: what a neighbour can see and copy


def _bump(hour, centre, width):
    d = (hour - centre + 12) % 24 - 12
    return np.exp(-0.5 * (d / width) ** 2)


def graze_clock(env, clock, par):
    """How much the time of day says "eat": after sunrise and before sunset most, a short bout in the night (REP-s)."""
    return (par.graze_base + par.graze_dawn * _bump(env.hour, env.sunrise + par.dawn_after_h + clock, 1.7)
            + par.graze_dusk * _bump(env.hour, env.sunset - par.dusk_before_h + clock, 1.8)
            + par.graze_noon * _bump(env.hour, (env.sunrise + env.sunset) / 2 - 2.0, 1.6)
            + par.graze_midnight * _bump(env.hour, 0.5 + clock, 1.2)
            + par.graze_afternoon * _bump(env.hour, (env.sunrise + env.sunset) / 2 + 3.0, 2.0))


def utilities(h, idx, env):
    """How much each cow in idx wants to lie, lie chewing, stand, stand chewing and graze, plus copying."""
    par = h.par
    heat = h.heat[idx]
    wet = 1.0 if env.raining else 0.0
    cold_wind = max(0.0, env.wind_mps - 4) / 6 * (1.0 if env.temp_c < 15 else 0.3)
    hunger = clip(h.owed[idx] / 2.5 + 0.35, 0.0, 2.0) * clip((h.fill_max[idx] - h.fill[idx]) / 2.0, 0.0, 1.0)
    clock = graze_clock(env, h.clock[idx], par)
    if env.night:  # cattle graze mostly by day; a shortfall is made up in the cool
        # After a hot day: the feeding put off in the heat is made up in the cool of the night (R, cow-fitting A14).
        after_heat = clip(h.heat_load[idx] / par.makeup_heat_load, 0, 1)
        clock = par.night_graze * clock + par.night_makeup * after_heat * clip((h.owed[idx] - 1.0) / 3.0, 0, 1)
    else:
        clock = clock * (1.0 / (1.0 + 0.6 * heat * np.where(h.shaded()[idx], 1.5, 1.0)))
    graze = par.graze_drive * hunger * clock * (1 - 0.25 * wet)
    chew = clip(h.unchewed[idx] / 2.5, 0.0, 1.4)
    night = 1.0 if env.night else 0.0
    lie = clip(h.lie_need[idx] / 2.0, -1.0, 2.0) + 0.25 * night - 1.2 * wet - 0.5 * cold_wind - 0.15 * heat
    u = np.zeros((len(idx), 5))
    u[:, H.LIE] = par.lie_drive * lie + 0.5 * night - 0.45
    u[:, H.LIE_CHEW] = par.chew_drive * chew + par.lie_drive * lie - 0.05
    u[:, H.STAND] = -0.25 + 0.35 * heat + 0.7 * wet + 0.4 * cold_wind
    u[:, H.STAND_CHEW] = par.chew_drive * chew + 0.2 * heat + 0.4 * wet - 0.35
    u[:, H.GRAZE] = graze
    # Cows do what the cows around them are doing.
    if h.near.shape[1]:
        seen = CLASS[h.activity[h.near[idx]]]
        close = np.take_along_axis(h.dist[idx], h.near[idx], axis=1) < 40
        share = np.stack([((seen == c) & close).mean(axis=1) for c in range(3)], axis=1)
        u += par.copy_drive * (share - 0.3)[:, [0, 0, 1, 1, 2]]
    # Getting up or down takes effort.
    lying = h.lying()[idx]
    u[:, H.LIE] += par.posture_inertia * lying
    u[:, H.LIE_CHEW] += par.posture_inertia * lying
    u[:, H.GRAZE] += 0.25 * (h.activity[idx] == H.GRAZE)
    return u


def choose(h, idx, env):
    """Start a new bout for the cows in idx."""
    if len(idx) == 0:
        return
    par, rng = h.par, h.rng
    u = utilities(h, idx, env) / par.choice_temperature
    p = np.exp(u - u.max(axis=1, keepdims=True))
    p /= p.sum(axis=1, keepdims=True)
    pick = (p.cumsum(axis=1) < rng.random(len(idx))[:, None]).sum(axis=1).clip(0, 4)
    h.activity[idx] = pick
    h.goal[idx] = H.NOWHERE
    h.why[idx] = H.WHY_ID["her own choice"]
    h.choice_p[idx] = p
    mean = np.array([par.lie_bout_min, par.lie_bout_min, par.stand_bout_min, par.stand_bout_min,
                     par.graze_bout_min])[pick] * 60.0
    h.bout_left[idx] = rng.gamma(2.0, mean / 2.0)
    # Lying down at night: first go and join the others.
    alone = (pick <= H.LIE_CHEW) & env.night & (h.third[idx] > 18 * h.sociable[idx])
    if alone.any():
        set_walk(h, idx[alone], H.TO_HERD, h.cx, h.cy, spread=15.0)
        h.why[idx[alone]] = H.WHY_ID["joining the herd to lie down"]


def set_walk(h, idx, goal, x, y, spread=0.0, limit_s=1800.0):
    m = len(idx)
    h.activity[idx] = H.WALK
    h.goal[idx] = goal
    h.tx[idx] = x + (h.rng.normal(0, spread, m) if spread else 0)
    h.ty[idx] = y + (h.rng.normal(0, spread, m) if spread else 0)
    h.walk_left[idx] = limit_s
    h.bout_left[idx] = limit_s


def go_for(h, idx, goal):
    """Set off for water or shade: others may notice."""
    if len(idx) == 0:
        return
    if goal == H.TO_WATER:
        wx, wy = h.water_for(idx)
        set_walk(h, idx, goal, wx, wy, spread=2.0)
    else:
        # The trees nearest the herd (so they bunch up), leaving out ones she was warned on the way to.
        spots = np.array(h.p.shade)
        from_herd = np.hypot(spots[:, 0] - h.cx, spots[:, 1] - h.cy)
        best = np.argmin(from_herd[None, :] + 500.0 * h.shade_fear[idx], axis=1)
        willing = h.shade_fear[idx, best] < 0.5
        idx, best = idx[willing], best[willing]
        if not len(idx):
            return
        set_walk(h, idx, goal, spots[best, 0], spots[best, 1], spread=H.SHADE_RADIUS_M / 2)
    h.set_off[idx] = 0.0
    h.departed[idx] = goal


def update(h, dt: float, env):
    par, rng, n = h.par, h.rng, h.n
    h.bout_left -= dt
    h.set_off += dt
    free = ~h.busy_with_cue()

    check = h.due("check", CHECK_EVERY_S)
    if check:
        a = h.activity
        # Bouts that have lost their reason.
        full = (a == H.GRAZE) & ((h.fill >= h.fill_max - 0.2) | (h.owed <= -1.0))
        chewed = ((a == H.LIE_CHEW) | (a == H.STAND_CHEW)) & (h.unchewed <= 0.05)
        rested = h.lying() & (h.lie_need <= -1.0)
        # A very hungry cow gets up.
        starving = ((a != H.GRAZE) & (a != H.WALK) & (a != H.DRINK) & (h.owed > par.starve_owed)
                    & (rng.random(n) < check / 900))
        h.bout_left[full | chewed | rested | starving] = 0.0

        walking_far = (a == H.WALK) & ((h.goal == H.TO_WATER) | (h.goal == H.TO_SHADE))
        idle = free & ~walking_far & (a != H.DRINK)
        # Thirst. Bold, high-ranking cows start trips sooner; at night cows put it off.
        # A cow in milk drinks more at a time rather than walking in much more often.
        need = par.thirst_trip_l * (1.0 + h.milk_water / 55.0) * (1.0 - 0.12 * h.rank - 0.06 * h.bold) * (2.6 if env.night or not 6 <= env.hour < 19 else 1.0)
        want = idle & (h.water_owed > need) & (rng.random(n) < check / 600 * np.where(h.lying(), 0.4, 1.0))
        parched = idle & (h.water_owed > 2.5 * par.thirst_trip_l)
        go_for(h, np.flatnonzero(want | parched), H.TO_WATER)
        h.why[want & ~parched & (h.goal == H.TO_WATER)] = H.WHY_ID["thirsty"]
        h.why[parched & (h.goal == H.TO_WATER)] = H.WHY_ID["very thirsty"]
        # Heat: off to the trees.
        if h.p.shade and not env.night:
            hot = (idle & ~want & ~parched & (h.heat > 0.9) & ~h.shaded()
                   & (rng.random(n) < check / 2400 * (h.heat - 0.5)))
            go_for(h, np.flatnonzero(hot), H.TO_SHADE)
            h.why[hot & (h.goal == H.TO_SHADE)] = H.WHY_ID["hot: heading for shade"]
        # Cut off from the others: go back, through the line if need be, unless she is far out (OWN).
        if n > 3:
            d = np.hypot(h.x - h.cx, h.y - h.cy)
            lost = (free & (h.third > par.lost_m * h.sociable) & (d > par.lost_m) & (d < par.far_from_herd_m)
                    & ((a != H.WALK) | (h.goal == H.TO_PATCH)) & (a != H.DRINK)
                    & (rng.random(n) < check / np.where(h.lying(), 900, 120)))
            idx = np.flatnonzero(lost)
            if len(idx):
                set_walk(h, idx, H.TO_HERD, h.cx, h.cy, spread=10.0)
                h.why[idx] = H.WHY_ID["cut off from the herd"]
        # Her calf is a long way off: go to it.
        apart, cdx, cdy = h.calf_apart()
        fetch = np.flatnonzero(free & (apart > 90) & (apart < par.far_from_herd_m) & (a != H.DRINK)
                               & ((a != H.WALK) | (h.goal == H.TO_PATCH))
                               & (rng.random(n) < check / np.where(h.lying(), 2400, 600)))
        if len(fetch):
            set_walk(h, fetch, H.TO_CALF, h.x[fetch] + cdx[fetch], h.y[fetch] + cdy[fetch], limit_s=600)
            h.why[fetch] = H.WHY_ID["going to her calf"]
        # In heat she can't settle.
        restless = np.flatnonzero(h.in_heat & free & (a != H.WALK) & (a != H.DRINK)
                                  & (rng.random(n) < check / 900))
        if len(restless):
            set_walk(h, restless, H.TO_PATCH, h.x[restless] + rng.normal(0, 60, len(restless)),
                     h.y[restless] + rng.normal(0, 60, len(restless)), limit_s=300)
            h.why[restless] = H.WHY_ID["in heat, restless"]

    # Following: a cow that just set off close by takes others with her.
    social = h.due("follow", H.SOCIAL_EVERY_S)
    if social:
        leaving = np.flatnonzero((h.set_off < 600) & (h.activity == H.WALK))
        if len(leaving):
            for goal, ready in ((H.TO_WATER, h.water_owed > 0.55 * par.thirst_trip_l), (H.TO_SHADE, h.heat > 0.6)):
                who = leaving[h.departed[leaving] == goal]
                if not len(who):
                    continue
                can = np.flatnonzero(ready & free & (h.activity != H.WALK) & (h.activity != H.DRINK)
                                     & ~((goal == H.TO_SHADE) & h.shaded()))
                if not len(can):
                    continue
                d = h.dist[np.ix_(can, who)]
                friend = (h.group[can][:, None] == h.group[who][None, :])
                pull = ((d < 60) * (0.5 + h.rank[who])[None, :] * np.where(friend, 2.0, 1.0)).sum(axis=1)
                p = par.follow_rate * social * np.minimum(pull, 5.0) * np.where(h.lame[can], 0.4, 1.0)
                joined = can[rng.random(len(can)) < p]
                go_for(h, joined, goal)
                h.why[joined[h.goal[joined] == goal]] = H.WHY_ID[
                    "following others to water" if goal == H.TO_WATER else "following others to shade"]

    # Bouts that ended.
    ended = (h.bout_left <= 0) & free & (h.activity != H.DRINK)
    if ended.any():
        choose(h, np.flatnonzero(ended), env)

    # Drinking: the trough has room for a few; rank decides who gets in.
    nwx, nwy = h.p.nearest_water(h.x, h.y)
    at = np.hypot(h.x - nwx, h.y - nwy) < H.TROUGH_M + 6
    waiting = at & free & ((h.activity == H.DRINK) | (h.goal == H.TO_WATER))
    # Each trough has its own places (several troughs: the one nearest each cow).
    trough = (np.round(nwx) * 100003 + np.round(nwy)).astype(np.int64)
    for which in np.unique(trough[waiting]) if waiting.any() else ():
        idx = np.flatnonzero(waiting & (trough == which))
        order = idx[np.argsort(-(h.rank[idx] + 2.0 * (h.activity[idx] == H.DRINK)))]
        inside, outside = order[:par.trough_places], order[par.trough_places:]
        h.activity[inside] = H.DRINK
        h.why[inside] = H.WHY_ID["drinking"]
        h.water_owed[inside] -= par.drink_l_min * dt / 60.0
        h.drunk_l[inside] += par.drink_l_min * dt / 60.0
        new = outside[h.activity[outside] == H.WALK]
        h.activity[outside] = H.STAND  # waits at the edge for room
        h.why[outside] = H.WHY_ID["waiting for room at the trough"]
        h.bout_left[new] = rng.uniform(600, 1200, len(new))  # and gives up if it takes too long
        done = inside[h.water_owed[inside] <= 0.5]
        if len(done) and len(h.p.waters) > 1:  # she drank here: nothing to keep away from
            s = h.water_slot_near(h.x[done], h.y[done])
            h.water_fear[done[s >= 0], s[s >= 0]] = 0.0
        if len(done):
            h.activity[done] = H.STAND
            h.goal[done] = H.NOWHERE
            h.why[done] = H.WHY_ID["done drinking"]
            h.bout_left[done] = rng.exponential(240, len(done))
    h.activity[(h.activity == H.DRINK) & ~at] = H.STAND
