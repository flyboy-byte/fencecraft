"""What a run keeps so it can carry on after the computer restarts: each collar's flash, the cows, the grass and the
fences that went over the air. Like a real herd: the collars and animals remember, the programs start fresh."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

from .scenario import FenceRecord

FILE = "state.npz"


def save(runner):
    sim, herd, book = runner.sim, runner.herd, runner.book
    data = {f"nv{i}": np.frombuffer(sim.nv_export(i), dtype=np.uint8) for i in range(herd.n)}
    data["batteries"] = np.array([sim.battery_export(i) for i in range(herd.n)], dtype=np.float64)
    data |= runner.world.arrays()  # the same grass and cow keys a Simulation checkpoint holds
    meta = {"cows": herd.n, "seed": runner.a.seed, "origin": [runner.pasture.origin_lat, runner.pasture.origin_lon], "version": runner.backend.version,
            "fences": [[f.version, f.rings_local, f.active_from, f.created_at] for f in book.by_version.values()],
            "owner": runner.owner.save_state(),
            "faults": runner.faults.save(),  # E3: the fault timeline, drills included
            "applied_drills": list(getattr(runner, "applied_drills", [])),  # sandbox drill ids, so a retry is once
            "reset_drills_pending": np.flatnonzero(runner.drill_reset).tolist(),
            "ids": [int(v) for v in runner.ids], "dead": np.flatnonzero(runner.dead).tolist(),  # O59 spares
            "collars_off": {str(i): [float(x), float(y)] for i, (x, y) in enumerate(runner.dropped) if x == x},
            # The world's settings and clock (E1), so a viewer can open this same world: Simulation.from_ranch().
            # Resolved: troughs drawn on the map and other edits made while running come back too (Codex audit E1).
            "world": {"scenario": runner.world.resolved_scenario(), "elapsed_s": runner.world.elapsed_s,
                      "weather_hash": runner.weather.trace_hash,
                      "own_water": [list(w) for w in getattr(runner, "_own_water", runner.pasture.more_water)]}}
    data["meta"] = np.frombuffer(json.dumps(meta, default=float).encode(), dtype=np.uint8)
    tmp = runner.out / (FILE + ".tmp")
    with open(tmp, "wb") as f:
        np.savez(f, **data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, runner.out / FILE)


def load(out: Path, cows: int, seed: int, pasture) -> dict | None:
    path = out / FILE
    if not path.exists():
        return None
    with np.load(path) as z:
        data = {k: z[k] for k in z.files}
    data["meta"] = json.loads(data["meta"].tobytes())
    if data["meta"]["cows"] != cows or data["meta"]["seed"] != seed:
        raise SystemExit(f"{path} is from a run with {data['meta']['cows']} cows, seed {data['meta']['seed']}: "
                         "use the same, or another --out")
    if data["meta"].get("origin") != [pasture.origin_lat, pasture.origin_lon]:
        raise SystemExit(f"{path} is from a pasture somewhere else, and its collars hold fences for that place: "
                         "use the same --origin, or another --out")
    return data


def restore_world(runner, data: dict):
    meta = data["meta"]
    world = meta.get("world") or {}
    if "own_water" in world:  # the scenario's own troughs, so a mark deleted later still takes its trough away
        runner._own_water = tuple(tuple(w) for w in world["own_water"])
    if world.get("weather_hash") and world["weather_hash"] != runner.weather.trace_hash:
        print(f"weather trace changed since this run was saved ({world['weather_hash']} -> {runner.weather.trace_hash}): "
              "the run carries on with the file as it is now")
    if "pasture" in world.get("scenario", {}):
        runner.world.use_parts(world["scenario"]["pasture"])
    if not runner.world.restore(data):
        print("saved by an older cow model: the cows stay where they were, everything else about them starts fresh")
    for version, rings, active_from, created in meta["fences"]:
        rings = [[tuple(p) for p in ring] for ring in rings]
        runner.book.add(FenceRecord(version, rings, active_from, created))
        runner.backend.fences[version] = {"created": created, "active_from": active_from, "acks": {}}
    runner.backend.version = meta["version"]
    runner.faults.load(meta.get("faults", []))
    runner.applied_drills.extend(meta.get("applied_drills", []))
    for i in meta.get("reset_drills_pending", []):
        runner.drill_reset[i] = True
    for i, xy in meta.get("collars_off", {}).items():  # E2: a dropped collar is still in the grass after a restart
        runner.dropped[int(i)] = xy
