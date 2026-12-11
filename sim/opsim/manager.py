"""A simulated ranch manager (F29, Codex #67: docs/history/audits/codex-sim-owner-scope-2026-12-02.md), slices A-C.

It runs a ranch the way a person with the app would: it sees only what the app shows (collar reports, the move, the
rotation, saved paddocks), works through the engine's own requests, writes every decision to a log, and does field
work that takes ranch time. It sits beside the scripted stress owner (`scenario.FakeOwner`), which stays for tests.

- **A, what it sees and why it acts:** `observe()` keeps only app fields; `decide()` is a pure function of that view
  and the manager's own memory, so the same observations always give the same decisions, whatever the simulator's
  hidden state. Every decision goes in the log with a digest of what it saw. Shadow mode (the default) only logs.
- **B, running a rotation:** with two or more saved paddocks and nothing running, it starts one looping rotation (each
  paddock ROTATE_DAYS). It never accepts a warning: the engine's warnings (no lane, no water) go to a person. A refused
  request is tried again after RETRY_S, never in a loop. It won't start anything when it can't hear most of the herd.
  If a person changes the rotation (stops it, starts their own), it notices and steps back until told to resume.
- **C, field work:** a collar unheard for STALE_REPORTS reports gets an inspection: a trip that takes TRIP_S of ranch
  time, one at a time. In a sandbox the visit sees the collar itself (the simulator's truth, as a person standing by
  the cow would) and puts a collar that came off back on; elsewhere it asks a person. Tasks live in the log, so a
  restart neither repeats nor skips one.

A write is logged with an action id before it is sent. If the answer never comes (timeout, crash), the next look
settles it from the ranch's own state before anything else is decided: a rotation of the same paddocks started since
then is taken as its own, otherwise it was not applied.

It never moves a cow, chooses where cows go (#97), closes a move by force or accepts warnings.

    OP_PASSWORD=... python -m opsim.manager --ranch live --url http://127.0.0.1:5763    # shadow
    python -m opsim.manager --ranch mine --sandbox-cookie op_sbx=... --act              # sandbox
Use a fresh journal when upgrading a journal that was created before ranch binding.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

ROTATE_DAYS = 2.0
STALE_REPORTS = 3        # unheard this many report intervals: go and look
TRIP_S = 2 * 3600        # ranch seconds a field visit takes, door to door
RETRY_S = 6 * 3600       # a refused request is tried again after this
STUCK_S = 24 * 3600      # a move running this long: a person should know
MIN_HEARD = 0.5          # share of the herd heard lately before it starts anything


def observe(state: dict, rotation: dict | None) -> dict:
    """The manager's view: only what the app shows. Anything else in `state` is dropped here."""
    move = state.get("move") or {}
    interval = (state.get("report_interval_min") or 10) * 60
    return {
        "t": int(state["ranch_time"]),
        "interval_s": interval,
        "collars": sorted([[int(c["id"]), c.get("last_rx")] for c in state.get("collars", []) if not c.get("retired")]),
        "paddocks": sorted(int(p["id"]) for p in state.get("paddocks") or []),
        "move": None if move.get("state") != "running" else
        {"name": move.get("name"), "started": move.get("started"), "reason": move.get("reason")},
        "rotation": None if not rotation else
        {"state": rotation.get("state"), "started": rotation.get("started"), "reason": rotation.get("reason"),
         "paddocks": [s["paddock_id"] for s in rotation.get("steps", [])]},
    }


def digest(obs: dict) -> str:
    return hashlib.sha256(json.dumps(obs, sort_keys=True).encode()).hexdigest()[:12]


@dataclass
class Memory:
    """What the manager remembers between looks: rebuilt from its own log after a restart."""
    done: set = field(default_factory=set)      # decision keys already made
    rotation_started: int | None = None          # the `started` of the rotation it started itself
    paused: str | None = None                    # why it stepped back (a person took over), None when running
    tasks: list = field(default_factory=list)    # field tasks: {"id", "collar", "due", "state"}
    retry_at: dict = field(default_factory=dict)  # request key -> ranch time it may be tried again
    pending: dict | None = None                  # a write sent with no known result yet (its "intent" row)

    def apply(self, row: dict):
        """Replay one log row into memory."""
        do = row["do"]
        if do == "intent":
            self.pending = row
            return
        self.done.add(row["key"])
        if do in ("start_rotation", "reconciled") and not row.get("unknown"):
            self.pending = None
        if do == "reconciled":
            if row["applied"]:
                self.rotation_started = row["started"]
        elif do == "start_rotation" and row.get("ok"):
            self.rotation_started = row.get("started")
        elif do == "start_rotation" and row.get("retry_at"):
            self.retry_at[row["key"]] = row["retry_at"]
        elif do == "pause":
            self.paused = row["why"]
        elif do == "resume":
            self.paused, self.rotation_started = None, None
        elif do == "inspect_collar":
            self.tasks.append({"id": row["task"], "collar": row["collar"], "due": row["due"], "state": "travelling"})
        elif do == "finish_task":
            for t in self.tasks:
                if t["id"] == row["task"]:
                    t["state"] = "done"


def decide(obs: dict, mem: Memory) -> list[dict]:
    """Pure: the decisions for this look. Each has "do", "key" (stops a repeat) and "why"."""
    out: list[dict] = []
    t = obs["t"]
    if mem.pending:  # settle the unanswered write first; nothing else is decided on top of it
        sent, rot = mem.pending, obs["rotation"]
        wanted = [s["paddock_id"] for s in sent["body"]["steps"]]
        applied = bool(rot and rot["paddocks"] == wanted and rot["started"] is not None and rot["started"] >= sent["t"])
        return [{"do": "reconciled", "key": sent["key"], "action": sent["action"], "applied": applied,
                 "started": rot["started"] if applied else None,
                 "why": "the unanswered rotation request " + ("took effect" if applied else "did not take effect")}]
    new = lambda d: out.append(d) if d["key"] not in mem.done else None  # noqa: E731

    # Field work first: a visit that is due is finished whatever else is going on.
    for task in mem.tasks:
        if task["state"] == "travelling" and t >= task["due"]:
            new({"do": "finish_task", "key": f"finish:{task['id']}", "task": task["id"], "collar": task["collar"],
                 "why": "arrived at the collar"})

    stale = [cid for cid, rx in obs["collars"] if not rx or t - rx > STALE_REPORTS * obs["interval_s"]]
    busy = any(x["state"] == "travelling" for x in mem.tasks)
    for cid in stale:
        rx = dict(obs["collars"])[cid]
        key = f"inspect:{cid}:{rx}"
        if key in mem.done or busy:
            continue
        due = t + TRIP_S
        out.append({"do": "inspect_collar", "key": key, "collar": cid, "task": f"{cid}@{t}", "due": due,
                    "why": f"collar {cid} unheard for over {STALE_REPORTS} reports"})
        busy = True  # one trip at a time

    move = obs["move"]
    if move and move["started"] is not None and t - move["started"] > STUCK_S:
        new({"do": "ask_person", "key": f"stuck:{move['started']}",
             "why": f"the move to {move['name']} has run over a day: {move['reason']}"})

    rot = obs["rotation"]
    if mem.paused:
        return out  # stepped back: a person runs the herd until the manager is told to resume
    mine = mem.rotation_started is not None
    if mine and (rot is None or rot["started"] != mem.rotation_started or rot["state"] == "stopped"):
        new({"do": "pause", "key": f"pause:{mem.rotation_started}",
             "why": "a person changed the rotation it started: stepping back"})
        return out
    if rot and rot["state"] == "running":
        if rot["reason"]:
            new({"do": "ask_person", "key": f"rotation:{rot['reason']}", "why": rot["reason"]})
        return out
    if move:
        return out  # a move by hand is under way
    if len(obs["paddocks"]) < 2:
        new({"do": "wait", "key": "paddocks", "why": "fewer than two saved paddocks: nothing to rotate"})
        return out
    heard = len(obs["collars"]) - len(stale)
    if not obs["collars"] or heard < MIN_HEARD * len(obs["collars"]):
        new({"do": "wait", "key": f"unheard:{t // 86400}", "why": f"hears {heard} of {len(obs['collars'])} collars: "
             "won't start a rotation it can't follow"})
        return out
    key = f"rotate:{obs['paddocks']}"
    if t < mem.retry_at.get(key, 0):
        return out
    out.append({"do": "start_rotation", "key": key, "why": "saved paddocks and nothing running",
                "body": {"steps": [{"paddock_id": i, "days": ROTATE_DAYS} for i in obs["paddocks"]], "loop": True}})
    return out


class Manager:
    """Looks, decides, acts through the API and logs. `call(method, path, body)` -> (status, json)."""

    def __init__(self, call, log_path: str, act: bool = False, sandbox: bool = False, *, journal_id: str | None = None):
        self.call, self.log_path, self.act, self.sandbox = call, log_path, act, sandbox
        self.mem = Memory()
        if os.path.exists(log_path):
            self.load_journal(journal_id)
        if journal_id and (not os.path.exists(log_path) or not os.path.getsize(log_path)):
            self.write({"journal": journal_id})

    def load_journal(self, journal_id: str | None):
        with open(self.log_path, "rb+") as journal:
            first = True
            for line in iter(journal.readline, b""):
                offset = journal.tell() - len(line)
                if not line.strip():
                    if not line.endswith(b"\n"):
                        journal.truncate(offset)
                    continue
                try:
                    row = json.loads(line)
                except (ValueError, UnicodeError):
                    if line.endswith(b"\n"):
                        raise ValueError(f"Invalid record in manager journal {self.log_path}") from None
                    journal.truncate(offset)
                    break
                if first and journal_id and row.get("journal") != journal_id:
                    raise ValueError(f"Manager journal {self.log_path} belongs to another ranch or predates ranch binding")
                first = False
                if "journal" not in row:
                    self.mem.apply(row)
                if not line.endswith(b"\n"):  # the full record reached disk but its delimiter did not
                    journal.write(b"\n")
                    break
            if first:  # only whitespace or an incomplete first record
                journal.truncate(0)
            journal.flush()
            os.fsync(journal.fileno())

    def ask(self, method: str, path: str, body=None):
        """`call`, with an unreachable ranch as code None: the result is unknown, not a failure."""
        try:
            return self.call(method, path, body)
        except (OSError, ValueError):  # refused, timed out, reset, or half an answer
            return None, None

    def write(self, row: dict):
        with open(self.log_path, "a") as f:
            f.write(json.dumps(row) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def look(self) -> dict | None:
        code, state = self.ask("GET", "state")
        if code != 200:
            return None
        code, rot = self.ask("GET", "rotation")
        if code != 200:  # unavailable is not "no rotation": deciding on it could start a second one (Codex #68 P2)
            return None
        return observe(state, rot)

    def tick(self) -> list[dict]:
        obs = self.look()
        if obs is None:
            return []
        rows = []
        for d in decide(obs, self.mem):
            # The request goes in the log with the decision, so a run can be replayed and an unknown result checked.
            row = dict(d) | {"t": obs["t"], "saw": digest(obs), "shadow": not self.act}
            if self.act:
                if d["do"] == "start_rotation":
                    row["action"] = f"{d['key']}@{obs['t']}"
                    intent = row | {"do": "intent"}
                    self.write(intent)
                    self.mem.apply(intent)
                row |= self.carry_out(d, obs)
            self.mem.apply(row)
            self.write(row)
            rows.append(row)
        return rows

    def carry_out(self, d: dict, obs: dict) -> dict:
        if d["do"] == "start_rotation":
            code, out = self.ask("POST", "rotation", d["body"])
            if code is None or code >= 500:
                return {"unknown": True}
            if code in (200, 201):
                return {"ok": True, "started": out.get("started")}
            if code == 409 and isinstance(out, dict) and out.get("warnings"):  # never accepted for you
                return {"ok": False, "ask_person": out["warnings"], "retry_at": obs["t"] + RETRY_S}
            return {"ok": False, "code": code, "retry_at": obs["t"] + RETRY_S}
        if d["do"] == "finish_task":
            return self.field_visit(d["collar"])
        return {}

    def field_visit(self, collar: int) -> dict:
        """At the cow. A sandbox lets it see the collar itself; anywhere else a person has to."""
        if not self.sandbox:
            return {"found": None, "ask_person": f"collar {collar}: go and look"}
        code, movement = self.ask("GET", "sandbox/movement")
        seen = ((movement or {}).get("truth") or {}).get("collars", {}).get(str(collar)) if code == 200 else None
        if not seen:
            return {"found": "couldn't find it"}
        if not seen.get("on_cow", True):
            code, _ = self.ask("POST", "sandbox/drill", {"kind": "refit", "collar_id": collar})
            # unknown (None): the collar stays unheard if it didn't happen, and the next silence sends a new visit
            return {"found": "collar off, in the grass", "fixed": None if code is None else code < 300}
        return {"found": {k: seen.get(k) for k in ("battery", "gps", "safe", "faults", "base_m")}}


def web(url: str, password: str | None, cookie: str | None = None, ranch: str = "live"):
    """A `call` for a running engine, bound to one ranch: every read and write carries the same X-Ranch, so a sandbox
    run never reads or writes the shared ranch (Codex #68 P1). It fails closed if that ranch isn't there."""
    if ranch not in ("live", "mine"):
        raise SystemExit(f"unknown ranch {ranch!r}: live or mine")
    if ranch == "mine" and not cookie:
        raise SystemExit("a sandbox run needs --sandbox-cookie")
    headers = {"Content-Type": "application/json", "X-Ranch": ranch} | ({"Cookie": cookie} if cookie else {})

    def raw(method, path, body):
        req = urllib.request.Request(f"{url}/api/{path}", method=method, headers=headers,
                                     data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")

    if ranch == "mine":  # the browser cookie owns the sandbox; check it is there before anything else
        code, _ = raw("GET", "sandbox", None)
        if code != 200:
            raise SystemExit(f"no sandbox for that cookie ({code})")
        return raw
    code, out = raw("POST", "login", {"password": password})
    if code != 200:
        raise SystemExit(f"login failed ({code})")
    headers["Authorization"] = f"Bearer {out['token']}"
    return raw


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--url", default=os.environ.get("OP_URL", "http://127.0.0.1:5763"))
    ap.add_argument("--log", help="manager journal (default: one file per target ranch)")
    ap.add_argument("--every", type=float, default=60, help="wall seconds between looks")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--act", action="store_true", help="carry its decisions out (default: shadow, log only)")
    ap.add_argument("--ranch", required=True, choices=["live", "mine"],
                    help="which ranch every call goes to: the shared one, or the sandbox the cookie owns")
    ap.add_argument("--sandbox-cookie", help="the sandbox's cookie (with --ranch mine): field visits can see and refit collars")
    ap.add_argument("--resume", action="store_true", help="take over again after a person stepped in")
    a = ap.parse_args(argv)
    journal_id = digest({"url": a.url.rstrip("/"), "ranch": a.ranch,
                         "sandbox": a.sandbox_cookie if a.ranch == "mine" else None})
    log_path = a.log or f"runs/manager-{a.ranch}-{journal_id}.jsonl"
    os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
    password = os.environ.get("OP_PASSWORD") if a.ranch == "live" else None
    if a.ranch == "live" and not password:
        raise SystemExit("the live ranch needs OP_PASSWORD")
    try:
        m = Manager(web(a.url.rstrip("/"), password, a.sandbox_cookie, a.ranch), log_path, a.act, a.ranch == "mine",
                    journal_id=journal_id)
    except ValueError as error:
        ap.error(str(error))
    if a.resume and m.mem.paused:
        row = {"do": "resume", "key": f"resume:{time.time():.0f}", "why": "told to resume", "t": None}
        m.mem.apply(row)
        m.write(row)
    while True:
        for row in m.tick():
            print(row["do"], row["why"], flush=True)
        if a.once:
            return
        time.sleep(a.every)


if __name__ == "__main__":
    main()
