#!/usr/bin/env bash
# The night-watch: run hourly (systemd timer, or cron). Cheap by design: plain checks first, no model call unless
# something needs reading. The model (Haiku) has a fenced tool list and a spend cap; see RUNBOOK.md for its rules.
#   tools/lab/watch.sh            one check
#   tools/lab/watch.sh --no-llm   only the plain part (restart a dead lab, heartbeat line)
set -uo pipefail
cd "$(dirname "$0")/../.."
OUT="${LAB_OUT:-$PWD/runs/lab}"; mkdir -p "$OUT/notes"
note="$OUT/notes/$(date +%F).md"
st=$(tools/lab/lab.sh status 2>&1); rc=$?
seen="$OUT/notes/.last-flag-state"
sig=$(printf '%s\n' "$st" | grep -E '^(recent|internal error|disabled)' | md5sum | cut -d' ' -f1)
if [ "$rc" -ne 0 ] && printf '%s' "$st" | grep -qE 'NOT RUNNING|STALE'; then
  # the one repair that needs no judgment: the lab is down, start it again (at most twice an hour)
  stamp="$OUT/notes/.restarts"; recent=$(find "$stamp" -mmin -60 2>/dev/null | wc -l)
  n=$(cat "$stamp" 2>/dev/null | awk -v t="$(date +%s)" 't-$1<3600' | wc -l)
  if [ "$n" -lt 2 ]; then
    date +%s >> "$stamp"
    systemctl --user restart fencecraft-lab 2>&1 | tail -2
    sleep 60; st=$(tools/lab/lab.sh status 2>&1); rc=$?
    printf '\n## %s\nlab was down; restarted it. Now: %s\n' "$(date +%H:%M)" "$(printf '%s' "$st" | head -1)" >> "$note"
  fi
fi
if [ "$rc" -eq 0 ] && [ "$(cat "$seen" 2>/dev/null)" = "$sig" ] && [ "$(date +%H)" != 23 ]; then
  printf '\n## %s\n%s\n' "$(date +%H:%M)" "$(printf '%s' "$st" | sed -n '1p;3p')" >> "$note"   # all well, nothing new: no model call
  exit 0
fi
echo "$sig" > "$seen"
[ "${1:-}" = "--no-llm" ] && { printf '\n## %s\n%s\n' "$(date +%H:%M)" "$st" >> "$note"; exit 0; }
claude -p "You are the lab's night-watch. Follow tools/lab/RUNBOOK.md exactly. Time now: $(date '+%F %H:%M'). \
Write your note to $note (append). Current 'lab.sh status' output:
$st" \
  --model haiku --permission-mode dontAsk --max-budget-usd 0.30 --no-session-persistence --disable-slash-commands --strict-mcp-config \
  --allowedTools "Read" "Write($OUT/notes/*)" "Edit($OUT/notes/*)" "Bash(tools/lab/lab.sh status:*)" "Bash(tools/lab/lab.sh doctor:*)" \
    "Bash(tools/lab/lab.sh report:*)" "Bash(tools/lab/lab.sh repro:*)" "Bash(tools/lab/lab.sh pause:*)" "Bash(tail:*)" "Bash(grep:*)" "Bash(ls:*)" \
  --disallowedTools "Bash(git:*)" "Bash(rm:*)" "Bash(sudo:*)" "Bash(ssh:*)" "Bash(curl:*)" "Bash(systemctl:*)" \
  >> "$OUT/notes/watch-model.log" 2>&1 || printf '\n## %s\nnight-watch model call failed (credits or network?); plain status: %s\n' "$(date +%H:%M)" "$(printf '%s' "$st" | head -1)" >> "$note"
