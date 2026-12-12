#!/bin/bash
# The public demo ranch on the flyboybyte VPS, the way every app there runs (extraction
# docs/flyboybyte-vps-architecture.md): its own system user, code in /opt, state in /var/lib, secrets in /etc,
# sandboxed system units, nginx in front. No Docker (the box has none).
#
# Run ON THE BOX as ubuntu inside a sudo window (the owner runs vps-sudo first):
#   bash ~/open-pasture/deploy/vps/install.sh demo.fencecraft.flyboybyte.com
# The code must already be in ~/open-pasture (deploy/vps/push.sh copies it from the laptop).
# Safe to run again: it never overwrites the secrets or the database, and redeploys the code and units.
set -euo pipefail
NAME=${1:?usage: install.sh <web address>}
APP=open-pasture
U=pasture
SRC=$HOME/open-pasture
OPT=/opt/$APP
VAR=/var/lib/$APP
ETC=/etc/$APP
PORT=5763   # next free after 5762 (reserved for ffbackend)
say() { echo "== $*"; }

sudo -n true 2>/dev/null || { echo "no sudo window: the owner runs vps-sudo first"; exit 1; }
[ -f "$SRC/pyproject.toml" ] || { echo "no code in $SRC: run deploy/vps/push.sh on the laptop"; exit 1; }

say "packages (postgres + postgis, build tools for the collar firmware library)"
# PostGIS and the server upgrade together: 2026-12-08 a PostGIS built for 16.16 on a 16.15 server took the demo down.
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq postgresql postgresql-16 postgresql-client-16 libpq5 postgresql-16-postgis-3 cmake ninja-build \
    python3-venv >/dev/null
# Ubuntu's package takes the next free port if 5432 is in use: read the one it chose.
PGPORT=$(pg_lsclusters -h | awk '$1=="16" && $2=="main" {print $3}')
[ -n "$PGPORT" ] || { echo "no postgres 16 main cluster"; exit 1; }
pg() { sudo -u postgres psql -p "$PGPORT" "$@"; }
# Small on purpose: it shares the box.
PGCONF=$(pg -tAc "SHOW config_file")
if ! grep -q "open-pasture" "$PGCONF"; then
    printf '\n# open-pasture\nshared_buffers = 128MB\nmax_connections = 40\n' | sudo tee -a "$PGCONF" >/dev/null
    sudo systemctl restart postgresql
fi

say "user $U, folders"
id $U >/dev/null 2>&1 || sudo useradd --system --home-dir $VAR --no-create-home --shell /usr/sbin/nologin $U
sudo install -d -o $U -g $U -m 700 $VAR $VAR/sim $VAR/agent
sudo install -d -o root -g $U -m 750 $ETC

say "secrets (made once, never printed)"
if ! sudo test -f $ETC/env; then
    r() { python3 -c "import secrets; print(secrets.token_urlsafe($1))"; }
    DBPW=$(r 24)
    pg -qc "CREATE ROLE $U LOGIN PASSWORD '$DBPW'" 2>/dev/null \
        || pg -qc "ALTER ROLE $U PASSWORD '$DBPW'"
    { echo "OP_DB=postgresql://$U:$DBPW@127.0.0.1:$PGPORT/openpasture"
      echo "OP_PASSWORD=$(r 15)"
      echo "OP_AGENT_TOKEN=$(r 32)"
      echo "OP_SECRET=$(r 32)"
      echo "OP_PUBLIC=1"
      echo "OP_PUBLIC_EDITS=20"
      echo "OP_VISITOR_DAYS=30"
      echo "SIM_RANCH=$OPT/sim/ranches/live.toml"; } | sudo tee $ETC/env >/dev/null
    sudo chown root:$U $ETC/env && sudo chmod 640 $ETC/env
fi
pg -tAc "SELECT 1 FROM pg_database WHERE datname='openpasture'" | grep -q 1 \
    || sudo -u postgres createdb -p "$PGPORT" -O $U openpasture
pg -qd openpasture -c "CREATE EXTENSION IF NOT EXISTS postgis"

say "code -> $OPT (venv and firmware library built there)"
# The sandbox worker must not run while the code under it changes; it is started again below if switched on.
sudo systemctl stop open-pasture-sandbox 2>/dev/null || true
sudo install -d -o ubuntu -g $U -m 750 $OPT
# Owner and mode are set while copying: the sim keeps running and must be able to read its code throughout.
sudo rsync -a --delete --chown=ubuntu:$U --chmod=u=rwX,g=rX,o= --exclude .git --exclude .venv --exclude runs \
    --exclude 'firmware/build' --exclude '__pycache__' --exclude '*.egg-info' --exclude deploy/.env "$SRC/" $OPT/
sudo chown -R ubuntu:$U $OPT
[ -x $OPT/.venv/bin/python ] || python3 -m venv $OPT/.venv
$OPT/.venv/bin/pip install -q --upgrade pip
$OPT/.venv/bin/pip install -q $OPT     # not -e: the service must not import from anywhere but /opt
cmake -S $OPT/firmware -B $OPT/firmware/build -G Ninja >/dev/null
ninja -C $OPT/firmware/build op_tests opsim >/dev/null
$OPT/firmware/build/op_tests | tail -1
sudo chown -R ubuntu:$U $OPT   # again: the venv and build were made after the first chown
sudo chmod -R u=rwX,g=rX,o= $OPT

say "units"
for f in $OPT/deploy/vps/*.service; do
    sed "s/@PORT@/$PORT/g" "$f" | sudo tee /etc/systemd/system/$(basename "$f") >/dev/null
done
sudo systemctl daemon-reload
sudo systemctl enable open-pasture-engine open-pasture-sim open-pasture-agent >/dev/null 2>&1
sudo systemctl restart open-pasture-engine   # a redeploy must load the new code
for i in $(seq 30); do curl -fsS http://127.0.0.1:$PORT/healthz >/dev/null 2>&1 && break; sleep 1; done
curl -fsS http://127.0.0.1:$PORT/healthz >/dev/null && echo "RESULT engine healthy" || { echo "RESULT engine failed";
    sudo journalctl -u open-pasture-engine -n 30 --no-pager; exit 1; }
# Restarting the sim reboots every collar: "Check collar" (no GPS fix, no fence yet) for a minute or few; each collar
# reports again within a minute of booting cleanly (firmware, 2026-11-28). So restart it only when its code or ranch changed (or FORCE_SIM=1).
SIMHASH=$(sh $OPT/deploy/vps/sim-hash.sh $OPT)
if [ "${FORCE_SIM:-0}" = 1 ] || ! sudo test -f $VAR/sim-code.sha || [ "$(sudo cat $VAR/sim-code.sha)" != "$SIMHASH" ] \
        || ! systemctl is-active -q open-pasture-sim; then
    sudo systemctl restart open-pasture-sim open-pasture-agent
    echo "$SIMHASH" | sudo tee $VAR/sim-code.sha >/dev/null
    echo "RESULT sim restarted (collars reboot; the base waits until they have a fix, so the app keeps their last report)"
else
    sudo systemctl restart open-pasture-agent
    echo "RESULT sim left running"
fi

# The worker runs only when the owner's env file switches the sandbox on (README, "Sandbox").
if sudo grep -qx 'OP_SANDBOX=1' $ETC/env; then
    sudo systemctl enable open-pasture-sandbox >/dev/null 2>&1
    sudo systemctl restart open-pasture-sandbox
    sleep 3
    systemctl is-active -q open-pasture-sandbox && echo "RESULT sandbox worker running" || {
        echo "RESULT sandbox worker failed"; sudo journalctl -u open-pasture-sandbox -n 30 --no-pager; exit 1; }
else
    sudo systemctl disable open-pasture-sandbox >/dev/null 2>&1 || true
    echo "RESULT sandbox off (OP_SANDBOX=1 is not in $ETC/env)"
fi

say "nginx site $NAME (http; the certificate step is below)"
if [ ! -f /etc/nginx/sites-available/$NAME ]; then
    sed -e "s/@NAME@/$NAME/g" -e "s/@PORT@/$PORT/g" $OPT/deploy/vps/nginx-site.conf \
        | sudo tee /etc/nginx/sites-available/$NAME >/dev/null
    sudo ln -sf /etc/nginx/sites-available/$NAME /etc/nginx/sites-enabled/$NAME
fi
sudo nginx -t && sudo systemctl reload nginx
# An existing site (certbot edits it) is never overwritten, so new limits need merging by hand.
grep -q openpasture_api /etc/nginx/sites-available/$NAME \
    || echo "RESULT nginx site is OLD: merge deploy/vps/nginx-site.conf into it by hand (README, \"Sandbox\")"
echo "RESULT installed. Next: DNS A record for $NAME -> this box, then: sudo certbot --nginx -d $NAME"
echo "Owner password: sudo grep OP_PASSWORD $ETC/env"
