"""Replay a licensed paddock fixture against both collar cores on identical world inputs.

This records delivery, recovery and raw cues. Cow response is outside the comparison until
the acoustic model is calibrated. Run from the repository as `python -m opsim.peer_replay`.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from .devices import FencecraftBank, OpenCollarDevices, samples
from .simulation import Scenario, Simulation

ROOT = Path(__file__).resolve().parents[2]
PADDOCK = ROOT / "tests/fixtures/openpasture/ames-paddock.geojson"
SEED = 2
DELAY_START = 390
DELAY_END = 420
RESTART = 450
SECONDS = 900


def replay(collar: str) -> dict:
    raw = PADDOCK.read_bytes()
    feature = json.loads(raw)
    rings = feature["geometry"]["coordinates"]
    lon, lat = rings[0][0]
    scenario = Scenario(cows=3, seed=SEED,
                        pasture={"origin_lon": lon, "origin_lat": lat, "width": 600, "height": 500},
                        start_box=[40, 180, 160, 320])
    world = Simulation(scenario)
    boundary = [[world.pasture.to_local(lat, lon) for lon, lat in (ring[:-1] if ring[0] == ring[-1] else ring)]
                for ring in rings]
    native = collar == "fencecraft"
    bank = (FencecraftBank(scenario.cows, SEED, world.now, world.pasture) if native
            else OpenCollarDevices(scenario.cows, world.pasture))
    trace = hashlib.sha256()
    checkpoints, cues = [], Counter()
    commanded_at = world.now
    try:
        response = bank.set_fence(boundary, 15.0)
        for elapsed in range(1, SECONDS + 1):
            if elapsed == RESTART:
                bank.reboot(0)
            world.step()
            fixes = samples(world, elapsed * 1000)
            if elapsed >= RESTART:
                fixes[0] = replace(fixes[0], fix=replace(fixes[0].fix, uptime_ms=(elapsed - RESTART + 1) * 1000))
            if DELAY_START <= elapsed < DELAY_END:
                fixes[0] = replace(fixes[0], fix=replace(fixes[0].fix, valid=False))
            for sample in fixes:
                fix = sample.fix
                trace.update(f"{fix.lat_deg:.7f},{fix.lon_deg:.7f},{int(fix.valid)}\n".encode())
            for event in bank.step(world.now, fixes):
                cues[f"{event.kind}:{event.detail}:{event.duration_ms}ms"] += 1
            if elapsed in (1, DELAY_START, DELAY_END, RESTART, SECONDS):
                checkpoints.append({"elapsed_s": elapsed,
                                    "position_input_valid": [sample.fix.valid for sample in fixes],
                                    "core_versions": [bank.fence_version(i) for i in range(bank.n)],
                                    "base_observed_versions": bank.backend.reported[:] if native else None})
    finally:
        bank.close()
    return {"collar": collar, "paddock_sha256": hashlib.sha256(raw).hexdigest(), "seed": SEED,
            "sensor_trace_sha256": trace.hexdigest(), "seconds": SECONDS, "commanded_at": commanded_at,
            "position_unavailable_s": [DELAY_START, DELAY_END], "reboot_s": RESTART,
            "transport": "simulated radio and base" if native else "direct host commands, no radio",
            "boundary_reply": response, "checkpoints": checkpoints, "raw_cues": dict(cues),
            "cow_feedback": "off for this replay"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--collar", choices=["fencecraft", "opencollar", "both"], default="both")
    args = ap.parse_args()
    if args.collar != "both":
        print(json.dumps(replay(args.collar), indent=2))
        return
    runs = [json.loads(subprocess.check_output(
        [sys.executable, "-m", "opsim.peer_replay", "--collar", collar],
        text=True)) for collar in ("fencecraft", "opencollar")]
    print(json.dumps(runs, indent=2))
    if runs[0]["sensor_trace_sha256"] != runs[1]["sensor_trace_sha256"]:
        raise SystemExit("Collar runs received different position traces")
    for run in runs:
        last = run["checkpoints"][-1]
        if last["core_versions"] != [1, 1, 1]:
            raise SystemExit(f"{run['collar']} did not recover the fixture fence")
        if last["base_observed_versions"] not in (None, [1, 1, 1]):
            raise SystemExit("Fencecraft's simulated base did not observe all collars on the fixture fence")


if __name__ == "__main__":
    main()
