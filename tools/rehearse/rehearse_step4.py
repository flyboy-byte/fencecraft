"""Step 4: live release 33917cc -> new (a new table), then back, then all the way to the old layout.

usage: rehearse_step4.py <scratch dir> <repo>   (scratch holds old/ old-venv/ new/ new-venv/; container fc-pg as for
rehearse.py, whose helpers this reuses)
"""
from pathlib import Path

exec(Path(__file__).with_name("rehearse.py").read_text().split("\ntry:\n")[0])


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


def has_marks(schema):
    with psycopg.connect(SUPER) as c:
        return c.execute("SELECT to_regclass(%s) IS NOT NULL", (f"{schema}.mark",)).fetchone()[0]


def mark_count(schema):
    with psycopg.connect(SUPER) as c:
        return c.execute(f"SELECT count(*) FROM {schema}.mark").fetchone()[0]


try:
    web = httpx.Client(base_url=URL, timeout=20)
    engine("old", sandbox=True)
    chain("old")
    worker("old")
    assert web.post("/api/sandbox", json={}).status_code == 201
    mine_ready(web)
    end = time.monotonic() + 120
    while True:
        time.sleep(3)
        try:
            if snap("ranch_live")["reports"] > 150:
                break
        except (psycopg.Error, TypeError):
            pass
        assert time.monotonic() < end
    with psycopg.connect(SUPER) as c:
        schema = c.execute("SELECT schema_name FROM public.sandbox").fetchone()[0]
    assert not has_marks(schema) and not has_marks("ranch_live")
    say("1 live release:", {"mark_tables": 0, **snap("ranch_live")})

    # Deploy as install.sh does it; the simulator's code changed, so it restarts too.
    stop("sandbox", "engine")
    a = snap("ranch_live")
    engine("new", sandbox=True)
    assert has_marks(schema) and has_marks("ranch_live")  # at engine start, before any worker or visitor
    stop("sim", "agent")
    chain("new")
    worker("new")
    b = wait_growth("ranch_live", more=120)
    kept(a, b)
    mine_ready(web)
    end = time.monotonic() + 60
    while not (mine := web.get("/api/state", headers={"X-Ranch": "mine"}).json())["marks"]:
        assert time.monotonic() < end, "the old sandbox never got its trough"
        time.sleep(1)
    live = web.get("/api/state").json()
    assert [m["name"] for m in live["marks"]] == ["Trough"] == [m["name"] for m in mine["marks"]], (live["marks"], mine["marks"])
    assert live["fence"]["current"]["size"]["area_m2"] > 0
    stop("sim", "agent")
    chain("new")  # a second sim start must not mark the trough again
    c = wait_growth("ranch_live", more=60)
    assert mark_count("ranch_live") == 1
    say("2 upgraded:", {"live_size": live["fence"]["current"]["size"], "live_marks": 1, "mine_marks": 1, **c})

    stop("sandbox", "sim", "agent", "engine")
    d = snap("ranch_live")
    engine("old", sandbox=True)
    chain("old")
    worker("old")
    e = wait_growth("ranch_live")
    kept(d, e)
    assert mine_ready(web)["collars"]
    say("3 back on the live release:", e)

    stop("sandbox", "sim", "agent", "engine")
    f = snap("ranch_live")
    done = psql_file(S / "new/deploy/vps/rollback-live.sql")  # all the way back moves the new table too
    assert done.returncode == 0, done.stderr
    assert has_marks("public") and not has_marks("ranch_live")
    kept(f, snap("public"))
    engine("new")
    assert has_marks("ranch_live") and mark_count("ranch_live") == 1
    say("4 moved to the old layout and back:", snap("ranch_live"))
    for log in RUN.glob("*.log"):
        print(f"  {log.name}: {log.read_text().count('Traceback')} tracebacks")
    print("REHEARSAL PASSED")
finally:
    stop(*list(procs))
