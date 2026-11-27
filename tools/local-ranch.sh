#!/bin/sh
# The whole thing on this computer: database, engine, base agent and a simulated ranch, in the background.
#   tools/local-ranch.sh up [cows]     start (default 30 cows, real time)    then open http://127.0.0.1:8800
#   tools/local-ranch.sh up-lan [cows] the same, reachable from a phone on the same network (plain http)
#   tools/local-ranch.sh status | down
#   tools/local-ranch.sh reset         down, and forget the herd and the database
# The password is made once and kept in runs/ranch/password. Needs docker, .venv and a firmware build (sim/README.md).
set -eu
cd "$(dirname "$0")/.."
D=runs/ranch
DB=op-local-db
PY=.venv/bin/python
mkdir -p "$D"

running() { [ -f "$D/$1.pid" ] && kill -0 "$(cat "$D/$1.pid")" 2>/dev/null; }
start() { # name, command...
    n=$1; shift
    running "$n" && return 0
    setsid "$@" >> "$D/$n.log" 2>&1 < /dev/null &
    echo $! > "$D/$n.pid"
}
down() {
    for n in sim agent engine; do
        if running $n; then kill "$(cat "$D/$n.pid")"; fi
    done
    for n in sim agent engine; do
        i=0
        while running $n && [ $i -lt 100 ]; do i=$((i + 1)); $PY -c "import time; time.sleep(0.2)"; done
        rm -f "$D/$n.pid"
    done
    docker stop "$DB" >/dev/null 2>&1 || true
}

case "${1:-}" in
up | up-lan)
    host=127.0.0.1
    [ "$1" = up-lan ] && host=0.0.0.0
    secret() { [ -s "$D/$1" ] || (umask 077; $PY -c "import secrets; print(secrets.token_urlsafe($2))" > "$D/$1"); cat "$D/$1"; }
    OP_PASSWORD=$(secret password 9); OP_AGENT_TOKEN=$(secret agent-token 24); dbpw=$(secret db-password 18)
    export OP_PASSWORD OP_AGENT_TOKEN
    docker image inspect openpasture-db >/dev/null 2>&1 || docker build -t openpasture-db -f deploy/db.Dockerfile deploy
    if ! docker container inspect "$DB" >/dev/null 2>&1; then
        docker run -d --name "$DB" --network host -e POSTGRES_PASSWORD="$dbpw" -v op-local-db:/var/lib/postgresql/data \
            openpasture-db -p 5439 -c listen_addresses=127.0.0.1 >/dev/null
    else
        docker start "$DB" >/dev/null
    fi
    start engine env OP_DB="postgresql://postgres:$dbpw@127.0.0.1:5439/postgres" OP_HOST=$host OP_PORT=8800 $PY -m engine.main
    start agent $PY -m base_agent.main --radio tcp://127.0.0.1:7700 --engine http://127.0.0.1:8800 --db "$D/agent.db"
    start sim $PY -m opsim.run --base-port 7700 --engine http://127.0.0.1:8800 --cows "${2:-30}" --days 3650 \
        --plan shift --resume --keep-going --track-s 0 --out "$D/sim"
    echo "App: http://127.0.0.1:8800   password: cat $(pwd)/$D/password"
    [ "$1" = up-lan ] && echo "On a phone on this network: http://<this computer's address>:8800"
    echo "Logs in $D/. The first positions appear within about 10 minutes." ;;
status)
    for n in engine agent sim; do running $n && echo "$n running" || echo "$n stopped"; done
    if [ -f "$D/sim/status.json" ]; then cat "$D/sim/status.json"; echo; fi ;;
down) down ;;
reset)
    down
    docker rm -f "$DB" >/dev/null 2>&1 || true
    docker volume rm op-local-db >/dev/null 2>&1 || true
    rm -rf "$D/sim" "$D/agent.db" "$D/agent.db-wal" "$D/agent.db-shm" "$D/db-password" ;;
*) sed -n '2,8p' "$0"; exit 2 ;;
esac
