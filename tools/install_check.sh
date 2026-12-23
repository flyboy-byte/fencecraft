#!/usr/bin/env bash
# Install Fencecraft the way docs/first-ranch.md says, from a clean copy of HEAD, with a simulated ranch in place of the
# hardware. Passes when the app logs in and collars report through the base. Its own containers, ports and volumes,
# removed at the end; never touches an existing install. ~3 min after the first build. Needs Docker.
# CHECK_HANDOFF=1 also switches twice between isolated projects in one browser.
# Requires Python Playwright and its Chromium installation for that leg.
set -euo pipefail
cd "$(dirname "$0")/.."
port=${PORT:-8891}
# Compose gives exported variables precedence over the disposable .env.
unset COMPOSE_PROFILES OP_PASSWORD OP_AGENT_TOKEN OP_SECRET OP_DB_PASSWORD OP_PUBLIC OP_LOCAL_PORT SIM_COWS SIM_PLAN
tmp=$(mktemp -d); name=fcinstall$(python3 -c 'import secrets; print(secrets.token_hex(6))')
dc() { docker compose -p "$name" -f "$tmp/deploy/compose.yml" --env-file "$tmp/deploy/.env" --profile sim "$@"; }
cleanup() {
  dc down -v >/dev/null 2>&1 || true
  docker compose -p "$name-own" -f "$tmp/deploy/compose.yml" --env-file "$tmp/deploy/.env" down -v >/dev/null 2>&1 || true
  rm -rf "$tmp"
}
trap cleanup EXIT
git archive HEAD | tar -x -C "$tmp"
"$tmp/deploy/make-env.sh" >/dev/null
sed -i "s/^OP_LOCAL_PORT=.*/OP_LOCAL_PORT=$port/; s/^SIM_COWS=.*/SIM_COWS=5/" "$tmp/deploy/.env"
dc up -d --build >"$tmp/up.log" 2>&1 || { tail -30 "$tmp/up.log"; exit 1; }
python3 - "$tmp/deploy/.env" "$port" <<'PY' || { dc logs --tail 20; exit 1; }
import http.cookiejar, json, sys, time, urllib.request
env = dict(l.strip().split("=", 1) for l in open(sys.argv[1]) if "=" in l and not l.startswith("#"))
web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def call(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{sys.argv[2]}/api/{path}", data, {"Content-Type": "application/json"})
    return json.load(web.open(req, timeout=10))
end, s = time.time() + 300, None
while time.time() < end:
    try:
        if s is None:
            call("login", {"password": env["OP_PASSWORD"]})
        s = call("state")
        placed = [c for c in s["collars"] if c["last_fix"]]
        if s["base"]["online"] and s["base"]["radio_connected"] and placed:
            print(f"install OK: logged in, base online, {len(placed)} collars with a position")
            sys.exit(0)
    except OSError:
        pass
    time.sleep(5)
sys.exit(f"install FAILED: base {s and s['base']}, collars {s and len(s['collars'])}")
PY
dc run --rm --no-deps sim-agent op-base-agent --check 2>/dev/null

# CI supplies Playwright on x86. Keep the Docker-only smoke test usable on a Pi.
if [[ ${CHECK_HANDOFF:-0} == 1 ]]; then
  python3 "$tmp/tools/install_handoff.py" "$tmp" "$name" "$port"
fi
