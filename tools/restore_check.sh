#!/usr/bin/env bash
# Lose the server, get the ranch back (OW-37): a simulated ranch runs, is backed up, moves to a new fence, then its engine
# and database are destroyed and rebuilt from the backup with deploy/restore.sh. The collars and the base carry on through
# it. Passes when no collar goes back to the older fence and a new one reaches them all. Its own containers, ports and
# volumes. About 5 min after the first build. Needs Docker.
set -euo pipefail
cd "$(dirname "$0")/.."
port=${PORT:-8892}
tmp=$(mktemp -d); name=fcrestore$$
export OP_COMPOSE_ARGS="-p $name -f $tmp/deploy/compose.yml -f $tmp/deploy/fast.yml --env-file $tmp/deploy/.env --profile sim"
dc() { docker compose $OP_COMPOSE_ARGS "$@"; }
trap 'dc down -v >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT
mkdir "$tmp/src"; git ls-files -z --cached --others --exclude-standard -- . ':!.codex-attachments' ':!runs' | tar --null -T - -c --ignore-failed-read | tar -x -C "$tmp/src"
mv "$tmp"/src/* "$tmp"/src/.dockerignore "$tmp/"
"$tmp/deploy/make-env.sh" >/dev/null
sed -i "s/^OP_LOCAL_PORT=.*/OP_LOCAL_PORT=$port/; s/^SIM_PLAN=.*/SIM_PLAN=static/" "$tmp/deploy/.env"
echo "OP_RANCH_CLOCK=radio" >>"$tmp/deploy/.env"   # the simulated ranch runs 20 times faster than the wall clock
cat >"$tmp/deploy/fast.yml" <<'Y'
services:
  sim:
    command: [opsim, --base-host=0.0.0.0, --base-port=7700, --engine=http://engine:8000, --cows=5, --plan=static, --days=3650, --speed=20, --resume, --keep-going, --track-s=0, --out=/data/run]
Y
step() { python3 "$tmp/ranch.py" "$tmp/deploy/.env" "$port" "$tmp/state.json" "$1"; }
cat >"$tmp/ranch.py" <<'PY'
import http.cookiejar, json, sys, time, urllib.error, urllib.request
envf, port, statef, step = sys.argv[1:]
env = dict(l.strip().split("=", 1) for l in open(envf) if "=" in l and not l.startswith("#"))
web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def call(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    return json.load(web.open(urllib.request.Request(f"http://127.0.0.1:{port}/api/{path}", data, {"Content-Type": "application/json"}), timeout=15))
def wait(what, test, seconds=240):
    end = time.time() + seconds
    while time.time() < end:
        try:
            s = call("state")
            if test(s):
                return s
        except OSError:
            pass
        time.sleep(3)
    sys.exit(f"FAILED waiting for {what}: fences {[c['fence_running'] for c in s['collars']]}, restored {s.get('restored')}")
for _ in range(60):
    try:
        call("login", {"password": env["OP_PASSWORD"]}); break
    except OSError:
        time.sleep(2)
running = lambda v: lambda s: len(s["collars"]) >= 5 and all(c["fence_running"] == v for c in s["collars"])
def send(shrink):
    f = call("state")["fence"]; ring = (f["current"] or f["next"])["rings"][0]
    mx, my = sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
    return call("fences", {"inclusion": [[mx + (x - mx) * shrink, my + (y - my) * shrink] for x, y in ring], "accept_warnings": True, "name": "check"})["version"]
if step == "before":
    first = wait("the first fence", lambda s: s["fence"] and s["fence"]["current"] and running(s["fence"]["current"]["version"])(s))
    call(f"collars/{first['collars'][0]['id']}", {"name": "Daisy", "notes": "keeps her name"})
    json.dump({"old": first["fence"]["current"]["version"]}, open(statef, "w"))
elif step == "moved":
    st = json.load(open(statef)); st["new"] = send(0.97); wait("the newer fence", running(st["new"])); json.dump(st, open(statef, "w"))
    print(f"backup has fence {st['old']}; every collar now runs fence {st['new']}")
elif step == "restored":
    st = json.load(open(statef)); s = wait("reports after the restore", lambda s: s["restored"] and running(st["new"])(s))
    assert any(c["name"] == "Daisy" for c in s["collars"]), "her name was lost"
    t = s["ranch_time"]; end = time.time() + 75; seen = set()  # 25 simulated minutes: two report rounds
    while time.time() < end:
        s = call("state"); seen |= {c["fence_running"] for c in s["collars"]}; time.sleep(3)
    assert seen == {st["new"]}, f"collars changed fence by themselves: {seen}"
    v = send(0.99); wait("the owner's fence", lambda s: s["restored"] is None and running(v)(s))
    print(f"restore OK: collars stayed on fence {st['new']} for {(s['ranch_time'] - t) // 60} ranch minutes, then took fence {v}")
PY
dc up -d --build >"$tmp/up.log" 2>&1 || { tail -30 "$tmp/up.log"; exit 1; }
step before
dump=$("$tmp/deploy/backup.sh" "$tmp/away")
[[ $dump = /* ]] || dump=$tmp/deploy/$dump
step moved
if "$tmp/deploy/restore.sh" "$dump" >"$tmp/refused.log" 2>&1; then echo "FAILED: it replaced a ranch in use without --replace"; exit 1; fi
grep -q -- --replace "$tmp/refused.log" || { cat "$tmp/refused.log"; exit 1; }
dc rm -sf engine db >/dev/null 2>&1; docker volume rm "${name}_db" >/dev/null   # the server is gone
"$tmp/deploy/restore.sh" "$dump" 2>"$tmp/restore.log" || { tail -20 "$tmp/restore.log"; exit 1; }
step restored
