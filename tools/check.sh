#!/usr/bin/env bash
# The release check (F26, Codex #65): the full Python suite and the firmware tests, failing if a required layer
# (database, firmware simulator) was skipped, the board build where Zephyr is set up, then a receipt for this exact commit that ship.sh looks for.
#   tools/check.sh            # ~6-13 min; Postgres from OP_TEST_DB or Docker
# Edit loop instead: .venv/bin/pytest -q -m "not db and not native and not browser"  (and the tests you touched)
set -euo pipefail
cd "$(dirname "$0")/.."
commit=$(git rev-parse --short HEAD)
dirty=$( (git status --porcelain | grep -v '^??' || true) | wc -l)
out=runs/receipts; mkdir -p "$out"
logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT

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
  trap 'rm -rf "$logs" "$shim"' EXIT
fi

# Three groups at once (2026-12-21): each pytest starts its own database on a free port. "rest" is every file the first
# two don't name, so a new test file always runs.
world=(tests/test_{one_world,collar_fences,herd_move_sim,demo_workload,sandbox_recovery,sandbox_runner,simulation_firmware}.py)
phone=(tests/test_{e2e,embedded_base,simulation,opencollar,planner_trial,pwa,marks_phone,herd_move_phone,phone_walk,walk_wasm}.py)
run() { local name=$1; shift; .venv/bin/pytest -q -rfEs --durations=5 -p no:cacheprovider "$@" >"$logs/$name" 2>&1; }
pids=()
run world "${world[@]}" & pids+=($!)
run phone "${phone[@]}" & pids+=($!)
run rest tests $(printf -- '--ignore=%s ' "${world[@]}" "${phone[@]}") & pids+=($!)
code=0
for pid in "${pids[@]}"; do wait "$pid" || code=$?; done
for f in "$logs"/*; do echo "$(basename "$f"): $(tail -1 "$f")"; done
grep -hE '^(FAILED|ERROR) ' "$logs"/* | cut -c1-200 || true  # the names, since the logs are removed on exit (2026-12-12)
if grep -qE "^(FAILED|ERROR) " "$logs"/*; then  # and the evidence, for the last failed check only
  rm -rf runs/last-failed-check && mkdir -p runs && cp -r "$logs" runs/last-failed-check && echo "logs kept: $PWD/runs/last-failed-check"
fi

.venv/bin/python - "$logs" "$commit" "$dirty" "$code" "$fw" "$out" "$board" <<'PY'
import json, pathlib, re, sys, time
logs, commit, dirty, code, fw, out, board = sys.argv[1:]
texts = [p.read_text() for p in sorted(pathlib.Path(logs).iterdir())]
text = "\n".join(texts)
counts, finished = {}, 0
for t in texts:
    summary = re.findall(r"^=*\s*(\d+ (?:passed|failed).*?) in [\d.]+s", t, re.M)
    finished += bool(summary)
    for n, k in re.findall(r"(\d+) (passed|failed|skipped|errors?)", summary[-1] if summary else ""):
        counts[k] = counts.get(k, 0) + int(n)
skips = re.findall(r"SKIPPED \[\d+\] (\S+): (.*)", text)
required = [s for s in skips if re.search(r"firmware|libopsim|OP_TEST_DB|docker|database", s[1], re.I)]
fw_ok = all(part.strip().endswith("0 failed checks") for part in fw.split("|"))  # collar core, base agent
board_ok = board.startswith("skipped") or all(": built" in part for part in board.split(";"))  # every image built
ok = code == "0" and finished == 3 and not required and fw_ok and board_ok and counts.get("failed", 0) == 0
receipt = {"commit": commit, "dirty_files": int(dirty), "ok": ok, "pytest_exit": int(code), "counts": counts,
           "skips": [{"where": w, "why": r} for w, r in skips], "required_layer_skips": len(required),
           "firmware": fw.strip(), "board": board.strip(), "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
json.dump(receipt, open(f"{out}/{commit}.json", "w"), indent=1)
print(f"receipt {out}/{commit}.json: {'OK' if ok else 'NOT OK'} {counts}; required-layer skips {len(required)}")
if int(dirty):
    print("note: uncommitted changes; the receipt is for the commit plus them, so commit before ship.sh")
sys.exit(0 if ok else 1)
PY
