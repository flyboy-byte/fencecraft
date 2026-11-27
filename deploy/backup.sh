#!/bin/sh
# One compressed dump of the database into the folder given (default ./backups). Restore with pg_restore.
set -eu
cd "$(dirname "$0")"
out=${1:-backups}
mkdir -p "$out"
umask 077
file="$out/openpasture-$(date -u +%Y%m%d-%H%M%S).dump"
trap 'rm -f "$file.part"' EXIT
# OP_COMPOSE_ARGS: extra compose options, e.g. -p or --env-file
docker compose ${OP_COMPOSE_ARGS:-} exec -T db pg_dump -U op -d openpasture -Fc ${OP_PG_ARGS:-} > "$file.part"
mv "$file.part" "$file"
echo "$file"
