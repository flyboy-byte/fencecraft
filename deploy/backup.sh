#!/bin/sh
# One compressed dump of the database into the folder given (default ./backups). Restore with pg_restore.
set -eu
cd "$(dirname "$0")"
out=${1:-backups}
mkdir -p "$out"
umask 077
part=$(mktemp "$out/openpasture-$(date -u +%Y%m%d-%H%M%S)-XXXXXX.part")
file="${part%.part}.dump"
trap 'rm -f "$part"' EXIT
# OP_COMPOSE_ARGS: extra compose options, e.g. -p or --env-file
docker compose ${OP_COMPOSE_ARGS:-} exec -T db pg_dump -U op -d openpasture -Fc ${OP_PG_ARGS:-} > "$part"
mv "$part" "$file"
echo "$file"
