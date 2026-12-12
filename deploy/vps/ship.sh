#!/usr/bin/env bash
# One-command deploy for the live demo, on the owner's word. Run from the laptop, on a clean, pushed main:
#   deploy/vps/ship.sh "what changed"
# Steps: push.sh (copies the committed tree) -> DB backup on the box (root 600, never copied off: it holds visitor
# IPs) -> install.sh -> one line in the box's ~/security/hardening-log.md. Each install restarts the sandbox worker,
# so sandbox collars reboot: batch changes rather than shipping each commit.
set -euo pipefail
note=${1:?usage: ship.sh "what changed"}
cd "$(dirname "$0")/../.."
commit=$(git rev-parse --short HEAD)
# F26: a passing tools/check.sh receipt for this exact commit. Warns for now (owner unsure, 2026-12-02); may refuse later.
receipt="runs/receipts/$commit.json"
if ! python3 -c "import json,sys; r=json.load(open(sys.argv[1])); sys.exit(0 if r['ok'] and not r['dirty_files'] else 1)" "$receipt" 2>/dev/null; then
  echo "WARNING: no passing tools/check.sh receipt for $commit (or it was made with uncommitted changes). Deploying anyway." >&2
  note="$note; NO TEST RECEIPT"
fi
deploy/vps/push.sh >/dev/null
ssh flyboybyte "bash -s -- $(printf %q "$commit") $(printf %q "$note")" <<'REMOTE'
set -euo pipefail
commit=$1 note=$2
T=$(date -u +%Y%m%dT%H%M%SZ)
part=$(sudo mktemp "/var/backups/open-pasture/pre-$T-XXXXXX.dump.part")
dump=${part%.part}
trap 'sudo rm -f -- "$part"' EXIT
# Written aside and listed before it takes the name: a half dump is never counted as a recovery copy.
sudo -u pasture sh -c 'set -a; . /etc/open-pasture/env; set +a; pg_dump -Fc "$OP_DB"' | sudo tee "$part" >/dev/null
sudo chmod 600 "$part"
sudo pg_restore -l "$part" >/dev/null || { echo "backup is not readable: $part" >&2; exit 1; }
sudo mv "$part" "$dump"
bash ~/open-pasture/deploy/vps/install.sh demo.fencecraft.flyboybyte.com | grep RESULT
live=$(cat /opt/open-pasture/DEPLOYED_COMMIT)
[ "$live" = "$commit" ] || { echo "live is $live, expected $commit" >&2; exit 1; }
# A deploy counts only with its services up and the base talking to the engine again (audit #73).
sleep 5
units="engine sim agent"
systemctl is-enabled -q open-pasture-sandbox && units="$units sandbox"
for u in $units; do
  systemctl is-active -q open-pasture-$u || { echo "open-pasture-$u is not running: deploy NOT logged" >&2; exit 1; }
done
online=
for _ in $(seq 30); do
  curl -fsS https://demo.fencecraft.flyboybyte.com/api/state | grep -q '"online": *true' && online=1 && break
  sleep 5
done
[ "$online" ] || { echo "the base is not reporting to the engine: deploy NOT logged" >&2; exit 1; }
# Dumps hold visitor IPs: keep the three newest only, and only once the new one's deploy has worked.
sudo sh -c 'cd /var/backups/open-pasture && ls -1t pre-*.dump | tail -n +4 | xargs -r rm --'
echo "- $(date -u '+%F %H:%MZ') deployed open-pasture $commit ($note); backup $(basename "$dump")" >> ~/security/hardening-log.md
echo "live $live; backup $(sudo stat -c %s "$dump") bytes; up: $units; base online"
REMOTE
