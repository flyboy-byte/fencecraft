#!/usr/bin/env bash
# Launcher for the lab (tools/lab/lab.py). Works from any clone of the repo.
#   lab.sh setup            venv, firmware, OpenCollar core: everything the lab needs (needs git, cmake, ninja, python3.10+, a C compiler; docker for engine jobs)
#   lab.sh run [args]       run forever; restarts the lab if it dies (backoff, crash-loop guard); keeps the machine awake
#   lab.sh install-service  systemd user service (starts at login, restarts on crash or hang) + hourly night-watch timer (watch.sh)
#   lab.sh status|doctor|report|pause|resume|stop|add|repro      the same commands as lab.py
set -uo pipefail
cd "$(dirname "$0")/../.."
ROOT=$PWD
PY="$ROOT/.venv/bin/python"
OUT="${LAB_OUT:-$ROOT/runs/lab}"
cmd="${1:-run}"; shift || true
case "$cmd" in
  setup)
    [ -x "$PY" ] || python3 -m venv .venv
    .venv/bin/pip install -q -e '.[dev]' || exit 1
    cmake -S firmware -B firmware/build -G Ninja >/dev/null && ninja -C firmware/build >/dev/null || exit 1
    [ -d runs/opencollar-de11033/.git ] || "$PY" -m opsim.opencollar --clone || echo "OpenCollar core unavailable: compare jobs will be off"
    "$PY" tools/lab/lab.py --out "$OUT" doctor ;;
  run)
    mkdir -p "$OUT"; fails=0
    while true; do
      start=$(date +%s)
      if command -v systemd-inhibit >/dev/null && [ -z "${INVOCATION_ID:-}" ]; then
        systemd-inhibit --what=sleep:idle --who="Fencecraft lab" --why="long test run" "$PY" tools/lab/lab.py --out "$OUT" run "$@"
      else
        "$PY" tools/lab/lab.py --out "$OUT" run "$@"
      fi
      rc=$?
      [ -f "$OUT/STOP" ] && rm -f "$OUT/STOP"
      [ "$rc" = 0 ] && { echo "lab stopped cleanly"; exit 0; }       # asked to stop (STOP file, SIGTERM, --hours)
      ran=$(( $(date +%s) - start ))
      [ "$ran" -gt 600 ] && fails=0 || fails=$((fails+1))
      wait=$(( fails < 8 ? 5 * 2 ** fails : 600 ))                      # crash-loop backoff, at most 10 minutes
      echo "$(date '+%F %T') lab exited $rc after ${ran}s; restart in ${wait}s (crash $fails)" | tee -a "$OUT/supervisor-restarts.log"
      sleep "$wait"
    done ;;
  install-service)
    mkdir -p "$HOME/.config/systemd/user" "$OUT"
    cat > "$HOME/.config/systemd/user/fencecraft-lab.service" <<EOF
[Unit]
Description=Fencecraft long-running test lab
StartLimitIntervalSec=0

[Service]
Type=notify
NotifyAccess=main
WorkingDirectory=$ROOT
ExecStart=$PY $ROOT/tools/lab/lab.py --out $OUT run
Restart=on-failure
RestartSec=15
WatchdogSec=180
TimeoutStopSec=60
KillMode=mixed
Nice=10
MemoryHigh=8G
MemoryMax=10G

[Install]
WantedBy=default.target
EOF
    cat > "$HOME/.config/systemd/user/fencecraft-lab-watch.service" <<EOF
[Unit]
Description=Fencecraft lab night-watch (one hourly check)
[Service]
Type=oneshot
WorkingDirectory=$ROOT
Environment=LAB_OUT=$OUT
Environment=CLAUDE_BIN=$(command -v claude || echo "$HOME/.local/bin/claude")
Environment=PATH=$PATH
ExecStart=$ROOT/tools/lab/watch.sh
TimeoutStartSec=900
EOF
    cat > "$HOME/.config/systemd/user/fencecraft-lab-watch.timer" <<EOF
[Unit]
Description=Hourly lab night-watch
[Timer]
OnCalendar=hourly
Persistent=true
[Install]
WantedBy=timers.target
EOF
    systemctl --user daemon-reload && systemctl --user enable --now fencecraft-lab.service && \
      systemctl --user enable --now fencecraft-lab-watch.timer
    echo "installed. Logs: journalctl --user -u fencecraft-lab -f   Status: tools/lab/lab.sh status"
    echo "To keep it running when nobody is logged in (one-off, needs you): sudo loginctl enable-linger $USER" ;;
  *) exec "$PY" tools/lab/lab.py --out "$OUT" "$cmd" "$@" ;;
esac
