#!/usr/bin/env python3
"""Route one placed collar board with several Freerouting copies at once, one cost model each, and keep the best by
KiCad DRC (errors + unconnected, tie-break fewest signal vias), not by Freerouting's own count.

  python run_variants.py S 55 55 OUTROOT [--copies 8]

Needs: KiCad 10 (its python and kicad-cli), Java 21, the patched Freerouting 2.0.1 jar (pcb-design skill,
freerouting_patch/make_jar.py; it honours max passes, keeps the best pass, and stops after FR_STALL passes with no
gain). Set FREEROUTING_JAR to its path. Each copy gets a private java temp dir holding its own freerouting.json.
PROPOSED (Claude, for @sidewinderzz, 2026-12-09)."""
import json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
KPY = os.environ.get("KICAD_PYTHON", os.path.expandvars(r"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe"))
JAVA = os.environ.get("JAVA", shutil.which("java") or "java")
JAR = os.environ.get("FREEROUTING_JAR", os.path.expanduser(r"~\e2-route\fr\freerouting-2.0.1-nvt.jar"))
# (via cost, undesired-direction cost): the six that converged on NVT rev E (pcb-design skill, section 6) and two more
MODELS = [(30, 1.8), (35, 2.3), (40, 2.0), (50, 2.5), (65, 3.0), (100, 1.5), (45, 2.0), (80, 2.5)]


def fr_json(via, dirc, passes):
    return {"profile": {"id": "00000000-0000-0000-0000-000000000000", "email": "", "allow_telemetry": False, "allow_contact": False},
            "gui": {"enabled": False, "input_directory": "", "dialog_confirmation_timeout": 5},
            "router": {"default_preferred_direction_trace_cost": 1.0, "default_undesired_direction_trace_cost": dirc,
                       "job_timeout": "00:20:00", "max_passes": passes, "fanout_max_passes": 20, "max_threads": 1,
                       "improvement_threshold": 0.01, "trace_pull_tight_accuracy": 500, "allowed_via_types": True,
                       "via_costs": via, "plane_via_costs": 5, "start_ripup_costs": 100, "automatic_neckdown": False},
            "usage_and_diagnostic_data": {"disable_analytics": True},
            "feature_flags": {"logging": True, "multi_threading": False, "select_mode": False, "macros": False, "other_menu": False,
                              "snapshots": False, "file_load_dialog_at_startup": False, "save_jobs": False},
            "api_server": {"enabled": False, "http_allowed": False, "endpoints": []}, "version": "2.0.1"}


def one(args):
    i, (via, dirc), variant, W, H, root, passes = args
    d = os.path.join(root, f"r{i}_v{via}_d{dirc}")
    shutil.rmtree(d, ignore_errors=True); os.makedirs(os.path.join(d, "tmp", "freerouting"))
    json.dump(fr_json(via, dirc, passes), open(os.path.join(d, "tmp", "freerouting", "freerouting.json"), "w"), indent=1)
    dsn = os.path.join(root, "base", "collar.dsn"); ses = os.path.join(d, "collar.ses")
    t0 = time.time()
    r = subprocess.run([JAVA, "-Xmx1g", "-XX:+UseSerialGC", f"-Djava.io.tmpdir={os.path.join(d, 'tmp')}",
                        "-Djava.awt.headless=true", "-Dfreerouting.stall_passes=8", "-jar", JAR, "-de", dsn, "-do", ses,
                        "-mp", str(passes), "--gui.enabled=false", "-mt", "1"], capture_output=True, text=True, timeout=1500, cwd=d)
    open(os.path.join(d, "fr.log"), "w").write(r.stdout + r.stderr)
    fr_t = time.time() - t0
    if not os.path.exists(ses) or os.path.getsize(ses) < 100:
        return dict(run=i, via=via, dir=dirc, ok=False, why="no session", fr_s=round(fr_t))
    f = subprocess.run([KPY, os.path.join(HERE, "gen_board_collar.py"), "finish", variant, str(W), str(H), d, ses],
                       capture_output=True, text=True, timeout=1800)
    open(os.path.join(d, "finish.log"), "w").write(f.stdout + f.stderr)
    try:
        res = json.load(open(os.path.join(d, "result.json")))
    except Exception:
        return dict(run=i, via=via, dir=dirc, ok=False, why="finish failed", fr_s=round(fr_t))
    last = [l for l in (r.stdout + r.stderr).splitlines() if "PASS " in l and "best=" in l]
    res.update(run=i, via=via, dir=dirc, ok=True, fr_s=round(fr_t), fr_last=last[-1].split("INFO")[-1].strip() if last else "")
    return res


def main():
    variant, W, H, root = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
    n = int(sys.argv[sys.argv.index("--copies") + 1]) if "--copies" in sys.argv else len(MODELS)
    passes = int(sys.argv[sys.argv.index("--passes") + 1]) if "--passes" in sys.argv else 30
    os.makedirs(root, exist_ok=True)
    p = subprocess.run([KPY, os.path.join(HERE, "gen_board_collar.py"), "place", variant, str(W), str(H), os.path.join(root, "base")],
                       capture_output=True, text=True)
    print(p.stdout.strip(), p.stderr.strip()[-500:])
    if "overflow: none" not in p.stdout: sys.exit("FAIL placement overflow")
    jobs = [(i, MODELS[i % len(MODELS)], variant, W, H, root, passes) for i in range(n)]
    with ThreadPoolExecutor(max_workers=min(n, 10)) as ex:
        results = list(ex.map(one, jobs))
    ok = [r for r in results if r.get("ok")]
    ok.sort(key=lambda r: (r["errors"] + r["unconnected"], r["signal_vias"]))
    for r in results: print(json.dumps(r))
    summary = dict(variant=variant, W=W, H=H, runs=results, best=ok[0] if ok else None)
    json.dump(summary, open(os.path.join(root, "summary.json"), "w"), indent=1)
    if ok:
        b = ok[0]; print(f"BEST run {b['run']} via {b['via']} dir {b['dir']}: {b['errors']} errors, {b['unconnected']} unconnected, "
                         f"{b['signal_vias']} signal vias")


if __name__ == "__main__":
    main()
