"""Step 3: live release 33fd433 -> new, the sim left running while the engine is down, then back.

usage: rehearse_step3.py <scratch dir> <repo>   (scratch holds old/ old-venv/ new/ new-venv/; container fc-pg as
for rehearse.py, whose helpers this reuses)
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
                break
        assert time.monotonic() < end, status
        time.sleep(1)
    return {"mine_collars": len(state.json()["collars"]), "mine_clock": web.get("/api/sandbox").json()["clock"]["last_ranch_time"]}


def scalar(sql):
    with psycopg.connect(SUPER, options="-c search_path=ranch_live,public") as c:
        return c.execute(sql).fetchone()[0]


try:
    web = httpx.Client(base_url=URL, timeout=20)
    engine("old", sandbox=True)
    chain("old")
    worker("old")
    assert web.post("/api/sandbox", json={}).status_code == 201
    first = mine_ready(web)
    end = time.monotonic() + 120
    while True:
        time.sleep(3)
        try:
            if snap("ranch_live")["reports"] > 150:
                break
        except (psycopg.Error, TypeError):
            pass
        assert time.monotonic() < end
    say("1 live release:", {**first, **snap("ranch_live")})

    # Deploy as install.sh now does it: worker stopped, engine replaced, sim untouched, agent restarted afterwards.
    sim = procs["sim"]
    stop("sandbox", "engine")
    a = snap("ranch_live")
    down_from = scalar("SELECT extract(epoch FROM max(time))::bigint FROM report")
    time.sleep(30)  # an hour of ranch time at 120x with nothing to upload to
    engine("new", sandbox=True)
    stop("agent")
    start("agent", "new", "base_agent.main", "--radio", f"tcp://127.0.0.1:{RADIO}", "--engine", URL, "--db",
          str(RUN / "agent.db"))
    worker("new")
    b = wait_growth("ranch_live", more=200)
    kept(a, b)
    held = scalar(f"SELECT count(DISTINCT collar_id) FROM report WHERE time > to_timestamp({down_from + 300}) "
                  f"AND time <= to_timestamp({down_from + 2700})")
    assert held >= 25, held
    assert procs["sim"] is sim and sim.poll() is None
    later = mine_ready(web)
    assert later["mine_clock"] >= first["mine_clock"], (first, later)
    say("2 upgraded, same sim process:", {"sim_pid": sim.pid, "collars_with_reports_from_the_outage": held, **later, **b})

    stop("sandbox", "sim", "agent", "engine")
    c = snap("ranch_live")
    engine("old", sandbox=True)
    chain("old")
    worker("old")
    d = wait_growth("ranch_live")
    kept(c, d)
    say("3 back on the live release:", {**mine_ready(web), **d})
    for log in RUN.glob("*.log"):
        print(f"  {log.name}: {log.read_text().count('Traceback')} tracebacks")
    print("REHEARSAL PASSED")
finally:
    stop(*list(procs))
