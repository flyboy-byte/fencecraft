"""One `ocpower` job: power cut during an OpenCollar fence update, at many flash-byte counts, then reboot.

Invariant (the collar must never come back worse than it was): after the cut and a reboot, a fix through the core shows a
fence that is fenced and whose version is the old one or the new one, and the collar still takes the next signed fence.
A collar that boots unfenced, with some other version, or refuses the next good command is a finding. Local only: nothing
here is sent to OpenCollar. Prints one JSON line."""
import json
import random
import sys
from collections import Counter
from pathlib import Path

spec = json.loads(Path(sys.argv[1]).read_text())
rng = random.Random(spec["seed"])
from opsim.devices import OpenCollarDevices, samples  # noqa: E402
from opsim.scenario import rect  # noqa: E402
from opsim.simulation import Scenario, Simulation  # noqa: E402

world = Simulation(Scenario(cows=1, seed=spec["seed"]))
dev = OpenCollarDevices(1, world.pasture)
bank = dev.bank
out, examples, up = Counter(), [], [0]


def fix():
    up[0] += 1000
    world.step()
    dev.step(world.now, samples(world, up[0]))
    r = bank.last[0]
    return (int(r["version"]) if r and r["fenced"] else 0) if r else None


def reboot():
    up[0] += 5000
    dev.reboot(0)
    up[0] = 1000


def ring(k):  # a different rectangle each version, all around the herd's start
    d = (k % 7) * 3
    return [rect(5 + d, 5 + d, 305 - d, 395 - d)]


try:
    dev.set_fence(ring(1), 15.0)
    v = fix()
    out["start_v"] = v
    for t in range(spec["trials"]):
        old = dev.version
        cut = rng.choice([rng.randrange(1, 60), rng.randrange(1, 700), rng.randrange(1, 1500)])
        bank.cut_power(0, cut)
        dev.set_fence(ring(old + 1), 15.0)
        was_off = bank.is_off(0)
        out["cut_took_effect" if was_off else "cut_not_reached"] += 1
        reboot()
        v = fix()
        newv = old + 1
        if v == old:
            out["old"] += 1
        elif v == newv:
            out["new"] += 1
        else:
            out["BAD"] += 1
            if len(examples) < 6:
                examples.append(f"trial {t}: cut after {cut} bytes, version before {old}, after reboot {v}")
            dev.version = max(dev.version, newv)
        # the next good command must still be accepted
        dev.version = max(old, v or 0) if v in (old, newv) else dev.version
        r = dev.set_fence(ring(dev.version + 1), 15.0)[0]
        if not r or r.get("code") not in ("ok", "OK", None) and r.get("ack") not in ("applied", "APPLIED", "accepted"):
            out["next_refused"] += 1
            if len(examples) < 6:
                examples.append(f"trial {t}: next command refused after a cut at {cut}: {r}")
        fix()
finally:
    dev.close()
print(json.dumps({"ocpower_ok": True, "trials": spec["trials"], "outcomes": dict(out), "bad": out["BAD"] + out["next_refused"],
                  "examples": examples}))
