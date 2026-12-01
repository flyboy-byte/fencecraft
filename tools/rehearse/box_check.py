"""After a deploy, run ON THE SERVER: python3 ~/open-pasture/tools/rehearse/box_check.py

Looks at the live ranch as a visitor would, then makes a sandbox, walks its herd to a wider paddock with Move herd,
and deletes it. Uses one of this address's new sandboxes for the day (5). Needs only the standard library.

Saved from the step 6 check of 2026-11-30, which ran it inline; paddocks and the sandbox clock added after the audit. It asserts nothing: read the
output. Expected: anonymous POSTs 403, the move ends "complete" with every collar on its fence, delete 204.
"""
import http.cookiejar
import json
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:5763"
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def call(path, body=None, mine=False, method=None):
    headers = {"Content-Type": "application/json"}
    if mine:
        headers["X-Ranch"] = "mine"
    request = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(),
                                     headers=headers, method=method)
    try:
        response = opener.open(request, timeout=20)
        data = response.read()
        return response.status, json.loads(data) if data else None
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200]


def ready():
    for _ in range(90):
        clock = call("/api/sandbox")[1]["clock"]
        if clock["status"] == "ready":
            state = call("/api/state", mine=True)[1]
            fence = state["fence"]
            if len(state["collars"]) == 30 and fence and fence["current"] and not fence["next"]:
                return state
        time.sleep(2)
    raise SystemExit("sandbox not ready")


live = call("/api/state")[1]
print("live", len(live["collars"]), "collars, fence", live["fence"]["current"]["version"], live["fence"]["delivery"],
      "own", live["fence"]["own"], "move", live["move"])
print("live GET move", call("/api/move"), "| anonymous start",
      call("/api/move", {"inclusion": live["fence"]["current"]["rings"][0]})[0], "| anonymous cancel",
      call("/api/move/cancel", {})[0])
print("create", call("/api/sandbox", {})[0])
try:
    mine = ready()
    ring = mine["fence"]["current"]["rings"][0]
    print("own clock: day_one", call("/api/sandbox")[1].get("day_one"), "(expect 1780318800) | paddocks",
          [(p["name"], p["herd_here"]) for p in mine.get("paddocks", [])])
    lons, lats, d = [p[0] for p in ring], [p[1] for p in ring], 0.0004
    wider = [[min(lons) - d, min(lats) - d], [max(lons) + d, min(lats) - d], [max(lons) + d, max(lats) + d],
             [min(lons) - d, max(lats) + d]]
    preview = call("/api/move/preview", {"inclusion": wider}, mine=True)[1]
    print("preview", preview["ok"], preview.get("errors"), preview.get("preview"), preview.get("warnings"))
    code, move = call("/api/move", {"inclusion": wider, "name": "Deploy check", "accept_warnings": True}, mine=True)
    print("start", code, move["state"] if code == 201 else move)
    print("fast-forward", call("/api/sandbox/clock", {"skip_s": 7200}, mine=True)[0])
    seen = []
    for _ in range(150):
        move = call("/api/move", mine=True)[1]
        step = (move["state"], move["stage"], move.get("across"), move.get("closed"))
        if not seen or seen[-1] != step:
            seen.append(step)
        if move["state"] != "running":
            break
        time.sleep(2)
    print("progress", seen)
    state = call("/api/state", mine=True)[1]
    print("end", move["state"], move["reason"], "fence", state["fence"]["current"]["version"], "dest", move["dest"],
          state["fence"]["delivery"], "own", state["fence"]["own"], "outside",
          sum(c["state"] in (3, 4) for c in state["collars"]))
    history = call("/api/history?hours=6", mine=True)[1]
    print("history moves", [(m["name"], m["state"]) for m in history["moves"]], "fences_from", history["fences_from"])
finally:
    print("delete", call("/api/sandbox", method="DELETE")[0])
