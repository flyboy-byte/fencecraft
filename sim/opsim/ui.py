"""A basic web page for the simulator: live map, controls, daily results.

    python -m opsim.ui                    # http://127.0.0.1:8787
    python -m opsim.ui --host 0.0.0.0     # reachable from a phone on the same network (anyone there can control runs)

It only reads the run folders. Pause, speed and stop go through <run>/control.json, so it also works with a run
started from the command line, and closing the page never stops a run.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .cattle import CATTLE, SEASONS

NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,40}$")
PAGE = Path(__file__).with_name("ui.html")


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
            body = json.loads(self.rfile.read(min(length, 16384)) or b"{}")
            parts = self.path.strip("/").split("/")
            if parts == ["api", "start"]:
                return self.start(body)
            if len(parts) == 3 and parts[:2] == ["api", "fence"] and (d := self.run_dir(parts[2])):
                if body.get("action") not in ("grow", "shrink", "move", "shape", "exclusion", "clear_exclusions", "draw"):
                    return self.reply(400, {"error": "unknown fence action"})
                (d / "fence_request.json").write_text(json.dumps(body))
                return self.reply(200, {"queued": True})
            if len(parts) == 3 and parts[:2] == ["api", "control"] and (d := self.run_dir(parts[2])):
                ctl = read_json(d / "control.json") or {}
                if "speed" in body:
                    ctl["speed"] = max(0.0, float(body["speed"]))
                for k in ("paused", "stop"):
                    if k in body:
                        ctl[k] = bool(body[k])
                (d / "control.json").write_text(json.dumps(ctl))
                return self.reply(200, ctl)
        except (ValueError, TypeError, KeyError) as e:
            return self.reply(400, {"error": str(e)})
        self.reply(404, {"error": "not found"})

    def start(self, body):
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
        cmd += ["--plan", plan, "--weather", weather, "--cattle", cattle]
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
