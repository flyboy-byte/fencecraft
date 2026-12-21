"""Diagnose a simulated ranch layer by layer: run a sandbox like a visitor's and log every time a cow truly leaves or
re-enters the active fence, with what each layer (cow, collar, radio, ranch management) was doing at that moment.

    python tools/ranch_diag.py --days 2 --cows 50 --seed 1 --out /tmp/diag/a.json [--paddock 300 390]

Needs what tools/herd_move_trial.py needs (OP_TEST_DB, built firmware simulator). Truth (where the cow really is) and
belief (what her collar thinks, from the GPS fix and the fence it holds) are kept apart on purpose.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from shapely.geometry import Point, Polygon

from engine.api import create_app
from engine.config import Settings
from engine.resources import Capacity, ResourceBudget
from engine.sandbox_runner import Supervisor

ROOT = Path(__file__).resolve().parents[1]
MINE = {"X-Ranch": "mine"}
SYNC_S = 60
STATES = {0: "IDLE", 1: "WARN", 2: "PULSING", 3: "ESCAPED", 4: "OUTSIDE_ON_ACTIVATION", 5: "SAFE"}


def run(db_url, work, cows, seed, days, preset="demo", overrides=None, script=None):
    start = datetime(2026, 6, 10, 7, tzinfo=timezone(timedelta(hours=-7)))
    settings = Settings(db=db_url, password="ranch-password", agent_token="agent-token", sandbox=True, public=True,
                        tick_s=3600)
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/sandbox", json={"preset": preset}).status_code == 201
        ov = {"run": {"cows": cows, "seed": seed, "days": days + 1, "start": start.isoformat()}, **(overrides or {})}
        assert client.post("/api/sandbox/reset", json={"overrides": ov}).status_code == 200
        budget = ResourceBudget(work, probe=lambda _: Capacity(2048, 1024, None, None))
        boss = Supervisor(client.app.state.db, settings, ROOT / "sim" / "ranches", work, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            return watch(client, session, days, script)
        finally:
            boss.close()


def watch(client, session, days, script):
    runner, sim = session.runner, session.runner.sim
    pas = runner.pasture

    def ask(method, path, **kw):
        r = client.request(method, f"/api/{path}", headers=MINE, **kw)
        assert r.status_code < 300, (path, r.status_code, r.text)
        return r.json()

    def fence_poly():
        s = ask("GET", "state")
        ring = s["fence"]["inclusion"] if "inclusion" in s["fence"] else None
        return s, ring

    session.sync(60, False)
    n = runner.herd.n
    why_names = {v: k for k, v in __import__("opsim.cattle.herd", fromlist=["WHY_ID"]).WHY_ID.items()}
    poly = None
    version = None
    out_since = np.full(n, -1.0)
    deepest = np.zeros(n)
    log, spans = [], []
    t0 = runner.now()
    margin_truth = np.zeros(n)
    mah0 = sim.out["mah_used"].copy()
    safe_s = seen_s = 0

    def refresh():
        nonlocal poly, version
        s = ask("GET", "state")
        f = s["fence"]
        geo = ask("GET", "paddocks")
        return s

    def step(seconds):
        for _ in range(seconds):
            runner.step(session.steps)
            session.steps += 1
            if session.steps % SYNC_S == 0:
                session.sync(60, False)
            if session.steps % 10 == 0:
                tick()

    prev_in = None

    def tick():
        nonlocal prev_in, poly, safe_s, seen_s
        safe_s += int((sim.out["safe"] != 0).sum())
        seen_s += n
        if poly is None:
            return
        pts = [Point(x, y) for x, y in zip(runner.herd.x, runner.herd.y)]
        inside = np.array([poly.contains(p) for p in pts])
        d = np.array([poly.exterior.distance(p) for p in pts])
        truth = np.where(inside, d, -d)
        if prev_in is not None:
            for i in np.flatnonzero(inside != prev_in):
                rec = {"t_h": round((runner.now() - t0) / 3600, 3), "cow": int(i), "truth_m": round(float(truth[i]), 1),
                       "collar_margin": round(float(sim.out["margin_m"][i]), 1),
                       "state": STATES.get(int(sim.out["state"][i])), "zone": int(sim.out["zone"][i]),
                       "sound": int(sim.out["buzzer_hz"][i]), "version": int(sim.out["fence_version"][i]),
                       "why": why_names.get(int(runner.herd.why[i]), "?"), "activity": int(runner.herd.activity[i]),
                       "stopped": bool(runner.herd.stop_left[i] > 0), "turning_away": bool(runner.herd.away_left[i] > 0),
                       "gps_err_m": round(float(np.hypot(sim.out["out_x"][i] - runner.herd.x[i],
                                                         sim.out["out_y"][i] - runner.herd.y[i])), 1)}
                log.append(("left" if not inside[i] else "back", rec))
        prev_in = inside
        for i in range(n):
            if not inside[i] and out_since[i] < 0:
                out_since[i] = runner.now()
                deepest[i] = 0
            if not inside[i]:
                deepest[i] = min(deepest[i], truth[i])
            elif out_since[i] >= 0:
                spans.append({"cow": i, "min": round((runner.now() - out_since[i]) / 60, 1),
                              "deepest_m": round(float(deepest[i]), 1), "h": round((runner.now() - t0) / 3600, 1)})
                out_since[i] = -1

    def set_poly(rings_local):
        nonlocal poly
        poly = Polygon(rings_local)

    moves = []
    def mark(what):
        n_out = int((out_since >= 0).sum())
        log.append(("mark", {"what": what, "t_h": round((runner.now() - t0) / 3600, 2), "out_now": n_out}))
    ctx = {"moves": moves, "mark": mark, "t0": t0, "runner": runner, "sim": sim, "ask": ask, "set_poly": set_poly, "step": step, "pas": pas,
           "session": session, "tally": log}
    if script:
        script(ctx)
    summary = {"cows": n, "days": days}
    leaves = [r for k, r in log if k == "left"]
    summary["leaves"] = len(leaves)
    summary["cows_that_left"] = len({r["cow"] for r in leaves})
    summary["by_state_when_leaving"] = Counter(r["state"] for r in leaves)
    summary["by_why_when_leaving"] = Counter(r["why"] for r in leaves)
    summary["still_out_min"] = {int(i): round((runner.now() - out_since[i]) / 60, 1) for i in range(n) if out_since[i] >= 0}
    summary["spans"] = sorted(spans, key=lambda s: s["deepest_m"])[:15]
    summary["deepest_overall_m"] = min([s["deepest_m"] for s in spans] + [float(deepest.min())])
    summary["mah_per_cow_day"] = round(float((sim.out["mah_used"] - mah0).mean()) / ((runner.now() - t0) / 86400), 1)
    summary["safe_cow_share"] = round(safe_s / max(1, seen_s), 4)
    summary["audio"] = int(sim.out["audio_cues"].sum())
    summary["pulses"] = int(runner.metrics.pulses)
    summary["escapes"] = int(runner.metrics.escapes)
    summary["moves"] = moves
    summary["out_at_end"] = {int(i): {"min": round((runner.now() - out_since[i]) / 60, 1),
                                      "state": STATES.get(int(sim.out["state"][i])), "version": int(sim.out["fence_version"][i]),
                                      "why": why_names.get(int(runner.herd.why[i]), "?")}
                             for i in range(n) if out_since[i] >= 0}
    return {"summary": summary, "events": [(k, r) for k, r in log][:600]}


def _starting(ctx):
    """Only the Starting paddock: two days. Its box comes from the engine."""
    runner = ctx["runner"]
    ask = ctx["ask"]
    pads = ask("GET", "paddocks")
    first = pads[0] if isinstance(pads, list) else pads["paddocks"][0]
    ring = first["rings"][0]  # lon, lat pairs
    ctx["set_poly"]([ctx["pas"].to_local(p[1], p[0]) for p in ring])
    ctx["step"](int(ctx["days"] * 86400))


def _money_then_back(ctx):
    """The owner's ranch (2026-12-10): a big paddock around the small starting one; the herd grazes the big one, then
    is moved (guided) back into the small one. What does each layer do while the herd is pulled into the small one?"""
    runner, ask, pas, step = ctx["runner"], ctx["ask"], ctx["pas"], ctx["step"]
    small = ask("GET", "paddocks")[0]["rings"][0]
    sx = [pas.to_local(p[1], p[0]) for p in small]
    x0, x1 = min(p[0] for p in sx), max(p[0] for p in sx)
    y0, y1 = min(p[1] for p in sx), max(p[1] for p in sx)
    big = [(x0 - 150, y0 - 1300), (x1 + 450, y0 - 1300), (x1 + 450, y1 + 60), (x0 - 150, y1 + 60)]
    ctx["set_poly"](sx)
    step(int(0.5 * 86400))
    ll = lambda pts: [list(pas.to_lonlat(x, y)) for x, y in pts]
    ask("POST", "fences", json={"inclusion": ll(big), "name": "Money", "accept_warnings": True})
    ctx["set_poly"](big)
    step(int(ctx["money_days"] * 86400))
    ctx["mark"]("move asked")
    mv = ask("POST", "move", json={"inclusion": small, "name": "Starting paddock", "close_at": 0.9,
                                   "accept_warnings": True, "mode": "guide"})
    ctx["set_poly"](sx)
    for _ in range(int(ctx["after_h"] * 6)):
        step(600)
        m = ask("GET", "move")
        ctx["moves"].append([round((runner.now() - ctx["t0"]) / 3600, 2), m["state"], m.get("reason"), m.get("across"),
                             m.get("closed"), m.get("total")])
        if m["state"] != "running":
            break
    ctx["mark"]("move ended")
    step(2 * 3600)


def _money_then_send(ctx):
    """Same ranch, but the small paddock is plainly sent (not a guided move) while the herd is spread over the big one:
    every cow outside it when it switches on is OUTSIDE_ON_ACTIVATION. Do they find their way in?"""
    runner, ask, pas, step = ctx["runner"], ctx["ask"], ctx["pas"], ctx["step"]
    small = ask("GET", "paddocks")[0]["rings"][0]
    sx = [pas.to_local(p[1], p[0]) for p in small]
    x0, x1 = min(p[0] for p in sx), max(p[0] for p in sx)
    y0, y1 = min(p[1] for p in sx), max(p[1] for p in sx)
    big = [(x0 - 150, y0 - 1300), (x1 + 450, y0 - 1300), (x1 + 450, y1 + 60), (x0 - 150, y1 + 60)]
    ll = lambda pts: [list(pas.to_lonlat(x, y)) for x, y in pts]
    ask("POST", "fences", json={"inclusion": ll(big), "name": "Money", "accept_warnings": True})
    ctx["set_poly"](big)
    step(int(1.0 * 86400))
    ask("POST", "fences", json={"inclusion": small, "name": "Starting paddock", "accept_warnings": True})
    step(600)
    ctx["set_poly"](sx)
    ctx["mark"]("small fence sent")
    for h in range(int(ctx["after_h"])):
        step(3600)
        ctx["mark"](f"+{h + 1} h")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=2)
    ap.add_argument("--cows", type=int, default=50)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--preset", default="demo")
    ap.add_argument("--out", type=Path, default=Path("/tmp/diag/out.json"))
    ap.add_argument("--scenario", default="start", choices=["start", "money", "send"])
    ap.add_argument("--gnss-mode", type=float, help="firmware gnss_mode override (the demo preset uses 1.0)")
    ap.add_argument("--money-days", type=float, default=2)
    ap.add_argument("--after-h", type=float, default=16)
    a = ap.parse_args()
    import tempfile
    def script(ctx):
        ctx["days"] = a.days
        ctx["money_days"], ctx["after_h"] = a.money_days, a.after_h
        {"money": _money_then_back, "send": _money_then_send}.get(a.scenario, _starting)(ctx)
    import psycopg
    admin = os.environ["OP_TEST_DB"]
    name = f"diag_{uuid.uuid4().hex[:8]}"  # a database of its own, so runs can go side by side
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(f"CREATE DATABASE {name}")
    url = admin.replace("/postgres?", f"/{name}?", 1)
    res = run(url, Path(tempfile.mkdtemp()), a.cows, a.seed, a.days + 1, a.preset,
              overrides={"firmware": {"gnss_mode": a.gnss_mode}} if a.gnss_mode is not None else None, script=script)
    a.out.write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res["summary"], indent=1, default=str))


if __name__ == "__main__":
    main()
