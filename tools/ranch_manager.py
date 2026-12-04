#!/usr/bin/env python3
"""A simulated ranch manager, slices A and B (F29, docs/audits/codex-sim-owner-scope-2026-12-02.md).

It sees only what the app sees (collar reports through the engine's API), decides with a pure function, and writes
every decision to a log. In shadow (the default) that is all. With --act it starts the saved rotation through the
engine's own workflow and never accepts a warning for you. Not built: field tasks (slice C).

  OP_PASSWORD=... python tools/ranch_manager.py --url http://127.0.0.1:5763 --log runs/manager.jsonl [--act]
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import time
import urllib.error
import urllib.request

STALE_S = 3 * 3600
STUCK_S = 24 * 3600
ROTATE_DAYS = 2.0


def observe(state: dict) -> dict:
    """The bounded view: only fields a rancher's app has."""
    move = state.get("move") or {}
    return {"t": state["ranch_time"],
            "collars": [{"id": c["id"], "last_rx": c.get("last_rx")} for c in state["collars"]],
            "paddocks": [p["id"] for p in state.get("paddocks") or []],
            "rotation": (state.get("rotation") or {}).get("state"),
            "rotation_reason": (state.get("rotation") or {}).get("reason"),
            "move": None if move.get("state") != "running" else
            {"name": move.get("name"), "started": move.get("started"), "reason": move.get("reason")}}


def decide(obs: dict) -> list[dict]:
    """Same observations, same decisions. Each: {"do", "why", "key"}; the key stops a decision being logged twice."""
    out = []
    t = obs["t"]
    for c in obs["collars"]:
        if not c["last_rx"] or t - c["last_rx"] > STALE_S:
            out.append({"do": "inspect_collar", "collar": c["id"], "key": f"stale:{c['id']}:{c['last_rx']}",
                        "why": "nothing heard from this collar for over 3 h"})
    move = obs["move"]
    if move and t - move["started"] > STUCK_S:
        out.append({"do": "ask_person", "key": f"stuck:{move['started']}",
                    "why": f"the move to {move['name']} has run over a day: {move['reason']}"})
    if obs["rotation_reason"]:
        out.append({"do": "ask_person", "key": f"rotation:{obs['rotation_reason']}", "why": obs["rotation_reason"]})
    if obs["rotation"] != "running" and not move:
        if len(obs["paddocks"]) >= 2:
            out.append({"do": "start_rotation", "key": f"rotate:{obs['paddocks']}",
                        "why": "saved paddocks and no rotation running",
                        "body": {"steps": [{"paddock_id": i, "days": ROTATE_DAYS} for i in obs["paddocks"]],
                                 "loop": True}})
        else:
            out.append({"do": "wait", "key": "paddocks", "why": "fewer than two saved paddocks: nothing to rotate"})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--url", default=os.environ.get("OP_URL", "http://127.0.0.1:5763"))
    ap.add_argument("--log", default="runs/manager.jsonl")
    ap.add_argument("--every", type=float, default=600, help="seconds between looks")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--act", action="store_true", help="carry out rotation starts (default: shadow, log only)")
    a = ap.parse_args()
    web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(path, body=None):
        req = urllib.request.Request(f"{a.url}/api/{path}", data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with web.open(req, timeout=30) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")

    code, _ = call("login", {"password": os.environ["OP_PASSWORD"]})
    if code != 200:
        raise SystemExit(f"login failed ({code})")
    os.makedirs(os.path.dirname(a.log) or ".", exist_ok=True)
    seen = set()
    if os.path.exists(a.log):  # a restart doesn't redo what it already decided
        with open(a.log) as f:
            seen = {json.loads(line)["key"] for line in f if line.strip()}
    while True:
        code, state = call("state")
        if code == 200:
            obs = observe(state)
            for d in decide(obs):
                if d["key"] in seen:
                    continue
                seen.add(d["key"])
                row = {**d, "t": obs["t"], "shadow": not a.act}
                if a.act and d["do"] == "start_rotation":
                    row["result"] = list(call("rotation", d["body"]))  # a warning is refused here and left to a person
                with open(a.log, "a") as f:
                    f.write(json.dumps(row) + "\n")
                print(d["do"], d["why"], flush=True)
        if a.once:
            return
        time.sleep(a.every)


if __name__ == "__main__":
    main()
