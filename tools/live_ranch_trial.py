"""The public ranch's layout on this computer: the demo herd, the fake owner holding still (`static`), then the four
paddocks, troughs and looping rotation `tools/seed_live_demo.py` gives the live ranch. Reports whether the rotation's
moves finish, and where the herd stands while they wait. Made to check why the live ranch's first move stuck at
"waiting for 27 to be across" (PLAN §3 item 1).

    python tools/live_ranch_trial.py --seeds 1 2 --before-days 1 --after-days 2 --jobs 2 --out runs/live-trial

Needs the firmware simulator built, `pip install -e '.[dev]'`, and docker (or OP_TEST_DB). Time steps 1 s; about
3 minutes of wall time a simulated day.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from engine.api import create_app
from engine.config import Settings
from engine.resources import Capacity, ResourceBudget
from engine.sandbox_runner import Supervisor
from opsim.cattle.herd import WHY

sys.path.insert(0, str(Path(__file__).resolve().parent))
from herd_move_trial import _database, _one_db  # noqa: E402
from trial_jobs import run_jobs  # noqa: E402
from seed_live_demo import X_SPLIT, Y_SPLIT, paddocks  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MINE = {"X-Ranch": "mine"}
SYNC_S = 60
START = datetime(2026, 6, 10, 7, tzinfo=timezone(timedelta(hours=-7)))


def trial(db_url: str, work: Path, seed: int = 1, before_s: int = 86400, after_s: int = 2 * 86400) -> dict:
    settings = Settings(db=db_url, password="ranch-password", agent_token="agent-token", sandbox=True, public=True,
                        tick_s=3600)
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/sandbox", json={"preset": "demo"}).status_code == 201
        reset = client.post("/api/sandbox/reset", json={"overrides": {
            "run": {"seed": seed, "days": (before_s + after_s) / 86400 + 1, "start": START.isoformat()},
            "fence": {"plan": "static", "edits_per_week": 0.0}}})
        assert reset.status_code == 200, reset.text
        budget = ResourceBudget(work, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(client.app.state.db, settings, ROOT / "sim" / "ranches", work, limit=1, budget=budget)
        try:
            boss.tick()
            return _run(client, next(iter(boss.sessions.values())), seed, before_s, after_s)
        finally:
            boss.close()


def sample_due(next_at: int, now: int, every: int = 3600) -> tuple[bool, int]:
    """Is an hourly sample due at `now`, and when is the next one. Hours count from the observation start, not from
    the 60 s sync grid: a 61 s warm-up gave no samples at all (Codex audit #68 P2)."""
    if now < next_at:
        return False, next_at
    while next_at <= now:
        next_at += every
    return True, next_at


def _run(client, session, seed, before_s, after_s) -> dict:
    runner = session.runner
    herd, pasture = runner.herd, runner.pasture

    def step(seconds: int, each=None):
        for _ in range(seconds):
            runner.step(session.steps)
            session.steps += 1
            if session.steps % SYNC_S == 0:
                session.sync(60, False)
                if each:
                    each()

    def ask(method, path, **kw):
        r = client.request(method, f"/api/{path}", headers=MINE, **kw)
        assert r.status_code < 300, (path, r.status_code, r.text)
        return r.json()

    session.sync(60, False)
    step(before_s)
    lonlat = lambda x, y: list(pasture.to_lonlat(x, y))  # noqa: E731
    ids = []
    for name, ((x0, y0, x1, y1), (tx, ty)) in paddocks(pasture.width, pasture.height).items():
        ring = [lonlat(x0, y0), lonlat(x1, y0), lonlat(x1, y1), lonlat(x0, y1)]
        ids.append(ask("POST", "paddocks", json={"name": name, "inclusion": ring})["id"])
        lon, lat = lonlat(tx, ty)
        if not any(abs(m["lon"] - lon) < 2e-4 and abs(m["lat"] - lat) < 2e-4 for m in ask("GET", "state")["marks"]):
            ask("POST", "marks", json={"kind": "water", "name": f"{name} trough", "lon": lon, "lat": lat})
    ask("POST", "rotation", json={"steps": [{"paddock_id": i, "days": 2.0} for i in ids], "loop": True,
                                  "accept_warnings": True})
    begin = runner.now()
    timeline, moves = [], []
    next_at = [begin + 3600]  # samples on the hour after the rotation starts, wherever the 60 s sync falls (#68 P2)

    def watch():
        now = runner.now()
        due, next_at[0] = sample_due(next_at[0], now)
        if not due:
            return
        mv, rot = ask("GET", "move"), ask("GET", "rotation") or {}
        quad = Counter(("W" if x < X_SPLIT else "E") + ("S" if y < Y_SPLIT else "N") for x, y in zip(herd.x, herd.y))
        why = Counter(WHY[int(i)] for i in herd.why)
        row = {"h": round((now - begin) / 3600), "move": mv.get("state") if mv else None,
               "reason": (mv or {}).get("reason"), "across": (mv or {}).get("across"),
               "needed": (mv or {}).get("needed"), "rotation_step": rot.get("i"), "herd": dict(quad),
               "thirsty": int((herd.water_owed > herd.par.thirst_trip_l).sum())}
        row["why"] = dict(why.most_common(4))
        # Which trough each cow would head for now, and how much she has learned to keep away from each (F7): tells
        # a walk back to the old trough that is only nearer from one that fear of the new one drives.
        place = lambda x, y: ("W" if x < X_SPLIT else "E") + ("S" if y < Y_SPLIT else "N")  # noqa: E731
        waters = [place(x, y) for x, y in herd.p.waters]
        idx = np.arange(herd.n)
        wx, wy = herd.water_for(idx) if hasattr(herd, "water_for") else herd.p.nearest_water(herd.x, herd.y)
        row["trough"] = dict(Counter(place(x, y) for x, y in zip(wx, wy)))
        if hasattr(herd, "water_fear_of"):
            fear = herd.water_fear_of(idx)
            row["fear"] = {w: round(float(fear[:, j].mean()), 3) for j, w in enumerate(waters)}
        row["centre"] = [round(float(herd.x.mean())), round(float(herd.y.mean()))]
        timeline.append(row)

    step(after_s, watch)
    # Every move's outcome from the engine's own move log, not from hourly polls (a move that ends between two
    # samples was missed before; Codex #68 P2).
    from engine import moves as engine_moves
    with session.db.connection() as conn:
        log = engine_moves.history(conn, begin)
    moves = [[m["name"], m["ended"], m["state"], round((m["ended"] - m["begin"]) / 3600, 1)]
             for m in log if m.get("ended")]
    active = [m["name"] for m in log if not m.get("ended")]
    first = next((m for m in moves if m[2] == "complete"), None)
    expected = after_s // 3600
    return {"seed": seed, "before_s": before_s, "after_s": after_s, "moves_done": moves, "moves_active_at_end": active,
            "moves_started": len(log), "samples_expected": expected, "samples": len(timeline),
            "first_move_h": first[3] if first else None, "last": timeline[-1] if timeline else None,
            "timeline": timeline}


def _job(admin: str, args: dict) -> dict:
    return _one_db(admin, args, trial)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2])
    ap.add_argument("--before-days", type=float, default=1.0)
    ap.add_argument("--after-days", type=float, default=2.0)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--out", type=Path, default=Path("runs/live-trial"))
    ap.add_argument("--fresh", action="store_true", help="forget finished runs in --out and run them all again")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    admin, container = _database()
    try:
        jobs = [{"work": str(a.out), "seed": s, "before_s": int(a.before_days * 86400),
                 "after_s": int(a.after_days * 86400)} for s in a.seeds]
        # Each run is saved as it finishes; run again with the same --out to carry on (tools/trial_jobs.py).
        results = run_jobs(a.out, jobs, partial(_job, admin), a.jobs, fresh=a.fresh)
    finally:
        if container:
            import subprocess
            subprocess.run(["docker", "rm", "-f", container], capture_output=True)
    for r in results:
        print(json.dumps({k: v for k, v in r.items() if k != "timeline"}))
    return 0


if __name__ == "__main__":
    np.seterr(all="ignore")
    raise SystemExit(main())
