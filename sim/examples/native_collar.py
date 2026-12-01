"""Optional Fencecraft adapter: the independent world drives real host-built collar firmware.

Run from a full repository installation (not required by the standalone NumPy-only package):
    .venv/bin/python sim/examples/native_collar.py --seconds 1800

Uses ideal true-position GPS fixes to keep this example small. The production Fencecraft runner additionally
models GPS error, power, radio faults and its backend. Only firmware audio/pulse outputs enter the cow model.
"""

from __future__ import annotations

import argparse
import json

import numpy as np

from opsim.backend import SimBackend
from opsim.native import NativeSim
from opsim.scenario import FenceBook, rect
from opsim.simulation import Scenario, Simulation


def run(seconds=1800):
    world = Simulation(Scenario(cows=6, cattle="mixed", seed=2))
    herd, p = world.herd, world.pasture
    native = NativeSim(herd.n, 2, world.now, net=0x4F50, ranch_key=bytes(range(16)))
    try:
        ids = [1000 + i for i in range(herd.n)]
        for i, cid in enumerate(ids):
            native.collar_init(i, cid, 1, 10000)
        backend = SimBackend(native, p, ids, FenceBook(), lambda: world.now)
        backend.submit([rect(5, 5, 305, 395)], 15, world.now)
        pulses = 0
        for _ in range(seconds):
            world.step()
            inp = native.inp
            inp["lat_e7"], inp["lon_e7"] = p.to_latlon_e7(herd.x, herd.y)
            inp["hdop"], inp["sats"], inp["valid"] = 0.9, 10, True
            inp["moving"] = herd.imu_moving()
            inp["speed_mps"] = herd.speed
            inp["course_deg"] = (90 - np.degrees(herd.h)) % 360
            inp["x_m"], inp["y_m"] = herd.x - p.base[0], herd.y - p.base[1]
            inp["temp_c"] = world.weather.sample(world.now).temp_c
            native.step(1000)
            backend.poll()
            for pulse in native.pulses():
                world.pulse(int(pulse.collar))
                pulses += 1
            world.audio(np.flatnonzero(native.out["buzzer_hz"] > 0).tolist())
        return {
            "elapsed_s": world.elapsed_s,
            "collars": herd.n,
            "calves": herd.calves.m,
            "reporting": len(backend.status),
            "running_fence": native.out["fence_version"].tolist(),
            "pulses": pulses,
            "world": world.observe(),
        }
    finally:
        native.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=1800)
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error("seconds must be positive")
    result = run(args.seconds)
    print(json.dumps({k: v for k, v in result.items() if k != "world"}, default=int))
