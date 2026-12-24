"""Run inside each disposable engine image. Compare only stable public API fields."""
import http.cookiejar
import json
import os
import sys
import time
import urllib.request

from opcodec import MT_STATUS, Status

web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def call(path, body=None, agent=False):
    headers = {"Content-Type": "application/json"}
    if agent:
        headers["Authorization"] = "Bearer " + os.environ["OP_AGENT_TOKEN"]
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request("http://127.0.0.1:8000/api/" + path, data, headers)
    with web.open(req, timeout=10) as response:
        return json.load(response)


def report(seq, version):
    t = int(time.time()) - (4 - seq)
    status = Status(t, 340515000, -1068985000, 10, 9, 80, 25, 0, 0, 0, version, 0, 0, 0, 0, 1)
    msg = dict(kind="uplink", rx_time=t + 1, collar=1001, type=MT_STATUS, flags=0, fc=seq,
               rssi=-90, snr=5.0, via=0, payload=status.encode().hex())
    answer = call("agent/ingest", dict(store_id="upgrade-test", items=[dict(seq=seq, msg=msg)]), agent=True)
    assert answer["acked"] == seq, answer


def snapshot():
    cow = call("collars/1001")
    fence = call("state")["fence"]["current"]
    paddock = next(p for p in call("paddocks") if p["id"] == fence["paddock_id"])
    points = call("collars/1001/track")["points"]
    assert len(points) == 2 and cow["fence_running"] == fence["version"] > 0
    assert cow["name"] == "Daisy" and cow["notes"] == "West herd"
    assert paddock["name"] == "Home" and paddock["rings"] == fence["rings"]
    return dict(points=points, animal={k: cow[k] for k in ("id", "name", "notes", "fence_running")},
                fence={k: fence[k] for k in ("version", "paddock_id", "rings", "active_from", "zone_width_m")})


if sys.argv[1:] not in (["old"], ["new"]):
    raise SystemExit("Run tools/upgrade_check.sh in a disposable project")
call("login", {"password": os.environ["OP_PASSWORD"]})
if sys.argv[1] == "old":
    report(1, 0)
    call("collars/1001", dict(name="Daisy", notes="West herd"))
    ring = [[-106.9, 34.05], [-106.897, 34.05], [-106.897, 34.053], [-106.9, 34.053]]
    pid = call("paddocks", dict(name="Home", inclusion=ring))["id"]
    report(2, call(f"paddocks/{pid}/send", dict(accept_warnings=True))["version"])
saved = snapshot()
if sys.argv[1] == "new":
    report(3, saved["fence"]["version"])
    points = call("collars/1001/track")["points"]
    assert len(points) == 3 and points[:2] == saved["points"]
print(json.dumps(saved, sort_keys=True, indent=2))
