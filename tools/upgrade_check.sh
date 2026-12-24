#!/usr/bin/env bash
# Exercise the real-ranch update from the first installable revision. Never enable the sim profile.
set -euo pipefail
cd "$(dirname "$0")/.."
old=e13861bfa2950f5138681fad5bcdaacb904905a9
git cat-file -e "$old^{commit}" || { echo "Fetch history back to $old first" >&2; exit 1; }
unset COMPOSE_PROFILES COMPOSE_FILE OP_PASSWORD OP_AGENT_TOKEN OP_SECRET OP_DB_PASSWORD OP_PUBLIC OP_LOCAL_PORT
unset OP_EXTRA_BASES OP_NTFY_URL OP_NTFY_TOKEN OP_RANCH_CLOCK
name=fcupgrade$(python3 -c 'import secrets; print(secrets.token_hex(6))')
tmp=$(mktemp -d)
dc() {
  docker compose -p "$name" --env-file "$tmp/$1/deploy/.env" -f "$tmp/$1/deploy/compose.yml" \
    -f "$tmp/images.yml" "${@:2}"
}
cleanup() {
  if [[ -f "$tmp/images.yml" ]]; then
    dc old down -v --remove-orphans || echo "Check disposable project $name" >&2
    docker image rm "$name-db" "$name-engine" >/dev/null || true
  fi
  rm -rf "$tmp"
}
trap cleanup EXIT
mkdir "$tmp/old" "$tmp/new"
git archive "$old" | tar -x -C "$tmp/old"
git archive HEAD | tar -x -C "$tmp/new"
"$tmp/old/deploy/make-env.sh" >/dev/null
sed -i 's/^OP_LOCAL_PORT=.*/OP_LOCAL_PORT=0/' "$tmp/old/deploy/.env"
cp "$tmp/old/deploy/.env" "$tmp/new/deploy/.env"
# Do not replace the normal openpasture-* image tags on a developer's computer.
cat > "$tmp/images.yml" <<YAML
services:
  db:
    image: $name-db
  engine:
    image: $name-engine
YAML
for phase in old new; do
  echo "Starting $phase ranch"
  dc "$phase" up -d --build --wait --wait-timeout 120 db engine
  id=$(dc "$phase" ps -q engine)
  if [[ $phase == new && $id == "$previous" ]]; then
    echo "Old engine still running" >&2
    exit 1
  fi
  previous=$id
  dc "$phase" exec -T engine python - "$phase" < tools/upgrade_ranch.py > "$tmp/$phase.json"
done
diff -u "$tmp/old.json" "$tmp/new.json"
echo "Upgrade OK: animal, track, saved paddock and active fence retained. New report accepted."
