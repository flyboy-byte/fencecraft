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
if [ "$rc" -ne 0 ] && printf '%s' "$st" | grep -qE 'NOT RUNNING|STALE' \
   && [ "$(systemctl --user show -p Result --value fencecraft-lab 2>/dev/null)" != success ]; then  # a clean stop stays stopped (O72)
  # the one repair that needs no judgment: the lab died (not stopped on purpose), start it again (at most twice an hour)
  stamp="$OUT/notes/.restarts"; recent=$(find "$stamp" -mmin -60 2>/dev/null | wc -l)
  n=$(cat "$stamp" 2>/dev/null | awk -v t="$(date +%s)" 't-$1<3600' | wc -l)
  if [ "$n" -lt 2 ]; then
    date +%s >> "$stamp"
    systemctl --user restart fencecraft-lab 2>&1 | tail -2
    sleep 60; st=$(tools/lab/lab.sh status 2>&1); rc=$?
    printf '\n## %s\nlab was down; restarted it. Now: %s\n' "$(date +%H:%M)" "$(printf '%s' "$st" | head -1)" >> "$note"
  fi
fi
h=$((10#$(date +%H)))
# Credits (owner 2026-12-06: Haiku is cheap, hourly is fine): the model reads every hour something changed, on any problem, and at 23:00.
if [ "$rc" -eq 0 ] && [ "$(cat "$seen" 2>/dev/null)" = "$sig" ] && [ "$h" -ne 23 ]; then
  printf '\n## %s\n%s\n' "$(date +%H:%M)" "$(printf '%s' "$st" | sed -n '1p;3p')" >> "$note"   # all well, nothing new: no model call
  exit 0
fi
echo "$sig" > "$seen"
[ "${1:-}" = "--no-llm" ] && { printf '\n## %s\n%s\n' "$(date +%H:%M)" "$st" >> "$note"; exit 0; }
CLAUDE="${CLAUDE_BIN:-$(command -v claude || echo "$HOME/.local/bin/claude")}"
[ -x "$CLAUDE" ] || { printf '\n## %s\nnight-watch: the claude command was not found (set CLAUDE_BIN); plain status: %s\n' "$(date +%H:%M)" "$(printf '%s' "$st" | head -1)" >> "$note"; exit 0; }
reply=$("$CLAUDE" -p "You are the lab's night-watch. Follow tools/lab/RUNBOOK.md. Time now: $(date '+%F %H:%M'). \
Do NOT write or edit any file: reply with the note text only, 3-8 lines, no heading (the script adds the time heading and saves it). \
Put every NEEDS OWNER item on its own line starting with 'NEEDS OWNER:'. Current 'lab.sh status' output:
$st" \
  --model haiku --permission-mode dontAsk --max-budget-usd 0.15 --no-session-persistence --disable-slash-commands --strict-mcp-config \
  --allowedTools "Read" "Bash(tools/lab/lab.sh status:*)" "Bash(tools/lab/lab.sh doctor:*)" "Bash(tools/lab/lab.sh report:*)" \
    "Bash(tools/lab/lab.sh repro:*)" "Bash(tools/lab/lab.sh pause:*)" "Bash(tail:*)" "Bash(grep:*)" "Bash(ls:*)" \
  --disallowedTools "Write" "Edit" "Bash(git:*)" "Bash(rm:*)" "Bash(sudo:*)" "Bash(ssh:*)" "Bash(curl:*)" "Bash(systemctl:*)" \
  2>>"$OUT/notes/watch-model.log")
if [ -n "$reply" ]; then printf '\n## %s\n%s\n' "$(date +%H:%M)" "$reply" >> "$note"
else printf '\n## %s\nnight-watch model call failed (see watch-model.log; credits, network or login); plain status: %s\n' "$(date +%H:%M)" "$(printf '%s' "$st" | head -1)" >> "$note"; fi
