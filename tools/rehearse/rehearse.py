"""Deploy and roll back the real releases, installed as on the box: old engine -> new -> sandbox on -> rollback -> new.

usage: rehearse.py <scratch dir> <repo>   (needs <scratch>/old-venv, new-venv, old/, new/ and Postgres container fc-pg)
The database is owned by a non-superuser, as on the VPS. The agent and the sim keep their files throughout.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx
import psycopg

S, REPO = Path(sys.argv[1]), Path(sys.argv[2])
RUN = S / "rehearsal"
shutil.rmtree(RUN, ignore_errors=True)
RUN.mkdir()
ADMIN = "postgresql://postgres:test@127.0.0.1:55439/postgres"
DB = "postgresql://pasture:pw@127.0.0.1:55439/rehearse"
SUPER = "postgresql://postgres:test@127.0.0.1:55439/rehearse"
API, RADIO = 5863, 7800
URL = f"http://127.0.0.1:{API}"
procs = {}

with psycopg.connect(ADMIN, autocommit=True) as c:
    c.execute("DROP DATABASE IF EXISTS rehearse WITH (FORCE)")
    c.execute("DROP ROLE IF EXISTS pasture")
    c.execute("CREATE ROLE pasture LOGIN PASSWORD 'pw'")
    c.execute("CREATE DATABASE rehearse OWNER pasture")
with psycopg.connect(SUPER, autocommit=True) as c:
    c.execute("CREATE EXTENSION postgis")


def env(rel, sandbox=False):
    root = S / rel
    e = {**os.environ, "OP_DB": DB, "OP_PASSWORD": "ranch-password", "OP_AGENT_TOKEN": "agent-token-123",
         "OP_PORT": str(API), "OP_HOST": "127.0.0.1", "OP_PUBLIC": "1", "OP_APP_DIR": str(root / "app/web"),
         "OPSIM_ROOT": str(root), "OP_SANDBOX_PRESETS": str(root / "sim/ranches"),
         "OPSIM_LIB": str(REPO / "firmware/build/sim/libopsim.so")}
    e.pop("PYTHONPATH", None)
    if sandbox:
        e["OP_SANDBOX"] = "1"
    return e


def start(name, rel, *args, sandbox=False):
    log = open(RUN / f"{name}-{rel}.log", "a")
    procs[name] = subprocess.Popen([str(S / f"{rel}-venv/bin/python"), "-m", *args], cwd=RUN, env=env(rel, sandbox),
                                   stdout=log, stderr=subprocess.STDOUT)


def stop(*names):
    for n in names:
        p = procs.pop(n, None)
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(30)
            except subprocess.TimeoutExpired:
                p.kill()


def engine(rel, sandbox=False):
    start("engine", rel, "engine.main", sandbox=sandbox)
    end = time.monotonic() + 40
    while True:
        assert procs["engine"].poll() is None, (RUN / f"engine-{rel}.log").read_text()[-2000:]
        try:
            httpx.get(URL + "/healthz", timeout=2).raise_for_status()
            return
        except httpx.HTTPError:
            assert time.monotonic() < end
            time.sleep(0.3)


def chain(rel):
    start("agent", rel, "base_agent.main", "--radio", f"tcp://127.0.0.1:{RADIO}", "--engine", URL, "--db",
          str(RUN / "agent.db"))
    start("sim", rel, "opsim.run", f"--ranch={S / rel / 'sim/ranches/demo.toml'}", "--base-host=127.0.0.1",
          f"--base-port={RADIO}", f"--engine={URL}", "--days=3650", "--speed=120", "--resume", "--keep-going",
          "--track-s=0", f"--out={RUN / 'sim'}")


def snap(schema):
    with psycopg.connect(SUPER, options=f"-c search_path={schema},public") as c:
        q = lambda s: c.execute(s).fetchone()[0]
        return {"collars": q("SELECT count(*) FROM collar"), "reports": q("SELECT count(*) FROM report"),
                "events": q("SELECT count(*) FROM event"), "fence": q("SELECT version FROM fence ORDER BY seq DESC LIMIT 1"),
                "fences": q("SELECT count(*) FROM fence"), "last_seq": q("SELECT max(last_seq) FROM base_station"),
                "owner": q("SELECT tableowner FROM pg_tables WHERE tablename='collar' AND schemaname=current_schema()")}


def wait_growth(schema, more=60, seconds=150):
    before = snap(schema)
    end = time.monotonic() + seconds
    while True:
        time.sleep(3)
        now = snap(schema)
        if now["reports"] >= before["reports"] + more and now["last_seq"] > before["last_seq"]:
            return now
        assert time.monotonic() < end, f"no new reports: {before} -> {now}"
        for n, p in procs.items():
            assert p.poll() is None, f"{n} exited"


def kept(before, after):
    assert after["collars"] == before["collars"] == 30, (before, after)
    for k in ("reports", "events", "fences", "last_seq"):
        assert after[k] >= before[k], (k, before, after)
    assert after["owner"] == "pasture", after


def psql_file(path):
    with open(path) as f:
        return subprocess.run(["docker", "exec", "-i", "fc-pg", "psql", "-U", "postgres", "-p", "55439", "-d", "rehearse",
                               "-v", "ON_ERROR_STOP=1"], stdin=f, capture_output=True, text=True)


def say(step, data):
    print(step, json.dumps(data), flush=True)


try:
    engine("old")
    chain("old")
    end = time.monotonic() + 120
    while True:
        time.sleep(3)
        try:
            if snap("public")["reports"] > 150:
                break
        except (psycopg.Error, TypeError):
            pass
        assert time.monotonic() < end, "old release never filled the database"
    a = snap("public")
    say("1 old release running:", a)

    # Deploy: engine restarts first (as install.sh does), then the sim and agent.
    stop("engine")
    engine("new")
    stop("sim", "agent")
    a = snap("ranch_live")
    chain("new")
    b = wait_growth("ranch_live")
    kept(a, b)
    say("2 new release, sandbox off:", b)

    stop("engine")
    engine("new", sandbox=True)
    start("sandbox", "new", "engine.sandbox_runner", "--runs", str(RUN / "sandboxes"), sandbox=True)
    with httpx.Client(base_url=URL) as web:
        r = web.post("/api/sandbox", json={})
        assert r.status_code == 201, r.text
        end = time.monotonic() + 60
        while web.get("/api/sandbox").json()["clock"]["status"] != "ready":
            assert time.monotonic() < end
            time.sleep(1)
        time.sleep(20)
        mine = web.get("/api/state", headers={"X-Ranch": "mine"}).json()
        live = web.get("/api/state").json()
        refused = web.post("/api/fences", json={"inclusion": []}).status_code
        owner = web.post("/api/login", json={"password": "ranch-password"}).json()["token"]
        allowed = web.post("/api/fences/validate", json={"inclusion": live["fence"]["current"]["rings"][0]},
                           headers={"Authorization": f"Bearer {owner}"}).status_code
    assert refused == 403 and allowed == 200 and len(live["collars"]) == 30, (refused, allowed)
    b2 = wait_growth("ranch_live")
    say("3 sandbox on:", {"mine_collars": len(mine["collars"]), "anonymous_live_edit": refused, "owner": allowed, **b2})

    stop("sandbox", "sim", "agent", "engine")
    c = snap("ranch_live")
    done = psql_file(S / "new/deploy/vps/rollback-live.sql")
    assert done.returncode == 0, done.stderr
    kept(c, snap("public"))
    engine("old")
    chain("old")
    d = wait_growth("public")
    kept(c, d)
    say("4 rolled back, old release:", d)

    stop("sim", "agent", "engine")
    e = snap("public")
    engine("new")
    chain("new")
    f = wait_growth("ranch_live")
    kept(e, f)
    say("5 upgraded again:", f)
    for log in RUN.glob("*.log"):
        text = log.read_text()
        print(f"  {log.name}: {text.count('Traceback')} tracebacks")
    print("REHEARSAL PASSED")
finally:
    stop(*list(procs))
