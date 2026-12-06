"""One `pair` job: the same herd, seed, ranch and weather, run once per level of ONE setting (the axis).

Because only the axis changes, the difference between levels is that setting's effect with the herd's luck taken out
(common random numbers). This is the decision-grade data; the random `sim` jobs are for finding crashes and rules that
break somewhere in the space. Each level runs through simjob.py in its own folder; result.json holds every level's
numbers and the lab turns them into paired differences."""
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kinds  # noqa: E402

spec_path = Path(sys.argv[1])
spec = json.loads(spec_path.read_text())
job = spec_path.parent
out = {"axis": spec["axis"], "levels": {}}


def run_level(lv):
    d = job / f"L-{lv}"
    d.mkdir(exist_ok=True)
    s = json.loads(json.dumps(spec["base"]))
    s["factors"][spec["axis"]] = lv
    (d / "spec.json").write_text(json.dumps(s))
    try:
        p = subprocess.run([sys.executable, str(HERE / "simjob.py"), str(d / "spec.json")], capture_output=True, text=True,
                           timeout=spec["level_timeout_s"])
    except subprocess.TimeoutExpired as e:  # one slow level must not lose the others: record it, the pair is then invalid
        (d / "log.txt").write_text(f"timed out after {spec['level_timeout_s']} s\n" + str(e.stdout or "")[-3000:])
        return str(lv), {"status": "invalid", "metrics": {}, "flags": [], "why": [f"level timed out after {spec['level_timeout_s']} s"]}
    (d / "log.txt").write_text((p.stdout + p.stderr)[-20000:])
    j = kinds.sim_judge(d, s, p.returncode)
    for f in list(d.glob("out/*.npz")) + list(d.glob("out/track*.csv")):
        f.unlink(missing_ok=True)
    return str(lv), {"status": j["status"], "metrics": j["metrics"], "flags": j["flags"], "why": j["why"]}


with ThreadPoolExecutor(max_workers=2) as pool:  # the job holds two scheduler slots: two levels at a time
    res = dict(pool.map(run_level, spec["levels"]))
out["levels"] = {str(lv): res[str(lv)] for lv in spec["levels"]}  # in level order: the first is the baseline
(job / "result.json").write_text(json.dumps(out, indent=1, default=str))
