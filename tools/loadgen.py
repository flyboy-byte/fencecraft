"""Load the engine with a synthetic herd and time the targets in server/docs/backend-engine.md §4.

    .venv/bin/python tools/loadgen.py --db postgresql://…/empty_database [--collars 300] [--year]

It starts its own engine on the database given (use an empty one: it fills it with made-up data). P1 sends reports for
`--collars` collars at 100x real time through the agent's HTTP route; P2-P4 time the app's queries. --year first adds a
year of reports (P6). P5 reports the engine's memory and the database's size; P7 (pulling the plug) is a bench test.
"""
from __future__ import annotations

import argparse
import os
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import psycopg

from opcodec import MT_STATUS, Status

PASSWORD, TOKEN = "load-test-password", "load-test-agent-token"


def reports_msg(collar: int, t: int, fc: int) -> dict:
    lat = 34.05 + (collar % 20) * 1e-4 + (t % 7) * 1e-5
    lon = -106.9 + (collar % 17) * 1e-4 + (t % 11) * 1e-5
    s = Status(t, round(lat * 1e7), round(lon * 1e7), 10, 9, 80, 25, 0, 0, 0, 1, (t % 86400) // 3600, 0, 0, 0, 3)
    return {"kind": "uplink", "rx_time": t + 1, "collar": collar, "type": MT_STATUS, "flags": 0, "fc": fc,
            "rssi": -95, "snr": 4.0, "via": 0, "payload": s.encode().hex()}


def percentile(v: list[float], q: float) -> float:
    return sorted(v)[int(q * (len(v) - 1))]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", required=True)
    ap.add_argument("--collars", type=int, default=300)
    ap.add_argument("--seconds", type=int, default=120, help="length of the ingest test")
    ap.add_argument("--year", action="store_true")
    a = ap.parse_args()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = {**os.environ, "OP_DB": a.db, "OP_PASSWORD": PASSWORD, "OP_AGENT_TOKEN": TOKEN, "OP_PORT": str(port)}
    log = tempfile.NamedTemporaryFile("w+", prefix="loadgen-engine-", suffix=".log", delete=False)
    engine = subprocess.Popen([sys.executable, "-m", "engine.main"], env=env, stdout=log, stderr=log,
                              cwd=Path(__file__).resolve().parents[1])
    try:
        for _ in range(100):
            try:
                httpx.get(url + "/healthz").raise_for_status()
                break
            except httpx.HTTPError:
                time.sleep(0.3)
        agent = httpx.Client(base_url=url, headers={"Authorization": f"Bearer {TOKEN}"}, timeout=60)
        token = httpx.post(url + "/api/login", json={"password": PASSWORD}).json()["token"]
        owner = httpx.Client(base_url=url, headers={"Authorization": f"Bearer {token}"}, timeout=120)
        now = int(time.time())
        seq = fc = 0

        def send(msgs):
            nonlocal seq
            items = []
            for m in msgs:
                seq += 1
                items.append({"seq": seq, "msg": m})
            t = time.perf_counter()
            agent.post("/api/agent/ingest", json={"store_id": "load", "stats": {"radio_connected": True},
                                                  "items": items}).raise_for_status()
            return time.perf_counter() - t

        send([reports_msg(1000 + i, now - 90000, 1) for i in range(a.collars)])
        if a.year:
            t = time.perf_counter()
            with psycopg.connect(a.db, options="-c search_path=ranch_live,public") as db:
                first = time.gmtime(now - 366 * 86400)
                for k in range(14):
                    y, m = divmod(first.tm_year * 12 + first.tm_mon - 1 + k, 12)
                    y2, m2 = divmod(y * 12 + m + 1, 12)
                    db.execute(f"CREATE TABLE IF NOT EXISTS report_{y}_{m + 1:02d} PARTITION OF report FOR VALUES FROM "
                               f"('{y}-{m + 1:02d}-01 00:00+00') TO ('{y2}-{m2 + 1:02d}-01 00:00+00')")
                db.execute(
                    "INSERT INTO report (time, collar_id, rx_time, geom, batt, state, fence_version, warnings, rssi, audio_today) "
                    "SELECT to_timestamp(t), c, to_timestamp(t+1), ST_SetSRID(ST_MakePoint(-106.9 + random()*0.004, "
                    "34.05 + random()*0.004), 4326), 80, 0, 1, (random() < 0.02)::int, -95, 0 "
                    "FROM generate_series(%s::bigint, %s::bigint, 600) t, generate_series(1000, %s) c "
                    "ON CONFLICT DO NOTHING", (now - 365 * 86400, now - a.seconds * 100 - 600, 999 + a.collars))
                db.commit()
                db.execute("ANALYZE report")
            print(f"a year of reports added in {time.perf_counter() - t:.0f} s")
        # P1: 100x real time. A day of reports at one per collar per 10 minutes, in agent-sized batches.
        rate = a.collars / 600 * 100  # messages per second
        sim_t, lat = now - int(a.seconds * 100), []
        start, sent, backlog = time.monotonic(), 0, 0.0
        while time.monotonic() - start < a.seconds:
            due = int((time.monotonic() - start) * rate) - sent
            if due < 1:
                time.sleep(0.02)
                continue
            due = min(due, 500)
            batch = []
            for k in range(due):
                i = sent + k
                fc += 1
                batch.append(reports_msg(1000 + i % a.collars, sim_t + int(i / rate * 100), fc + 1))
            lat.append(send(batch) / len(batch))
            sent += due
            backlog = (time.monotonic() - start) * rate - sent
        print(f"P1  {sent} messages at {rate:.0f}/s for {a.seconds} s: {backlog:.0f} behind at the end, per message "
              f"p50 {1000 * percentile(lat, .5):.1f} ms, p99 {1000 * percentile(lat, .99):.1f} ms")

        def timed(path, n=15):
            out = []
            for _ in range(n):
                t = time.perf_counter()
                r = owner.get(path)
                r.raise_for_status()
                out.append((time.perf_counter() - t) * 1000)
            return statistics.median(out), max(out), len(r.content)

        for name, path in (("P2  live map", "/api/state"),
                           ("P3  one animal, 24 h", "/api/collars/1000/track?hours=24"),
                           ("P4  grazing heat map, 1 day", "/api/heatmap?hours=24"),
                           ("    history, 4 days hourly", "/api/stats/hourly?hours=96"),
                           ("    per animal, 4 days", "/api/stats/animals?hours=96"),
                           ("    per animal, 31 days", "/api/stats/animals?hours=744")):
            med, worst, size = timed(path, 5 if "31 days" in name else 15)
            print(f"{name}: median {med:.0f} ms, worst {worst:.0f} ms, {size // 1024} KB")
        rss = next(int(line.split()[1]) for line in open(f"/proc/{engine.pid}/status") if line.startswith("VmRSS"))
        with psycopg.connect(a.db, options="-c search_path=ranch_live,public") as db:
            rows, size = db.execute("SELECT (SELECT count(*) FROM report), "
                                    "pg_size_pretty(pg_database_size(current_database()))").fetchone()
        print(f"P5  engine memory {rss // 1024} MB; database {size} for {rows} reports")
        errors = Path(log.name).read_text().count(" ERROR ")
        if errors:
            sys.exit(f"the engine logged {errors} errors: {log.name}")
        os.unlink(log.name)
    finally:
        engine.terminate()
        engine.wait(timeout=20)


if __name__ == "__main__":
    main()
