"""Collar-free cattle/world simulation. Only NumPy and the standard library are required.

External integrations may observe and supply audio/pulse cues. They do not supply destinations or movement goals.
The clock always advances in one-second steps, independent of viewer speed and wall time.
"""

from __future__ import annotations

import json
import hashlib
import math
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from .cattle import ACTIVITIES, CALF_ACTIVITIES, Herd, Params, Weather
from .cattle.weather import read_trace, trace_path
from .cattle.classes import NAMES
from .cattle.herd import MODEL, WHY
from .world import Pasture

FORMAT = 1
GOALS = ("none", "water", "shade", "herd", "forage", "calf")


@dataclass
class Scenario:
    cows: int = 30
    cattle: str = "mixed"
    seed: int = 1
    start_unix: int = 1780318800  # a fixed summer morning, not the wall clock
    pasture: dict = field(default_factory=dict)
    cow_params: dict = field(default_factory=dict)
    weather: str | list = "summer"
    start_box: list | None = None
    response: str = "normal"  # "poor": cows that respond to audio less and learn slower

    def validate(self):
        if type(self.cows) is not int or not 1 <= self.cows <= 500:
            raise ValueError("cows must be an integer from 1 to 500")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("seed must be an integer from 0 to 2**32-1")
        if type(self.start_unix) is not int or not 0 <= self.start_unix <= 4102444800:
            raise ValueError("start_unix must be an integer between 1970 and 2100")
        if not isinstance(self.pasture, dict) or not isinstance(self.cow_params, dict):
            raise ValueError("pasture and cow_params must be objects")
        known = {k: v for k, v in Pasture.__dataclass_fields__.items() if v.init}
        if set(self.pasture) - set(known):
            raise ValueError(
                "unknown pasture settings: "
                + ", ".join(sorted(set(self.pasture) - set(known)))
            )

        def number(name, default, minimum):
            value = self.pasture.get(name, default)
            if (
                type(value) not in (float, int)
                or not math.isfinite(value)
                or value < minimum
            ):
                raise ValueError(
                    f"pasture.{name} must be finite and at least {minimum}"
                )
            return value

        w, h, cell = (
            number("width", 600, 25),
            number("height", 400, 25),
            number("cell", 10, 1),
        )
        edge = round(number("margin", 0, 0) / cell)
        if (
            min(w, h) < cell
            or (int(w / cell) + 2 * edge) * (int(h / cell) + 2 * edge) > 250_000
        ):
            raise ValueError(
                "pasture must have 1–250,000 grass cells, including its margin"
            )
        for name, value in self.cow_params.items():
            if type(value) is bool:  # a switch (forage_by_intake)
                continue
            if type(value) not in (float, int) or not math.isfinite(value):
                raise ValueError(f"cow_params.{name} must be finite")
        if isinstance(self.weather, list):
            if len(self.weather) != 7 or not all(
                type(v) in (int, float) and math.isfinite(v) for v in self.weather
            ):
                raise ValueError("custom weather must contain seven finite numbers")
            lo, hi, humidity, cloud, wind, showers, length = self.weather
            if not (
                -70 <= lo <= hi <= 70
                and 0 <= humidity <= 100
                and 0 <= cloud <= 1
                and wind >= 0
                and 0 <= showers <= 100
                and length > 0
            ):
                raise ValueError("invalid custom weather ranges")



def weather_hash(season) -> str | None:
    """The hash of a weather trace a scenario names, None for a generated season."""
    if isinstance(season, str) and season.startswith("trace:"):
        return read_trace(trace_path(season))[2]
    return None

class Simulation:
    """The one world (#102, ranch-engine E1): land, grass, weather and cows on one clock. The collar runner
    (`opsim.run.Runner`) holds one of these and adds collars, radio and base around it; the viewer and the scoreboard
    use it alone."""

    def __init__(self, scenario: Scenario | None = None, *, rng: np.random.Generator | None = None):
        """`rng`: the cows' random stream; default one seeded from `scenario.seed`. The runner passes its own so runs
        made before E1 keep their seeds."""
        # Own a configuration copy: changing an input dict later cannot change a checkpoint's meaning.
        self.scenario = Scenario(
            **json.loads(json.dumps(asdict(scenario or Scenario())))
        )
        cfg = self.scenario
        cfg.validate()
        pasture = dict(cfg.pasture)
        for key in ("water", "base"):
            if key in pasture:
                pasture[key] = tuple(pasture[key])
        if "fences" in pasture:
            pasture["fences"] = tuple((float(a), float(b), float(c), float(d), int(k)) for a, b, c, d, k in pasture["fences"])
        for key in ("shade", "more_water"):
            if key in pasture:
                pasture[key] = tuple(tuple(p) for p in pasture[key])
        self.pasture = p = Pasture(**pasture)
        params = Params()
        for key, value in cfg.cow_params.items():
            params.set(f"{key}={value}")
        # Avoid division by zero in the model rather than producing an invalid trajectory.
        for key in (
            "forage_pull",
            "memory_half_life_d",
            "forget_half_life_d",
            "choice_temperature",
            "thirst_trip_l",
            "intake_half_biomass",
            "spacing_graze_m",
            "spacing_rest_m",
        ):
            if getattr(params, key) <= 0:
                raise ValueError(f"cow_params.{key} must be positive")
        box = cfg.start_box or [5, 5, min(200, p.width - 5), p.height - 5]
        if (
            len(box) != 4
            or not all(type(v) in (int, float) and math.isfinite(v) for v in box)
            or not (
                p.x_min + 2 <= box[0] < box[2] <= p.x_max - 2
                and p.y_min + 2 <= box[1] < box[3] <= p.y_max - 2
            )
            or min(box[2] - box[0], box[3] - box[1]) <= 20
        ):
            raise ValueError(
                "start_box must fit inside the physical enclosure and exceed 20 m per side"
            )
        self.herd = Herd(
            cfg.cows,
            p,
            rng if rng is not None else np.random.default_rng(cfg.seed),
            tuple(box),
            response=cfg.response,
            params=params,
            cattle=cfg.cattle,
        )
        self.weather = Weather(cfg.seed, p.origin_lat, p.origin_lon, cfg.weather)
        self.elapsed_s = 0
        self.model_signature = self._model_signature()

    @staticmethod
    def _model_signature():
        root = Path(__file__).resolve().parent
        digest = hashlib.sha256()
        for path in sorted(
            [root / "world.py", root / "simulation.py", *(root / "cattle").glob("*.py")]
        ):
            digest.update(path.name.encode())
            digest.update(path.read_bytes())
        return digest.hexdigest()

    @property
    def now(self):
        return self.scenario.start_unix + self.elapsed_s

    def tick(self):
        """One second of the world: grass (hourly), weather, cows. Returns the weather the cows had."""
        if self.elapsed_s % 3600 == 0:
            self.pasture.regrow(3600)
        env = self.weather.sample(self.now)
        self.herd.step(1.0, env)
        self.elapsed_s += 1
        return env

    def step(self, seconds: int = 1):
        if type(seconds) is not int or seconds < 0:
            raise ValueError("seconds must be a nonnegative integer")
        for _ in range(seconds):
            self.tick()

    def audio(self, cows: list[int], scale_s: float = 10):
        """A collar adapter's audible cue. No fence or destination enters the cow model."""
        if not math.isfinite(scale_s) or scale_s <= 0:
            raise ValueError("audio scale must be positive")
        mask = np.zeros(self.herd.n, dtype=bool)
        for cow in cows:
            self._cow(cow)
            mask[cow] = True
        self.herd.hear_audio(mask, scale_s)

    def pulse(self, cow: int):
        """A modeled collar stimulus, supplied by an external collar implementation."""
        self._cow(cow)
        self.herd.feel_pulse(cow)

    # ---- editing the world while it runs (#99): the cows find out the way they would on a real ranch ----
    def add_place(self, kind: str, x: float, y: float):
        """Put a trough ("water") or a clump of trees ("shade") on the land."""
        p = self.pasture
        if kind not in ("water", "shade"):
            raise ValueError("kind is water or shade")
        if not all(type(v) in (int, float) and math.isfinite(v) for v in (x, y)) or not p.on_land(x, y):
            raise ValueError("that spot is off the land")
        if len(p.waters) + len(p.shade) >= 64:
            raise ValueError("at most 64 troughs and shade clumps")
        if kind == "water":
            p.more_water = tuple(p.more_water) + ((float(x), float(y)),)
        else:
            p.shade = tuple(p.shade) + ((float(x), float(y)),)
            h = self.herd
            h.shade_fear = np.concatenate([h.shade_fear, np.zeros((h.n, 1))], axis=1)

    def add_fence(self, x1: float, y1: float, x2: float, y2: float, kind: int = 0):
        """A real fence (kind 0) or gate (1 open, 2 shut) from (x1, y1) to (x2, y2), on the land."""
        p = self.pasture
        pts = (x1, y1, x2, y2)
        if not all(type(v) in (int, float) and math.isfinite(v) for v in pts) or kind not in (0, 1, 2):
            raise ValueError("a fence is four finite numbers and a kind 0, 1 or 2")
        if not (p.on_land(x1, y1) and p.on_land(x2, y2)) or math.hypot(x2 - x1, y2 - y1) < 2:
            raise ValueError("a fence must be on the land and at least 2 m long")
        if len(p.fences) >= 200:
            raise ValueError("at most 200 fence pieces")
        p.fences = tuple(p.fences) + ((float(x1), float(y1), float(x2), float(y2), int(kind)),)
        self.herd.way_for[:] = np.inf  # everyone works out her way again

    def set_fence(self, index: int, kind: int | None = None):
        """Make a piece a fence, an open gate or a shut gate; kind None removes it."""
        p = self.pasture
        if type(index) is not int or not 0 <= index < len(p.fences):
            raise ValueError("no such fence piece")
        fences = list(p.fences)
        if kind is None:
            fences.pop(index)
        elif kind in (0, 1, 2):
            fences[index] = (*fences[index][:4], int(kind))
        else:
            raise ValueError("kind is 0 fence, 1 open gate, 2 shut gate")
        p.fences = tuple(fences)
        self.herd.way_for[:] = np.inf

    def remove_place(self, kind: str, index: int):
        """Take one away. The first trough is the ranch's own and stays."""
        p, h = self.pasture, self.herd
        if kind == "water":
            if type(index) is not int or not 1 <= index < len(p.waters):
                raise ValueError("that trough can't be removed")
            more = list(p.more_water)
            more.pop(index - 1)
            p.more_water = tuple(more)
            self._rethink(h.goal == GOALS.index("water"))  # cows heading for a trough think again
        elif kind == "shade":
            if type(index) is not int or not 0 <= index < len(p.shade):
                raise ValueError("no such shade")
            shade = list(p.shade)
            shade.pop(index)
            p.shade = tuple(shade)
            h.shade_fear = np.delete(h.shade_fear, index, axis=1)
            self._rethink(h.goal == GOALS.index("shade"))
        else:
            raise ValueError("kind is water or shade")

    def _rethink(self, who):
        h = self.herd
        walking = who & (h.activity == ACTIVITIES.index("walk"))
        h.goal[who] = 0
        h.activity[walking] = ACTIVITIES.index("stand")
        h.bout_left[walking] = 0.0

    def _cow(self, cow):
        if type(cow) is not int or not 0 <= cow < self.herd.n:
            raise ValueError("cow id is outside this herd")

    def observe(self, *, grass: bool = False):
        h, p, c = self.herd, self.pasture, self.herd.calves
        env = self.weather.sample(self.now)
        world = {
            "bounds": [p.x_min, p.y_min, p.x_max, p.y_max],
            "water": p.waters.tolist(),
            "shade": list(p.shade),
            "fences": [list(f) for f in p.fences],
            "origin": [p.origin_lat, p.origin_lon],
        }
        if grass:
            stride = max(1, math.ceil(max(p.grass.shape) / 60))
            world["grass"] = {
                "cell_m": p.cell * stride,
                "quantity": p.grass[::stride, ::stride].tolist(),
            }
        return {
            "format": FORMAT,
            "model": MODEL,
            "clock": {
                "elapsed_s": self.elapsed_s,
                "unix_s": self.now,
                "day": 1 + self.elapsed_s // 86400,
                "hour": env.hour,
            },
            "world": world,
            "weather": {
                "temp_c": env.temp_c,
                "raining": env.raining,
                "wind_mps": env.wind_mps,
                "night": env.night,
            },
            "cows": [
                {
                    "id": i,
                    "kind": NAMES[int(h.kind[i])],
                    "x": float(h.x[i]),
                    "y": float(h.y[i]),
                    "heading": float(h.h[i]),
                    "speed": float(h.speed[i]),
                    "activity": ACTIVITIES[int(h.activity[i])],
                    "destination": GOALS[int(h.goal[i])],
                    "target": [float(h.tx[i]), float(h.ty[i])] if h.goal[i] else None,
                    "why": WHY[int(h.why[i])],
                    "odds": {name: round(float(v), 3) for name, v in zip(ACTIVITIES[:5], h.choice_p[i])},
                    "body": {
                        "gut_kg": float(h.fill[i]),
                        "hunger_kg": float(h.owed[i]),
                        "water_owed_l": float(h.water_owed[i]),
                        "heat": float(h.heat[i]),
                        "lie_need_h": float(h.lie_need[i]),
                    },
                }
                for i in range(h.n)
            ],
            "calves": [
                {
                    "id": i,
                    "dam": int(c.dam[i]),
                    "x": float(c.x[i]),
                    "y": float(c.y[i]),
                    "heading": float(c.h[i]),
                    "activity": CALF_ACTIVITIES[int(c.activity[i])],
                }
                for i in range(c.m)
            ],
        }

    def resolved_scenario(self) -> dict:
        """The world as it is now (troughs, shade, wire and gates added or removed while running), as a Scenario's
        fields: what any checkpoint must keep, not the settings it started from (Codex audit E1, 2026-12-02)."""
        config = asdict(self.scenario)
        config["pasture"] = {
            name: getattr(self.pasture, name)
            for name, f in Pasture.__dataclass_fields__.items()
            if f.init
        }
        config["cow_params"] = asdict(self.herd.par)
        config["weather"] = self.weather.season if self.weather.season.startswith("trace:") else list(self.weather.values)
        return config

    def use_parts(self, pasture: dict):
        """Put back the troughs, shade and wire a checkpoint's `resolved_scenario()` holds, before `restore()`."""
        p, h = self.pasture, self.herd
        p.more_water = tuple(tuple(map(float, w)) for w in pasture.get("more_water", p.more_water))
        p.fences = tuple((*map(float, f[:4]), int(f[4])) for f in pasture.get("fences", p.fences))
        shade = tuple(tuple(map(float, s)) for s in pasture.get("shade", p.shade))
        if len(shade) != len(p.shade):
            h.shade_fear = np.zeros((h.n, len(shade)))  # restore() fills it when the saved one matches
        p.shade = shade
        h.way_for[:] = np.inf

    def save(self, path: str | Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        config = self.resolved_scenario()
        meta = {
            "format": FORMAT,
            "model": MODEL,
            "scenario": config,
            "elapsed_s": self.elapsed_s,
            "model_sha256": self.model_signature,
            "numpy": np.__version__,
            "weather_hash": self.weather.trace_hash,  # which weather trace file, exactly (F27)
        }
        data = {"meta": np.frombuffer(json.dumps(meta).encode(), dtype=np.uint8), **self.arrays()}
        temp = path.with_name(path.name + ".tmp")
        with temp.open("wb") as out:
            np.savez(out, **data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)

    def arrays(self) -> dict:
        """The world's part of any checkpoint: grass and cows. The runner's state.npz holds these same keys."""
        return {"grass": self.pasture.grass, **{f"herd.{k}": v for k, v in self.herd.save().items()}}

    def restore(self, data: dict) -> bool:
        """Carry on from `arrays()` saved by another build (the live ranch after a deploy). Not exact: grass saved
        with another margin is fitted, and cows saved by an older model keep only where they were. Returns whether
        the cows came back whole."""
        if data["grass"].shape == self.pasture.grass.shape:
            self.pasture.grass[...] = data["grass"]
        else:  # saved with another margin (all runs before 2026-11-30 had none)
            self.pasture.fit_grass(data["grass"])
        return bool(self.herd.load({k[5:]: v for k, v in data.items() if k.startswith("herd.")}))

    @classmethod
    def from_ranch(cls, path: str | Path):
        """The world inside a collar run's checkpoint (`<out>/state.npz` of the live ranch, a sandbox or a trial):
        the same land, grass, weather and cows at the same moment, without the collars. Not exact (a run that
        resumed restarts its clock); for watching and what-ifs."""
        with np.load(path, allow_pickle=False) as saved:
            data = {k: saved[k] for k in saved.files}
        meta = json.loads(data["meta"].tobytes())
        if "world" not in meta:
            raise ValueError("this checkpoint predates the one world (E1, 2026-12-01): let the run save once more")
        sim = cls(Scenario(**meta["world"]["scenario"]))
        sim.restore(data)
        sim.elapsed_s = int(meta["world"]["elapsed_s"])
        return sim

    @classmethod
    def load(cls, path: str | Path):
        with np.load(path, allow_pickle=False) as saved:
            data = {k: saved[k] for k in saved.files}
        meta = json.loads(data["meta"].tobytes())
        if meta.get("weather_hash") != weather_hash(meta["scenario"].get("weather")):
            raise ValueError("the weather trace file changed since this checkpoint; exact continuation is unavailable")
        if meta["format"] != FORMAT or meta["model"] != MODEL:
            raise ValueError(
                "checkpoint format or cow-model version differs; exact continuation is unavailable"
            )
        if (
            meta.get("numpy") != np.__version__
            or meta.get("model_sha256") != cls._model_signature()
        ):
            raise ValueError(
                "checkpoint requires the same cow/world source and NumPy version for exact continuation"
            )
        sim = cls(Scenario(**meta["scenario"]))
        if data["grass"].shape != sim.pasture.grass.shape:
            raise ValueError("checkpoint grass does not match its scenario")
        sim.pasture.grass[:] = data["grass"]
        herd = {k[5:]: v for k, v in data.items() if k.startswith("herd.")}
        expected = sim.herd.save()
        if set(herd) != set(expected):
            raise ValueError("checkpoint has incomplete cow continuation state")
        for key, value in herd.items():
            if key != "continuation" and not key.endswith("rng_state"):
                if (
                    value.shape != expected[key].shape
                    or value.dtype != expected[key].dtype
                ):
                    raise ValueError(
                        f"checkpoint array {key} does not match its scenario"
                    )
        if not sim.herd.load(herd):
            raise ValueError("checkpoint lacks exact cow continuation state")
        sim.elapsed_s = meta["elapsed_s"]
        return sim
