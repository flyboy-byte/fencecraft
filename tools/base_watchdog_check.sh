#!/usr/bin/env bash
# Freeze only the child of a disposable Pi agent. No network, physical radio or ranch secrets.
set -euo pipefail
cd "$(dirname "$0")/.."
name=fcwatch$(python3 -c 'import secrets; print(secrets.token_hex(6))')
tmp=$(mktemp -d)
export OP_ENGINE_URL=http://127.0.0.1:1 OP_AGENT_TOKEN=offline-test OP_RADIO_DEVICE=/dev/null OP_SERIAL_GID=20
cat > "$tmp/test.yml" <<YAML
services:
  agent:
    image: $name-agent
    network_mode: none
    environment:
      OP_RADIO: tcp://127.0.0.1:2
YAML
dc() { docker compose --env-file /dev/null -p "$name" -f deploy/compose.pi.yml -f "$tmp/test.yml" "$@"; }
cleanup() {
  dc down -v || true
  docker image rm "$name-agent" >/dev/null || true
  rm -rf "$tmp"
}
trap cleanup EXIT
dc up -d --build agent
id=$(dc ps -q agent)
restarts() { docker inspect --format '{{.RestartCount}}' "$id"; }
store() {
  dc exec -T agent python -c 'import os, sqlite3
db = sqlite3.connect("file:" + os.environ["OP_AGENT_DB"] + "?mode=ro", uri=True)
print(db.execute("SELECT value FROM meta WHERE key=?", ("store_id",)).fetchone()[0])'
}
sleep 75
before=$(store)
[[ -n $before && $(restarts) == 0 ]]
echo "Offline agent stayed up past watchdog timeout"
dc exec -T agent python -c 'import os, signal
child, = open("/proc/1/task/1/children").read().split()
assert b"base_agent.watchdog" in open(f"/proc/{child}/cmdline", "rb").read()
os.kill(int(child), signal.SIGSTOP)'
for i in {1..45}; do
  if [[ $(restarts) == 1 ]] && [[ $(store 2>/dev/null || true) == "$before" ]]; then
    dc logs --no-color agent | grep 'Base event loop stalled'
    sleep 12
    [[ $(restarts) == 1 && $(store) == "$before" ]]
    echo "Frozen agent restarted with the same store"
    exit 0
  fi
  sleep 2
done
dc logs --tail 20 agent
exit 1
