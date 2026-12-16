#!/bin/sh
# Copy the live demo ranch's data from the VPS into runs/vps/<UTC stamp>/ (git-ignored), then report on it:
#   tools/vps-pull.sh                      # pull and print the report
#   python -m opsim.vpsreport runs/vps/X   # report on an earlier pull
# Every sandbox ranch goes in ranches/<schema>/ the same way, with its settings, move log and saved simulator state
# (owner, 2026-12-16: they are his own runs). tools/ranch_moves.py turns a pull into one row per herd move.
# Engine tables as CSV, from what the collars sent over the radio, plus the sim's own files (what the cows really
# did). The visitor table is never copied: IP addresses stay on the box. Needs sudo on the box (vps-sudo).
set -eu
cd "$(dirname "$0")/.."
out=runs/vps/$(date -u +%Y%m%d-%H%M)
mkdir -p "$out"
ssh flyboybyte 'sh -s' <<'EOF' | tar -xzf - -C "$out"
set -eu
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
port=$(pg_lsclusters -h | awk '$1=="16" && $2=="main" {print $3}')
q() { sudo -n -u postgres env PGOPTIONS="-c search_path=ranch_live,public" psql -p "$port" -d openpasture -qc "\copy ($2) TO STDOUT CSV HEADER" > "$t/$1.csv"; }
q collar   "SELECT id, name, retired, first_seen FROM collar"
q report   "SELECT time, collar_id, rx_time, ST_Y(geom) lat, ST_X(geom) lon, hdop, sats, speed, batt, solar_mv, temp,
            state, zone, fence_version, flags, audio_today, pulse_today, warnings, rssi, snr FROM report ORDER BY time"
q event    "SELECT time, rx_time, collar_id, name, value, seq, ST_Y(geom) lat, ST_X(geom) lon FROM event ORDER BY time"
q fence    "SELECT version, seq, name, zone_width_m, rings, active_from, created_ranch, created_at FROM fence ORDER BY seq"
q delivery "SELECT collar_id, grp, version, status, at FROM delivery"
q feedback "SELECT id, at, runs, tried, wants, pay, contact FROM feedback ORDER BY at"
q alert    "SELECT collar_id, type, message, raised_ranch, raised_at, cleared_at FROM alert ORDER BY raised_at"
# Settings, move plans and paddocks: what the report tables don't say. Keys that could hold a secret stay on the box.
extra() {
  psql_s() { sudo -n -u postgres env PGOPTIONS="-c search_path=$1,public" psql -p "$port" -d openpasture -qc "\copy ($2) TO STDOUT CSV HEADER"; }
  psql_s "$1" "SELECT key, value FROM meta WHERE key !~* 'token|secret|vapid|ntfy|pass|push|key'" > "$2/meta.csv"
  for x in paddock mark config collar_fence; do psql_s "$1" "SELECT * FROM $x" > "$2/$x.csv"; done
}
extra ranch_live "$t"
for s in $(sudo -n -u postgres psql -p "$port" -d openpasture -Atc "SELECT schema_name FROM public.sandbox ORDER BY created_at"); do
  r="$t/ranches/$s"; mkdir -p "$r"
  q2() { sudo -n -u postgres env PGOPTIONS="-c search_path=$s,public" psql -p "$port" -d openpasture -qc "\copy ($2) TO STDOUT CSV HEADER" > "$r/$1.csv"; }
  q2 report "SELECT time, collar_id, rx_time, ST_Y(geom) lat, ST_X(geom) lon, hdop, sats, speed, batt, solar_mv, temp,
             state, zone, fence_version, flags, audio_today, pulse_today, warnings, rssi, snr FROM report ORDER BY time"
  q2 event "SELECT time, rx_time, collar_id, name, value, seq, ST_Y(geom) lat, ST_X(geom) lon FROM event ORDER BY time"
  q2 fence "SELECT version, seq, name, zone_width_m, rings, active_from, created_ranch, created_at, herd FROM fence ORDER BY seq"
  q2 delivery "SELECT collar_id, grp, version, status, at FROM delivery"
  q2 alert "SELECT collar_id, type, message, raised_ranch, raised_at, cleared_at FROM alert ORDER BY raised_at"
  q2 sandbox "SELECT preset, created_at, last_seen, runner_state, speed, overrides FROM public.sandbox WHERE schema_name='$s'"
  extra "$s" "$r"
  for f in events.csv pulses.csv metrics.jsonl state.npz; do
    d=/var/lib/open-pasture-sandbox/runs/$s/$f
    sudo -n test -f $d && sudo -n cat $d > "$r/sim-$f"
  done
done
for u in engine agent sim sandbox; do sudo -n journalctl -u open-pasture-$u --no-pager -o short-iso; done |
  sed -E 's/([0-9]{1,3}\.){3}[0-9]{1,3}/IP/g; s/([0-9a-f]{0,4}:){4,7}[0-9a-f]{1,4}/IP6/g' > "$t/journal.txt"
for f in events.csv pulses.csv metrics.jsonl live.json track.csv summary.json; do
  sudo -n test -f /var/lib/open-pasture/sim/run/$f && sudo -n cat /var/lib/open-pasture/sim/run/$f > "$t/sim-$f"
done
cat /opt/open-pasture/DEPLOYED_COMMIT > "$t/deployed_commit" 2>/dev/null || true
date -u +%FT%TZ > "$t/pulled_at"
tar -czf - -C "$t" .
EOF
echo "pulled to $out"
.venv/bin/python -m opsim.vpsreport "$out"
