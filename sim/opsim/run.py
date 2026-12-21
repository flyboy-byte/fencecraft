"""Run a herd: the real firmware core (libopsim) + cows + GPS + sun + a fake owner (sim/docs/simulator.md).

    opsim --cows 10 --days 7 --out runs/week     # fast: as quick as the machine allows
    opsim --live --cows 20 --out runs/live       # live: real time, starting now, 2 days

Writes hourly lines to <out>/metrics.jsonl, the latest numbers to <out>/status.json, the live picture for the web
page (opsim.ui) to <out>/live.json and the result to <out>/summary.json. <out>/control.json ({"speed", "paused",
"stop"}) is read while running. Exit code 2 means a safety invariant was broken.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import signal
import sys
import time
from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from opcodec import Config

from . import state
from .backend import SimBackend
from .bridge import BridgeBackend, EngineClient, RadioPort
from .cattle import ACTIVITIES, CATTLE, PURPOSES, SEASONS, Params
from .cattle.weather import trace_path
from .cattle.herd import WHY
from .datalog import DataLog
from .faults import FaultBook
from .native import NativeSim, find_lib
from .scenario import PLANS, FenceBook, Metrics, relearn
from .simulation import Scenario, Simulation
from .world import GpsModel

DT = 1.0  # world step, seconds
WARMUP_S = 180  # after a resume: base off (at most this long) until the restarted collars have a fix (F3)
SAVE_EVERY_S = 60  # sim seconds between saves of state.npz
# Charge current with the sun straight overhead: the chosen 0.6 W panel (Voltaic P123, #138), at the ~1/3 of its rating
# assumed since the 0.5 W panel (45 mA; electrical-architecture.md, INF). Flat on the collar, so winter sun gives far less.
PANEL_PEAK_MA = 54.0



def _in_ring(x: np.ndarray, y: np.ndarray, ring) -> np.ndarray:
    """Even-odd rule, vectorised: which of the points (x, y) lie inside the polygon `ring`."""
    inside = np.zeros(x.shape, dtype=bool)
    n = len(ring)
    for k in range(n):
        (x1, y1), (x2, y2) = ring[k], ring[(k + 1) % n]
        crosses = (y1 > y) != (y2 > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            xc = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
        inside ^= crosses & (x < xc)
    return inside


def graze_inside(pasture, rings, factor: float):
    """Eat the grass inside the first fence down to `factor` of what it was; the land outside stays as it is (O71,
    lab audit A1: scaling the grass everywhere took the pull off the fence)."""
    nx, ny = pasture.grass.shape
    gx, gy = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
    x = (gx + 0.5) * pasture.cell - pasture.margin_used
    y = (gy + 0.5) * pasture.cell - pasture.margin_used
    inside = _in_ring(x, y, rings[0])
    for hole in rings[1:]:
        inside &= ~_in_ring(x, y, hole)
    pasture.grass[inside] *= factor

def _season(name: str) -> str:
    if name.startswith("trace:"):
        trace_path(name)  # raises ValueError if there is none
    elif name not in SEASONS:
        raise argparse.ArgumentTypeError(f"unknown season {name}: one of {', '.join(sorted(SEASONS))} or trace:NAME")
    return name


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ranch", metavar="FILE", action="append", default=[],
                    help="a ranch file (sim/ranches/*.toml) with any of the knobs below and many more. Repeat to "
                    "stack them (later files win, e.g. a ranch then a collar); flags given here beat every file. "
                    "List: python -m opsim.ranchfile knobs")
    ap.add_argument("--cows", type=int, default=10, help="collared animals")
    ap.add_argument("--live", action="store_true", help="real time from the current time, 2 days unless --days says otherwise")
    ap.add_argument("--days", type=float, help="default 1, or 2 with --live")
    ap.add_argument("--seed", type=int, default=1, help="same seed, same run")
    ap.add_argument("--species", choices=["cattle", "sheep"], default="cattle", help="sets the firmware's pulse limits")
    ap.add_argument("--start", help="UTC start time; default 2026-06-01T13:00:00, or now with --live")
    ap.add_argument("--out", default="runs/latest")
    ap.add_argument("--speed", type=float, help="times real time, 0 = as fast as possible; default 0, or 1 with --live")
    ap.add_argument("--audio-scale", type=int, default=10, help="length of the rising audio warning, s (5-20)")
    ap.add_argument("--level", type=int, default=1, help="pulse level 1-3, always within the firmware's hard limits")
    ap.add_argument("--training", action="store_true", help="audio only")
    ap.add_argument("--report-min", type=int, default=10, help="minutes between collar reports")
    ap.add_argument("--plan", choices=["static", "shift", "shapes", "strip"], default="strip",
                    help="how the fake owner changes the fence: never, an edge in/out, shapes, or strip grazing")
    ap.add_argument("--size", type=float, default=1.0, help="paddock size factor (static/shift/shapes)")
    ap.add_argument("--zone-w", type=float, default=15.0, help="warning zone width, m (5-50)")
    ap.add_argument("--shift-m", type=float, default=30.0, help="edge move for --plan shift")
    ap.add_argument("--move-days", type=float, default=2.0, help="days between fence moves")
    ap.add_argument("--edits-per-week", type=float, default=3.0, help="fake owner's fence edits (plan strip)")
    ap.add_argument("--grazed-inside", type=float, default=1.0,
                    help="multiply the grass inside the first fence by this at the start (O71: a grazed-down paddock "
                         "beside fresh grass is what makes cattle lean on a fence; 1 leaves it)")
    ap.add_argument("--cow-response", choices=["normal", "poor"], default="normal",
                    help="poor: cows that respond to audio less and learn slower")
    ap.add_argument("--outage", action="append", default=[], metavar="START_H:HOURS", help="base radio off for a while")
    ap.add_argument("--fault", action="append", default=[], metavar="KIND:START_H[:HOURS[:COLLAR]]",
                    help="a fault on the timeline (sim/opsim/faults.py): base_off, gps_off, pulse_fault, muddy_panel, "
                    "failing_battery; HOURS 0: until reset; COLLAR an index (default 0)")
    ap.add_argument("--base-reboot", action="append", default=[], type=float, metavar="HOUR",
                    help="restart the base radio at this hour (its memory is lost; the Pi restores it)")
    ap.add_argument("--reboots-per-day", type=float, default=0.0, help="random collar resets per collar per day")
    ap.add_argument("--motion", choices=["doppler", "track"], default="doppler",
                    help="how the collar judges movement (#54): GNSS speed, or progress over a window")
    ap.add_argument("--cow", action="append", default=[], metavar="NAME=VALUE",
                    help="cow model setting (sim/opsim/cattle/params.py), e.g. memory_avoid=0.3")
    ap.add_argument("--weather", type=_season, default="summer",
                    help="named season or trace:NAME from sim/weather/ (sim/opsim/cattle/weather.py)")
    ap.add_argument("--cattle", default="dry", help="dry, pairs (calves at foot, uncollared), yearlings, mixed, "
                    "or counts like dry=10,pairs=20,yearlings=10")
    ap.add_argument("--track-s", type=int, default=60, help="seconds between rows of track.csv; 0 = none")
    ap.add_argument("--base-port", type=int, help="act as a ranch: the base radio's USB stream on this TCP port, "
                    "for a real base agent (default speed 1)")
    ap.add_argument("--base-host", default="127.0.0.1")
    ap.add_argument("--engine", help="with --base-port: the engine's URL; the fake owner moves fences through it "
                    "(password from OP_PASSWORD)")
    ap.add_argument("--wait-base", type=float, default=60.0, help="seconds to wait for the base agent before starting")
    ap.add_argument("--origin", metavar="LAT,LON", help="put the pasture's south-west corner here")
    ap.add_argument("--resume", action="store_true", help="carry on from <out>/state.npz if it exists")
    ap.add_argument("--keep-going", action="store_true", help="don't stop at the first safety violation")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                    help="firmware simulator setting: radio, power, GNSS, battery, pulse board")
    ap.set_defaults(pasture_kw={}, gps_kw={}, start_box=None, weather_custom=None, fence_y=200.0)
    return ap


def parse_args(argv=None, *, ranch_data=None):
    ap = build_parser()
    first, _ = ap.parse_known_args(argv)
    if first.ranch or ranch_data is not None:
        from . import ranchfile
        try:
            ranchfile.apply(ap, ranchfile.merge([*[ranchfile.load(f) for f in first.ranch], ranch_data or {}]))
        except ranchfile.RanchFileError as e:
            ap.error(str(e))
    a = ap.parse_args(argv)
    if a.engine and a.base_port is None:
        ap.error("--engine needs --base-port")
    if a.base_port is not None:
        a.live = True  # a ranch runs from the current time
    if a.days is None:
        a.days = 2.0 if a.live else 1.0
    if a.speed is None:
        a.speed = 1.0 if a.live else 0.0
    if a.start is None:
        a.start = (datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") if a.live else "2026-06-01T13:00:00")
    return a



WITHHELD = ("training_or_level", "safe", "battery", "fix", "direction", "day_cap", "interval", "event_cap")

class Runner:
    """Collars, radio, base and the fake owner around one world (`self.world`, an `opsim.simulation.Simulation`:
    land, grass, weather, cows and the clock). `self.pasture`, `self.herd` and `self.weather` are the world's own."""

    def __init__(self, a, *, backend_factory=None, owner_factory=None):
        self.a = a
        n = a.cows
        self.t0 = int(datetime.fromisoformat(a.start).replace(tzinfo=timezone.utc).timestamp())
        seeds = np.random.SeedSequence(a.seed).spawn(5)
        herd_rng, gps_rng, owner_rng, misc_rng, key_rng = [np.random.default_rng(s) for s in seeds]
        self.rng = misc_rng
        self.out = Path(a.out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.speed, self.paused = a.speed, False

        cow_params, given = Params(), []
        try:
            for s in a.cow:
                cow_params.set(s)
                given.append(s.partition("=")[0])
        except ValueError as e:
            sys.exit(str(e))
        pasture = dict(a.pasture_kw)
        if a.origin:
            lat, lon = (float(v) for v in a.origin.split(","))
            if not (-85 <= lat <= 85 and -180 <= lon <= 180):
                sys.exit("--origin is LAT,LON in degrees")
            pasture["origin_lat"], pasture["origin_lon"] = lat, lon
        # The one world (E1): land, grass, weather and cows, on the clock that starts at t0.
        scenario = Scenario(cows=n, cattle=a.cattle, seed=a.seed, start_unix=self.t0, pasture=pasture,
                            cow_params={name: getattr(cow_params, name) for name in given},
                            weather=list(a.weather_custom) if a.weather_custom else a.weather,
                            start_box=list(a.start_box) if a.start_box else None, response=a.cow_response)
        try:
            self.world = Simulation(scenario, rng=herd_rng)
        except (ValueError, TypeError) as e:
            sys.exit(f"ranch: {e}")
        self.pasture, self.herd, self.weather = self.world.pasture, self.world.herd, self.world.weather
        self.resumed = state.load(self.out, n, a.seed, self.pasture) if a.resume else None
        for old in ("control.json", "summary.json") + (() if self.resumed else ("metrics.jsonl", "state.npz")):
            (self.out / old).unlink(missing_ok=True)
        self.inside_s, self.fenced_s = np.zeros(n), np.zeros(n)  # per animal, for the split by kind
        self.calf_inside_s = self.calf_fenced_s = 0.0
        self.gps = GpsModel(n, gps_rng, **a.gps_kw)
        species = 0 if a.species == "sheep" else 1
        self.species = np.full(n, species)
        # Load a private copy of the firmware library, so rebuilding it can't crash a run that lasts days.
        if backend_factory is None:
            lib_src, lib_copy = Path(find_lib()).resolve(), (self.out / "libopsim.so").resolve()
            if lib_src != lib_copy:
                lib_copy.unlink(missing_ok=True)
                shutil.copy2(lib_src, lib_copy)
                os.environ["OPSIM_LIB"] = str(lib_copy)
        self.sim = NativeSim(n, a.seed, self.t0, net=0x4F50, ranch_key=key_rng.bytes(16))
        # One clock: the collars' starts at 1 s, so the world starts there too (runs before E1 kept that time).
        self.world.scenario.start_unix = self.t0 + self.sim.now_ms() // 1000
        self.sim.set_param("motion_mode", 1 if a.motion == "track" else 0)
        for s in a.set:
            name, value = s.split("=", 1)
            try:
                self.sim.set_param(name, float(value))
            except (ValueError, KeyError) as e:
                sys.exit(f"--set {s}: {e}")
        # Faults on a timeline (E3): scheduled ones, outages and drills, kept in the checkpoint. A resumed run uses the
        # saved list instead (restore_world), so a fault already past doesn't happen twice.
        self.faults = FaultBook(n)
        if not self.resumed:
            try:
                for o in a.outage:
                    start_h, hours = (float(v) for v in o.split(":"))
                    self.faults.add("base_off", None, self.t0 + int(start_h * 3600), self.t0 + int((start_h + hours) * 3600))
                for f in a.fault:
                    self.faults.parse(f, self.t0)
            except (ValueError, IndexError) as e:
                sys.exit(f"--fault/--outage: {e}")
        self._pulse_broken = np.zeros(n, dtype=bool)  # what the collars' pulse boards were last told
        self.drill_reset = np.zeros(a.cows, dtype=bool)
        self.applied_drills = deque(maxlen=50)  # [sandbox drill id, what it did], kept in the checkpoint
        self.base_down = False
        # F3: a resumed run restarts the collars (their RAM isn't saved). Keep the base deaf until they have a GPS fix
        # (cold start ~32 s), so the app keeps their last real report instead of a burst of "no fix" boot reports.
        self.warmup_left = WARMUP_S if self.resumed else 0
        # Collar ids by cow: 1000 + her index, until a spare replaces a dead one (sandbox drill, O59). Kept in the
        # checkpoint with which collars are dead, so a restart keeps the spare and the dead one stays dead.
        saved = self.resumed["meta"] if self.resumed else {}
        self.ids = [int(v) for v in saved.get("ids", [1000 + i for i in range(n)])]
        self.dead = np.zeros(n, dtype=bool)
        self.dead[saved.get("dead", [])] = True
        ids = self.ids
        for i, cid in enumerate(ids):
            if self.resumed:
                self.sim.nv_import(i, self.resumed[f"nv{i}"].tobytes())
            self.sim.collar_init(i, cid, species, 6800 if species == 0 else 15000)
            if self.resumed and "batteries" in self.resumed:
                self.sim.battery_import(i, self.resumed["batteries"][i])
        for i in np.flatnonzero(self.dead):
            self.sim.collar_kill(int(i))
        if self.resumed and "batteries" not in self.resumed:
            print("checkpoint predates physical battery state: batteries start at configured soc0 this once", flush=True)
        self.panel = misc_rng.uniform(0.5, 1.2, n)  # mounting angle / dirt per collar (INF)
        # Collars are parts fitted to cows (E2). One that falls off lies where it fell: its GPS stays there, it feels no
        # movement, and its cues reach no one. Collar i belongs to cow i; `dropped[i]` is where it lies (NaN: on her).
        self.dropped = np.full((n, 2), np.nan)
        self.off_cow_cues = 0

        self.book = FenceBook()
        if backend_factory is not None:
            self.port = None
            self.backend = backend_factory(self.sim, self.pasture, ids, self.book, self.now)
        elif a.base_port is None:
            self.port = None
            self.backend = SimBackend(self.sim, self.pasture, ids, self.book, self.now)
        else:
            self.port = RadioPort(a.base_host, a.base_port)
            engine = EngineClient(a.engine, os.environ.get("OP_PASSWORD", "")) if a.engine else None
            self.backend = BridgeBackend(self.sim, self.pasture, ids, self.book, self.now, self.port, engine)
            print(f"base radio on tcp://{a.base_host}:{self.port.port}", flush=True)
        if self.resumed:
            state.restore_world(self, self.resumed)
        self.data = DataLog(self.out, n, a.track_s, append=bool(self.resumed))
        self.backend.on_event = lambda rx, i, e: self.data.row(
            "events", [rx - self.t0, e.time_s - self.t0 if e.time_s else "", i, e.name, e.value, e.seq])
        cfg = Config(1, a.audio_scale, a.level, int(a.training), a.report_min, 5)
        if errs := cfg.validate():
            sys.exit("; ".join(errs))
        if cfg != Config(1) and not self.resumed:
            self.backend.send_config(cfg)
        self.owner = (owner_factory or PLANS[a.plan])(self.pasture, owner_rng, move_days=a.move_days, edits_per_week=a.edits_per_week,
                                   size=a.size, zone_w=a.zone_w, shift_m=a.shift_m, fence_y=a.fence_y)
        self.hourly_warnings: list[int] = []
        self.last_audio = 0
        # Every start, resumed too: the engine keeps only the first, so an existing ranch gets its troughs once.
        p = self.pasture
        self.backend.mark_water([p.to_lonlat(x, y) for x, y in p.waters],
                                land=[p.to_lonlat(x, y) for x, y in ((p.x_min, p.y_min), (p.x_max, p.y_min),
                                                                     (p.x_max, p.y_max), (p.x_min, p.y_max))])
        if self.resumed:  # the fence is already on the collars (and in the engine): carry on where the owner was
            saved = self.resumed["meta"].get("owner")
            newest = max(self.book.by_version.values(), key=lambda f: f.created_at, default=None)
            if saved is not None:
                self.owner.load_state(saved)
            elif newest is not None:
                self.owner.guess_state(newest.rings_local, newest.created_at, self.now())
            else:
                self.owner.next_move = self.now() + a.move_days * 86400
            # A live run restarts its clock at the real time: one that ran faster than real time comes back earlier
            # than it left, so a saved move could lie days ahead. Never wait more than one move for it.
            if self.owner.next_move is not None:
                self.owner.next_move = min(self.owner.next_move, self.now() + a.move_days * 86400)
        else:
            self.owner.initial(self.now(), self.backend.submit)
            if a.grazed_inside < 1:
                graze_inside(self.pasture, self.owner.rings(), a.grazed_inside)
        self.metrics = Metrics(n, self.species, a.audio_scale, str(self.out / "metrics.jsonl"), not a.keep_going)
        self.stop = False
        self.mark = None  # the day's starting totals, read after the first step: a resumed run's collars start with a past

    def now(self) -> int:
        """The world's clock. The collars' own clock (`self.sim.now_ms()`) is stepped alongside it, second for second."""
        return self.world.now

    def use_map_water(self):
        """Troughs drawn on the map join the scenario's own; removing a drawn mark removes its trough."""
        drawn = self.backend.map_water
        if drawn is None or drawn == getattr(self, "_map_water", None):
            return
        self._map_water = drawn
        p = self.pasture
        if not hasattr(self, "_own_water"):
            self._own_water = tuple(p.more_water)
        troughs = [tuple(p.water), *self._own_water]
        for lon, lat in drawn:
            x, y = p.to_local(lat, lon)
            if p.on_land(x, y) and all(math.hypot(x - tx, y - ty) > 10 for tx, ty in troughs):
                troughs.append((x, y))
        p.more_water = tuple(troughs[1:])

    DRILL_S = {"base_off": 1800, "gps_off": 3600, "pulse_fault": 7200, "muddy_panel": 3 * 86400, "failing_battery": None}

    @property
    def fitted(self) -> np.ndarray:
        return np.isnan(self.dropped[:, 0])

    def take_off(self, i: int):
        """The collar comes off cow i (a broken strap, or taken off for the trailer) and lies where she was."""
        self.dropped[i] = (self.herd.x[i], self.herd.y[i])

    def fit(self, i: int):
        """The collar goes back on cow i, wherever she is now."""
        self.dropped[i] = np.nan

    def fit_spare(self, i: int, new_id: int):
        """A fresh collar (new id, blank flash, full battery, no fence yet) replaces cow i's. The old one leaves the
        ranch: its faults go with it, and it never reports again. The engine first sees the spare as a new blank
        collar; the rancher's "Put a spare collar on her" moves her record to it (server/engine/swap.py)."""
        now = self.now()
        self.faults.items = [f for f in self.faults.items if f.collar != i]
        self.drill_reset[i] = False
        self.dead[i] = False
        self.dropped[i] = np.nan
        self.ids[i] = new_id
        self.sim.collar_init(i, new_id, int(self.species[i]), 6800 if self.species[i] == 0 else 15000)
        self.sim.inject(i, 0)  # a new pulse board
        self._pulse_broken[i] = False
        self.backend.refit(i, new_id, now)

    def drill(self, kind: str, collar: int | None = None) -> str:
        """A fault on purpose, from now (F4, sandbox "Break something"). Collar drills hit `collar` (an index) or a
        random one. Returns what happened, for the app. Timed ones go on the fault timeline (E3), which the checkpoint
        keeps, so a restart doesn't end them."""
        i = int(self.rng.integers(self.a.cows)) if collar is None else collar
        if not 0 <= i < self.a.cows:
            raise IndexError(f"no collar {collar}")
        now = self.now()
        if kind in self.DRILL_S:
            span = self.DRILL_S[kind]
            self.faults.add(kind, None if kind == "base_off" else i, now, None if span is None else now + span)
            return {"base_off": "base radio unplugged for 30 min", "gps_off": f"#{self.ids[i]}: GPS blocked for 1 h",
                    "pulse_fault": f"#{self.ids[i]}: pulse board broken for 2 h",
                    "muddy_panel": f"#{self.ids[i]}: solar panel covered in mud (3 days, till rain washes it)",
                    "failing_battery": f"#{self.ids[i]}: battery starting to fail (it leaks a little more each day)"}[kind]
        if kind == "reset":
            self.drill_reset[i] = True
            return f"#{self.ids[i]}: restart scheduled for the next simulator step"
        if kind == "collar_off":  # E2: lies in the grass until refitted; the app should notice it stopped moving
            if collar is None and self.fitted.any():
                i = int(self.rng.choice(np.flatnonzero(self.fitted)))
            if not self.fitted[i]:  # already in the grass: it stays where it fell
                return f"#{self.ids[i]}: that collar is already off"
            self.take_off(i)
            return f"#{self.ids[i]}: collar came off (strap broke); she walks on without it"
        if kind == "refit":
            if collar is None and not self.fitted.all():
                i = int(np.flatnonzero(~self.fitted)[0])
            if self.fitted[i]:
                return f"#{self.ids[i]}: already on her cow"
            self.fit(i)
            return f"#{self.ids[i]}: collar back on"
        if kind == "dead":  # O59: water in it, or a cracked board; it stops for good and a spare must go on
            if collar is None and (~self.dead).any():
                i = int(self.rng.choice(np.flatnonzero(~self.dead)))
            if self.dead[i]:
                return f"#{self.ids[i]}: that collar is already dead"
            self.dead[i] = True
            self.sim.collar_kill(i)
            return f"#{self.ids[i]}: collar died; it won't report again"
        if kind == "spare":  # O59: a new collar from the shelf goes on this cow; the old one goes in the truck
            if collar is None:
                if not self.dead.any():
                    return "No dead collar to replace: kill one first (Collar dies)"
                i = int(np.flatnonzero(self.dead)[0])
            if not self.dead[i]:  # Codex #77: the drill is recovery from a dead collar, not swapping a working one
                return f"#{self.ids[i]} is still working: a spare replaces a dead collar (Collar dies first)"
            old, new = self.ids[i], max(self.ids) + 1
            self.fit_spare(i, new)
            return f"#{old} came off; spare collar #{new} is on her now. Find #{new} under Put a spare collar on her"
        raise ValueError(kind)

    def collar_truth(self) -> dict:
        """E4: what each collar is really doing, by collar id: cue state, sounding, battery, GPS, safe mode, the fence it
        runs, metres inside its line (- outside), faults on it, on the cow or in the grass, metres from the base. The
        simulator's truth, which the app only learns from reports."""
        o, now, on, herd = self.sim.out, self.now(), self.fitted, self.herd
        broken: dict[int, list[str]] = {}
        for kind in ("gps_off", "pulse_fault", "muddy_panel", "failing_battery"):
            for f in self.faults.active(kind, now):
                broken.setdefault(f.collar, []).append(kind)
        bx, by = self.pasture.base
        to = self.pasture.to_lonlat
        collars = {}
        leak = self.faults.leak_ma(now)
        for i in range(self.a.cows):
            x, y = (herd.x[i], herd.y[i]) if on[i] else self.dropped[i]
            cell = self.sim.battery_export(i)
            collars[str(self.ids[i])] = {
                "state": int(o["state"][i]), "sound": bool(o["buzzer_hz"][i] > 0), "battery": round(100 * cell[0]),
                "power": {"used_mah": round(cell[1], 2), "solar_mah": round(cell[2], 2),
                          "leak_ma": round(float(leak[i]), 2)},
                "gps": bool(o["gnss_on"][i]), "safe": bool(o["safe"][i]), "fence": int(o["fence_version"][i]),
                "margin_m": round(float(o["margin_m"][i])), "faults": broken.get(i, []) + (["dead"] if self.dead[i] else []),
                "on_cow": bool(on[i]),
                "base_m": round(math.hypot(x - bx, y - by)), "warnings": int(o["audio_cues"][i]), "pulses": int(o["pulses"][i]),
                "at": [round(v, 6) for v in to(x, y)]}  # where the collar really is: lon, lat
        return {"base_off": bool(self.faults.base_down(now)), "base": [round(v, 6) for v in to(bx, by)],
                "collars": collars}

    def step(self, k: int):
        herd, inp = self.herd, self.sim.inp
        env = self.world.tick()  # grass, weather and cows: one second
        on = self.fitted
        if on.all():
            cx, cy, cv, jitter = herd.x, herd.y, herd.speed, herd.head_jitter()
        else:  # a dropped collar sees the sky from the grass, standing still
            cx, cy = np.where(on, herd.x, self.dropped[:, 0]), np.where(on, herd.y, self.dropped[:, 1])
            cv, jitter = np.where(on, herd.speed, 0.0), np.where(on, herd.head_jitter(), 0.0)
        mx, my, hdop, sats, speed, course, valid = self.gps.sample(cx, cy, cv, herd.h, DT, jitter, herd.gps_penalty())
        inp["lat_e7"], inp["lon_e7"] = self.pasture.to_latlon_e7(mx, my)
        now, faults = self.now(), self.faults.items
        if faults:  # E3: what is broken this second
            valid = valid & ~self.faults.collars("gps_off", now)
        inp["hdop"], inp["sats"], inp["valid"] = hdop, sats, valid
        inp["moving"] = herd.imu_moving() & on
        inp["speed_mps"], inp["course_deg"] = speed, course
        inp["x_m"] = cx - self.pasture.base[0]
        inp["y_m"] = cy - self.pasture.base[1]
        inp["solar_ma"] = PANEL_PEAK_MA * env.sun * (1.0 - 0.7 * env.cloud) * self.panel * (
            self.faults.panel_share(now) if faults else 1.0)
        inp["leak_ma"] = self.faults.leak_ma(now) if faults else 0.0
        inp["temp_c"] = env.temp_c

        if any(k == int(hh * 3600 / DT) for hh in self.a.base_reboot):
            self.sim.base_reboot()
            self.backend.base_restarted()
        if self.a.reboots_per_day:
            reset = self.rng.random(self.a.cows) < self.a.reboots_per_day * DT / 86400
            self.sim.inp["reboot"] = reset
            self.metrics.boots += reset
        self.k = k
        if self.drill_reset.any():
            self.sim.inp["reboot"] = self.sim.inp["reboot"] | self.drill_reset
            self.metrics.boots += self.drill_reset
            self.drill_reset[:] = False
        broken = self.faults.collars("pulse_fault", now) if faults else np.zeros_like(self._pulse_broken)
        for i in np.flatnonzero(broken != self._pulse_broken):  # tell a pulse board when it breaks or is mended
            # 3: a stuck charger switch, which the collar's idle checks catch at once (fault, pulse off). A dead SCR
            # (1) is only found on the next pulse, so a drill on a calm cow showed nothing (audit 2026-12-02 #3).
            self.sim.inject(int(i), 3 if broken[i] else 0)
        self._pulse_broken = broken
        if faults and k % 3600 == 0:
            self.faults.prune(now)
        if self.warmup_left > 0:  # done early once every collar is out of safe mode (has a fix and a fence)
            ready = WARMUP_S - self.warmup_left >= 30 and not (self.sim.out["safe"] != 0).any()
            self.warmup_left = 0 if ready else self.warmup_left - 1
        down = (faults and self.faults.base_down(now)) or self.warmup_left > 0
        if down != self.base_down:
            self.base_down = down
            self.sim.set_param("base_down", down)
        self.sim.step(int(DT * 1000))
        if self.mark is None:
            self.mark = self._totals()
        self.backend.poll()
        self.use_map_water()
        o = self.sim.out
        for p in self.sim.pulses():
            i = p.collar
            if not on[i]:  # into the grass: no cow felt it, and her truth says nothing about the collar
                self.off_cow_cues += 1
                continue
            self.metrics.on_pulse(p, p.t_ms / 1000.0, herd, o)
            heading_in = (math.cos(herd.h[i]) * o["out_x"][i] + math.sin(herd.h[i]) * o["out_y"][i]) * herd.speed[i] < 0
            self.data.row("pulses", [f"{p.t_ms / 1000.0:.2f}", i, p.commanded, f"{p.energy_j:.4f}", p.audio_ms, p.state,
                                     p.zone, p.event_id, f"{herd.x[i]:.1f}", f"{herd.y[i]:.1f}", f"{herd.speed[i]:.2f}",
                                     int(herd.truly_standing()[i]), int(heading_in)])
            herd.feel_pulse(p.collar)
        herd.hear_audio((o["buzzer_hz"] > 0) & on, self.a.audio_scale)
        self.data.track(k, o, herd, mx, my, valid)
        if k % 60 == 0:
            self.data.flush()
        versions = o["fence_version"]
        inside = self.book.inside(versions, herd.x, herd.y)
        self.metrics.on_step(DT, inside, o["state"], versions > 0)
        self.inside_s += inside * (versions > 0) * DT
        self.fenced_s += (versions > 0) * DT
        calves = herd.calves
        if calves.m and k % 10 == 0:  # no collars: judged against the fence their mothers run
            theirs = versions[calves.dam]
            self.calf_inside_s += float(self.book.inside(theirs, calves.x, calves.y)[theirs > 0].sum()) * 10 * DT
            self.calf_fenced_s += float((theirs > 0).sum()) * 10 * DT
        # Out with no warning: really past the line while the collar is idle and silent.
        self.metrics.silent_out_s += float(((~inside) & (versions > 0) & (o["state"] == 0) & (o["buzzer_hz"] == 0)).sum()) * DT
        if k % 60 == 0:
            self.owner.tick(self.now(), herd.x, self.backend.submit)

    def by_kind(self, days: float) -> dict:
        o, out = self.sim.out, {}
        for k, name in enumerate(CATTLE):
            m = self.herd.kind == k
            if m.any():
                out[name] = {"head": int(m.sum()),
                             "containment": round(float(self.inside_s[m].sum() / max(self.fenced_s[m].sum(), 1)), 5),
                             "audio_per_cow_day": round(float(o["audio_cues"][m].mean()) / days, 2),
                             "pulses_per_cow_day": round(float(o["pulses"][m].mean()) / days, 3)}
        if self.herd.calves.m:
            out["calves"] = {"head": self.herd.calves.m, "collared": False,
                             "containment": round(self.calf_inside_s / max(self.calf_fenced_s, 1), 5)}
        return out

    def _totals(self) -> dict:
        o = self.sim.out
        return {"pulses": int(o["pulses"].sum()), "audio": int(o["audio_cues"].sum()),
                "mah_used": float(o["mah_used"].sum()), "mah_solar": float(o["mah_solar"].sum()),
                "escapes": self.metrics.escapes if hasattr(self, "metrics") else 0}

    def snapshot(self, sim_s: float, wall_s: float) -> dict:
        o, m = self.sim.out, self.metrics
        return {
            "sim_h": round(sim_s / 3600, 2), "wall_s": round(wall_s, 1),
            "containment": round(m.containment(), 4), "pulses": m.pulses, "audio_cues": int(o["audio_cues"].sum()),
            "escapes": m.escapes, "violations": len(m.violations),
            "soc_min": round(float(o["soc"].min()), 3), "soc_mean": round(float(o["soc"].mean()), 3),
            "fence": self.backend.version, "on_latest": int((o["fence_version"] == self.backend.version).sum()),
            "safe": int((o["safe"] != 0).sum()), "stim_faults": int(o["stim_faults"].sum()),
            "misfires": int(o["misfires"].sum()), "events_dropped": int(o["events_dropped"].sum()),
            # Due pulses not given, by the first gate that blocked them (op::Withheld, proportionality review P4).
            "withheld": dict(zip(WITHHELD, (int(x) for x in o["withheld"].sum(axis=0)))),
        }

    def hour_line(self, k: int, wall_s: float) -> dict:
        """The hourly log line (#99 Q6): collars and fence, plus what the herd did and why, for pulling later."""
        sim_s = k * DT
        snap = self.snapshot(sim_s, wall_s)
        h, o = self.herd, self.sim.out
        audio = int(o["audio_cues"].sum())
        pulses = self.metrics.pulses
        last = getattr(self, "_hour_mark", (audio, pulses))
        self._hour_mark = (audio, pulses)
        env = self.weather.sample(self.now())
        snap |= {
            "t": int(self.now()),
            "hour_audio": audio - last[0], "hour_pulses": pulses - last[1],
            "doing": dict(Counter(ACTIVITIES[int(i)] for i in h.activity)),
            "why": dict(Counter(WHY[int(i)] for i in h.why).most_common(6)),
            "thirst_l": round(float(h.water_owed.mean()), 1), "hunger_kg": round(float(h.owed.mean()), 2),
            "heat": round(float(h.heat.mean()), 2),
            "spread_m": round(float(np.hypot(h.x - h.cx, h.y - h.cy).mean()), 1),
            "troughs": len(self.pasture.waters),
        }
        if env is not None:
            snap["temp_c"] = round(env.temp_c, 1)
        return snap

    def day_line(self, day: int, sim_s: float) -> dict:
        m, n = self.metrics, self.a.cows
        now = self._totals()
        d = {k: now[k] - (self.mark or now)[k] for k in now}  # no mark: stopped before the first step
        self.mark = now
        frac = sim_s / 86400 - (day - 1)  # the last day may be partial
        per = n * frac
        line = {"day": day, "days_covered": round(frac, 3),
                "containment": round(m.day_inside / m.day_cow_s, 4) if m.day_cow_s else None,
                "audio_per_cow_day": round(d["audio"] / per, 2), "pulses_per_cow_day": round(d["pulses"] / per, 2),
                "escapes": d["escapes"], "mah_used_per_cow_day": round(d["mah_used"] / per, 1),
                "mah_solar_per_cow_day": round(d["mah_solar"] / per, 1)}
        m.day_inside = m.day_cow_s = 0.0
        m.daily.append(line)
        m.emit({"daily": line})
        return line

    def read_control(self):
        try:
            c = json.loads((self.out / "control.json").read_text())
        except (OSError, ValueError):
            return
        self.speed = float(c.get("speed", self.speed))
        self.paused = bool(c.get("paused", False))
        self.stop = self.stop or bool(c.get("stop", False))

    def fence_request(self):
        """A fence change from the web page (<out>/fence_request.json), handled like an owner using the app."""
        path = self.out / "fence_request.json"
        try:
            req = json.loads(path.read_text())
        except (OSError, ValueError):
            return
        path.unlink(missing_ok=True)
        from shapely import affinity
        from shapely.geometry import Polygon
        from .scenario import circle, l_shape, rect, triangle
        p = self.pasture
        cur = self.book.by_version.get(self.backend.version)
        rings = [list(r) for r in cur.rings_local] if cur else [rect(5, 5, 300, 395)]
        zone_w = float(req.get("zone_w") or (cur and getattr(cur, "zone_w", None)) or self.a.zone_w)
        act = req.get("action")
        poly = Polygon(rings[0])
        if act in ("grow", "shrink"):
            f = 1.1 if act == "grow" else 1 / 1.1
            rings = [list(affinity.scale(Polygon(r), f, f, origin=poly.centroid).exterior.coords)[:-1] for r in rings[:1]] + rings[1:]
        elif act == "move":
            dx, dy = float(req.get("dx", 0)), float(req.get("dy", 0))
            rings = [[(x + dx, y + dy) for x, y in r] for r in rings]
        elif act == "shape":
            x0, y0, x1, y1 = poly.bounds
            kind = req.get("shape")
            if kind == "rectangle":
                rings[0] = rect(x0, y0, x1, y1)
            elif kind == "L":
                rings[0] = l_shape(x0, y0, x1, y1)
            elif kind == "circle":
                rings[0] = circle((x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) / 2)
            elif kind == "triangle":
                rings[0] = triangle(x0, y0, x1, y1)
        elif act == "exclusion":
            x, y, s = float(req["x"]), float(req["y"]), float(req.get("size", 50)) / 2
            rings.append(rect(x - s, y - s, x + s, y + s))
        elif act == "clear_exclusions":
            rings = rings[:1]
        elif act == "draw":
            rings = [[(float(x), float(y)) for x, y in req["points"]]] + rings[1:]
        else:
            return
        # Keep it inside the real perimeter fence and valid.
        rings[0] = [(min(max(x, p.x_min + 3), p.x_max - 3), min(max(y, p.y_min + 3), p.y_max - 3)) for x, y in rings[0]]
        rings = [[(round(x, 1), round(y, 1)) for x, y in r] for r in rings if len(r) >= 3][:9]
        if not rings or not Polygon(rings[0]).is_valid or Polygon(rings[0]).area < 400:
            self.owner.log.append({"t": self.now(), "action": f"page: {act} rejected (bad shape)"})
            return
        zone_w = min(max(zone_w, 5.0), 50.0)
        v = self.backend.submit(rings, zone_w, self.now() + int(req.get("delay_s", 0)))
        self.owner.log.append({"t": self.now(), "action": f"page: {act}", "version": v})

    def write_json(self, name: str, data: dict):
        tmp = self.out / (name + ".tmp")
        tmp.write_text(json.dumps(data, separators=(",", ":"), default=float))
        os.replace(tmp, self.out / name)  # a reader never sees half a file

    def write_live(self, sim_s: float, wall_s: float, done: bool = False):
        o, h, p = self.sim.out, self.herd, self.pasture
        now = self.now()
        cows = [[round(float(h.x[i]), 1), round(float(h.y[i]), 1), round(float(h.h[i]), 2), int(o["state"][i]),
                 int(o["fence_version"][i]), int(o["buzzer_hz"][i]), round(100 * float(o["soc"][i])),
                 int(o["audio_cues"][i]), int(o["pulses"][i]), round(float(o["margin_m"][i])), int(h.activity[i])]
                for i in range(self.a.cows)]
        versions = [v for v, f in self.book.by_version.items() if f.active_from <= now]
        current = max(versions, default=0)
        fences = [{"version": v, "pending": v > current, "rings": f.rings_local}
                  for v, f in self.book.by_version.items() if v >= current]
        st = self.sim.stats()
        env = self.weather.sample(now)
        c = h.calves
        self.write_json("live.json", {
            "kinds": h.kind.tolist(),
            "calves": [[round(float(c.x[i]), 1), round(float(c.y[i]), 1), round(float(c.h[i]), 2), int(c.activity[i]),
                        int(c.dam[i])] for i in range(c.m)],
            "weather": {"temp_c": round(env.temp_c), "wind_mps": round(env.wind_mps), "rain": env.raining,
                        "night": env.night},
            "wall": time.time(), "done": done, "paused": self.paused, "speed": self.speed, "days": self.a.days,
            "local_unix": now + p.origin_lon * 240,  # solar time at the pasture
            "pasture": {"width": p.width, "height": p.height, "margin": p.margin_used, "water": p.water, "waters": p.waters.tolist(), "shade": p.shade},
            "fences": fences, "cows": cows, "zone_w": self.a.zone_w,
            "hourly": self.hourly_warnings[-96:], "hour_now": len(self.hourly_warnings),
            "changes_h": [round((f.active_from - self.t0) / 3600, 2) for v, f in self.book.by_version.items() if v > 1],
            "log": [{"h": round((e["t"] - self.t0) / 3600, 1), "what": e["action"]} for e in self.owner.log[-8:]], "operator": self.backend.fence_state(),
            "silence_s": self.backend.reporting()["longest_silence_s"]["worst_collar"], "stats": self.snapshot(sim_s, wall_s),
            "lost_pct": round(100 * (1 - st["up_rx_ok"] / st["up_tx"]), 1) if st["up_tx"] else 0.0,
            "radio": {k: st[k] for k in ("up_tx", "up_rx_ok", "up_lost_collision", "up_lost_base_busy", "up_lost_range",
                                         "down_rx_ok", "down_lost_closed", "down_lost_range",
                                         "down_lost_collision", "down_lost_busy")}})

    def run(self) -> int:
        a, m = self.a, self.metrics
        steps = int(a.days * 86400 / DT)
        t_wall = time.monotonic()
        anchor = (t_wall, 0.0, self.speed)  # wall, sim time and speed the pacing counts from
        next_ui = 0.0
        next_save = SAVE_EVERY_S
        k = 0
        if self.port:
            deadline = t_wall + a.wait_base
            while not self.port.conn and time.monotonic() < deadline and not self.stop:
                self.port.accept()
                self.write_live(0.0, time.monotonic() - t_wall)
                time.sleep(0.2)
            anchor = (time.monotonic(), 0.0, self.speed)
        while k < steps and not self.stop:
            wall = time.monotonic()
            sim_s = k * DT
            if wall >= next_ui:
                next_ui = wall + 0.5
                self.read_control()
                self.fence_request()
                self.write_live(sim_s, wall - t_wall)
            if self.paused:
                anchor = (wall, sim_s, self.speed)
                if self.port:
                    self.backend.poll()
                time.sleep(0.2)
                continue
            if self.speed != anchor[2]:
                anchor = (wall, sim_s, self.speed)
            if self.speed > 0:
                ahead = (sim_s - anchor[1]) / self.speed - (wall - anchor[0])
                if ahead > 0:
                    if self.port:  # hand the Pi's replies to the radio while the sim waits, as a live link would
                        self.backend.poll()
                        time.sleep(min(ahead, 0.02))
                    else:
                        time.sleep(min(ahead, 0.2))
                    continue
            self.step(k)
            k += 1
            sim_s = k * DT
            if m.violations and m.stop_on_violation:
                break
            if sim_s >= next_save:
                next_save = sim_s + SAVE_EVERY_S
                state.save(self)
            if k % 3600 == 0:
                audio = int(self.sim.out["audio_cues"].sum())
                self.hourly_warnings.append(audio - self.last_audio)
                self.last_audio = audio
            if k % 3600 == 0 or k == steps:
                snap = self.hour_line(k, time.monotonic() - t_wall)
                m.emit(snap)
                self.write_json("status.json", snap)
                print(json.dumps(snap), flush=True)
            if k % 86400 == 0:
                print(json.dumps(self.day_line(k // 86400, sim_s)), flush=True)
        sim_s = k * DT
        if not m.violations:
            state.save(self)
        if k % 86400:
            self.day_line(k // 86400 + 1, sim_s)
        st = self.sim.stats()
        summary = {
            "args": vars(a), "result": self.snapshot(sim_s, time.monotonic() - t_wall), "daily": m.daily,
            "violations": m.violations[:50], "soft": dict(m.soft), "radio": st,
            "channel_busy_fraction": round((st["airtime_ms_up"] + st["airtime_ms_down"]) / (sim_s * 1000), 4) if sim_s else 0.0,
            "fences": self.backend.delivery(), "owner": self.owner.log,
            "fence_state": self.backend.fence_state(),
            "relearn": relearn(self.hourly_warnings, [(f.active_from - self.t0) / 3600 for v, f in self.book.by_version.items()
                                                       if v > 1], a.cows),
            "hourly_warnings": self.hourly_warnings, "reporting": self.backend.reporting(),
            "warnings_by_purpose": {name: int(c) for name, c in zip(PURPOSES, self.herd.warned_why)},
            "by_kind": self.by_kind(sim_s / 86400),
            "uplinks_received": self.backend.uplinks, "events_received": dict(self.backend.events),
            "pulse_energy_j_max": max(m.energies, default=0.0),
            "decision": {"pulse_per_warning": round(m.pulses / max(int(self.sim.out["audio_cues"].sum()), 1), 4),
                         "audio_per_cow_day": round(int(self.sim.out["audio_cues"].sum()) / (a.cows * sim_s / 86400), 2),
                         "pulses_per_cow_day": round(m.pulses / (a.cows * sim_s / 86400), 3),
                         "silent_out_min_per_cow_day": round(m.silent_out_s / 60 / (a.cows * sim_s / 86400), 2),
                         "pulse_on_cow_heading_in": m.soft.get("pulse_while_truly_heading_in", 0),
                         "escapes": m.escapes, "containment": round(m.containment(), 5),
                         "safety_violations": len(m.violations)},
        }
        (self.out / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
        self.data.flush()
        self.write_live(sim_s, time.monotonic() - t_wall, done=True)
        if self.port:
            self.port.close()
        print(f"done: {sim_s / 3600:.1f} sim h, {len(m.violations)} safety violations -> {self.out}/summary.json")
        return 2 if m.violations else 0


def main(argv=None):
    r = Runner(parse_args(argv))

    def stop(*_):  # finish the step and write the summary
        r.stop = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    code = r.run()
    r.sim.close()
    sys.exit(code)


if __name__ == "__main__":
    main()
