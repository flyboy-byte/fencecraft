#!/bin/sh
# Writes deploy/.env with new random secrets. Never overwrites one; the file stays out of git.
set -eu
cd "$(dirname "$0")"
[ -e .env ] && { echo ".env already exists: not touching it" >&2; exit 1; }
rand() { python3 -c "import secrets; print(secrets.token_urlsafe($1))"; }
umask 077
cat > .env <<ENV
OP_PASSWORD=$(rand 15)
OP_AGENT_TOKEN=$(rand 32)
OP_SECRET=$(rand 32)
OP_DB_PASSWORD=$(rand 24)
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
echo "Wrote $(pwd)/.env. Your app password is the OP_PASSWORD line: cat it when you need it."
