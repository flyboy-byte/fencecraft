#!/usr/bin/env bash
# The whole release, in one command, from any session:
#   tools/release.sh "what changed"        # check HEAD in a clean worktree, then deploy it (ssh flyboybyte)
#   tools/release.sh --check-only          # the same check, no deploy
# Needs: a clean main level with origin, .venv, Docker, runs/zephyr and runs/opencollar-de11033, ~6-13 minutes.
set -euo pipefail
note=${1:?usage: tools/release.sh \"what changed\" | --check-only}
repo=$(cd "$(dirname "$0")/.." && pwd)
cd "$repo"
git fetch -q origin
[ -z "$(git status --porcelain)" ] || { echo "uncommitted or untracked files: commit them first" >&2; exit 1; }
[ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] || { echo "HEAD is not origin/main: pull or push first" >&2; exit 1; }
commit=$(git rev-parse --short HEAD)
for need in .venv runs/zephyr runs/opencollar-de11033; do
  [ -e "$need" ] || { echo "missing $need: the check would skip or fail" >&2; exit 1; }
done
tree=$(mktemp -d)/release
git worktree add -q --detach "$tree" "$commit"
trap 'cd "$repo"; git worktree remove --force "$tree"' EXIT
mkdir -p "$tree/runs"
ln -s "$repo/runs/zephyr" "$tree/runs/zephyr"
ln -s "$repo/runs/opencollar-de11033" "$tree/runs/opencollar-de11033"
ln -s "$repo/.venv" "$tree/.venv"
cd "$tree"
code=0
PYTHONPATH=$tree/server:$tree/sim:$tree/base:$tree/tools tools/check.sh || code=$?
mkdir -p "$repo/runs/receipts"
cp "runs/receipts/$commit.json" "$repo/runs/receipts/" 2>/dev/null || true
if [ "$code" != 0 ] && [ -d "runs/failed-checks/$commit" ]; then  # this worktree is about to go: keep the logs
  mkdir -p "$repo/runs/failed-checks/$commit"
  cp -r "runs/failed-checks/$commit/." "$repo/runs/failed-checks/$commit/"
  echo "logs kept: $repo/runs/failed-checks/$commit"
fi
[ "$code" = 0 ] || { echo "check failed: nothing deployed" >&2; exit "$code"; }
rm .venv  # push.sh refuses any untracked file
if [ "$note" = --check-only ]; then
  echo "checked $commit: OK. Not deployed."
else
  deploy/vps/ship.sh "$note"
fi
