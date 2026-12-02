"""Run or watch an independent enclosed herd: python -m opsim.cows [--view]."""

from __future__ import annotations

import argparse
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import signal
import threading
import time

from .simulation import Scenario, Simulation


def atomic_text(path, text):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    tmp.replace(path)


def atomic_json(path, data):
    atomic_text(path, json.dumps(data, allow_nan=False))


class Run:
    def __init__(
        self, sim, out: Path, *, resume=False, track_s=60, speed=60, paused=False
    ):
        self.sim, self.out = sim, out
        self.track_s, self.speed, self.paused = track_s, speed, paused
        self.actual = 0.0  # simulated seconds per real second, measured (#98 Q5)
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.saved_at = sim.elapsed_s
        path = out / "observations.jsonl"
        if resume and path.exists():
            # After a hard stop the file can hold rows past the checkpoint; resuming would write them twice.
            keep = [
                line
                for line in path.read_text().splitlines(keepends=True)
                if line.strip() and json.loads(line)["clock"]["elapsed_s"] <= sim.elapsed_s
            ]
            atomic_text(path, "".join(keep))
        self.track = path.open("a" if resume else "w")
        if not resume:
            self.record()

    def record(self):
        if self.track_s:
            self.track.write(json.dumps(self.sim.observe(), allow_nan=False) + "\n")
            self.track.flush()

    def snapshot(self, grass=False):
        with self.lock:
            return {
                **self.sim.observe(grass=grass),
                "control": {"speed": self.speed, "paused": self.paused, "actual": round(self.actual, 1)},
                "activity": dict(
                    Counter(c["activity"] for c in self.sim.observe()["cows"])
                ),
            }

    def save(self):
        with self.lock:
            self.sim.save(self.out / "world.npz")
            self.saved_at = self.sim.elapsed_s
            atomic_json(self.out / "status.json", self.snapshot())

    def step(self):
        self.sim.step()
        if self.track_s and self.sim.elapsed_s % self.track_s == 0:
            self.record()
        if self.sim.elapsed_s - self.saved_at >= 60:
            self.save()

    def close(self):
        with self.lock:
            self.save()
            self.track.close()

    def control(self, body):
        if not isinstance(body, dict) or set(body) - {"speed", "paused", "save", "add", "remove", "fence", "set_fence"}:
            raise ValueError("controls are speed, paused, save, add, remove, fence and set_fence")
        for key in ("add", "remove", "fence", "set_fence"):
            if key in body and not isinstance(body[key], dict):
                raise ValueError(f"{key} is an object")
        if "speed" in body and (
            type(body["speed"]) not in (float, int)
            or not math.isfinite(body["speed"])
            or not 1 <= body["speed"] <= 1000
        ):
            raise ValueError("speed must be between 1 and 1000")
        for key in ("paused", "save"):
            if key in body and type(body[key]) is not bool:
                raise ValueError(f"{key} must be true or false")
        with self.lock:
            if "speed" in body:
                self.speed = body["speed"]
            if "paused" in body:
                self.paused = body["paused"]
            if "add" in body:
                a = body["add"]
                self.sim.add_place(a.get("kind"), a.get("x"), a.get("y"))
            if "fence" in body:
                f = body["fence"]
                self.sim.add_fence(f.get("x1"), f.get("y1"), f.get("x2"), f.get("y2"), f.get("kind", 0))
            if "set_fence" in body:
                f = body["set_fence"]
                self.sim.set_fence(f.get("index"), f.get("kind"))
            if "remove" in body:
                r = body["remove"]
                self.sim.remove_place(r.get("kind"), r.get("index"))
            if body.get("save"):
                self.save()
            return {"speed": self.speed, "paused": self.paused}


def serve(run: Run, host="127.0.0.1", port=8788, *, max_seconds=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, data, ctype="application/json"):
            body = (
                data
                if isinstance(data, bytes)
                else json.dumps(data, allow_nan=False).encode()
            )
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                return self.reply(
                    200,
                    Path(__file__).with_name("cows.html").read_bytes(),
                    "text/html; charset=utf-8",
                )
            if self.path == "/api/state":
                return self.reply(200, run.snapshot(grass=True))
            self.reply(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/api/control":
                return self.reply(404, {"error": "not found"})
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self.reply(415, {"error": "send JSON"})
            # This local viewer is not an account service: another website must not drive it via browser requests.
            origin = self.headers.get("Origin")
            hostname = self.headers.get("Host", "").rsplit(":", 1)[0]
            # A page whose DNS name is rebound to 127.0.0.1 sends its own name as Host; refuse it on loopback.
            if host in ("127.0.0.1", "localhost", "::1") and hostname not in ("127.0.0.1", "localhost", "[::1]"):
                return self.reply(403, {"error": "open the viewer at its loopback address"})
            if origin and origin != "http://" + self.headers.get("Host", ""):
                return self.reply(
                    403, {"error": "use this viewer to control its simulation"}
                )
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024:
                    raise ValueError("control body is too large or empty")
                self.reply(200, run.control(json.loads(self.rfile.read(size))))
            except (ValueError, TypeError) as e:
                self.reply(400, {"error": str(e)})

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(
        f"Cattle simulator: http://{host}:{server.server_port} · Ctrl-C saves and stops",
        flush=True,
    )
    last, credit = time.monotonic(), 0.0
    started = run.sim.elapsed_s
    window_t, window_s = last, run.sim.elapsed_s
    try:
        while not run.stop.is_set():
            now = time.monotonic()
            with run.lock:
                # Limit debt after a slow frame; a machine waking from sleep does not skip the herd into the future.
                credit = (
                    0.0
                    if run.paused
                    else min(100, credit + min(1, now - last) * run.speed)
                )
                last = now
                if (
                    max_seconds is not None
                    and run.sim.elapsed_s - started >= max_seconds
                ):
                    run.paused = True
                if not run.paused:
                    for _ in range(int(credit)):
                        if (
                            max_seconds is not None
                            and run.sim.elapsed_s - started >= max_seconds
                        ):
                            run.paused = True
                            break
                        run.step()
                        credit -= 1
                if now - window_t >= 1.0:
                    run.actual = (run.sim.elapsed_s - window_s) / (now - window_t)
                    window_t, window_s = now, run.sim.elapsed_s
            run.stop.wait(0.01)
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--scenario",
        type=Path,
        help="JSON object with Scenario fields; no firmware configuration needed",
    )
    p.add_argument(
        "--from-ranch",
        type=Path,
        metavar="DIR",
        help="start from the world a collar run saved (its <DIR>/state.npz: the live ranch, a sandbox, a trial), "
        "without the collars",
    )
    p.add_argument("--cows", type=int)
    p.add_argument("--cattle", help="dry, pairs, yearlings, mixed, or explicit counts")
    p.add_argument("--seed", type=int)
    p.add_argument("--out", type=Path, default=Path("runs/cows"))
    p.add_argument(
        "--resume",
        action="store_true",
        help="load world.npz; do not supply new scenario settings",
    )
    length = p.add_mutually_exclusive_group()
    length.add_argument("--seconds", type=int)
    length.add_argument("--days", type=float)
    p.add_argument(
        "--track-s",
        type=int,
        default=60,
        help="truth observation interval; 0 disables JSONL",
    )
    p.add_argument(
        "--view",
        action="store_true",
        help="watch and control this herd in a local browser",
    )
    p.add_argument(
        "--speed", type=float, default=60, help="viewer seconds per real second, 1–1000"
    )
    p.add_argument("--paused", action="store_true", help="open the viewer paused")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8788)
    return p


def main(argv=None):
    p = parser()
    a = p.parse_args(argv)
    try:
        seconds = (
            a.seconds
            if a.seconds is not None
            else round(a.days * 86400)
            if a.days is not None
            else None
        )
        if (seconds is not None and seconds < 1) or a.track_s < 0:
            raise ValueError("duration must be positive; track-s must be nonnegative")
        if not math.isfinite(a.speed) or not 1 <= a.speed <= 1000:
            raise ValueError("speed must be between 1 and 1000")
        checkpoint = a.out / "world.npz"
        if a.resume:
            if any(v is not None for v in (a.scenario, a.cows, a.cattle, a.seed)):
                raise ValueError(
                    "resume uses its saved scenario; use another output directory for different settings"
                )
            sim = Simulation.load(checkpoint)
        elif a.from_ranch:
            if any(v is not None for v in (a.scenario, a.cows, a.cattle, a.seed)):
                raise ValueError("--from-ranch uses that run's world; drop the scenario settings")
            if checkpoint.exists() or (a.out / "observations.jsonl").exists():
                raise ValueError("run already exists: use --resume or choose another --out")
            sim = Simulation.from_ranch(a.from_ranch / "state.npz")
        else:
            if checkpoint.exists() or (a.out / "observations.jsonl").exists():
                raise ValueError(
                    "run already exists: use --resume or choose another --out"
                )
            data = json.loads(a.scenario.read_text()) if a.scenario else {}
            for key in ("cows", "cattle", "seed"):
                if getattr(a, key) is not None:
                    data[key] = getattr(a, key)
            sim = Simulation(Scenario(**data))
        a.out.mkdir(parents=True, exist_ok=True)
        run = Run(
            sim,
            a.out,
            resume=a.resume,
            track_s=a.track_s,
            speed=a.speed,
            paused=a.paused,
        )
    except (ValueError, TypeError, OSError) as e:
        p.error(str(e))
    previous = {
        s: signal.signal(s, lambda *_: run.stop.set())
        for s in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        if a.view:
            serve(run, a.host, a.port, max_seconds=seconds)
        else:
            for _ in range(seconds or 86400):
                if run.stop.is_set():
                    break
                run.step()
        print(
            json.dumps(
                {
                    "elapsed_s": sim.elapsed_s,
                    "cows": sim.herd.n,
                    "calves": sim.herd.calves.m,
                    "checkpoint": str(checkpoint),
                }
            ),
            flush=True,
        )
    finally:
        run.close()
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    main()
