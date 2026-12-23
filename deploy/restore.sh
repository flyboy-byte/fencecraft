#!/bin/sh
# Put a backup.sh dump back, on this machine or a new one: ./restore.sh backups/openpasture-….dump
# Then open the app: it asks where the herd is. Until you send a fence, collars keep the one they have (fences.held).
# Refuses a ranch that already has data unless you add --replace, which saves that data to backups/ first.
set -eu
here=$(pwd)
dump=${1:?usage: ./restore.sh FILE.dump [--replace]}
case $dump in /*) ;; *) dump=$here/$dump ;; esac
cd "$(dirname "$0")"
[ -s "$dump" ] || { echo "No such backup: $dump" >&2; exit 1; }
[ -e .env ] || { echo "No .env here. Copy the old one, or run ./make-env.sh (then the base needs the new OP_AGENT_TOKEN)." >&2; exit 1; }
# OP_COMPOSE_ARGS: extra compose options, as in backup.sh
dc() { docker compose ${OP_COMPOSE_ARGS:-} "$@"; }
sql() { dc exec -T db psql -U op -v ON_ERROR_STOP=1 -qAt "$@"; }
dc up -d --build --wait db
new=openpasture_restore
sql -d postgres -c "DROP DATABASE IF EXISTS $new" -c "CREATE DATABASE $new"
echo "Reading the backup..."
dc exec -T db pg_restore -U op -d "$new" --exit-on-error --no-owner < "$dump"
found=$(sql -d "$new" -c "SELECT (SELECT count(*) FROM ranch_live.collar)||' collars, '||(SELECT count(*) FROM ranch_live.paddock)||' paddocks, '||(SELECT count(*) FROM ranch_live.report)||' reports'")
sql -d "$new" -c "INSERT INTO ranch_live.meta VALUES ('restored', jsonb_build_object('at', extract(epoch FROM now())::bigint, 'fence', true, 'config', true)) ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value"
if [ "$(sql -d openpasture -c "SELECT to_regclass('ranch_live.collar') IS NOT NULL")" = t ]; then
    have=$(sql -d openpasture -c "SELECT (SELECT count(*) FROM ranch_live.collar)+(SELECT count(*) FROM ranch_live.fence)+(SELECT count(*) FROM ranch_live.paddock)")
    if [ "$have" != 0 ]; then
        if [ "${2:-}" != --replace ]; then
            sql -d postgres -c "DROP DATABASE $new"
            echo "This ranch already has collars, fences or paddocks. To replace them, add --replace (they are backed up first)." >&2
            exit 1
        fi
        echo "Saving what is here now: $(./backup.sh)"
    fi
fi
dc stop engine
sql -d postgres -c "DROP DATABASE openpasture WITH (FORCE)" -c "ALTER DATABASE $new RENAME TO openpasture"
dc up -d --build --wait engine
echo "Restored: $found."
echo "Next: open the app. Under Fence, send the herd the paddock it is in now. Collars keep their fence until then."
