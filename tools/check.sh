#!/usr/bin/env bash
# The release check (F26, Codex #65): the full Python suite and the firmware tests, failing if a required layer
# (database, firmware simulator) was skipped, the board build where Zephyr is set up, then a receipt for this exact commit that ship.sh looks for.
#   tools/check.sh            # ~11 min; Postgres from OP_TEST_DB or Docker
# Edit loop instead: .venv/bin/pytest -q -m "not db and not native and not browser"  (and the tests you touched)
set -euo pipefail
cd "$(dirname "$0")/.."
commit=$(git rev-parse --short HEAD)
dirty=$( (git status --porcelain | grep -v '^??' || true) | wc -l)
out=runs/receipts; mkdir -p "$out"
log=$(mktemp)
trap 'rm -f "$log"' EXIT

cmake -S firmware -B firmware/build -G Ninja >/dev/null && ninja -C firmware/build >/dev/null
fw="$(firmware/build/op_tests | tail -1) | base agent: $(firmware/build/base_agent/base_agent_tests | tail -1)"
echo "firmware: $fw"
# The same core built for the real board (Phase 2), where Zephyr is set up (tools/build_collar.sh does it once).
if [ -d runs/zephyr/zephyr/.git ]; then
  board="$(tools/build_collar.sh 2>&1 | tail -1); $(tools/build_collar.sh base 2>&1 | tail -1); $(tools/build_base_host.sh 2>&1 | tail -1)"
else
  board="skipped: Zephyr not set up (tools/build_collar.sh)"
fi
echo "board: $board"

# The phone tests look for `chromium`; Chrome does the same job, so lend it the name rather than skip them.
if ! command -v chromium >/dev/null && command -v google-chrome-stable >/dev/null; then
  shim=$(mktemp -d); ln -s "$(command -v google-chrome-stable)" "$shim/chromium"; PATH="$shim:$PATH"
  trap 'rm -rf "$log" "$shim"' EXIT
fi

set +e
.venv/bin/pytest -q -rfEs -p no:cacheprovider 2>&1 | tee "$log" | tail -3
code=${PIPESTATUS[0]}
grep -E '^(FAILED|ERROR) ' "$log" | cut -c1-200  # the names, since $log is removed on exit (2026-12-12)
set -e

.venv/bin/python - "$log" "$commit" "$dirty" "$code" "$fw" "$out" "$board" <<'PY'
import json, re, sys, time
log, commit, dirty, code, fw, out, board = sys.argv[1:]
text = open(log).read()
summary = re.findall(r"^=*\s*(\d+ (?:passed|failed).*?) in [\d.]+s", text, re.M)
counts = {k: int(n) for n, k in re.findall(r"(\d+) (passed|failed|skipped|errors?)", summary[-1] if summary else "")}
skips = re.findall(r"SKIPPED \[\d+\] (\S+): (.*)", text)
required = [s for s in skips if re.search(r"firmware|libopsim|OP_TEST_DB|docker|database", s[1], re.I)]
fw_ok = all(part.strip().endswith("0 failed checks") for part in fw.split("|"))  # collar core, base agent
board_ok = board.startswith("skipped") or all(": built" in part for part in board.split(";"))  # every image built
ok = code == "0" and not required and fw_ok and board_ok and counts.get("failed", 0) == 0
receipt = {"commit": commit, "dirty_files": int(dirty), "ok": ok, "pytest_exit": int(code), "counts": counts,
           "skips": [{"where": w, "why": r} for w, r in skips], "required_layer_skips": len(required),
           "firmware": fw.strip(), "board": board.strip(), "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
json.dump(receipt, open(f"{out}/{commit}.json", "w"), indent=1)
print(f"receipt {out}/{commit}.json: {'OK' if ok else 'NOT OK'} {counts}; required-layer skips {len(required)}")
if int(dirty):
    print("note: uncommitted changes; the receipt is for the commit plus them, so commit before ship.sh")
sys.exit(0 if ok else 1)
PY
