"""A basic web page for the simulator: live map, controls, daily results.

    python -m opsim.ui                    # http://127.0.0.1:8787
    python -m opsim.ui --host 0.0.0.0     # reachable from a phone on the same network (anyone there can control runs)

It only reads the run folders. Pause, speed and stop go through <run>/control.json, so it also works with a run
started from the command line, and closing the page never stops a run.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import time
from threading import Lock
from uuid import uuid4
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .cattle import CATTLE, SEASONS

NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,40}$")
PAGE = Path(__file__).with_name("ui.html")
PRESETS = Path(__file__).resolve().parents[1] / "ranches"
SCENARIOS = {
    "normal": (),
    "poor-gps": ("--ranch", str(PRESETS / "gps-poor.toml")),
    "hilly-radio": ("--ranch", str(PRESETS / "radio-hilly.toml")),
    "radio-outage": ("--outage", "0:0.5"),
}
WRITE_LOCK = Lock()


def write_request(path: Path, body: dict):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(body))
    temporary.replace(path)


def read_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def is_running(live) -> bool:
    return bool(live) and not live.get("done") and time.time() - live.get("wall", 0) < 15


class Handler(BaseHTTPRequestHandler):
    runs: Path

    def log_message(self, *_):
        pass

    def reply(self, code: int, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def run_dir(self, name: str) -> Path | None:
        d = self.runs / name
        return d if NAME.match(name) and d.is_dir() else None

    def list_runs(self):
        out = []
        for d in self.runs.iterdir() if self.runs.is_dir() else []:
            live = read_json(d / "live.json") if NAME.match(d.name) else None
            if live:
                out.append({"name": d.name, "running": is_running(live), "wall": live["wall"]})
            elif NAME.match(d.name) and (d / "log.txt").is_file():
                out.append({"name": d.name, "running": False, "wall": (d / "log.txt").stat().st_mtime})
        return sorted(out, key=lambda r: (not r["running"], -r["wall"]))

    def do_GET(self):
        parts = self.path.split("?")[0].strip("/").split("/")
        if parts == [""]:
            return self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if parts == ["api", "runs"]:
            return self.reply(200, self.list_runs())
        if len(parts) == 3 and parts[:2] == ["api", "run"] and (d := self.run_dir(parts[2])):
            live = read_json(d / "live.json")
            daily, violations = [], []
            try:
                for line in (d / "metrics.jsonl").read_text().splitlines():
                    if line.startswith('{"daily"'):
                        daily.append(json.loads(line)["daily"])
                    elif line.startswith('{"violation"'):
                        violations.append(json.loads(line)["violation"])
            except (OSError, ValueError):
                pass
            return self.reply(200, {"live": live, "running": is_running(live), "daily": daily,
                                    "violations": violations[:20]})
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        # Requiring a JSON content type stops another website's form from driving the sim through the browser.
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self.reply(415, {"error": "send application/json"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= 16384:
                return self.reply(413, {"error": "request is too large"})
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                return self.reply(400, {"error": "expected an object"})
            parts = self.path.strip("/").split("/")
            if parts == ["api", "sandbox"]:
                scenario = body.get("scenario", "normal")
                if not isinstance(scenario, str) or scenario not in SCENARIOS:
                    return self.reply(400, {"error": "unknown sandbox scenario"})
                return self.start({"name": f"sandbox-{uuid4().hex[:12]}", "cows": 30, "days": 2,
                                   "cattle": "mixed"}, ["--speed", "10", *SCENARIOS[scenario]])
            if parts == ["api", "start"]:
                return self.start(body)
            if len(parts) == 3 and parts[:2] == ["api", "fence"] and (d := self.run_dir(parts[2])):
                if body.get("action") not in ("grow", "shrink", "move", "shape", "exclusion", "clear_exclusions", "draw"):
                    return self.reply(400, {"error": "unknown fence action"})
                delay = body.get("delay_s", 0)
                if type(delay) is not int or not 0 <= delay <= 86400:
                    return self.reply(400, {"error": "activation delay must be 0 to 86400 seconds"})
                path = d / "fence_request.json"
                with WRITE_LOCK:
                    if path.exists():
                        return self.reply(409, {"error": "wait for the previous fence change to be processed"})
                    write_request(path, body)
                return self.reply(200, {"queued": True})
            if len(parts) == 3 and parts[:2] == ["api", "control"] and (d := self.run_dir(parts[2])):
                speed = float(body["speed"]) if "speed" in body else None
                if speed is not None and (not math.isfinite(speed) or speed < 0):
                    return self.reply(400, {"error": "speed must be finite and nonnegative"})
                with WRITE_LOCK:
                    path = d / "control.json"
                    ctl = read_json(path) or {}
                    if speed is not None:
                        ctl["speed"] = speed
                    for k in ("paused", "stop"):
                        if k in body:
                            ctl[k] = bool(body[k])
                    write_request(path, ctl)
                return self.reply(200, ctl)
        except (ValueError, TypeError, KeyError) as e:
            return self.reply(400, {"error": str(e)})
        self.reply(404, {"error": "not found"})

    def start(self, body, extra_args=()):
        name = str(body.get("name") or time.strftime("run-%m%d-%H%M%S"))
        if not NAME.match(name):
            return self.reply(400, {"error": "name: letters, numbers, - and _ only"})
        d = self.runs / name
        if is_running(read_json(d / "live.json")):
            return self.reply(409, {"error": "that run is still going"})
        live = body.get("mode", "live") == "live"
        cows, days = int(body.get("cows", 20)), float(body.get("days", 2 if live else 7))
        if not (1 <= cows <= 500 and 0 < days <= 365):
            return self.reply(400, {"error": "cows 1-500, days up to 365"})
        d.mkdir(parents=True, exist_ok=True)
        for old in ("live.json", "control.json", "summary.json"):
            (d / old).unlink(missing_ok=True)
        cmd = [sys.executable, "-m", "opsim.run", "--cows", str(cows), "--days", str(days), "--out", str(d)]
        if live:
            cmd.append("--live")
        if body.get("training"):
            cmd.append("--training")
        plan = body.get("plan", "static")
        if plan not in ("static", "shift", "shapes", "strip"):
            return self.reply(400, {"error": "unknown plan"})
        weather = body.get("weather", "summer")
        if weather not in SEASONS:
            return self.reply(400, {"error": "unknown weather"})
        cattle = body.get("cattle", "dry")
        if cattle not in (*CATTLE, "mixed"):
            return self.reply(400, {"error": "unknown cattle"})
        cmd += ["--plan", plan, "--weather", weather, "--cattle", cattle, *extra_args]
        with open(d / "log.txt", "w") as log:  # its own session: it keeps running if this server stops
            subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        self.reply(200, {"name": name})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--runs", default="runs")
    a = ap.parse_args(argv)
    Handler.runs = Path(a.runs).resolve()
    print(f"simulator page: http://{a.host}:{a.port}  (runs in {Handler.runs})", flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
