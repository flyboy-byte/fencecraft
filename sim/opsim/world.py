"""The simulated world: pasture, grass, water, sun, cows and GPS error (docs/simulator.md §3-§4).

Kept simple on purpose. Every number is a starting guess (INF) or from the cited studies (REP); tune with real data.
All positions are local metres (x east, y north) from the pasture origin.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

REST, GRAZE, WALK = 0, 1, 2

# Time budget from a GPS-collar HMM study of cattle herds: rest ~47 %, forage ~37 %, travel ~16 % (REP, INRAE 2024).
TARGET_BUDGET = np.array([0.47, 0.37, 0.16])
# Embedded jump chain (INF): where a bout goes next.
JUMP = np.array([[0.0, 0.8, 0.2],
                 [0.55, 0.0, 0.45],
                 [0.35, 0.65, 0.0]])
GRAZE_BOUT_MIN = 40.0  # mean grazing bout (INF)
# Chance per second that a cow joins in, per fraction of the herd walking (INF). Keep it well under 1 / walk bout, or
# joining feeds itself until the whole herd walks all day.
JOIN_RATE = 0.0001
WALK_MPS, WALK_SIGMA = 0.4, 0.15
MEMORY_SPOTS = 8         # places a cow remembers being warned (INF)
MEMORY_HALF_LIFE_S = 2 * 86400  # REP that approaches fall over days on a fixed line; the rate is INF
MEMORY_AVOID = 1.0       # how much a remembered spot outweighs grass (INF; swept with --world)
GRASS_PULL = 4.0         # how hard fresh grass pulls (INF; swept with --world)
MEMORY_RADIUS_M = 20.0   # it grazes short of a remembered spot by about this much (INF)
SOCIAL_M = 15.0  # herd mates this close notice a cow being cued (INF)
FAR_FROM_HERD_M = 250.0  # past this a cow that's out doesn't find its way back on its own (INF)
# Herd rhythm (docs/cow-model.md §6). Chance the herd is grazing, by local solar hour: big bouts at dawn and late
# afternoon, resting in the midday heat and most of the night (REP for the shape; the numbers are INF).
GRAZE_BY_HOUR = np.array([0.15, 0.15, 0.25, 0.15, 0.2, 0.6, 0.8, 0.8, 0.7, 0.5, 0.4, 0.3,
                          0.15, 0.1, 0.15, 0.3, 0.6, 0.8, 0.85, 0.7, 0.4, 0.3, 0.2, 0.15])
SYNC = 0.75             # chance a cow follows the herd's activity when it changes what it's doing (INF; REP that cattle synchronise)
LEADER_FRACTION = 0.1   # cows that start group moves (INF)
TRIP_THIRST = 0.75      # mean herd thirst that sets off a group walk to water (INF; ~3 trips a day)
SHADE_HOURS = (11, 16)  # midday: resting cows go to shade when it's hot (INF)
SHADE_TEMP_C = 27.0


def bout_means_s() -> np.ndarray:
    """Mean bout length per state so the long-run budget matches TARGET_BUDGET."""
    w, v = np.linalg.eig(JUMP.T)
    nu = np.real(v[:, np.argmin(np.abs(w - 1))])
    nu = nu / nu.sum()
    d = TARGET_BUDGET / nu
    return d / d[GRAZE] * GRAZE_BOUT_MIN * 60.0


@dataclass
class Pasture:
    width: float = 600.0
    height: float = 400.0
    cell: float = 10.0
    water: tuple[float, float] = (40.0, 200.0)
    shade: tuple[tuple[float, float], ...] = ((150.0, 360.0), (330.0, 60.0), (520.0, 300.0))  # tree clumps
    base: tuple[float, float] = (-250.0, 150.0)  # base station mast, metres from the pasture origin
    # The pasture's south-west corner: empty rangeland in eastern New Mexico (checked on aerial imagery), so the map
    # shows grass under the cows.
    origin_lat: float = 34.30
    origin_lon: float = -104.95
    biomass0: float = 1.0
    regrow_per_day: float = 0.01
    grass: np.ndarray = field(init=False)

    def __post_init__(self):
        nx, ny = int(self.width / self.cell), int(self.height / self.cell)
        rng = np.random.default_rng(7)
        self.grass = self.biomass0 * (0.7 + 0.3 * rng.random((nx, ny)))

    def grass_at(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        ix = np.clip((x / self.cell).astype(int), 0, self.grass.shape[0] - 1)
        iy = np.clip((y / self.cell).astype(int), 0, self.grass.shape[1] - 1)
        inside = (x >= 0) & (x < self.width) & (y >= 0) & (y < self.height)
        return np.where(inside, self.grass[ix, iy], 0.0)

    def graze(self, x: np.ndarray, y: np.ndarray, amount: np.ndarray):
        inside = (x >= 0) & (x < self.width) & (y >= 0) & (y < self.height)
        ix = np.clip((x[inside] / self.cell).astype(int), 0, self.grass.shape[0] - 1)
        iy = np.clip((y[inside] / self.cell).astype(int), 0, self.grass.shape[1] - 1)
        np.subtract.at(self.grass, (ix, iy), amount[inside])
        np.clip(self.grass, 0.0, None, out=self.grass)

    def regrow(self, dt_s: float):
        self.grass += self.regrow_per_day * dt_s / 86400.0 * (self.biomass0 - self.grass)

    # local metres <-> lat/lon (same equirectangular projection as the firmware)
    def to_latlon_e7(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        m_per_deg = 6371008.8 * math.pi / 180.0
        lat = self.origin_lat + y / m_per_deg
        lon = self.origin_lon + x / (m_per_deg * math.cos(math.radians(self.origin_lat)))
        return np.round(lat * 1e7).astype(np.int64), np.round(lon * 1e7).astype(np.int64)

    def to_local(self, lat: float, lon: float) -> tuple[float, float]:
        m_per_deg = 6371008.8 * math.pi / 180.0
        return ((lon - self.origin_lon) * m_per_deg * math.cos(math.radians(self.origin_lat)),
                (lat - self.origin_lat) * m_per_deg)

    def to_lonlat(self, x: float, y: float) -> tuple[float, float]:
        m_per_deg = 6371008.8 * math.pi / 180.0
        return (self.origin_lon + x / (m_per_deg * math.cos(math.radians(self.origin_lat))),
                self.origin_lat + y / m_per_deg)


def wrap(a: np.ndarray) -> np.ndarray:
    return (a + np.pi) % (2 * np.pi) - np.pi


class Herd:
    """N cows. Vectorised: one numpy op per rule per step."""

    def __init__(self, n: int, pasture: Pasture, rng: np.random.Generator, start_box: tuple[float, float, float, float],
                 response: str = "normal"):
        self.n, self.p, self.rng = n, pasture, rng
        x0, y0, x1, y1 = start_box
        self.x = rng.uniform(x0 + 10, x1 - 10, n)
        self.y = rng.uniform(y0 + 10, y1 - 10, n)
        self.h = rng.uniform(-np.pi, np.pi, n)  # heading, math convention (0 = east, CCW)
        self.state = rng.choice(3, n, p=TARGET_BUDGET)
        self.bout = bout_means_s()
        self.state_left = rng.exponential(self.bout[self.state])
        self.speed = np.zeros(n)
        self.thirst = rng.uniform(0, 0.6, n)
        self.drinking = np.zeros(n)
        self.leader = rng.random(n) < LEADER_FRACTION
        self.leader[0] = True
        self.herd_mode = GRAZE
        self.mode_left = 0.0
        self.trip = False                      # group walk to water under way
        self.trip_delay = np.zeros(n)          # followers set off a while after the leaders
        self.trip_left = 0.0
        # Response to cues (docs/cow-model.md). Cows arrive trained (a week in a pen, OWN): `trained` is the chance
        # they stop when the sound starts. Most are well trained, about 1 in 10 is weak (INF).
        self.trained = np.clip(rng.normal(0.78, 0.1, n), 0.4, 0.98)  # REP: 74.5 % of cues answered (Campbell 2018)
        weak = rng.random(n) < 0.1
        self.trained[weak] = rng.uniform(0.3, 0.6, weak.sum())
        self.alpha = rng.uniform(0.1, 0.25, n)        # how much one pulse strengthens it (INF)
        if response == "poor":  # pessimistic herd for sensitivity runs (INF)
            self.trained *= 0.6
        self.boldness = rng.uniform(0.5, 1.5, n)      # pull toward fresh grass
        self.mem_xy = np.full((n, MEMORY_SPOTS, 2), 1e9)  # where warnings happened
        self.mem_w = np.zeros((n, MEMORY_SPOTS))           # how strongly remembered (0-1)
        self.mem_k = np.zeros(n, dtype=int)
        self.heard = np.zeros(n, dtype=bool)          # sound on last second (to see when a cue starts)
        self.stop_in = np.full(n, -1.0)               # seconds until this cow stops for the sound; -1 none
        self.stop_left = np.zeros(n)                  # seconds standing still after stopping
        self.turned_left = np.zeros(n)                # seconds walking away after a stop or a pulse
        self.v_hist = np.zeros((n, 10))               # true speed, last 10 s (for the standing-animal invariant)
        self.k = 0

    # --- reactions, called by the runner from collar outputs ---
    def hear_audio(self, mask: np.ndarray, scale_s: float):
        """Every second. A trained cow stops shortly after the sound starts, stands a bit, then moves off away from
        where it was walking (it doesn't know where the fence is). A cow that didn't stop keeps going."""
        rng, n = self.rng, self.n
        start = mask & ~self.heard
        # Remember where the warning came (docs/cow-model.md §1): a place, so it's wrong once the fence moves.
        idx = np.flatnonzero(start)
        if idx.size:
            k = self.mem_k[idx] % MEMORY_SPOTS
            self.mem_xy[idx, k, 0], self.mem_xy[idx, k, 1] = self.x[idx], self.y[idx]
            self.mem_w[idx, k] = self.trained[idx]
            self.mem_k[idx] += 1
        self.heard = mask.copy()
        busy = (self.stop_left > 0) | (self.turned_left > 0) | (self.stop_in >= 0)
        decide = start & ~busy
        # A cow that just saw a herd mate stop is likelier to stop too (REP: social facilitation, Colusso 2020).
        chance = self.trained.copy()
        if (self.stop_left > 0).any():
            sx, sy = self.x[self.stop_left > 0], self.y[self.stop_left > 0]
            for k in np.flatnonzero(decide):
                if np.min(np.hypot(sx - self.x[k], sy - self.y[k])) < SOCIAL_M:
                    chance[k] = 1 - (1 - chance[k]) * 0.5
        stop = decide & (rng.random(n) < chance)
        self.stop_in[stop] = rng.uniform(0.5, 3.0, stop.sum())
        # Sound stopped (it worked, or the cue ended): nothing left to react to.
        self.stop_in[~mask & (self.stop_in >= 0)] = -1.0

    def feel_pulse(self, i: int):
        """A trained cow on a pulse just turns and walks off (OWN: they don't bolt or trot)."""
        self.stop_in[i] = -1.0
        self.stop_left[i] = 0.0
        self.h[i] = wrap(self.h[i] + np.pi + self.rng.normal(0, 0.5))
        self.turned_left[i] = self.rng.uniform(15, 30)
        self.state[i] = WALK
        self.state_left[i] = self.turned_left[i]
        self.trained[i] += self.alpha[i] * (1.0 - self.trained[i])
        # Herd mates close by react too (REP: one cow's pulse made the group retreat; social facilitation).
        d = np.hypot(self.x - self.x[i], self.y - self.y[i])
        near = (d < SOCIAL_M) & (d > 0) & (self.stop_left <= 0) & (self.turned_left <= 0)
        near &= self.rng.random(self.n) < 0.5
        if near.any():
            self.stop_left[near] = self.rng.uniform(2, 8, near.sum())

    def _cue_reactions(self, dt: float):
        rng = self.rng
        due = (self.stop_in >= 0) & (self.stop_in <= dt)
        self.stop_in[self.stop_in >= 0] -= dt
        self.stop_in[due] = -1.0
        self.stop_left[due] = rng.uniform(3, 15, due.sum())
        # Done standing: move off away from where it was going.
        self.stop_left -= dt
        go = (self.stop_left <= 0) & (self.stop_left > -dt)
        if go.any():
            self.h[go] = wrap(self.h[go] + np.pi + rng.normal(0, 0.8, go.sum()))
            self.turned_left[go] = rng.uniform(10, 30, go.sum())
            self.state[go] = GRAZE  # moves off grazing, slowly
            self.state_left[go] = self.turned_left[go] + rng.exponential(600, go.sum())
        self.stop_left = np.maximum(self.stop_left, 0)

    def truly_standing(self) -> np.ndarray:
        # No movement at all for 10 s. (Until 2026-11-26 this was "mean speed under 0.1 m/s", which counted a cow
        # grazing in stop-go steps as standing; changed because a grazing cow is moving, see docs/cow-model.md.)
        return self.v_hist.max(axis=1) < 0.03

    # --- motion ---
    def step(self, dt: float, hour: float, temp_c: float = 20.0):
        n, rng = self.n, self.rng
        # Herd activity: what the group is mostly doing now (re-drawn every ~30 min from the time of day).
        self.mode_left -= dt
        if self.mode_left <= 0:
            self.mode_left = rng.uniform(1200, 2400)
            new = GRAZE if rng.random() < GRAZE_BY_HOUR[int(hour) % 24] else REST
            if new != self.herd_mode:
                self.herd_mode = new
                # Cows drift into the new activity over the next several minutes (synchrony).
                follow = (self.state != WALK) & (rng.random(n) < SYNC)
                self.state_left[follow] = np.minimum(self.state_left[follow], rng.exponential(300, follow.sum()))
        # Bout switching: mostly join what the herd is doing, otherwise the cow's own rhythm.
        self.state_left -= dt
        sw = self.state_left <= 0
        if sw.any():
            cur = self.state[sw]
            own = np.array([rng.choice(3, p=JUMP[c]) for c in cur])
            nxt = np.where(rng.random(sw.sum()) < SYNC, self.herd_mode, own)
            self.state[sw] = nxt
            scale = np.where(nxt == self.herd_mode, 1.5, 0.7)
            self.state_left[sw] = rng.exponential(self.bout[nxt]) * scale
        cx, cy = np.median(self.x), np.median(self.y)
        # Thirst: ~3 trips a day, mostly as a group behind the leaders.
        self.thirst += dt / (8 * 3600.0)
        dxw, dyw = self.p.water[0] - self.x, self.p.water[1] - self.y
        dw = np.hypot(dxw, dyw)
        at_water = dw < 12
        if not self.trip and self.thirst.mean() > TRIP_THIRST and self.herd_mode == GRAZE or (
                not self.trip and self.thirst.mean() > 1.1):
            self.trip, self.trip_left = True, 3600.0
            self.trip_delay = np.where(self.leader, 0.0, rng.exponential(300, n))
        if self.trip:
            self.trip_left -= dt
            self.trip_delay -= dt
            if self.trip_left <= 0 or (self.thirst < 0.3).all():
                self.trip = False
        drink = at_water & (self.thirst > 0.4)
        self.drinking[drink] += dt
        self.drinking[~at_water] = 0  # pushed off the water: start again later
        done = self.drinking > 600
        self.thirst[done] = 0
        self.drinking[done] = 0
        self.state[done] = GRAZE  # back to grazing after a drink
        self.state_left[done] = rng.exponential(self.bout[GRAZE], done.sum())
        to_water = (self.thirst > 0.4) & ~at_water & ((self.trip & (self.trip_delay <= 0)) | (self.thirst > 1.3))
        self.state[to_water & (self.state != WALK)] = WALK
        self.state_left[to_water] = np.maximum(self.state_left[to_water], 60)
        # Midday heat: the resting herd goes to the shade nearest the group (it may be past the fence: pressure).
        hot = SHADE_HOURS[0] <= hour < SHADE_HOURS[1] and temp_c >= SHADE_TEMP_C and self.herd_mode == REST
        sx, sy = self.x * 0, self.y * 0
        seek_shade = np.zeros(n, dtype=bool)
        if hot and self.p.shade:
            tx, ty = min(self.p.shade, key=lambda s: math.hypot(s[0] - cx, s[1] - cy))
            sx, sy = tx - self.x, ty - self.y
            ds = np.hypot(sx, sy)
            # Walk there and lie down on arrival; a clump of trees shades ~35 m around (INF).
            seek_shade = ((self.state == REST) | (self.state == WALK)) & (ds > 35) & ~to_water & (self.turned_left <= 0)
            arrived = (self.state == WALK) & (ds <= 35) & ~to_water
            self.state[seek_shade] = WALK
            self.state_left[seek_shade] = np.maximum(self.state_left[seek_shade], 30)
            self.state[arrived] = REST
            self.state_left[arrived] = rng.exponential(1800, arrived.sum())

        # Goal direction per cow.
        # 1) best grass among 8 directions at 25 m, weighted by boldness (fresh grass past the fence pulls).
        angs = np.linspace(-np.pi, np.pi, 8, endpoint=False)
        gx = self.x[:, None] + 25 * np.cos(angs)[None, :]
        gy = self.y[:, None] + 25 * np.sin(angs)[None, :]
        g = self.p.grass_at(gx.ravel(), gy.ravel()).reshape(n, 8)
        here = self.p.grass_at(self.x, self.y)
        # Places it was warned put it off going there.
        self.mem_w *= 0.5 ** (dt / MEMORY_HALF_LIFE_S)
        dm = np.hypot(gx[:, :, None] - self.mem_xy[:, None, :, 0], gy[:, :, None] - self.mem_xy[:, None, :, 1])
        avoid = (self.mem_w[:, None, :] * np.clip(1 - dm / MEMORY_RADIUS_M, 0, 1)).max(axis=2)
        g = g - MEMORY_AVOID * avoid
        best = np.argmax(g + rng.normal(0, 0.05, g.shape), axis=1)
        grass_dir = angs[best]
        grass_gain = (g[np.arange(n), best] - here) * self.boldness
        # 2) herd centre when far from it.
        dcx, dcy = cx - self.x, cy - self.y
        dc = np.hypot(dcx, dcy)
        herd_dir = np.arctan2(dcy, dcx)
        herd_w = np.clip((dc - 40.0) / 60.0, 0, 2)
        # Cut off from the group: head back to it (through the line if need be), unless it's far out (OWN).
        lost = (dc > 60.0) & (dc < FAR_FROM_HERD_M)
        herd_w = np.where(lost, 3.0, herd_w)
        self.state[lost & (self.state == REST)] = WALK
        # 3) water when thirsty.
        water_dir = np.arctan2(dyw, dxw)
        water_w = np.where(to_water, 3.0, 0.0)
        shade_dir = np.arctan2(sy, sx)
        shade_w = np.where(seek_shade, 2.0, 0.0)
        grass_w = np.where(to_water | seek_shade, 0.0, np.clip(grass_gain * GRASS_PULL, 0, 1.5))
        herd_w = np.where(to_water, 0.0, herd_w)
        vx = (np.cos(grass_dir) * grass_w + np.cos(herd_dir) * herd_w + np.cos(water_dir) * water_w
              + np.cos(shade_dir) * shade_w)
        vy = (np.sin(grass_dir) * grass_w + np.sin(herd_dir) * herd_w + np.sin(water_dir) * water_w
              + np.sin(shade_dir) * shade_w)
        goal = np.arctan2(vy, vx)
        has_goal = np.hypot(vx, vy) > 0.05

        self._cue_reactions(dt)
        # Heading and speed per state.
        sp = np.zeros(n)
        turn_sigma = np.where(self.state == GRAZE, 0.5, np.where(self.state == WALK, 0.12, 0.0))
        pull = np.where(self.state == GRAZE, 0.05, 0.25) * has_goal
        # Animals walking away after a cue keep their heading instead of chasing grass.
        away = self.turned_left > 0
        pull = np.where(away, 0.0, pull)
        self.h = wrap(self.h + pull * wrap(goal - self.h) * dt + rng.normal(0, 1, n) * turn_sigma * math.sqrt(dt))
        graze_go = rng.random(n) < 0.6  # stop-go while grazing
        sp = np.where(self.state == GRAZE, np.where(graze_go, rng.lognormal(math.log(0.1), 0.4, n), 0.0), sp)
        sp = np.where(self.state == WALK, np.clip(rng.normal(WALK_MPS, WALK_SIGMA, n), 0.15, 1.2), sp)
        sp = np.where(self.drinking > 0, 0.0, sp)
        away = self.turned_left > 0
        sp = np.where(away & (self.state == GRAZE), np.maximum(sp, 0.15), sp)  # keeps moving off, slowly
        sp = np.where(self.stop_left > 0, 0.0, sp)  # stopped for the sound
        self.turned_left = np.maximum(self.turned_left - dt, 0)
        self.speed = sp
        self.x += sp * np.cos(self.h) * dt
        self.y += sp * np.sin(self.h) * dt
        # The paddock's outer boundary is a real fence (the virtual fence is inside it).
        wall = 2.0
        bx = (self.x < wall) | (self.x > self.p.width - wall)
        by = (self.y < wall) | (self.y > self.p.height - wall)
        self.x = np.clip(self.x, wall, self.p.width - wall)
        self.y = np.clip(self.y, wall, self.p.height - wall)
        self.h[bx] = wrap(np.pi - self.h[bx])
        self.h[by] = wrap(-self.h[by])
        # Grazing removes grass.
        grazing = (self.state == GRAZE)
        if grazing.any():
            self.p.graze(self.x[grazing], self.y[grazing], np.full(grazing.sum(), 0.00002 * dt))
        self.v_hist[:, self.k % 10] = sp
        self.k += 1

    def imu_moving(self) -> np.ndarray:
        # Head down grazing moves the collar even between steps; a cow stopped for the sound stands head up, still.
        grazing = (self.state == GRAZE) & (self.stop_left <= 0)
        return ((self.speed > 0.03) | grazing | (self.rng.random(self.n) < 0.01)) & (self.stop_left <= 0)


class GpsModel:
    """Slow-wandering error + white noise, bad-HDOP episodes and dropouts (INF; replace with T1/T2 data)."""

    def __init__(self, n: int, rng: np.random.Generator, sigma_m: float = 1.5, tau_s: float = 120.0,
                 white_m: float = 0.5, doppler_sigma: float = 0.07):
        self.n, self.rng = n, rng
        self.sigma, self.tau, self.white, self.dop = sigma_m, tau_s, white_m, doppler_sigma
        self.ex = rng.normal(0, sigma_m, n)
        self.ey = rng.normal(0, sigma_m, n)
        self.bad_left = np.zeros(n)
        self.drop_left = np.zeros(n)

    def sample(self, x, y, speed, heading, dt: float):
        n, rng = self.n, self.rng
        a = math.exp(-dt / self.tau)
        s = self.sigma * math.sqrt(1 - a * a)
        self.ex = a * self.ex + rng.normal(0, s, n)
        self.ey = a * self.ey + rng.normal(0, s, n)
        # Episodes: bad geometry ~ every 6 h for 2-10 min; dropouts ~ every 12 h for 1-5 min.
        start_bad = (self.bad_left <= 0) & (rng.random(n) < dt / (6 * 3600))
        self.bad_left[start_bad] = rng.uniform(120, 600, start_bad.sum())
        start_drop = (self.drop_left <= 0) & (rng.random(n) < dt / (12 * 3600))
        self.drop_left[start_drop] = rng.uniform(60, 300, start_drop.sum())
        bad = self.bad_left > 0
        drop = self.drop_left > 0
        self.bad_left -= dt
        self.drop_left -= dt
        k = np.where(bad, 3.0, 1.0)
        mx = x + self.ex * k + rng.normal(0, self.white, n) * k
        my = y + self.ey * k + rng.normal(0, self.white, n) * k
        hdop = np.where(bad, rng.uniform(2.2, 5.0, n), np.clip(rng.normal(0.9, 0.15, n), 0.6, 1.6))
        sats = np.where(bad, rng.integers(4, 7, n), rng.integers(8, 14, n))
        vx = speed * np.cos(heading) + rng.normal(0, self.dop, n) * k
        vy = speed * np.sin(heading) + rng.normal(0, self.dop, n) * k
        gspeed = np.hypot(vx, vy)
        course = (90.0 - np.degrees(np.arctan2(vy, vx))) % 360.0  # degrees clockwise from north
        return mx, my, hdop, sats, gspeed, course, ~drop


def sun_elevation(unix_s: float, lat: float, lon: float) -> float:
    day = (unix_s / 86400.0) % 365.25
    decl = -23.44 * math.cos(2 * math.pi * (day + 10) / 365.25)
    solar_time = ((unix_s % 86400) / 3600.0 + lon / 15.0) % 24
    ha = math.radians(15 * (solar_time - 12))
    la, de = math.radians(lat), math.radians(decl)
    return math.degrees(math.asin(math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(ha)))


def local_hour(unix_s: float, lon: float) -> float:
    return ((unix_s % 86400) / 3600.0 + lon / 15.0) % 24
