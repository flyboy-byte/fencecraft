"""Our simulated cattle wearing OpenCollar's collar core, reporting to a running openpasture server.

    openpasture serve --bind 127.0.0.1 --port 7878          # theirs, on a fresh --data-dir
    python -m opsim.openpasture_link --minutes 20 --move-after 120

Each collar is their unchanged core (opsim.opencollar). This file is only the network it doesn't have yet: v1 of
their collar protocol over HTTP (signed boundary downloads, acks, position reports). The cattle are ours and hear
only the collar's sounds. It runs in real time, because the server judges silence, escapes and moves by its own
clock. Not sent: episodes, health, battery or the slot list, and no signed config is asked for.

It creates a farm (if there is none), a paddock, a herd and collars through the app API, so point it at a throwaway
data directory, never a real farm. Details and limits: sim/docs/opencollar.md.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from .devices import samples
from .opencollar import OpenCollarBank
from .scenario import rect
from .simulation import Scenario, Simulation

CAPS = ["holes", "slots", "collar_id", "cue_mode"]
LIMITS = {"outer": 128, "holes": 16, "hole_vertices": 32, "total": 384, "slots": 16, "slot_bytes": 24576}
NAME = "Fencecraft sim"


def stamp(t: float) -> str:
    return datetime.fromtimestamp(int(t), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Server:
    def __init__(self, url: str, token: str | None):
        self.url, self.token = url.rstrip("/"), token

    def call(self, method: str, path: str, body=None, key: str | None = None) -> tuple[int, str]:
        req = urllib.request.Request(self.url + path, method=method,
                                     data=None if body is None else json.dumps(body).encode())
        req.add_header("Content-Type", "application/json")
        if key or self.token:
            req.add_header("Authorization", f"Bearer {key or self.token}")
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def api(self, method: str, path: str, body=None) -> dict | list:
        status, text = self.call(method, path, body)
        if status >= 300:
            raise SystemExit(f"{method} {path}: {status} {text[:300]}")
        return json.loads(text) if text else {}


class Link:
    """One collar's side of the protocol."""

    def __init__(self, i: int, server: Server, bank: OpenCollarBank, linked: dict, public_key: str):
        self.i, self.server, self.bank = i, server, bank
        self.id, self.key, self.herd_id = linked["collar"]["id"], linked["key"], linked["collar"]["herd_id"]
        bank.boot(i)
        reply = bank.provision(i, self.id, self.herd_id, public_key)
        if not (reply or "").startswith("ok "):
            raise SystemExit(f"collar {i} refused provisioning: {reply}")
        self.fixes, self.cues, self.commands, self.have, self.version = [], [], {}, 0, 0
        self.errors: list[str] = []

    def post(self, path: str, body: dict) -> dict:
        status, text = self.server.call("POST", f"/collar/v1/{path}", body, self.key)
        if status >= 300:
            self.errors.append(f"{path} {status} {text[:200]}")
            return {}
        return json.loads(text) if text else {}

    def ack(self, version: int, status: str, at: float, code: str | None = None):
        body = {"command_id": self.commands.get(version, ""), "version": version, "status": status, "at": stamp(at)}
        if code and code != "none":
            body["code"] = body["reason"] = code
        self.post("ack", body)

    def sample(self, r: dict, fix, now: float):
        """The core's answer to one fix: keep what the next report carries, and say when a staged fence applies."""
        self.version = r["version"] if r["fenced"] else 0
        if r["applied"]:
            self.ack(r["applied_version"], "applied", now)
        point = [round(fix.lon_deg, 7), round(fix.lat_deg, 7)]
        if int(now) % 5 == 0:
            self.fixes.append({"at": stamp(now), "point": point, "accuracy_m": fix.accuracy_m, "sats": 10})
        if r["cue"]:
            c = r["cue"]
            self.cues.append({"at": stamp(now), "kind": c.kind, "level": min(255, max(0, c.volume)),
                              "dur_ms": c.duration_ms, "margin_m": round(r["margin_m"], 2),
                              "ring": max(0, r["nearest_ring"]), "boundary_version": r["version"], "point": point})

    def report(self):
        body = {"device": {"fw": "0.2.0-fencecraft-sim", "caps": CAPS, "limits": LIMITS},
                "fixes": self.fixes, "cues": self.cues}
        if self.version:
            body["boundary_version"] = self.version
        self.post("report", body)
        self.fixes, self.cues = [], []

    def poll(self, now: float):
        while True:
            status, wire = self.server.call(
                "GET", f"/collar/v1/boundary?have={self.have}&free={LIMITS['slots'] - 1}"
                       f"&free_bytes={LIMITS['slot_bytes']}", key=self.key)
            if status != 200:
                if status != 204:
                    self.errors.append(f"boundary {status} {wire[:200]}")
                return
            cmd = json.loads(wire)
            self.commands[cmd["version"]] = cmd["command_id"]
            got = self.bank.boundary(self.i, wire)  # the bytes as sent: the core checks the signature
            if not got or not got["ack"]:
                self.errors.append(f"v{cmd['version']} not taken: {got}")
                return
            self.ack(got["version"], got["ack"], now, got["ack_code"])
            if got["version"] <= self.have:
                return
            self.have = got["version"]


def main(argv: list[str] | None = None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--server", default="http://127.0.0.1:7878")
    ap.add_argument("--token", help="app token, for a server that isn't on this machine")
    ap.add_argument("--cows", type=int, default=12)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--report-s", type=int, default=10)
    ap.add_argument("--move-after", type=int, default=0,
                    help="after this many seconds, send the east two thirds of the paddock as the new fence")
    a = ap.parse_args(argv)

    box = [5, 5, 305, 395]
    world = Simulation(Scenario(cows=a.cows, cattle="mixed", seed=a.seed, start_unix=int(time.time()),
                                start_box=[15, 15, 295, 385]))
    p = world.pasture

    def polygon(b):
        ring = [[round(v, 7) for v in p.to_lonlat(x, y)] for x, y in rect(*b)]
        return {"type": "Polygon", "coordinates": [ring + [ring[0]]]}

    server = Server(a.server, a.token)
    center = [round(v, 7) for v in p.to_lonlat((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)]
    farm = server.api("GET", "/api/state")["farm"]
    if farm is None:
        farm = server.api("POST", "/api/farm", {"name": NAME, "center": center})
    elif max(abs(farm["center"][0] - center[0]), abs(farm["center"][1] - center[1])) > 0.05:
        raise SystemExit(f"the server already has a farm elsewhere ({farm['name']}): use a fresh --data-dir")
    paddock = server.api("POST", "/api/paddocks", {"name": NAME, "geometry": polygon(box)})
    herd = server.api("POST", "/api/herds", {"name": NAME, "species": "cattle", "count": a.cows,
                                             "paddock_id": paddock["id"]})
    bank = OpenCollarBank(a.cows)
    try:
        links = []
        for i in range(a.cows):
            linked = server.api("POST", "/api/collars", {"name": f"sim {i + 1}", "herd_id": herd["id"]})
            links.append(Link(i, server, bank, linked, linked["public_key"]))
        server.api("POST", f"/api/herds/{herd['id']}/boundary", {"geometry": polygon(box), "warn_m": 15.0})
        print(f"{a.cows} collars on herd {herd['id']}; open {a.server}", flush=True)

        target = None
        cue_s = refused = 0
        began = time.monotonic()
        for t in range(1, int(a.minutes * 60) + 1):
            time.sleep(max(0.0, began + t - time.monotonic()))
            world.step()
            if t == a.move_after:
                target = [105, 5, 305, 395]
                server.api("POST", f"/api/herds/{herd['id']}/boundary", {"geometry": polygon(target), "warn_m": 15.0})
                print(f"t={t}s new fence sent: the west third closes", flush=True)
            heard = []
            for link, s in zip(links, samples(world, t * 1000)):
                r = bank.fix(link.i, s.fix)
                link.sample(r, s.fix, world.now)
                if r["cue"]:
                    heard.append(link.i)
                if (t + link.i) % a.report_s == 0:
                    link.report()
                    link.poll(world.now)
            if heard:
                world.audio(heard)
                cue_s += len(heard)
            if t % 60 == 0 or t == int(a.minutes * 60):
                states = [bank.last[i]["state_name"] for i in range(a.cows)]
                line = {s: states.count(s) for s in sorted(set(states))}
                moved = f", {int((world.herd.x >= target[0]).sum())} of {a.cows} in the new fence" if target else ""
                print(f"t={t}s fences {sorted({k.version for k in links})} {line} cue cow-seconds {cue_s}{moved}",
                      flush=True)
        status = server.api("GET", f"/api/herds/{herd['id']}/boundary")
        acks = status.get("acks", [])
        print(json.dumps({"server_active_version": (status.get("active") or {}).get("version"),
                          "server_acks": {s: sum(x["status"] == s for x in acks)
                                          for s in ("received", "applied", "rejected")},
                          "server_positions": len(server.api("GET", f"/api/positions?herd_id={herd['id']}")),
                          "cue_cow_seconds": cue_s}))
        errors = [e for k in links for e in k.errors]
        if errors:
            raise SystemExit(f"{len(errors)} protocol errors, first: {errors[0]}")
    finally:
        bank.close()


if __name__ == "__main__":
    main()
