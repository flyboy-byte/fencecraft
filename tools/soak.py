#!/usr/bin/env python3
"""Soak test: a whole ranch (sim -> base agent -> engine -> Postgres) left running, then judged.

    tools/soak.py run runs/soak/a --cows 100 --days 3 --speed 60          # about 75 minutes
    tools/soak.py run runs/soak/b --cows 100 --days 1 --speed 60 --disrupt
    tools/soak.py run runs/soak/live --cows 100 --days 7 --speed 1        # a real week
    tools/soak.py run runs/soak/c --cows 50 -- --cow-response poor        # after --: more opsim.run options
    tools/soak.py report runs/soak/live                                   # judge a run, finished or not

It measures what grows (memory, database, files), looks for crashes and lost events, and checks every alert against
where the simulator's cows really were, in both directions: alerts with nothing behind them, and escapes nobody was
told about. Writes report.md, result.json and samples.csv in the run folder. Exit code 1 means a failure.

Needs .venv, a firmware build, and docker (or --db URL of an empty PostGIS database). The throwaway database
container is removed at the end unless --keep-db.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import secrets
import signal
import socket
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np
import psycopg
import shapely

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
from opsim.scenario import FenceBook, FenceRecord  # noqa: E402

LIB = ROOT / "firmware/build/sim/libopsim.so"
IMAGE = "openpasture-db"
FIRST_ID = 1000          # collar id of cow 0 (opsim.run)
PROCS = ("engine", "agent", "sim")
# An escape the owner should hear about: this far past the fence, for this long (our yardstick, not the firmware's).
OUT_M, OUT_S = 15.0, 600
SAMPLE_FIELDS = ["wall_s", "sim_h", "engine_rss_mb", "agent_rss_mb", "sim_rss_mb", "engine_cpu_s", "agent_cpu_s",
                 "sim_cpu_s", "engine_fds", "agent_fds", "agent_backlog", "agent_db_mb", "db_mb", "reports", "events",
                 "alerts", "run_mb", "api_state_ms"]


# ---------------------------------------------------------------- running

def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True)


def start_database(run: Path) -> tuple[str, str]:
    if docker("image", "inspect", IMAGE).returncode:
        subprocess.run(["docker", "build", "-t", IMAGE, "-f", str(ROOT / "deploy/db.Dockerfile"), str(ROOT / "deploy")],
                       check=True)
    name, port, pw = f"op-soak-{secrets.token_hex(3)}", free_port(), secrets.token_hex(12)
    r = docker("run", "-d", "--name", name, "--network", "host", "-e", f"POSTGRES_PASSWORD={pw}", IMAGE,
               "-p", str(port), "-c", "listen_addresses=127.0.0.1")
    if r.returncode:
        sys.exit(r.stderr)
    return f"postgresql://postgres:{pw}@127.0.0.1:{port}/postgres", name


def wait_db(url: str):
    end = time.monotonic() + 90
    while True:
        try:
            with psycopg.connect(url, connect_timeout=2) as c:
                c.execute("SELECT 1")
            return
        except psycopg.OperationalError:
            if time.monotonic() > end:
                raise
            time.sleep(0.5)


def proc_usage(pid: int) -> tuple[float, float, int]:
    """Resident MB, CPU seconds and open files of a process (zeros if it's gone)."""
    try:
        status = Path(f"/proc/{pid}/status").read_text()
        rss = int(re.search(r"VmRSS:\s+(\d+)", status)[1]) / 1024
        stat = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        cpu = (int(stat[11]) + int(stat[12])) / os.sysconf("SC_CLK_TCK")
        return rss, cpu, len(os.listdir(f"/proc/{pid}/fd"))
    except (OSError, TypeError):
        return 0.0, 0.0, 0


class Soak:
    def __init__(self, a):
        self.a = a
        self.run = Path(a.dir).resolve()
        if not a.dir or (self.run.exists() and any(self.run.iterdir())):
            sys.exit(f"{self.run} isn't an empty folder: pick a new one")
        self.run.mkdir(parents=True, exist_ok=True)
        self.procs: dict[str, subprocess.Popen] = {}
        self.down_since: dict[str, float] = {}
        self.crashes: list[str] = []
        self.disruptions: list[dict] = []
        self.stop = False

    def spawn(self, name: str):
        log = open(self.run / f"{name}.log", "a")
        self.procs[name] = subprocess.Popen([sys.executable, "-m", *self.cmd[name]], cwd=ROOT, env=self.env,
                                            stdout=log, stderr=subprocess.STDOUT, start_new_session=True)

    def end(self, name: str, sig=signal.SIGTERM):
        p = self.procs[name]
        if p.poll() is None:
            p.send_signal(sig)
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self.crashes.append(f"{name} did not stop within 30 s")
                p.kill()
                p.wait()

    def live(self) -> dict:
        try:
            return json.loads((self.run / "sim/live.json").read_text())
        except (OSError, ValueError):
            return {}

    def plan_disruptions(self) -> tuple[list[tuple[float, float, str]], list[str]]:
        """(start hour, length hours, what) done by this tool, and the sim's own flags."""
        if not self.a.disrupt:
            return [], []
        hours = self.a.days * 24
        kinds = ["agent_killed", "engine_restarted", "database_dropped"]
        ours = [(h, 0.5 if k != "database_dropped" else 0.0, k)
                for h, k in ((2.0 + 3.0 * i, kinds[i % 3]) for i in range(int(hours // 3) + 1)) if h < hours - 2]
        flags, injected = [], []
        for h in np.arange(9.5, hours - 3, 12.0):
            flags += ["--outage", f"{h}:1.5"]
            injected.append({"from_h": float(h), "to_h": float(h) + 1.5, "what": "radio_outage"})
        for h in np.arange(6.5, hours - 2, 12.0):
            flags += ["--base-reboot", str(float(h))]
            injected.append({"from_h": float(h), "to_h": float(h), "what": "base_reboot"})
        self.disruptions += injected
        return ours, flags

    def start(self):
        a = self.a
        if not LIB.exists():
            sys.exit("build the firmware first (sim/README.md)")
        self.db, self.container = (a.db, None) if a.db else start_database(self.run)
        wait_db(self.db)
        api, radio = free_port(), free_port()
        self.url = f"http://127.0.0.1:{api}"
        self.password, token = secrets.token_urlsafe(12), secrets.token_urlsafe(24)
        start = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        # The engine checks its "didn't happen" rules every tick_s of real time: keep that near 15-30 ranch seconds.
        tick = max(0.5, 15.0 / max(a.speed, 1.0))
        self.env = {**os.environ, "OP_DB": self.db, "OP_PASSWORD": self.password, "OP_AGENT_TOKEN": token,
                    "OP_PORT": str(api), "OP_HOST": "127.0.0.1", "OP_TICK_S": str(tick), "OPSIM_LIB": str(LIB),
                    "OP_NTFY_URL": "", "PYTHONUNBUFFERED": "1"}
        self.ours, flags = self.plan_disruptions()
        self.cmd = {
            "engine": ["engine.main"],
            "agent": ["base_agent.main", "--radio", f"tcp://127.0.0.1:{radio}", "--engine", self.url,
                      "--db", str(self.run / "agent.db")],
            "sim": ["opsim.run", "--cows", str(a.cows), "--days", str(a.days), "--speed", str(a.speed),
                    "--base-port", str(radio), "--engine", self.url, "--start", start, "--seed", str(a.seed),
                    "--plan", a.plan, "--move-days", str(a.move_days), "--track-s", str(a.track_s),
                    "--keep-going", "--out", str(self.run / "sim"), *flags, *a.sim_args],
        }
        info = {"args": {k: v for k, v in vars(a).items() if k not in ("db", "func")}, "start": start,
                "db": self.db, "container": self.container, "url": self.url,
                "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                         text=True).stdout.strip()}
        self.info = info
        self.save_info()
        self.spawn("engine")
        end = time.monotonic() + 60
        while True:
            try:
                httpx.get(self.url + "/healthz", timeout=2).raise_for_status()
                break
            except httpx.HTTPError:
                if time.monotonic() > end or self.procs["engine"].poll() is not None:
                    sys.exit((self.run / "engine.log").read_text()[-3000:])
                time.sleep(0.3)
        self.spawn("agent")
        self.spawn("sim")

    def save_info(self):
        path = self.run / "soak.json"
        path.touch(mode=0o600, exist_ok=True)  # holds the throwaway database's password
        path.write_text(json.dumps({**self.info, "disruptions": self.disruptions, "crashes": self.crashes}, indent=1))

    def sample(self, t_wall: float, token: dict) -> dict:
        row = dict.fromkeys(SAMPLE_FIELDS, "")
        row["wall_s"] = round(time.monotonic() - t_wall, 1)
        row["sim_h"] = self.live().get("stats", {}).get("sim_h", 0.0)
        for name in PROCS:
            p = self.procs[name]
            rss, cpu, fds = proc_usage(p.pid) if p.poll() is None else (0.0, 0.0, 0)
            row[f"{name}_rss_mb"], row[f"{name}_cpu_s"] = round(rss, 1), round(cpu, 1)
            if name != "sim":
                row[f"{name}_fds"] = fds
        agent_db = self.run / "agent.db"
        row["agent_db_mb"] = round(sum(f.stat().st_size for f in self.run.glob("agent.db*")) / 1e6, 3)
        try:
            import sqlite3
            c = sqlite3.connect(f"file:{agent_db}?mode=ro", uri=True, timeout=2)
            row["agent_backlog"] = c.execute("SELECT count(*) FROM outbox").fetchone()[0]
            c.close()
        except sqlite3.Error:
            pass
        try:
            with psycopg.connect(self.db, connect_timeout=2) as c:
                row["db_mb"] = round(c.execute("SELECT pg_database_size(current_database())").fetchone()[0] / 1e6, 2)
                for key, table in (("reports", "report"), ("events", "event"), ("alerts", "alert")):
                    row[key] = c.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        except psycopg.Error:
            pass
        row["run_mb"] = round(sum(f.stat().st_size for f in (self.run / "sim").glob("*") if f.is_file()) / 1e6, 2)
        try:
            with httpx.Client(base_url=self.url, timeout=10) as http:
                if not token:
                    token["t"] = http.post("/api/login", json={"password": self.password}).json()["token"]
                t = time.perf_counter()
                http.get("/api/state", headers={"Authorization": f"Bearer {token['t']}"}).raise_for_status()
                row["api_state_ms"] = round((time.perf_counter() - t) * 1000, 1)
        except (httpx.HTTPError, KeyError, ValueError):
            pass
        return row

    def disrupt(self, sim_h: float):
        for name, until in list(self.down_since.items()):
            if sim_h >= until:
                self.spawn(name)
                del self.down_since[name]
        while self.ours and sim_h >= self.ours[0][0]:
            _, length, kind = self.ours.pop(0)
            if kind == "agent_killed":
                self.end("agent", signal.SIGKILL)
                self.down_since["agent"] = sim_h + length
            elif kind == "engine_restarted":
                self.end("engine")
                self.down_since["engine"] = sim_h + length
            else:
                with psycopg.connect(self.db, autocommit=True) as c:
                    c.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                              "WHERE datname = current_database() AND pid <> pg_backend_pid()")
            self.disruptions.append({"from_h": round(sim_h, 2), "to_h": round(sim_h + length, 2), "what": kind})
            print(f"sim hour {sim_h:.2f}: {kind}", flush=True)
            self.save_info()

    def loop(self):
        t_wall = time.monotonic()
        token: dict = {}
        next_sample, next_print = t_wall, t_wall
        with open(self.run / "samples.csv", "w", newline="") as f:
            w = csv.DictWriter(f, SAMPLE_FIELDS)
            w.writeheader()
            while not self.stop and self.procs["sim"].poll() is None:
                now = time.monotonic()
                sim_h = self.live().get("stats", {}).get("sim_h", 0.0)
                self.disrupt(sim_h)
                for name in ("engine", "agent"):
                    code = self.procs[name].poll()
                    if code is not None and name not in self.down_since:
                        self.crashes.append(f"{name} exited with code {code} at sim hour {sim_h}")
                        self.save_info()
                        self.spawn(name)  # as a service manager would
                if now >= next_sample:
                    next_sample = now + self.a.sample_s
                    row = self.sample(t_wall, token)
                    w.writerow(row)
                    f.flush()
                    if now >= next_print:
                        next_print = now + max(self.a.sample_s, 300)
                        print(json.dumps(row), flush=True)
                time.sleep(0.5)
            for name in list(self.down_since):
                self.spawn(name)
            time.sleep(5)  # the last upload
            w.writerow(self.sample(t_wall, token))
        code = self.procs["sim"].poll()
        if code not in (None, 0, 2):  # 2 = a safety rule broke, reported from the summary
            self.crashes.append(f"sim exited with code {code}")

    def finish(self):
        for name in ("sim", "agent", "engine"):
            if name in self.procs:
                self.end(name)
        self.save_info()


def cmd_run(a) -> int:
    s = Soak(a)

    def stop(*_):
        s.stop = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        s.start()
        s.loop()
    finally:
        s.finish()
    result = report(s.run)
    if s.container and not a.keep_db:
        docker("rm", "-f", "-v", s.container)
    return 1 if result["failures"] else 0


# ---------------------------------------------------------------- judging

class Truth:
    """Where the cows really were, from the sim's own logs."""

    def __init__(self, sim_dir: Path):
        with np.load(sim_dir / "state.npz") as z:
            meta = json.loads(z["meta"].tobytes())
        self.book = FenceBook()
        for version, rings, active_from, created in meta["fences"]:
            self.book.add(FenceRecord(version, [[tuple(p) for p in r] for r in rings], active_from, created))
        cols = ["t_s", "cow", "x", "y", "gps_valid", "fence", "soc"]
        with open(sim_dir / "track.csv") as f:
            head = f.readline().strip().split(",")
            whole = (line for line in f if line.endswith("\n") and line.count(",") == len(head) - 1)
            data = np.loadtxt(whole, delimiter=",", usecols=[head.index(c) for c in cols], ndmin=2)
        data = data.reshape(-1, len(cols))
        t = {c: data[:, i] for i, c in enumerate(cols)}
        # Metres outside the fence each collar is running; 0 when inside or without a fence.
        out = np.zeros(len(data))
        for v, rec in self.book.by_version.items():
            m = np.flatnonzero(t["fence"] == v)
            if len(m):
                gone = m[~shapely.contains_xy(rec.poly, t["x"][m], t["y"][m])]
                out[gone] = shapely.distance(rec.poly, shapely.points(t["x"][gone], t["y"][gone]))
        t["out_m"] = out
        self.cows = {}
        for cow in np.unique(t["cow"]).astype(int):
            m = t["cow"] == cow
            order = np.argsort(t["t_s"][m], kind="stable")
            self.cows[int(cow)] = {k: v[m][order] for k, v in t.items()}
        self.end_s = float(t["t_s"].max()) if len(data) else 0.0
        self.pulses = defaultdict(list)
        if (sim_dir / "pulses.csv").exists():
            for r in csv.DictReader(open(sim_dir / "pulses.csv")):
                if r.get("truly_heading_in") not in (None, ""):
                    self.pulses[int(r["cow"])].append(float(r["t_s"]))

    def window(self, cow: int, a: float, b: float) -> dict:
        c = self.cows.get(cow)
        if c is None:
            return {}
        i, j = np.searchsorted(c["t_s"], [a, b + 1e-6])
        return {k: v[i:j] for k, v in c.items()}

    def escapes(self) -> list[dict]:
        """Every stretch of at least OUT_S seconds more than OUT_M past the fence the collar was running."""
        found = []
        for cow, c in self.cows.items():
            far = c["out_m"] > OUT_M
            edges = np.flatnonzero(np.diff(np.concatenate([[False], far, [False]]).astype(int)))
            for i, j in zip(edges[::2], edges[1::2]):
                a, b = float(c["t_s"][i]), float(c["t_s"][j - 1])
                if b - a >= OUT_S:
                    found.append({"cow": cow, "from_s": a, "to_s": b, "max_m": float(c["out_m"][i:j].max())})
        return found


def judge_alerts(alerts: list[dict], truth: Truth, t0: float, injected: list[dict], interval_s: int,
                 pulses_per_day: int = 5) -> list[dict]:
    """Adds a verdict to each alert: "true", "false" (nothing behind it) or "injected" (a fault we caused)."""
    versions = sorted(truth.book.by_version.values(), key=lambda r: r.created_at)
    for al in alerts:
        t = al["raised_ranch"] - t0  # sim seconds
        kind, cow = al["type"], (al["collar_id"] - FIRST_ID if al["collar_id"] is not None else None)
        # Disruption times are in sim hours; allow an hour afterwards for things to catch up.
        near = [d["what"] for d in injected if d["from_h"] * 3600 - 60 <= t <= d["to_h"] * 3600 + 3600]
        verdict, note = "false", ""
        if kind in ("escape", "outside_fence"):
            w = truth.window(cow, t - 900, t + 120)
            far = float(w["out_m"].max()) if w and len(w["out_m"]) else 0.0
            verdict, note = ("true" if far > 0 else "false"), f"truly up to {far:.0f} m out"
        elif kind == "many_pulses":
            day = (al["raised_ranch"] // 86400) * 86400 - t0
            n = sum(1 for p in truth.pulses.get(cow, []) if day <= p <= t + 60)
            verdict, note = ("true" if n >= pulses_per_day else "false"), f"{n} pulses that day"
        elif kind == "low_battery":
            w = truth.window(cow, t - 3600, t + 120)
            soc = float(w["soc"].min()) if w and len(w["soc"]) else 1.0
            verdict, note = ("true" if soc < 0.25 else "false"), f"true charge {100 * soc:.0f} %"
        elif kind == "gps_lost":
            w = truth.window(cow, t - 1.5 * interval_s - 60, t)
            ok = float(w["gps_valid"].mean()) if w and len(w["gps_valid"]) else 0.0
            verdict, note = ("true" if ok < 0.5 else "false"), f"receiver could fix {100 * ok:.0f} % of the time"
        elif kind == "fence_behind":
            current = max((r for r in versions if r.created_at - t0 <= t), key=lambda r: r.created_at, default=None)
            behind = 0
            for c in truth.cows:
                w = truth.window(c, t - 120, t)
                behind += bool(current and w and len(w["fence"]) and w["fence"][-1] != current.version)
            verdict, note = ("true" if behind else "false"), f"{behind} collars truly behind"
        if verdict == "false" and near and kind in ("base_offline", "radio_offline", "herd_silent", "collar_silent",
                                                     "fence_behind", "gps_lost"):
            verdict, note = "injected", ", ".join(sorted(set(near)))
        al.update(verdict=verdict, note=note, sim_h=round(t / 3600, 2), cow=cow)
    return alerts


def missed_escapes(escapes: list[dict], alerts: list[dict], t0: float) -> list[dict]:
    """Real escapes with no escape or outside-fence alert open at any time while the animal was out."""
    missed = []
    for e in escapes:
        told = any(a["collar_id"] == FIRST_ID + e["cow"] and a["type"] in ("escape", "outside_fence")
                   and a["raised_ranch"] - t0 <= e["to_s"] + 1800
                   and (a.get("cleared_sim_s") is None or a["cleared_sim_s"] >= e["from_s"] - 1800)
                   for a in alerts)
        if not told:
            missed.append(e)
    return missed


def growth(samples: list[dict], key: str) -> dict:
    """First and last value, and the slope per sim day over the second half of the run (after warm-up)."""
    pts = [(float(s["sim_h"]) / 24, float(s[key])) for s in samples if s.get(key) not in ("", None) and float(s[key]) > 0]
    if len(pts) < 4:
        return {}
    half = [p for p in pts if p[0] >= pts[-1][0] / 2]
    x, y = np.array(half).T
    slope = float(np.polyfit(x, y, 1)[0]) if len(half) >= 3 and np.ptp(x) > 0 else 0.0
    return {"start": pts[min(3, len(pts) - 1)][1], "end": pts[-1][1], "max": max(p[1] for p in pts),
            "per_day": round(slope, 2)}


def report(run: Path) -> dict:
    run = Path(run).resolve()
    info = json.loads((run / "soak.json").read_text())
    args, injected = info["args"], info.get("disruptions", [])
    t0 = datetime.fromisoformat(info["start"]).replace(tzinfo=timezone.utc).timestamp()
    samples = list(csv.DictReader(open(run / "samples.csv")))
    truth = Truth(run / "sim")
    try:
        summary = json.loads((run / "sim/summary.json").read_text())
    except (OSError, ValueError):
        summary = None
    heard = {}
    for r in csv.DictReader(open(run / "sim/events.csv")):
        if r.get("seq"):
            heard[(FIRST_ID + int(r["cow"]), int(r["seq"]), r["name"])] = float(r["rx_s"])

    with psycopg.connect(info["db"], connect_timeout=5, options="-c search_path=ranch_live,public") as db:
        stored = {tuple(r) for r in db.execute("SELECT collar_id, seq, name FROM event").fetchall()}
        duplicates = db.execute("SELECT count(*) FROM (SELECT 1 FROM event GROUP BY collar_id, seq, code, collar_time "
                                "HAVING count(*) > 1) d").fetchone()[0]
        reports = db.execute("SELECT count(*) FROM report").fetchone()[0]
        per_collar = db.execute("SELECT collar_id, count(*), max(gap) FROM (SELECT collar_id, extract(epoch FROM "
                                "time - lag(time) OVER (PARTITION BY collar_id ORDER BY time)) AS gap FROM report) r "
                                "GROUP BY collar_id").fetchall()
        running = Counter(r[0] for r in db.execute("SELECT fence_running FROM collar").fetchall())
        # cleared_at is wall time: turn it into sim time with the samples (wall seconds -> sim hours).
        started = db.execute("SELECT extract(epoch FROM min(first_seen)) FROM collar").fetchone()[0]
        alert_rows = db.execute("SELECT collar_id, type, message, raised_ranch, extract(epoch FROM raised_at), "
                                "extract(epoch FROM cleared_at) FROM alert ORDER BY id").fetchall()
    alerts = []
    for collar, kind, message, raised, raised_wall, cleared_wall in alert_rows:
        cleared = None
        if cleared_wall is not None:  # the same offset between ranch and wall time as when it was raised
            cleared = (raised - t0) + (float(cleared_wall) - float(raised_wall)) * max(args["speed"], 1.0)
        alerts.append({"collar_id": collar, "type": kind, "message": message, "raised_ranch": raised,
                       "cleared_sim_s": cleared})
    interval_s = 600
    judge_alerts(alerts, truth, t0, injected, interval_s)
    escapes = truth.escapes()
    missed = missed_escapes(escapes, alerts, t0)

    sim_h = float(samples[-1]["sim_h"] or 0) if samples else 0.0
    days = max(sim_h / 24, 1e-9)
    due = {k for k, t in heard.items() if t < sim_h * 3600 - 1800}
    lost = sorted(due - stored)
    logs = {}
    for name in PROCS:
        text = (run / f"{name}.log").read_text(errors="replace") if (run / f"{name}.log").exists() else ""
        lines = text.splitlines()
        bad = [x for x in lines if re.search(r"\b(WARNING|ERROR|CRITICAL)\b|^engine: ", x)]
        shapes = Counter(re.sub(r"\d+", "N", re.sub(r"^[\d-]+ [\d:,]+ ", "", x))[:160] for x in bad)
        logs[name] = {"tracebacks": text.count("Traceback"), "warnings": len(bad), "common": shapes.most_common(6)}

    grow = {k: growth(samples, k) for k in ("engine_rss_mb", "agent_rss_mb", "sim_rss_mb", "engine_fds", "agent_fds",
                                            "db_mb", "agent_db_mb", "run_mb", "api_state_ms")}
    cpu = {}
    wall = float(samples[-1]["wall_s"]) if samples else 0.0
    for name in PROCS:  # restarts reset the counter, so add up the increases
        vals = [float(s[f"{name}_cpu_s"]) for s in samples if s.get(f"{name}_cpu_s") not in ("", None)]
        used = sum(max(0.0, b - a) for a, b in zip([0.0] + vals, vals))
        cpu[name] = round(used / days, 1)
    backlog = [int(s["agent_backlog"]) for s in samples if s.get("agent_backlog") not in ("", None)]

    verdicts = defaultdict(Counter)
    for a in alerts:
        verdicts[a["type"]][a["verdict"]] += 1
    silent = max((float(r[2] or 0) for r in per_collar), default=0.0)
    failures = list(info.get("crashes", []))
    failures += [f"{n}: {x['tracebacks']} tracebacks in the log" for n, x in logs.items() if x["tracebacks"]]
    if lost:
        failures.append(f"{len(lost)} events the radio heard are not in the database")
    if duplicates:
        failures.append(f"{duplicates} events stored twice")
    if summary and summary["violations"]:
        failures.append(f"{len(summary['violations'])} safety rule violations")
    if len(per_collar) < args["cows"]:
        failures.append(f"only {len(per_collar)} of {args['cows']} collars ever reported")
    result = {
        "commit": info.get("commit"), "args": args, "finished": summary is not None, "sim_days": round(sim_h / 24, 3),
        "wall_h": round(wall / 3600, 2), "failures": failures, "disruptions": injected,
        "events": {"heard": len(heard), "stored": len(stored), "lost": [list(k) for k in lost[:20]],
                   "duplicates": duplicates},
        "reports": {"stored": reports, "per_collar_day": round(reports / max(len(per_collar), 1) / days, 1),
                    "longest_gap_min": round(silent / 60, 1)},
        "fence_running": dict(running), "alerts": {k: dict(v) for k, v in sorted(verdicts.items())},
        "false_alerts": [a for a in alerts if a["verdict"] == "false"][:50],
        "escapes": {"real": len(escapes), "missed": missed[:50], "missed_count": len(missed),
                    "yardstick": f"more than {OUT_M:.0f} m past the fence for {OUT_S // 60} min or longer"},
        "growth": grow, "cpu_s_per_sim_day": cpu, "agent_backlog_max": max(backlog, default=0),
        "safety": summary["decision"] if summary else None, "logs": logs,
    }
    (run / "result.json").write_text(json.dumps(result, indent=1, default=float))
    (run / "report.md").write_text(markdown(result))
    print(markdown(result))
    return result


def markdown(r: dict) -> str:
    a, g = r["args"], r["growth"]
    out = [f"# Soak: {a['cows']} cows, {r['sim_days']} sim days in {r['wall_h']} h (speed {a['speed']:g}, seed "
           f"{a['seed']}, plan {a['plan']}, commit {r['commit']}){'' if r['finished'] else ' — still running or cut off'}",
           "", "**Failures:** " + ("none" if not r["failures"] else "")]
    out += [f"- {f}" for f in r["failures"]]
    if r["disruptions"]:
        out += ["", "Injected: " + ", ".join(f"{d['what']} @ {d['from_h']:g} h" for d in r["disruptions"])]
    e, rep = r["events"], r["reports"]
    out += ["", f"Events heard {e['heard']}, stored {e['stored']}, lost {len(e['lost'])}, doubled {e['duplicates']}. "
            f"Reports {rep['stored']} ({rep['per_collar_day']} per collar per day, longest gap "
            f"{rep['longest_gap_min']} min). Fence running now (version: collars): {r['fence_running']}.",
            "", "## Alerts against the truth", "", "| Alert | true | false | injected |", "|---|---|---|---|"]
    out += [f"| {k} | {v.get('true', 0)} | {v.get('false', 0)} | {v.get('injected', 0)} |"
            for k, v in r["alerts"].items()] or ["| none | | | |"]
    x = r["escapes"]
    out += ["", f"Real escapes ({x['yardstick']}): {x['real']}, with no alert: {x['missed_count']}."]
    for m in x["missed"][:10]:
        out.append(f"- cow {m['cow']}: sim hour {m['from_s'] / 3600:.2f} to {m['to_s'] / 3600:.2f}, up to {m['max_m']:.0f} m")
    for al in r["false_alerts"][:10]:
        out.append(f"- false {al['type']} (cow {al['cow']}, hour {al['sim_h']}): {al['note']}")
    out += ["", "## Growth", "", "| What | start | end | max | per sim day |", "|---|---|---|---|---|"]
    out += [f"| {k} | {v['start']:g} | {v['end']:g} | {v['max']:g} | {v['per_day']:+g} |" for k, v in g.items() if v]
    out += ["", f"CPU seconds per sim day: {r['cpu_s_per_sim_day']}. Largest upload backlog: {r['agent_backlog_max']}."]
    if r["safety"]:
        out += ["", "## Sim summary", "", ", ".join(f"{k} {v}" for k, v in r["safety"].items())]
    out += ["", "## Logs"]
    for name, x in r["logs"].items():
        out.append(f"- {name}: {x['tracebacks']} tracebacks, {x['warnings']} warnings")
        out += [f"  - {n}x `{text}`" for text, n in x["common"]]
    return "\n".join(out) + "\n"


def cmd_report(a) -> int:
    return 1 if report(Path(a.dir))["failures"] else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(required=True)
    r = sub.add_parser("run", help="start a ranch and watch it")
    r.add_argument("dir")
    r.add_argument("--cows", type=int, default=100)
    r.add_argument("--days", type=float, default=3.0, help="sim days")
    r.add_argument("--speed", type=float, default=60.0, help="times real time (1 = a real run)")
    r.add_argument("--seed", type=int, default=1)
    r.add_argument("--plan", default="shift", choices=["static", "shift", "shapes", "strip"])
    r.add_argument("--move-days", type=float, default=0.5)
    r.add_argument("--track-s", type=int, default=30)
    r.add_argument("--sample-s", type=float, default=15.0, help="real seconds between measurements")
    r.add_argument("--disrupt", action="store_true",
                   help="kill the agent, restart the engine, drop database connections, radio outages and reboots")
    r.add_argument("--db", help="use this empty database instead of a throwaway container")
    r.add_argument("--keep-db", action="store_true")
    r.set_defaults(func=cmd_run)
    p = sub.add_parser("report", help="judge a run folder (needs its database still up)")
    p.add_argument("dir")
    p.set_defaults(func=cmd_report)
    argv = list(sys.argv[1:] if argv is None else argv)
    cut = argv.index("--") if "--" in argv else len(argv)  # everything after -- goes to opsim.run
    a = ap.parse_args(argv[:cut])
    a.sim_args = argv[cut + 1:]
    sys.exit(a.func(a))


if __name__ == "__main__":
    main()
