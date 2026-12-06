"""One `sim` job: build the opsim.run command line from a spec (kinds.sim_spec) and run it. Runs inside the lab's
pinned code snapshot (PYTHONPATH, OPSIM_LIB set by the supervisor), so what it measures is one exact commit."""
import dataclasses
import json
import os
import random
import sys
from pathlib import Path

spec_path = Path(sys.argv[1])
spec = json.loads(spec_path.read_text())
job = spec_path.parent
f = spec["factors"]
code = Path(os.environ.get("LAB_CODE", Path(__file__).resolve().parents[2]))

(job / "ranch-override.toml").write_text(f"[gps]\nsigma_m = {f['sigma_m']}\n")
a = ["--ranch", str(code / "sim/ranches" / f"{f['ranch']}.toml"), "--ranch", str(job / "ranch-override.toml"),
     "--cows", spec["cows"], "--days", spec["days"], "--seed", spec["seed"], "--out", job / "out", "--track-s", 0,
     "--keep-going", "--speed", 0, "--cow-response", f["response"], "--motion", f["motion"], "--weather", f["season"],
     "--cattle", f["cattle"], "--level", f["level"], "--audio-scale", f["audio_scale"], "--zone-w", f["zone_w"],
     "--report-min", f["report_min"], "--plan", f["plan"], "--move-days", f["move_days"],
     "--edits-per-week", f["edits_per_week"], "--reboots-per-day", f["reboots_per_day"]]
for k in ("gnss_mode", "sf", "tx_dbm_collar", "pl_exp"):
    a += ["--set", f"{k}={f[k]}"]
for x in spec["faults"]:
    a += ["--fault", x]
for x in spec["outages"]:
    a += ["--outage", x]
for x in spec["base_reboots"]:
    a += ["--base-reboot", x]
cp = spec["cow_perturb"]
if cp["count"]:
    from opsim.cattle import Params
    rng = random.Random(cp["seed"])
    base = Params()
    names = [x.name for x in dataclasses.fields(Params) if isinstance(getattr(base, x.name), float) and getattr(base, x.name) > 0]
    for name in rng.sample(names, cp["count"]):
        a += ["--cow", f"{name}={getattr(base, name) * rng.uniform(cp['lo'], cp['hi']):.6g}"]
argv = [str(x) for x in a]
(job / "argv.txt").write_text(" ".join(argv) + "\n")
from opsim import run  # noqa: E402
print("opsim from", run.__file__, flush=True)
rc = run.main(argv)
sys.exit(rc if isinstance(rc, int) else 0)
