#!/bin/sh
# Writes deploy/.env with new random secrets. Never overwrites one; the file stays out of git.
set -eu
cd "$(dirname "$0")"
[ -e .env ] && { echo ".env already exists: not touching it" >&2; exit 1; }
command -v python3 >/dev/null || { echo "Install Python 3 and rerun ./make-env.sh" >&2; exit 1; }
# Generate before writing. A failed substitution inside a here-document can leave cat reporting success.
rand() {
  value=$(python3 -c "import secrets; print(secrets.token_urlsafe($1))") || return 1
  [ -n "$value" ] || return 1
  printf '%s' "$value"
}
password=$(rand 15)
token=$(rand 32)
secret=$(rand 32)
db_password=$(rand 24)
umask 077
tmp=$(mktemp .env.XXXXXX)
trap 'rm -f "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
cat > "$tmp" <<ENV
OP_PASSWORD=$password
OP_AGENT_TOKEN=$token
OP_SECRET=$secret
OP_DB_PASSWORD=$db_password
OP_LOCAL_PORT=8790
OP_DOMAIN=localhost
OP_NTFY_URL=
SIM_COWS=30
SIM_PLAN=shift
# Public demo: set OP_PUBLIC=1 and SIM_PLAN=static (visitors move the fences, not the sim's fake owner).
OP_PUBLIC=0
OP_PUBLIC_EDITS=20
OP_VISITOR_DAYS=30
ENV
# Publish only a complete file and never replace an existing one, even on concurrent runs.
ln "$tmp" .env
echo "Wrote $(pwd)/.env. Your app password is the OP_PASSWORD line: cat it when you need it."
