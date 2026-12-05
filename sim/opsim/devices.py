"""The collar boundary (F14 gate 1, Codex #58 F1): one world, any collar firmware behind the same few calls.

A bank of collars takes a sensor sample per collar per second (units named: `opencollar.Fix`, plus the motion an
IMU would feel) and returns actuator events. The world loop, `drive()`, passes those events to the cows as audio or a
pulse and nothing else: firmware never sets a position, path or destination (#97). Fences go to a bank in world
metres; how they reach the collar is the bank's own business, and each says so.

Banks:
- `FencecraftBank`: our firmware (libopsim) over our simulated radio and base, exactly as `sim/examples/native_collar.py`.
- `OpenCollarBank` (opsim.opencollar): their core, unchanged. Fences are signed boundary commands given straight to
  each core ("host injection": no radio; their transport isn't simulated). A beep is one timed sound.

`opsim.run.Runner`, the full ranch, still builds our bank directly: it needs our radio, base and engine, which only
our firmware speaks. A bank without the "radio" capability runs here, in the world loop.

The audio mapping in `drive()` is mechanical and uncalibrated (Codex #58 F2): an OpenCollar beep (300 ms) counts as
the cow hearing audio that second. Comparing how cows respond to the two collars needs that modelled first (gate 4).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np

from .opencollar import Fix

GPS_ACCURACY_M = 2.0  # the ideal fixes drive() gives: declared, not from the GPS model
GPS_HDOP = 0.9        # what our firmware takes instead of an accuracy (it is dimensionless)


@dataclass(frozen=True)
class Sample:
    fix: Fix
    moving: bool
    speed_mps: float
    course_deg: float


@dataclass(frozen=True)
class Actuation:
    collar: int
    kind: str          # "audio" or "pulse"
    detail: str = ""   # the firmware's own name for it ("warn", "outside", a buzzer frequency...)
    freq_hz: int = 0
    volume: int = 0
    duration_ms: int = 0


@dataclass
class FencecraftBank:
    """Our firmware: libopsim's collars, a simulated base and radio (SimBackend)."""
    n: int
    seed: int
    t0: int
    pasture: object
    capabilities: frozenset = frozenset({"gnss_hdop", "imu", "continuous_audio", "pulse", "radio", "flash"})
    _sim: object = field(default=None, repr=False)

    def __post_init__(self):
        from .backend import SimBackend
        from .native import NativeSim
        from .scenario import FenceBook
        self._sim = NativeSim(self.n, self.seed, self.t0, net=0x4F50, ranch_key=bytes(range(16)))
        self.ids = [1000 + i for i in range(self.n)]
        for i, cid in enumerate(self.ids):
            self._sim.collar_init(i, cid, 1, 10000)
        self._now = self.t0
        self.backend = SimBackend(self._sim, self.pasture, self.ids, FenceBook(), lambda: self._now)

    def set_fence(self, rings: list, zone_m: float, effective_at: int | None = None):
        """Over our radio, as the base sends it."""
        return self.backend.submit(rings, zone_m, self._now if effective_at is None else effective_at)

    def reboot(self, i: int):
        self._sim.inp["reboot"][i] = 1

    def step(self, now: int, samples: list[Sample]) -> list[Actuation]:
        self._now = now
        p, inp = self.pasture, self._sim.inp
        inp["lat_e7"] = [round(s.fix.lat_deg * 1e7) for s in samples]
        inp["lon_e7"] = [round(s.fix.lon_deg * 1e7) for s in samples]
        inp["hdop"], inp["sats"] = GPS_HDOP, 10
        inp["valid"] = [s.fix.valid for s in samples]
        inp["moving"] = [s.moving for s in samples]
        inp["speed_mps"] = [s.speed_mps for s in samples]
        inp["course_deg"] = [s.course_deg for s in samples]
        xy = [p.to_local(s.fix.lat_deg, s.fix.lon_deg) for s in samples]
        inp["x_m"] = [x - p.base[0] for x, _ in xy]
        inp["y_m"] = [y - p.base[1] for _, y in xy]
        self._sim.step(1000)
        self.backend.poll()
        out = [Actuation(int(q.collar), "pulse", "pulse") for q in self._sim.pulses()]
        hz = self._sim.out["buzzer_hz"]
        out += [Actuation(int(i), "audio", "buzzer", int(hz[i]), 0, 1000) for i in np.flatnonzero(hz > 0)]
        return out

    def fence_version(self, i: int) -> int:
        return int(self._sim.out["fence_version"][i])

    def close(self):
        self._sim.close()


class OpenCollarDevices:
    """OpenCollar's core as a bank for the world loop. Provisioned with their synthetic fixture key; fences are
    boundary commands signed with it and handed to each core (host injection, no transport)."""
    capabilities = frozenset({"gnss_fix", "timed_audio", "signed_commands", "flash"})

    def __init__(self, n: int, pasture, herd_id: str = "herd_FENCECRAFT_SIM"):
        from . import opencollar
        self.oc, self.pasture, self.herd_id = opencollar, pasture, herd_id
        self.vec = opencollar.vectors()
        self.bank = opencollar.OpenCollarBank(n)
        self.n, self.version = n, 0
        for i in range(n):
            self.bank.boot(i)
            reply = self.bank.provision(i, f"col_FENCECRAFT_{i:04d}", herd_id, self.vec["public_key"])
            if not (reply or "").startswith("ok "):
                raise RuntimeError(f"collar {i} refused provisioning: {reply}")

    def set_fence(self, rings: list, zone_m: float, effective_at: int | None = None) -> list[dict]:
        """One signed boundary to every collar. Rings in world metres (outer first, then holes)."""
        self.version += 1
        lonlat = [[[round(v, 7) for v in self.pasture.to_lonlat(x, y)] for x, y in ring] for ring in rings]
        cmd = {"command_id": f"bnd_sim_{self.version}", "herd_id": self.herd_id, "version": self.version,
               "boundary": lonlat[0], "warn_m": float(zone_m), "hysteresis_m": 1.0}
        if len(lonlat) > 1:
            cmd["holes"] = lonlat[1:]
        if effective_at is not None:
            from datetime import datetime, timezone
            cmd["effective_at"] = datetime.fromtimestamp(effective_at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        wire = self.oc.sign(self.vec["seed_hex"], cmd)
        return [self.bank.boundary(i, wire) for i in range(self.n)]

    def step(self, now: int, samples: list[Sample]) -> list[Actuation]:
        out = []
        for i, s in enumerate(samples):
            r = self.bank.fix(i, s.fix)
            if r and r["cue"]:
                c = r["cue"]
                out.append(Actuation(i, "audio", c.kind, c.freq_hz, c.volume, c.duration_ms))
        return out

    def fence_version(self, i: int) -> int:
        r = self.bank.last[i]
        return int(r["version"]) if r and r["fenced"] else 0

    def reboot(self, i: int):
        self.bank.boot(i)

    def close(self):
        self.bank.close()


def samples(world, uptime_ms: int) -> list[Sample]:
    """Ideal fixes at each collar's true position (accuracy GPS_ACCURACY_M), with the motion its IMU feels."""
    herd, p = world.herd, world.pasture
    lat, lon = p.to_latlon_e7(herd.x, herd.y)
    moving = herd.imu_moving()
    course = (90 - np.degrees(herd.h)) % 360
    return [Sample(Fix(float(lat[i]) / 1e7, float(lon[i]) / 1e7, GPS_ACCURACY_M, True, int(world.now), uptime_ms),
                   bool(moving[i]), float(herd.speed[i]), float(course[i])) for i in range(herd.n)]


def drive(world, bank, seconds: int, fence: tuple[list, float] | None = None) -> dict:
    """Run the world with a bank of collars. Only audio and pulses reach the cows."""
    if fence is not None:
        bank.set_fence(*fence)
    audio_s = pulses = 0
    kinds: dict[str, int] = {}
    for t in range(seconds):
        world.step()
        acts = bank.step(world.now, samples(world, (t + 1) * 1000))
        heard = sorted({a.collar for a in acts if a.kind == "audio"})
        if heard:
            world.audio(heard)
            audio_s += len(heard)
        for a in acts:
            kinds[a.detail] = kinds.get(a.detail, 0) + 1
            if a.kind == "pulse":
                world.pulse(a.collar)
                pulses += 1
    return {"seconds": seconds, "collars": bank.n, "capabilities": sorted(bank.capabilities),
            "fence_versions": [bank.fence_version(i) for i in range(bank.n)], "audio_cow_seconds": audio_s,
            "pulses": pulses, "events": kinds,
            "audio_mapping": "one beep or buzzer second = audio heard that second (uncalibrated, Codex #58 F2)"}


if __name__ == "__main__":
    import argparse

    from .scenario import rect
    from .simulation import Scenario, Simulation
    ap = argparse.ArgumentParser(description="the same world with either collar")
    ap.add_argument("--collar", choices=("fencecraft", "opencollar"), default="opencollar")
    ap.add_argument("--seconds", type=int, default=1800)
    a = ap.parse_args()
    world = Simulation(Scenario(cows=6, cattle="mixed", seed=2))
    bank = (FencecraftBank(6, 2, world.now, world.pasture) if a.collar == "fencecraft"
            else OpenCollarDevices(6, world.pasture))
    try:
        print(json.dumps(drive(world, bank, a.seconds, ([rect(5, 5, 305, 395)], 15.0))))
    finally:
        bank.close()
