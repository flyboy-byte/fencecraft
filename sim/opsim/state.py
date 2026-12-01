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
    data |= {f"herd.{k}": v for k, v in herd.save().items()}
    data["grass"] = runner.pasture.grass
    meta = {"cows": herd.n, "seed": runner.a.seed, "origin": [runner.pasture.origin_lat, runner.pasture.origin_lon], "version": runner.backend.version,
            "fences": [[f.version, f.rings_local, f.active_from, f.created_at] for f in book.by_version.values()],
            "owner": runner.owner.save_state()}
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
    herd, meta = runner.herd, data["meta"]
    if not herd.load({key[5:]: value for key, value in data.items() if key.startswith("herd.")}):
        print("saved by an older cow model: the cows stay where they were, everything else about them starts fresh")
    if data["grass"].shape == runner.pasture.grass.shape:
        runner.pasture.grass[...] = data["grass"]
    else:  # saved with another margin (all runs before 2026-11-30 had none)
        runner.pasture.fit_grass(data["grass"])
    for version, rings, active_from, created in meta["fences"]:
        rings = [[tuple(p) for p in ring] for ring in rings]
        runner.book.add(FenceRecord(version, rings, active_from, created))
        runner.backend.fences[version] = {"created": created, "active_from": active_from, "acks": {}}
    runner.backend.version = meta["version"]
