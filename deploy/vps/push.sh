#!/bin/sh
# From the laptop: copy the committed code to ~/open-pasture on the VPS (no sudo needed), then print the install line.
# The repo is private and the box has no GitHub key, so the code goes by rsync of a clean git export.
set -eu
cd "$(dirname "$0")/../.."
[ -z "$(git status --porcelain)" ] || { echo "commit first: only committed code is deployed"; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git archive HEAD | tar -x -C "$tmp"
git rev-parse --short HEAD > "$tmp/DEPLOYED_COMMIT"
rsync -a --delete "$tmp/" flyboybyte:open-pasture/
echo "Copied $(cat "$tmp/DEPLOYED_COMMIT"). On the box, inside a vps-sudo window:"
echo "  ssh flyboybyte 'bash ~/open-pasture/deploy/vps/install.sh <web address>'"
