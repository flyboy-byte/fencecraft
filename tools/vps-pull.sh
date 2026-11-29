#!/bin/sh
# Copy the live demo ranch's data from the VPS into runs/vps/<UTC stamp>/ (git-ignored), then report on it:
#   tools/vps-pull.sh                      # pull and print the report
#   python -m opsim.vpsreport runs/vps/X   # report on an earlier pull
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
for f in events.csv pulses.csv metrics.jsonl live.json track.csv summary.json; do
  sudo -n test -f /var/lib/open-pasture/sim/run/$f && sudo -n cat /var/lib/open-pasture/sim/run/$f > "$t/sim-$f"
done
cat /opt/open-pasture/DEPLOYED_COMMIT > "$t/deployed_commit" 2>/dev/null || true
date -u +%FT%TZ > "$t/pulled_at"
tar -czf - -C "$t" .
EOF
echo "pulled to $out"
.venv/bin/python -m opsim.vpsreport "$out"
