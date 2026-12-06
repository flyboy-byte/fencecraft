"""One `pair` job: the same herd, seed, ranch and weather, run once per level of ONE setting (the axis).

Because only the axis changes, the difference between levels is that setting's effect with the herd's luck taken out
(common random numbers). This is the decision-grade data; the random `sim` jobs are for finding crashes and rules that
break somewhere in the space. Each level runs through simjob.py in its own folder; result.json holds every level's
numbers and the lab turns them into paired differences."""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kinds  # noqa: E402

spec_path = Path(sys.argv[1])
spec = json.loads(spec_path.read_text())
job = spec_path.parent
out = {"axis": spec["axis"], "levels": {}}
for lv in spec["levels"]:
    d = job / f"L-{lv}"
    d.mkdir(exist_ok=True)
    s = json.loads(json.dumps(spec["base"]))
    s["factors"][spec["axis"]] = lv
    (d / "spec.json").write_text(json.dumps(s))
    p = subprocess.run([sys.executable, str(HERE / "simjob.py"), str(d / "spec.json")], capture_output=True, text=True,
                       timeout=spec["level_timeout_s"])
    (d / "log.txt").write_text((p.stdout + p.stderr)[-20000:])
    j = kinds.sim_judge(d, s, p.returncode)
    out["levels"][str(lv)] = {"status": j["status"], "metrics": j["metrics"], "flags": j["flags"], "why": j["why"]}
    for f in list(d.glob("out/*.npz")) + list(d.glob("out/track*.csv")):
        f.unlink(missing_ok=True)
(job / "result.json").write_text(json.dumps(out, indent=1, default=str))
