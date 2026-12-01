"""After the sim audit (2026-11-30): live release 876c135 -> new (saved paddocks, Move herd fixes, the sandbox's own
clock, the fake owner that remembers its fence). The simulator's code changes, so the deploy restarts the sim; it must
carry on from the live fence, not pull it back. The database gains the paddock table and fence.paddock_id. Then back to
the live release, and upgraded again.

usage: rehearse_paddocks.py <scratch dir> <repo>   (scratch holds old/ old-venv/ new/ new-venv/; see tools/README.md).
"""
from pathlib import Path

exec(Path(__file__).with_name("rehearse.py").read_text().split("\ntry:\n")[0])

MINE = {"X-Ranch": "mine"}
DAY_ONE = 1780318800  # 2026-06-01 13:00 UTC: a new sandbox's own clock starts here


def worker(rel):
    start("sandbox", rel, "engine.sandbox_runner", "--runs", str(RUN / "sandboxes"), sandbox=True)


def agent(rel):
    start("agent", rel, "base_agent.main", "--radio", f"tcp://127.0.0.1:{RADIO}", "--engine", URL, "--db",
          str(RUN / "agent.db"))


def sim(rel):
    start("sim", rel, "opsim.run", f"--ranch={S / rel / 'sim/ranches/demo.toml'}", "--base-host=127.0.0.1",
          f"--base-port={RADIO}", f"--engine={URL}", "--days=3650", "--speed=120", "--resume", "--keep-going",
          "--track-s=0", f"--out={RUN / 'sim'}")


def until(what, test, seconds=240):
    end = time.monotonic() + seconds
    while not (got := test()):
        assert time.monotonic() < end, what
        for n, p in procs.items():
            assert p.poll() is None, f"{n} exited"
        time.sleep(2)
    return got


def one(sql, args=()):
    with psycopg.connect(SUPER) as c:
        return c.execute(sql, args).fetchone()[0]


def running():
    with psycopg.connect(SUPER) as c:
        return dict(c.execute("SELECT id, fence_running FROM ranch_live.collar").fetchall())


def ok(response, code=200):
    assert response.status_code == code, (response.request.url, response.status_code, response.text[:400])
    return response.json() if response.content else None


def mine_ready(web, seconds=120):
    def ready():
        status = ok(web.get("/api/sandbox"))
        if status["clock"]["status"] == "ready":
            state = ok(web.get("/api/state", headers=MINE))
            return state if state["collars"] and state["fence"] else None
    return until("the sandbox never became ready", ready, seconds)


def wider(ring, by=0.0004):
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    w, e, s, n = min(lons) - by, max(lons) + by, min(lats) - by, max(lats) + by
    return [[w, s], [e, s], [e, n], [w, n]]


def east_edge(ring):
    return max(p[0] for p in ring)


def owner_headers(web):
    return {"Authorization": f"Bearer {ok(web.post('/api/login', json={'password': 'ranch-password'}))['token']}"}


try:
    web = httpx.Client(base_url=URL, timeout=20)
    engine("old", sandbox=True)
    agent("old")
    sim("old")
    worker("old")
    ok(web.post("/api/sandbox", json={}), 201)
    mine_ready(web)
    until("the live release never filled the database", lambda: one(
        "SELECT to_regclass('ranch_live.report') IS NOT NULL") and snap("ranch_live")["reports"] > 150)
    # Let the old fake owner move the strip forward once, so a restart that forgets it would pull it back.
    until("the old owner never moved the strip", lambda: snap("ranch_live")["fences"] >= 2, 900)
    switched = lambda: (f := ok(web.get("/api/state"))["fence"]) and not f["next"] and f  # noqa: E731
    live = until("the moved strip never switched on", switched, 600)["current"]  # the owner schedules 30 min ahead
    say("1 live release; the strip has moved:", {"fence": live["version"], "east": east_edge(live["rings"][0])})

    # Deploy as install.sh does when the simulator's code changed: everything restarts.
    stop("sandbox", "engine", "agent", "sim")
    a = snap("ranch_live")
    engine("new", sandbox=True)
    agent("new")
    sim("new")
    worker("new")
    b = wait_growth("ranch_live", more=120)
    kept(a, b)
    assert one("SELECT to_regclass('ranch_live.paddock') IS NOT NULL")
    say("2 upgraded, sim restarted:", b)

    # The restarted owner carries on from the live fence: its next move goes forward, not back to 200 m.
    before = b["fences"]
    after = until("the restarted owner never moved the strip", lambda: (f := ok(web.get("/api/state"))["fence"]) and
                  f["delivery"]["version"] != live["version"] and f, 900)
    newest = (after["next"] or after["current"])["rings"][0]
    assert east_edge(newest) > east_edge(live["rings"][0]), ("pulled back", east_edge(newest), east_edge(live["rings"][0]))
    say("3 the next strip went forward:", {"fences_before": before, "east": east_edge(newest)})

    # The sandbox made by the old release: no saved paddock; save the fence running now as one.
    old_mine = mine_ready(web)
    assert ok(web.get("/api/paddocks", headers=MINE)) == []
    ok(web.post("/api/paddocks", headers=MINE, json={"name": "Home", "inclusion": old_mine["fence"]["current"]["rings"][0],
                                                      "herd_fence": True}), 201)
    assert [p["name"] for p in ok(web.get("/api/state", headers=MINE))["paddocks"] if p["herd_here"]] == ["Home"]
    # Reset it: a new ranch starts on its own clock with its paddock saved and the herd in it.
    ok(web.post("/api/sandbox/reset", json={}))
    fresh = mine_ready(web)
    status = ok(web.get("/api/sandbox"))
    assert status["day_one"] == DAY_ONE and fresh["ranch_time"] < DAY_ONE + 86400, status
    assert [p["name"] for p in fresh["paddocks"] if p["herd_here"]] == ["Starting paddock"]
    ok(web.post("/api/sandbox/clock", json={"speed": 240}))
    say("4 sandbox: own clock, starting paddock saved:", {"day_one": status["day_one"]})

    # Move the live herd to a saved paddock that takes in the one they are in, so they are across at once. A move waits
    # for a scheduled fence to switch on first (the owner schedules its strip 30 min ahead).
    until("the strip never switched on", switched, 600)
    owner = owner_headers(web)
    ring = ok(web.get("/api/state"))["fence"]["current"]["rings"][0]
    big = ok(web.post("/api/paddocks", headers=owner, json={"name": "Round", "inclusion": wider(ring)}), 201)
    refused = httpx.post(URL + "/api/paddocks", json={"name": "X", "inclusion": wider(ring)})  # no login cookie
    assert refused.status_code == 403, refused.status_code
    ok(web.post("/api/move", headers=owner, json={"paddock_id": big["id"], "close_at": 0.5, "accept_warnings": True}), 201)
    done = until("the live move never finished", lambda: (m := ok(web.get("/api/move")))["state"] != "running" and m, 600)
    assert done["state"] == "complete", done
    assert set(running().values()) == {done["dest"]}
    assert [p["name"] for p in ok(web.get("/api/state"))["paddocks"] if p["herd_here"]] == ["Round"]
    say("5 live move to a saved paddock finished:", {"dest": done["dest"]})

    # Back to the live release: the sim restarts on the old code; the paddock table stays and is ignored.
    stop("sandbox", "agent", "engine", "sim")
    d = snap("ranch_live")
    engine("old", sandbox=True)
    agent("old")
    sim("old")
    worker("old")
    e = wait_growth("ranch_live", more=90)
    kept(d, e)
    assert mine_ready(web)["collars"]
    owner = owner_headers(web)
    older = ok(web.post("/api/fences", headers=owner, json={"inclusion": ring, "accept_warnings": True}))["version"]
    until("the live release's fence never reached everyone", lambda: set(running().values()) == {older}, 400)
    say("6 back on the live release:", {"fence": older, **snap("ranch_live")})

    stop("sandbox", "agent", "engine", "sim")
    f = snap("ranch_live")
    engine("new", sandbox=True)
    agent("new")
    sim("new")
    worker("new")
    g = wait_growth("ranch_live", more=90)
    kept(f, g)
    names = [p["name"] for p in ok(web.get("/api/paddocks"))]
    assert names == ["Round"], names
    assert mine_ready(web)["paddocks"]
    say("7 upgraded again, paddocks kept:", g)
    for log in sorted(RUN.glob("*.log")):
        print(f"  {log.name}: {log.read_text().count('Traceback')} tracebacks")
    print("REHEARSAL PASSED")
finally:
    stop(*list(procs))
