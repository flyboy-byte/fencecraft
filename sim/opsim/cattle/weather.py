"""Weather at the pasture. A pure function of the seed and the time, so a resumed run sees the same days."""
from __future__ import annotations

import csv
import math
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

# tmin, tmax (C), relative humidity (%), cloud (0-1), wind (m/s), rain showers per day, mean shower length (h)
SEASONS = {
    "summer": (17.0, 32.0, 40.0, 0.3, 3.5, 0.15, 1.0),   # eastern New Mexico summer, rough (INF)
    "hot": (24.0, 40.0, 40.0, 0.1, 2.0, 0.0, 1.0),
    "plains": (12.0, 29.0, 50.0, 0.3, 4.0, 0.15, 1.0),  # Colorado shortgrass summer, rough (INF), for CPER
    "mild": (8.0, 22.0, 45.0, 0.3, 3.5, 0.1, 1.0),
    "wet": (11.0, 17.0, 90.0, 0.9, 7.5, 7.0, 3.0),
    "winter": (-7.0, 9.0, 50.0, 0.35, 4.5, 0.1, 2.0),
}


@dataclass
class Env:
    hour: float          # local solar hour
    sunrise: float       # local solar hour
    sunset: float
    sun: float           # sine of the sun's elevation, 0 at night
    temp_c: float
    humidity: float
    cloud: float
    wind_mps: float
    wind_to: float       # direction the wind blows towards, radians (0 = east, CCW)
    raining: bool

    @property
    def night(self) -> bool:
        return self.sun <= 0.0

    @property
    def thi(self) -> float:
        f = 1.8 * self.temp_c + 32
        return f - (0.55 - 0.0055 * self.humidity) * (f - 58)


def trace_path(name: str) -> Path:
    """"trace:NAME" -> sim/weather/NAME.csv. A name only, never a path (a sandbox visitor can set the season)."""
    root = Path(os.environ.get("OPSIM_ROOT") or Path(__file__).resolve().parents[3])
    stem = name.removeprefix("trace:")
    path = root / "sim" / "weather" / f"{stem}.csv"
    if not stem.replace("-", "").isalnum() or not path.is_file():
        raise ValueError(f"no weather trace called {stem}")
    return path


class Weather:
    def __init__(self, seed: int, lat: float, lon: float, season: str | tuple = "summer"):
        """`season`: a name in SEASONS, or your own tuple in the same order (a ranch file's [weather] custom)."""
        if isinstance(season, (tuple, list)):
            if len(season) != 7:
                raise ValueError("custom weather needs tmin, tmax, humidity, cloud, wind, showers, shower_h")
            self.values = tuple(float(v) for v in season)
            season = "custom"
        elif season.startswith("trace:"):  # a frozen series (F27): replayed by the world's own clock, repeating
            lines = [x for x in trace_path(season).read_text().splitlines() if x and not x.startswith("#")]
            self._trace = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(lines)]
            self.values = SEASONS["summer"]
        else:
            if season not in SEASONS:
                raise ValueError(f"unknown season {season}: one of {', '.join(SEASONS)}")
            self.values = SEASONS[season]
        self.seed, self.lat, self.lon, self.season = seed, lat, lon, season
        if not season.startswith("trace:"):
            self._trace = None
        self._days: dict[int, tuple] = {}

    def _day(self, day: int):
        d = self._days.get(day)
        if d is None:
            tmin, tmax, rh, cloud, wind, showers, length = self.values
            r = np.random.default_rng([self.seed, 91, day])
            swing = r.normal(0, 2.0)
            c = float(np.clip(r.normal(cloud, 0.2), 0, 1))
            rain = [(s, s + r.exponential(length)) for s in r.uniform(0, 24, r.poisson(showers))]
            d = (tmin + swing + r.normal(0, 1), tmax + swing + r.normal(0, 1) - 3 * max(0.0, c - cloud),
                 float(np.clip(rh + r.normal(0, 8), 5, 100)), c, float(wind * r.lognormal(0, 0.3)),
                 float(r.uniform(-math.pi, math.pi)), rain)
            self._days[day] = d
        return d

    def sample(self, unix_s: float) -> Env:
        local = unix_s + self.lon * 240.0  # solar time
        day, hour = int(local // 86400), (local % 86400) / 3600.0
        tmin, tmax, rh, cloud, wind, wind_to, rain = self._day(day)
        decl = math.radians(-23.44 * math.cos(2 * math.pi * ((unix_s / 86400.0) % 365.25 + 10) / 365.25))
        la = math.radians(self.lat)
        half = math.degrees(math.acos(max(-1.0, min(1.0, -math.tan(la) * math.tan(decl))))) / 15.0
        rise, fall = 12 - half, 12 + half
        sun = math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(math.radians(15 * (hour - 12)))
        # Coldest at sunrise, warmest at 15:00.
        if rise <= hour <= 15:
            k = 0.5 - 0.5 * math.cos(math.pi * (hour - rise) / (15 - rise))
        else:
            k = 0.5 + 0.5 * math.cos(math.pi * ((hour - 15) % 24) / (24 - 15 + rise))
        raining = any(a <= hour < b for a, b in rain) or any(a <= hour + 24 < b for a, b in self._day(day - 1)[6])
        if self._trace:  # hourly rows, hour 0 = local midnight; the series repeats
            t = (local / 3600.0) % len(self._trace)
            a, b = self._trace[int(t)], self._trace[(int(t) + 1) % len(self._trace)]
            v = {key: a[key] + (b[key] - a[key]) * (t % 1) for key in a}
            return Env(hour, rise, fall, max(0.0, sun), v["temp_c"], v["humidity"], v["cloud"], v["wind_mps"], wind_to,
                       a["raining"] > 0)
        temp = tmin + (tmax - tmin) * k - (3.0 if raining else 0.0)
        gust = 1.0 + 0.3 * math.sin(2 * math.pi * (hour - 9) / 24) + 0.15 * math.sin(unix_s / 530.0)
        return Env(hour, rise, fall, max(0.0, sun), temp, min(100.0, rh + (25 if raining else 0)),
                   max(cloud, 0.9) if raining else cloud, wind * gust, wind_to, raining)
