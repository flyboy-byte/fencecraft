"""The simulated world around the cows: pasture and grass, water, shade, the sun and GPS error (docs/sim/simulator.md
§3-§4). The cows themselves are in the cattle package (docs/sim/cow-model.md).

Every number is a starting guess; tune with real data. All positions are local metres (x east, y north) from the
pasture origin.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Pasture:
    width: float = 600.0     # east-west, m
    height: float = 400.0    # north-south, m
    cell: float = 10.0       # grass grid cell, m
    water: tuple[float, float] = (40.0, 200.0)   # the main trough
    more_water: tuple[tuple[float, float], ...] = ()  # other troughs; a cow goes to the nearest
    shade: tuple[tuple[float, float], ...] = ((150.0, 360.0), (330.0, 60.0), (520.0, 300.0))  # tree clumps
    base: tuple[float, float] = (-250.0, 150.0)  # base station mast, metres from the pasture origin
    # The pasture's south-west corner: empty rangeland in eastern New Mexico (checked on aerial imagery), so the map
    # shows grass under the cows.
    origin_lat: float = 34.30
    origin_lon: float = -104.95
    biomass0: float = 1.0    # grass at the start and what it grows back to (1 = ungrazed)
    regrow_per_day: float = 0.01  # share of the gap to biomass0 that grows back each day
    cell_kg: float = 20.0    # dry matter a cell holds at biomass 1 (about 2 t/ha) (INF)
    grass_seed: int = 7      # which layout of good and poor patches
    quality_spread: float = 0.12  # how much patches differ in feed value (0 = all the same)
    grass: np.ndarray = field(init=False)
    quality: np.ndarray = field(init=False)

    def __post_init__(self):
        nx, ny = int(self.width / self.cell), int(self.height / self.cell)
        rng = np.random.default_rng(self.grass_seed)
        self.grass = self.biomass0 * (0.7 + 0.3 * rng.random((nx, ny)))
        # Better and worse feed in patches some tens of metres across (INF).
        gx, gy = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
        q = np.zeros((nx, ny))
        for _ in range(6):
            a, k = rng.uniform(0, 2 * math.pi), 2 * math.pi / rng.uniform(5, 15)
            q += np.sin(k * (gx * math.cos(a) + gy * math.sin(a)) + rng.uniform(0, 2 * math.pi))
        self.quality = np.clip(1.0 + self.quality_spread * q / math.sqrt(3), 0.5, 1.5)

    @property
    def waters(self) -> np.ndarray:
        return np.array((self.water,) + tuple(self.more_water), dtype=float)

    def nearest_water(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The trough nearest each point."""
        w = self.waters
        if len(w) == 1:
            return np.full(np.shape(x), w[0, 0]), np.full(np.shape(x), w[0, 1])
        j = np.argmin(np.hypot(np.asarray(x)[..., None] - w[:, 0], np.asarray(y)[..., None] - w[:, 1]), axis=-1)
        return w[j, 0], w[j, 1]

    def grass_at(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        ix = np.clip((x / self.cell).astype(int), 0, self.grass.shape[0] - 1)
        iy = np.clip((y / self.cell).astype(int), 0, self.grass.shape[1] - 1)
        inside = (x >= 0) & (x < self.width) & (y >= 0) & (y < self.height)
        return np.where(inside, self.grass[ix, iy], 0.0)

    def quality_at(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        ix = np.clip((x / self.cell).astype(int), 0, self.grass.shape[0] - 1)
        iy = np.clip((y / self.cell).astype(int), 0, self.grass.shape[1] - 1)
        return self.quality[ix, iy]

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


class GpsModel:
    """Slow-wandering error + white noise, bad-HDOP episodes and dropouts (INF; replace with T1/T2 data)."""

    def __init__(self, n: int, rng: np.random.Generator, sigma_m: float = 1.5, tau_s: float = 120.0,
                 white_m: float = 0.5, doppler_sigma: float = 0.07, bad_every_h: float = 6.0, bad_factor: float = 3.0,
                 drop_every_h: float = 12.0):
        self.n, self.rng = n, rng
        self.sigma, self.tau, self.white, self.dop = sigma_m, tau_s, white_m, doppler_sigma
        self.bad_every_h, self.bad_factor, self.drop_every_h = bad_every_h, bad_factor, drop_every_h
        self.ex = rng.normal(0, sigma_m, n)
        self.ey = rng.normal(0, sigma_m, n)
        self.bad_left = np.zeros(n)
        self.drop_left = np.zeros(n)

    def sample(self, x, y, speed, heading, dt: float, jitter=0.0, penalty=1.0):
        """`jitter`: speed of the antenna that isn't travel (a head working in the grass), m/s. `penalty`: how many
        times worse than open sky the receiver does (a lying cow, trees)."""
        n, rng = self.n, self.rng
        a = math.exp(-dt / self.tau)
        s = self.sigma * math.sqrt(1 - a * a)
        self.ex = a * self.ex + rng.normal(0, s, n)
        self.ey = a * self.ey + rng.normal(0, s, n)
        # Episodes: bad geometry ~ every 6 h for 2-10 min; dropouts ~ every 12 h for 1-5 min.
        start_bad = (self.bad_left <= 0) & (rng.random(n) < dt / (self.bad_every_h * 3600))
        self.bad_left[start_bad] = rng.uniform(120, 600, start_bad.sum())
        start_drop = (self.drop_left <= 0) & (rng.random(n) < dt * penalty ** 2 / (self.drop_every_h * 3600))
        self.drop_left[start_drop] = rng.uniform(60, 300, start_drop.sum())
        bad = self.bad_left > 0
        drop = self.drop_left > 0
        self.bad_left -= dt
        self.drop_left -= dt
        k = np.where(bad, self.bad_factor, 1.0) * penalty
        mx = x + self.ex * k + rng.normal(0, self.white, n) * k
        my = y + self.ey * k + rng.normal(0, self.white, n) * k
        hdop = np.where(bad, rng.uniform(2.2, 5.0, n), np.clip(rng.normal(0.9, 0.15, n) * np.sqrt(penalty), 0.6, 1.9))
        sats = np.where(bad, rng.integers(4, 7, n), rng.integers(8, 14, n))
        vx = speed * np.cos(heading) + rng.normal(0, self.dop, n) * k + rng.normal(0, 1, n) * jitter
        vy = speed * np.sin(heading) + rng.normal(0, self.dop, n) * k + rng.normal(0, 1, n) * jitter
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
