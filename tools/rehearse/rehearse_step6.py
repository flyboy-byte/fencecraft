"""Step 6: live release 4ea31ab -> new (Move herd) with the sim left running and an old-style staged move under way in a
sandbox; a move on the live ranch through the real radio chain and one in the sandbox; back to the live release; and
upgraded again. No database change in this step.

usage: rehearse_step6.py <scratch dir> <repo>   (scratch holds old/ old-venv/ new/ new-venv/; see tools/README.md).
"""
from pathlib import Path

exec(Path(__file__).with_name("rehearse.py").read_text().split("\ntry:\n")[0])

MINE = {"X-Ranch": "mine"}


def worker(rel):
    start("sandbox", rel, "engine.sandbox_runner", "--runs", str(RUN / "sandboxes"), sandbox=True)


def agent(rel):
    start("agent", rel, "base_agent.main", "--radio", f"tcp://127.0.0.1:{RADIO}", "--engine", URL, "--db",
          str(RUN / "agent.db"))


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


def hashed(rel):
    return subprocess.run(["sh", str(S / "new/deploy/vps/sim-hash.sh"), str(S / rel)], capture_output=True, text=True,
                          check=True).stdout


def ok(response, code=200):
    assert response.status_code == code, (response.request.url, response.status_code, response.text[:400])
    return response.json()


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


def owner_headers(web):
    return {"Authorization": f"Bearer {ok(web.post('/api/login', json={'password': 'ranch-password'}))['token']}"}


try:
    assert hashed("old") == hashed("new"), "the simulator's code differs: the deploy would restart it"
    web = httpx.Client(base_url=URL, timeout=20)
    engine("old", sandbox=True)
    chain("old")
    worker("old")
    ok(web.post("/api/sandbox", json={}), 201)
    first = mine_ready(web)["fence"]["current"]
    until("the live release never filled the database", lambda: one(
        "SELECT to_regclass('ranch_live.report') IS NOT NULL") and snap("ranch_live")["reports"] > 150)
    until("the first fence never reached everyone", lambda: set(running().values()) == {1})
    # A staged move of the old kind, under way in the sandbox while the upgrade happens.
    saved = ok(web.post("/api/fences", headers=MINE, json={"inclusion": wider(first["rings"][0]), "name": "Wider",
                                                           "accept_warnings": True}))["version"]
    ok(web.post("/api/move", headers=MINE, json={"stages": [{"version": first["version"], "hold_s": 3600},
                                                             {"version": saved, "hold_s": 0}]}), 201)
    say("1 live release, staged move under way in the sandbox:", snap("ranch_live"))

    # Deploy as install.sh does it: the worker stops, the engine and agent restart, the sim stays up.
    sim = procs["sim"].pid
    stop("sandbox", "engine")
    a = snap("ranch_live")
    engine("new", sandbox=True)
    stop("agent")
    agent("new")
    worker("new")
    b = wait_growth("ranch_live", more=120)
    kept(a, b)
    assert procs["sim"].pid == sim and procs["sim"].poll() is None
    state = ok(web.get("/api/state"))
    assert state["move"] is None and state["fence"]["own"] == []
    assert mine_ready(web)["move"] is None  # the old staged move is simply no longer carried on
    say("2 upgraded, sim kept running:", b)

    # A move on the live ranch: to a paddock that takes in the one they are in, so they are across at once.
    ring = state["fence"]["current"]["rings"][0]
    refused = httpx.post(URL + "/api/move", json={"inclusion": wider(ring)})  # no cookie: logging in leaves one
    assert refused.status_code == 403, refused.status_code
    owner = owner_headers(web)
    move = ok(web.post("/api/move", headers=owner, json={"inclusion": wider(ring), "name": "Round",
                                                         "close_at": 0.5, "accept_warnings": True}), 201)
    closing = until("the live move never started closing",
                    lambda: (m := ok(web.get("/api/move")))["state"] != "running" or m["dest"] and m, 400)
    assert closing["state"] in ("running", "complete"), closing
    done = until("the live move never finished", lambda: (m := ok(web.get("/api/move")))["state"] != "running" and m, 400)
    assert done["state"] == "complete", done
    assert set(running().values()) == {done["dest"]} and one("SELECT count(*) FROM ranch_live.collar_fence") == 0
    say("3 live move finished:", {"opened": move["open"], "closed": done["dest"]})

    # One in the sandbox, left running through the rollback.
    mine = mine_ready(web)
    got = ok(web.post("/api/move", headers=MINE, json={"inclusion": wider(mine["fence"]["current"]["rings"][0], 0.0002),
                                                       "name": "Mine", "accept_warnings": True}), 201)
    assert got["state"] == "running"
    # On the live ranch, as the rollback notes say: cancel what is running, then send the herd a fence.
    owner = owner_headers(web)
    ok(web.post("/api/move", headers=owner, json={"inclusion": wider(ring), "name": "Later", "delay_s": 86400,
                                                  "accept_warnings": True}), 201)
    assert ok(web.post("/api/move/cancel", headers=owner))["state"] == "cancelled"
    herd = ok(web.post("/api/fences", headers=owner, json={"inclusion": ring, "accept_warnings": True}))["version"]
    until("the herd fence never reached everyone", lambda: set(running().values()) == {herd}, 400)
    say("4 sandbox move running; live ranch on one herd fence:", {"fence": herd})

    stop("sandbox", "agent", "engine")
    d = snap("ranch_live")
    engine("old", sandbox=True)
    agent("old")
    worker("old")
    e = wait_growth("ranch_live", more=90)
    kept(d, e)
    assert procs["sim"].pid == sim
    assert mine_ready(web)["collars"]
    owner = owner_headers(web)
    older = ok(web.post("/api/fences", headers=owner, json={"inclusion": ring, "accept_warnings": True}))["version"]
    until("the live release's fence never reached everyone", lambda: set(running().values()) == {older}, 400)
    say("5 back on the live release:", {"fence": older, **snap("ranch_live")})

    stop("sandbox", "agent", "engine")
    f = snap("ranch_live")
    engine("new", sandbox=True)
    agent("new")
    worker("new")
    g = wait_growth("ranch_live", more=90)
    kept(f, g)
    assert ok(web.get("/api/state"))["move"]["state"] == "cancelled"
    mine = mine_ready(web)
    say("6 upgraded again:", {"sandbox_move": mine["move"] and mine["move"]["state"], **g})
    for log in sorted(RUN.glob("*.log")):
        print(f"  {log.name}: {log.read_text().count('Traceback')} tracebacks")
    print("REHEARSAL PASSED")
finally:
    stop(*list(procs))
