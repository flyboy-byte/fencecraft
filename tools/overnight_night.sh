#!/usr/bin/env bash
# One night of tools/overnight.py, in the order docs/research/overnight-compute-2026-12-10.md gives.
#   tools/overnight_night.sh            # start (or resume: same date folder, finished jobs are skipped)
#   tools/overnight_night.sh 2026-12-10 # resume an earlier night's folder
# Keeps the laptop awake while it runs (systemd-inhibit). Plug it in. Log: runs/overnight/night-<date>/night.log
# Estimated on the 5500U at 5 workers (INFERRED from the cloud figures, not measured here):
#   bench ~10 min, stepcheck ~15 min, ablation 12 seeds ~2-3 h, sensitivity 4 seeds ~2-3 h.
set -u
cd "$(dirname "$0")/.."
D=${1:-$(date +%F)}
N=runs/overnight/night-$D
mkdir -p "$N"
PY=.venv/bin/python
[ -x "$PY" ] || { echo "no .venv: python -m venv .venv && .venv/bin/pip install -e '.[dev]'"; exit 1; }
cmake -S firmware -B firmware/build -G Ninja >/dev/null && ninja -C firmware/build >/dev/null || { echo "firmware build failed"; exit 1; }

run() {  # a failed step is logged and the night goes on
  echo "== $(date +%T) $*" | tee -a "$N/night.log"
  nice "$PY" tools/overnight.py "$@" >>"$N/night.log" 2>&1 || echo "   exit $? (see above)" | tee -a "$N/night.log"
}
exec systemd-inhibit --what=sleep:idle --who=fencecraft --why="overnight sims" bash -c "$(declare -f run); N=$N PY=$PY
  run bench --out $N/bench
  run stepcheck --seeds 4 --snapshot --out $N/stepcheck
  run ablation --seeds 12 --snapshot --out $N/ablation
  run sensitivity --seeds 4 --snapshot --out $N/sensitivity
  echo \"== \$(date +%T) done; reports: $N/*/report.md\" | tee -a $N/night.log"
