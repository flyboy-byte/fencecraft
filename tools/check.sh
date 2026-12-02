#!/usr/bin/env bash
# The release check (F26, Codex #65): the full Python suite and the firmware tests, failing if a required layer
# (database, firmware simulator) was skipped, then a receipt for this exact commit that ship.sh looks for.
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
fw=$(firmware/build/op_tests | tail -1)
echo "firmware: $fw"

set +e
.venv/bin/pytest -q -rs -p no:cacheprovider 2>&1 | tee "$log" | tail -3
code=${PIPESTATUS[0]}
set -e

.venv/bin/python - "$log" "$commit" "$dirty" "$code" "$fw" "$out" <<'PY'
import json, re, sys, time
log, commit, dirty, code, fw, out = sys.argv[1:]
text = open(log).read()
summary = re.findall(r"^=*\s*(\d+ (?:passed|failed).*?) in [\d.]+s", text, re.M)
counts = {k: int(n) for n, k in re.findall(r"(\d+) (passed|failed|skipped|errors?)", summary[-1] if summary else "")}
skips = re.findall(r"SKIPPED \[\d+\] (\S+): (.*)", text)
required = [s for s in skips if re.search(r"firmware|libopsim|OP_TEST_DB|docker|database", s[1], re.I)]
fw_ok = fw.strip().endswith("0 failed checks")
ok = code == "0" and not required and fw_ok and counts.get("failed", 0) == 0
receipt = {"commit": commit, "dirty_files": int(dirty), "ok": ok, "pytest_exit": int(code), "counts": counts,
           "skips": [{"where": w, "why": r} for w, r in skips], "required_layer_skips": len(required),
           "firmware": fw.strip(), "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
json.dump(receipt, open(f"{out}/{commit}.json", "w"), indent=1)
print(f"receipt {out}/{commit}.json: {'OK' if ok else 'NOT OK'} {counts}; required-layer skips {len(required)}")
if int(dirty):
    print("note: uncommitted changes; the receipt is for the commit plus them, so commit before ship.sh")
sys.exit(0 if ok else 1)
PY
