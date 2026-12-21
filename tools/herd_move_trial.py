"""Try Move herd in the simulator: real collar firmware, base agent, engine and database, simulated cows.

Two 7.8 ha paddocks side by side, a trough in each (the layout the design was first tried in, herd-move-scope §5). The
herd grazes the west one, then at 7 in the morning the engine is asked to move it east, exactly as the app would ask.
Time steps 1 s; the engine takes its turn every 60 simulated seconds, as the sandbox does at 60x.

    python tools/herd_move_trial.py --seeds 1 2 3 4 --grazed 0.25 1 --jobs 8 --out runs/herd-move

`--grazed` multiplies the old paddock's grass when the move starts (1 leaves it). Needs the firmware simulator built,
`pip install -e '.[dev]'`, and docker (or OP_TEST_DB, an admin connection URL). About 10 minutes a run.

The numbers say what these simulated cows did. The cow model was never fitted to paddock moves.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import tempfile
import time
import sys
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from engine.api import create_app
from engine.config import Settings
from engine.resources import Capacity, ResourceBudget
from engine.sandbox_runner import Supervisor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from trial_jobs import run_jobs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MINE = {"X-Ranch": "mine"}
WIDTH, HEIGHT, EDGE = 400.0, 400.0, 200.0  # the west paddock ends at EDGE; the east one begins there
OUTSIDE_NEW, ESCAPED = 4, 3                # collar states
SYNC_S = 60
# The old paddock's trough: at its far end (the layout so far), or by the side the herd leaves from, so the back of a
# guided fence can come forward without passing it.
OLD_WATER_X = {"back": 40.0, "front": 170.0}
MOVE_AT = datetime(2026, 6, 10, 7, tzinfo=timezone(timedelta(hours=-7)))


def trial(db_url: str, work: Path, seed: int = 1, cows: int = 30, before_s: int = 2 * 86400, after_s: int = 2 * 86400,
          grazed: float = 1.0, close_at: float = 0.9, mode: str = "open", guide_version: int = 6,
          report_min: int | None = None, lag_report_min: int | None = None, water: str = "back") -> dict:
    """One run on an empty database. Returns what happened from the move's start for `after_s` seconds. The move is
    asked for at 7 in the morning, ranch time (cows lie down at night)."""
    pasture = {"width": WIDTH, "height": HEIGHT, "water": [OLD_WATER_X[water], 200.0], "more_water": [[360.0, 200.0]]}
    with trial_ranch(db_url, work, seed, cows, before_s, after_s, pasture) as (client, session):
        extra = {"guide_version": guide_version, "report_min": report_min, "lag_report_min": lag_report_min}
        return _run(client, session, before_s, after_s, grazed, close_at,
                    {"seed": seed, "cows": cows, "grazed": grazed, "mode": mode, "water": water, **(extra if mode == "guide" else {})},
                    mode, extra if mode == "guide" else {})


@contextmanager
def trial_ranch(db_url, work, seed, cows, before_s, after_s, pasture):
    """Isolated simulator with the engine, base and host firmware on one clock."""
    first = datetime.fromtimestamp(MOVE_AT.timestamp() - before_s, MOVE_AT.tzinfo)
    settings = Settings(db=db_url, password="ranch-password", agent_token="agent-token", sandbox=True, public=True,
                        tick_s=3600)
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/sandbox", json={"preset": "nm-dry-cows"}).status_code == 201
        reset = client.post("/api/sandbox/reset", json={"overrides": {
            "run": {"cows": cows, "seed": seed, "days": (before_s + after_s) / 86400 + 1, "start": first.isoformat()},
            "pasture": pasture,
            "fence": {"plan": "static", "size": 1.0}}})
        assert reset.status_code == 200, reset.text
        budget = ResourceBudget(work, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(client.app.state.db, settings, ROOT / "sim" / "ranches", work, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            yield client, session
        finally:
            boss.close()


def _run(client, session, before_s, after_s, grazed, close_at, result, mode="open", extra=None) -> dict:
    runner, sim = session.runner, session.runner.sim
    tally = {"warnings": 0}
    sounding = np.zeros(result["cows"], dtype=bool)

    def step(seconds: int, each=None):
        nonlocal sounding
        for _ in range(seconds):
            runner.step(session.steps)
            session.steps += 1
            on = sim.out["buzzer_hz"] > 0
            tally["warnings"] += int((on & ~sounding).sum())
            sounding = on.copy()
            if each:
                each()
            if session.steps % SYNC_S == 0:
                session.sync(60, False)

    def ask(method, path, **kw):
        r = client.request(method, f"/api/{path}", headers=MINE, **kw)
        assert r.status_code < 300, (path, r.status_code, r.text)
        return r.json()

    def paddock(west, east):
        corners = [(west, 5), (east, 5), (east, HEIGHT - 5), (west, HEIGHT - 5)]
        return [list(runner.pasture.to_lonlat(x, y)) for x, y in corners]

    session.sync(60, False)
    ask("POST", "fences", json={"inclusion": paddock(5, EDGE), "name": "West", "accept_warnings": True})
    step(before_s - 86400 if before_s > 86400 else 0)
    first_day = min(before_s, 86400)
    mark = tally["warnings"], runner.metrics.pulses
    step(first_day)
    result["day_before"] = {"warnings": tally["warnings"] - mark[0], "pulses": runner.metrics.pulses - mark[1],
                            "seconds": first_day}
    state = ask("GET", "state")
    assert state["fence"]["delivery"]["running"] == result["cows"], state["fence"]["delivery"]
    if grazed < 1:  # the old paddock is grazed down, which is why one moves
        runner.pasture.grass[:int(EDGE / runner.pasture.cell), :] *= grazed

    move = ask("POST", "move", json={"inclusion": paddock(EDGE, WIDTH - 5), "name": "East", "close_at": close_at,
                                     "accept_warnings": True, "mode": mode,
                                      **{k: v for k, v in (extra or {}).items() if v is not None}})
    start, begin = runner.now(), move["begin"]
    mark = tally["warnings"], runner.metrics.pulses, runner.metrics.escapes
    outside_s = np.zeros(result["cows"])
    escaped_s = np.zeros(result["cows"])
    times = {"closing_h": None, "all_closed_h": None, "done_h": None}
    series, seen, incidents, reasons, pushes = [], {}, [], [], []
    was = sim.out["state"].copy()

    def watch():
        state = sim.out["state"]
        for i in np.flatnonzero((state != was) & np.isin(state, (ESCAPED, OUTSIDE_NEW))):
            version = int(sim.out["fence_version"][i])
            incidents.append({"h": round((runner.now() - begin) / 3600, 2), "cow": int(i),
                              "what": "escaped" if state[i] == ESCAPED else "outside at switch",
                              "had_new_fence": version == seen.get("dest"), "metres_east_of_old_line":
                              round(float(runner.herd.x[i]) - EDGE, 1),
                              # to tell why (F1 seed 3): where she is, her collar's own distance to its line, what it was doing
                              "y_m": round(float(runner.herd.y[i]), 1), "margin_m": round(float(sim.out["margin_m"][i]), 1),
                              "state_before": int(was[i]), "version": version})
        was[:] = state
        outside_s[:] += sim.out["state"] == OUTSIDE_NEW
        escaped_s[:] += sim.out["state"] == ESCAPED
        now = runner.now()
        if now % 600:
            return
        got = ask("GET", "move")
        hours = round((now - begin) / 3600, 2)
        seen.update(got)
        mark_now = [got.get("steps"), len(got.get("lagging") or {}), round(got.get("back_m") or 0), got.get("mode")]
        if not pushes or pushes[-1][1:] != mark_now:
            pushes.append([hours, *mark_now])  # guided: steps, cows behind, the back line, guide or open
        if got.get("reason") and (not reasons or reasons[-1][1] != got["reason"]):
            reasons.append([hours, got["reason"]])  # what the move said it was waiting for, as it changed
        if got.get("dest") and times["closing_h"] is None:
            times["closing_h"] = hours
        if got["state"] == "running":
            if got["dest"] and got["closed"] == got["total"] and times["all_closed_h"] is None:
                times["all_closed_h"] = hours
            series.append([hours, got["across"], got["closed"] if got["dest"] else 0,
                           int((runner.herd.x > EDGE).sum()),  # truly east of the old line
                           int((sim.out["fence_version"] == got["open"]).sum())])
        elif times["done_h"] is None:
            times["done_h"] = hours
            times["all_closed_h"] = times["all_closed_h"] or hours

    step(after_s - (runner.now() - start), watch)
    final = ask("GET", "move")
    result.update(
        move_state=final["state"], reason=final["reason"], reasons=reasons[:60], pushes=pushes[:80], **times,
        loose_cows=int((outside_s > 0).sum()), loose_cow_h=round(float(outside_s.sum()) / 3600, 3),
        loose_longest_min=round(float(outside_s.max()) / 60, 1),
        escaped_cow_h=round(float(escaped_s.sum()) / 3600, 3), escapes=runner.metrics.escapes - mark[2],
        warnings_after=tally["warnings"] - mark[0], pulses_after=runner.metrics.pulses - mark[1],
        after_s=after_s, truly_outside_new_at_end=int((runner.herd.x <= EDGE).sum()),
        violations=len(runner.metrics.violations), incidents=incidents, series=series)
    return result


# ---- the command line ----
def _database():
    """An admin connection URL, and the name of the container to remove afterwards (None if it was given)."""
    import psycopg
    if url := os.environ.get("OP_TEST_DB"):
        return url, None
    name = f"herd-move-trial-{uuid.uuid4().hex[:8]}"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    subprocess.run(["docker", "run", "-d", "--rm", "--name", name, "--network", "host", "-e", "POSTGRES_PASSWORD=test",
                    "--tmpfs", "/var/lib/postgresql/data", "openpasture-db", "-p", str(port), "-c",
                    "listen_addresses=127.0.0.1", "-c", "max_connections=200"], check=True, capture_output=True)
    url, end = f"postgresql://postgres:test@127.0.0.1:{port}/postgres", time.monotonic() + 60
    while True:
        try:
            psycopg.connect(url, connect_timeout=2).close()
            return url, name
        except psycopg.OperationalError:
            assert time.monotonic() < end, "Postgres did not start"
            time.sleep(0.5)


def _one(job) -> dict:
    admin, args = job
    return _one_db(admin, args, trial)


def _one_settings(admin: str, args: dict) -> dict:
    return _one_db(admin, args, trial)


def _one_db(admin: str, args: dict, fn) -> dict:
    """fn(db_url, work_dir, **args) on a database of its own, dropped afterwards."""
    import psycopg
    from psycopg.conninfo import make_conninfo
    name = f"trial_{uuid.uuid4().hex[:10]}"
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(f"CREATE DATABASE {name}")
    try:
        with tempfile.TemporaryDirectory(dir=args["work"]) as work:
            args = {k: v for k, v in args.items() if k not in ("work", "_job_name")}  # _job_name: trial_jobs' label, not a trial setting
            return fn(make_conninfo(admin, dbname=name), Path(work), **args)
    finally:
        with psycopg.connect(admin, autocommit=True) as c:
            c.execute(f"DROP DATABASE {name} WITH (FORCE)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4])
    ap.add_argument("--grazed", type=float, nargs="+", default=[0.25, 1.0])
    ap.add_argument("--cows", type=int, default=30)
    ap.add_argument("--before-days", type=float, default=2.0)
    ap.add_argument("--after-days", type=float, default=2.0)
    ap.add_argument("--close-at", type=float, default=0.9)
    ap.add_argument("--modes", nargs="+", default=["open"], choices=["open", "guide"])  # guide: #100
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--guide-version", type=int, nargs="+", default=[6], choices=[6, 7, 8])  # 7: push, 8: wrap
    ap.add_argument("--report-min", type=int, help="report interval during a guided move")
    ap.add_argument("--lag-report-min", type=int, help="v7: for a cow behind the push fence")
    ap.add_argument("--water", default="back", choices=sorted(OLD_WATER_X), help="where the old paddock's trough is")
    ap.add_argument("--out", type=Path, default=Path("runs/herd-move"))
    ap.add_argument("--fresh", action="store_true", help="forget finished runs in --out and run them all again")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    admin, container = _database()
    try:
        jobs = [dict(work=str(a.out), seed=seed, cows=a.cows, grazed=grazed, close_at=a.close_at, mode=mode,
                     before_s=int(a.before_days * 86400), after_s=int(a.after_days * 86400), guide_version=v,
                     report_min=a.report_min, lag_report_min=a.lag_report_min, water=a.water)
                for mode in a.modes for v in (a.guide_version if mode == "guide" else [6])
                for grazed in a.grazed for seed in a.seeds]
        # Each run is saved as it finishes; run again with the same --out to carry on (tools/trial_jobs.py).
        results = run_jobs(a.out, jobs, partial(_one_settings, admin), a.jobs, fresh=a.fresh)
    finally:
        if container:
            subprocess.run(["docker", "rm", "-f", container], capture_output=True)
    for r in results:
        print(json.dumps({k: v for k, v in r.items() if k != "series"}))


if __name__ == "__main__":
    main()
