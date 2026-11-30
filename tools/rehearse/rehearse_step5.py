"""Step 5: live release c3829f2 -> new (per-collar fences) with the sim left running, a fence of their own for a few
collars, back to the live release, and all the way to the old layout.

usage: rehearse_step5.py <scratch dir> <repo>   (scratch holds old/ old-venv/ new/ new-venv/; container fc-pg as for
rehearse.py, whose helpers this reuses). Run with the repo's .venv, checked out at the new release.
"""
from pathlib import Path

exec(Path(__file__).with_name("rehearse.py").read_text().split("\ntry:\n")[0])

from psycopg.rows import dict_row  # noqa: E402

from engine import fences  # noqa: E402


def worker(rel):
    start("sandbox", rel, "engine.sandbox_runner", "--runs", str(RUN / "sandboxes"), sandbox=True)


def mine_ready(web, seconds=90):
    end = time.monotonic() + seconds
    while True:
        status = web.get("/api/sandbox").json()
        if status["clock"]["status"] == "ready":
            state = web.get("/api/state", headers={"X-Ranch": "mine"})
            assert state.status_code == 200, state.text[:300]
            if state.json()["collars"]:
                return state.json()
        assert time.monotonic() < end, status
        time.sleep(1)


def one(sql, args=()):
    with psycopg.connect(SUPER) as c:
        return c.execute(sql, args).fetchone()[0]


def upgraded(schema):
    table = one("SELECT to_regclass(%s) IS NOT NULL", (f"{schema}.collar_fence",))
    column = one("SELECT count(*) FROM information_schema.columns WHERE table_schema=%s AND table_name='fence' "
                 "AND column_name='herd'", (schema,))
    return table and column == 1


def until(what, test, seconds=240):
    end = time.monotonic() + seconds
    while not (got := test()):
        assert time.monotonic() < end, what
        for n, p in procs.items():
            assert p.poll() is None, f"{n} exited"
        time.sleep(2)
    return got


def running():
    """Which fence version each live collar says it is using."""
    with psycopg.connect(SUPER) as c:
        return dict(c.execute("SELECT id, fence_running FROM ranch_live.collar").fetchall())


def hashed(rel):
    return subprocess.run(["sh", str(S / "new/deploy/vps/sim-hash.sh"), str(S / rel)], capture_output=True, text=True,
                          check=True).stdout


try:
    assert hashed("old") == hashed("new"), "the simulator's code differs: the deploy would restart it"
    web = httpx.Client(base_url=URL, timeout=20)
    engine("old", sandbox=True)
    chain("old")
    worker("old")
    assert web.post("/api/sandbox", json={}).status_code == 201
    mine_ready(web)
    until("the live release never filled the database", lambda: one(
        "SELECT to_regclass('ranch_live.report') IS NOT NULL") and snap("ranch_live")["reports"] > 150)
    until("the first fence never reached everyone", lambda: set(running().values()) == {1})
    schema = one("SELECT schema_name FROM public.sandbox")
    assert not upgraded(schema) and not upgraded("ranch_live")
    say("1 live release:", snap("ranch_live"))

    # Deploy as install.sh does it: the worker stops, the engine and agent restart, the sim stays up.
    sim = procs["sim"].pid
    stop("sandbox", "engine")
    a = snap("ranch_live")
    engine("new", sandbox=True)
    assert upgraded(schema) and upgraded("ranch_live")  # at engine start, before any worker or visitor
    assert one("SELECT bool_and(herd) FROM ranch_live.fence")
    stop("agent")
    start("agent", "new", "base_agent.main", "--radio", f"tcp://127.0.0.1:{RADIO}", "--engine", URL, "--db",
          str(RUN / "agent.db"))
    worker("new")
    b = wait_growth("ranch_live", more=120)
    kept(a, b)
    assert procs["sim"].pid == sim and procs["sim"].poll() is None
    state = web.get("/api/state").json()
    assert state["fence"]["current"]["version"] == 1 and state["fence"]["own"] == []
    assert state["fence"]["delivery"] == {"version": 1, "target": 30, "running": 30, "stored": 0, "waiting": 0}
    assert all(c["own_fence"] is None for c in state["collars"])
    mine_ready(web)
    say("2 upgraded, sim kept running:", b)

    # A fence of their own for three live collars, through the real radio chain on the upgraded database.
    ring = state["fence"]["current"]["rings"][0]
    three = sorted(c["id"] for c in state["collars"])[:3]
    with psycopg.connect(DB, row_factory=dict_row, options="-c search_path=ranch_live,public") as c:
        made = fences.create(c, ring, [], 15, None, 0, "own", True, three)
    until("the three never ran their own fence", lambda: all(running()[i] == made["version"] for i in three))
    now = running()
    assert all(v == 1 for i, v in now.items() if i not in three), now
    say("3 own fence:", {"version": made["version"], "collars": three})

    # As the rollback notes say: send the herd a fence first, then go back.
    token = web.post("/api/login", json={"password": "ranch-password"}).json()["token"]
    owner = {"Authorization": f"Bearer {token}"}
    sent = web.post("/api/fences", json={"inclusion": ring, "accept_warnings": True}, headers=owner)
    assert sent.status_code == 200, sent.text
    herd = sent.json()["version"]
    assert one("SELECT count(*) FROM ranch_live.collar_fence") == 0
    until("the herd fence never reached everyone", lambda: set(running().values()) == {herd}, 400)
    say("4 everyone back on one herd fence:", {"version": herd})

    stop("sandbox", "agent", "engine")
    d = snap("ranch_live")
    engine("old", sandbox=True)
    start("agent", "old", "base_agent.main", "--radio", f"tcp://127.0.0.1:{RADIO}", "--engine", URL, "--db",
          str(RUN / "agent.db"))
    worker("old")
    e = wait_growth("ranch_live", more=90)
    kept(d, e)
    assert procs["sim"].pid == sim and set(running().values()) == {herd}
    assert mine_ready(web)["collars"]
    token = web.post("/api/login", json={"password": "ranch-password"}).json()["token"]
    sent = web.post("/api/fences", json={"inclusion": ring, "accept_warnings": True},
                    headers={"Authorization": f"Bearer {token}"})
    assert sent.status_code == 200, sent.text  # the live release stores a fence in the upgraded table
    older = sent.json()["version"]
    until("the live release's fence never reached everyone", lambda: set(running().values()) == {older}, 400)
    say("5 back on the live release:", {"fence": older, **snap("ranch_live")})

    stop("sandbox", "sim", "agent", "engine")
    f = snap("ranch_live")
    done = psql_file(S / "new/deploy/vps/rollback-live.sql")  # all the way back moves the new table too
    assert done.returncode == 0, done.stderr
    assert upgraded("public") and not upgraded("ranch_live")
    kept(f, snap("public"))
    engine("new")
    assert upgraded("ranch_live") and one("SELECT bool_and(herd) FROM ranch_live.fence WHERE version=%s", (older,))
    chain("new")
    g = wait_growth("ranch_live", more=60)
    # At 120x the restarted simulator resumes an older clock, so the newest fence may show as the next one.
    fence = web.get("/api/state").json()["fence"]
    newest = fence["next"] or fence["current"]
    assert newest["version"] >= older and newest["herd"] and fence["own"] == [], fence
    say("6 moved to the old layout and back:", g)
    for log in RUN.glob("*.log"):
        print(f"  {log.name}: {log.read_text().count('Traceback')} tracebacks")
    print("REHEARSAL PASSED")
finally:
    stop(*list(procs))
