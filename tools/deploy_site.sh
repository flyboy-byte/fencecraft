#!/usr/bin/env bash
# Build the website (site/ plus docs/manual.md as manual.html) and publish it to https://fencecraft.flyboybyte.com.
# Needs: `pip install markdown`, ssh access to `flyboybyte` with sudo. Run by the owner's word only (it publishes).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$(mktemp -d)"; trap 'rm -rf "$OUT"' EXIT
python3 "$ROOT/tools/build_site.py" "$OUT/_site" >/dev/null
tar -C "$OUT/_site" -czf "$OUT/site.tgz" .
scp -q "$OUT/site.tgz" flyboybyte:/tmp/fc-site.tgz
ssh flyboybyte 'D=/var/www/fencecraft.flyboybyte.com
  sudo rm -rf "$D"/* && sudo tar -xzf /tmp/fc-site.tgz -C "$D" && rm /tmp/fc-site.tgz
  sudo chown -R root:root "$D" && sudo find "$D" -type d -exec chmod 755 {} + && sudo find "$D" -type f -exec chmod 644 {} +'
curl -fsS -o /dev/null -w "site: %{http_code}\n" https://fencecraft.flyboybyte.com/
