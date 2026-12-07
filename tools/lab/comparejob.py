"""One `compare` job: the same world and the same sensor trace through our firmware and through OpenCollar's core.

    comparejob.py spec.json            runs both (each in its own process, so a crash in one is only that side's result)
    comparejob.py spec.json --side fencecraft|opencollar

OpenCollar here is only their collar core, fed fixes and signed fence commands directly (sim/opsim/opencollar.py):
no radio, base, engine or app, so this compares cues and containment from the same positions, not whole systems. Cow
response to either collar's audio uses the same mechanical mapping (devices.drive), uncalibrated (Codex #58 F2).
"""
import hashlib
import json
import os
import random
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

spec_path = Path(sys.argv[1])
spec = json.loads(spec_path.read_text())
job = spec_path.parent


def run_side(side: str) -> dict:
    from opsim.devices import FencecraftBank, OpenCollarDevices, samples
    from opsim.run import graze_inside
    from opsim.scenario import rect
    from opsim.simulation import Scenario, Simulation
    t0 = time.time()
    n = spec["cows"]
    w, h = spec["paddock_w"], spec["paddock_h"]
    box = [5, 5, 5 + w, 5 + h]
    start = [box[0] + 10, box[1] + 10, box[2] - 10, box[3] - 10]  # the herd starts inside the fence (O74)
    world = Simulation(Scenario(cows=n, cattle=spec["cattle"], seed=spec["seed"], start_box=start))
    if spec.get("grazed_inside", 1.0) < 1:  # a grazed paddock beside fresh grass, so cattle lean on the fence
        graze_inside(world.pasture, [rect(*box)], spec["grazed_inside"])
    bank = (FencecraftBank(n, spec["seed"], world.now, world.pasture) if side.startswith("fencecraft")
            else OpenCollarDevices(n, world.pasture))
    plan = random.Random(f"compare-plan-{spec['seed']}")  # the same for both sides
    secs = spec["seconds"]
    gaps = [(plan.randrange(n), s := plan.randrange(600, max(601, secs - 1300)), s + plan.randrange(120, 1200))
            for _ in range(spec["gps_gaps"])]
    resets = [(plan.randrange(n), plan.randrange(600, max(601, secs - 600))) for _ in range(spec["reboots"])]
    move_at = int(secs * 0.4) if spec["fence_move"] else -1
    restarted = {}
    trace = hashlib.sha256()
    inside_s = total = audio = pulses = escapes = far_out = 0
    was_in = [True] * n
    kinds = {}
    try:
        bank.set_fence([rect(*box)], float(spec["zone_w"]))
        if side == "fencecraft-audio":  # our collar with the pulse off (training mode): the fair match for OpenCollar, which has none (O67)
            from dataclasses import replace as _r
            from opcodec import Config
            bank.backend.send_config(_r(Config(1), training=1))
        for t in range(1, secs + 1):
            if t == move_at:
                dx = 40 if box[2] + 40 < 595 else -40
                box = [box[0] + dx, box[1], box[2] + dx, box[3]]
                bank.set_fence([rect(*box)], float(spec["zone_w"]))
            for i, at in resets:
                if t == at:
                    bank.reboot(i)
                    restarted[i] = t
            world.step()
            fixes = samples(world, t * 1000)
            for i, t0r in restarted.items():
                fixes[i] = replace(fixes[i], fix=replace(fixes[i].fix, uptime_ms=(t - t0r + 1) * 1000))
            for i, a, b in gaps:
                if a <= t < b:
                    fixes[i] = replace(fixes[i], fix=replace(fixes[i].fix, valid=False))
            for s in fixes if t <= 1 else ():  # same start for both; from then on the cows answer each collar's own cues
                trace.update(f"{s.fix.lat_deg:.7f},{s.fix.lon_deg:.7f},{int(s.fix.valid)}\n".encode())
            acts = bank.step(world.now, fixes)
            heard = sorted({x.collar for x in acts if x.kind == "audio"})
            if heard:
                world.audio(heard)
                audio += len(heard)
            for x in acts:
                kinds[x.detail] = kinds.get(x.detail, 0) + 1
                if x.kind == "pulse":
                    world.pulse(x.collar)
                    pulses += 1
            xs, ys = world.herd.x, world.herd.y
            ins = (xs >= box[0]) & (xs <= box[2]) & (ys >= box[1]) & (ys <= box[3])
            inside_s += int(ins.sum())
            far_out += int(((xs < box[0] - 10) | (xs > box[2] + 10) | (ys < box[1] - 10) | (ys > box[3] + 10)).sum())
            total += n
            for i in range(n):
                if was_in[i] and not ins[i]:
                    escapes += 1
                was_in[i] = bool(ins[i])
    finally:
        bank.close()
    return {"inside": inside_s / total, "escape_events": escapes, "far_out_cow_s": far_out, "audio_cow_s": audio, "pulses": pulses, "cues": kinds,
            "trace_sha": trace.hexdigest(), "wall_s": round(time.time() - t0, 1)}


if "--side" in sys.argv:
    side = sys.argv[sys.argv.index("--side") + 1]
    print(json.dumps(run_side(side)))
    sys.exit(0)

out = {"spec_seed": spec["seed"], "trace_sha": {}}
for side in ("fencecraft", "fencecraft-audio", "opencollar"):
    p = subprocess.run([sys.executable, __file__, str(spec_path), "--side", side], capture_output=True, text=True,
                       timeout=spec["seconds"] * 0.2 + 600)
    (job / f"{side}.stderr.txt").write_text(p.stderr[-20000:])
    try:
        r = json.loads(p.stdout.strip().splitlines()[-1])
        out[side] = r
        out["trace_sha"][side] = r.pop("trace_sha")
    except Exception:
        out[side] = {"error": f"exit {p.returncode}: {p.stderr.strip()[-300:] or p.stdout[-300:]}"}
(job / "result.json").write_text(json.dumps(out, indent=1))
