#!/usr/bin/env bash
# Build and publish the website to https://fencecraft.flyboybyte.com on the owner's word.
# Needs: python markdown, ssh access to flyboybyte with sudo, and rsync on the VPS.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$(mktemp -d)"
remote_stage=""
cleanup() {
  rm -rf "$OUT"
  if [ -n "$remote_stage" ]; then
    ssh flyboybyte "rm -rf -- '$remote_stage'" || true
  fi
}
trap cleanup EXIT
python3 "$ROOT/tools/build_site.py" "$OUT/_site" >/dev/null
tar -C "$OUT/_site" -czf "$OUT/site.tgz" .
upload_path="$(ssh flyboybyte 'mktemp -d /tmp/fencecraft-site.XXXXXXXX')"
[[ "$upload_path" =~ ^/tmp/fencecraft-site\.[a-zA-Z0-9]+$ ]] || {
  echo "unexpected remote staging path" >&2
  exit 1
}
remote_stage="$upload_path"
scp -q "$OUT/site.tgz" "flyboybyte:$remote_stage/site.tgz"
ssh flyboybyte bash -s -- "$remote_stage" <<'REMOTE'
set -euo pipefail
upload=$1
destination=/var/www/fencecraft.flyboybyte.com
stage=$(sudo mktemp -d /var/www/.fencecraft-site.XXXXXXXX)
trap 'sudo rm -rf -- "$stage"' EXIT
sudo tar --no-same-owner -xzf "$upload/site.tgz" -C "$stage"
for page in index.html builders.html manual.html; do
  sudo test -s "$stage/$page"
done
sudo chown -R root:root "$stage"
sudo find "$stage" -type d -exec chmod 755 {} +
sudo find "$stage" -type f -exec chmod 644 {} +
# Publish only a fully unpacked build. Delayed updates keep old files readable during copying.
sudo rsync -a --delete-delay --delay-updates "$stage/" "$destination/"
REMOTE
curl -fsS -o /dev/null -w "site: %{http_code}\n" https://fencecraft.flyboybyte.com/
