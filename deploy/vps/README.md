# Public demo ranch on the flyboybyte VPS

Status 2026-11-27: **live** at https://ranch.flyboybyte.com. Root steps need `sudo` on the box (`vps-sudo`).

Built to the box's own pattern (`~/projects/extraction/docs/flyboybyte-vps-architecture.md`): a `pasture` system
user, code in `/opt/open-pasture`, state in `/var/lib/open-pasture`, secrets in `/etc/open-pasture/env` (root:pasture
640), sandboxed system units, nginx in front. No Docker: the box has none, and the docker group would be root.

| Piece | Where |
|---|---|
| Postgres 16 + PostGIS | Ubuntu packages (the box had none; checked read-only 2026-11-27). 128 MB buffers |
| Engine (API + app), public mode on | `open-pasture-engine.service`, `127.0.0.1:5763` (5762 is reserved for ffbackend) |
| Simulated ranch: 30 cows, real collar firmware, real time, strip grazing | `open-pasture-sim.service`, state in `/var/lib/open-pasture/sim` (resumes after restarts) |
| Base agent | `open-pasture-agent.service` |
| nginx site | 10 requests/s per address, burst 40; `/api/agent/` closed from outside |

Box at the time of checking (2026-11-27, read-only): Ubuntu 24.04, 4 cores, 7.7 GB RAM (6 GB available), 44 GB disk
free, Python 3.12, g++, no cmake. The code was tested on Python 3.12.

## Deploy
```sh
# 1. Laptop: copy the committed code to ~/open-pasture on the box (no sudo)
deploy/vps/push.sh
# 2. Owner, own terminal: open a sudo window (~20 min)
vps-sudo
# 3. Install or update (safe to repeat; never touches the secrets or the database)
ssh flyboybyte 'bash ~/open-pasture/deploy/vps/install.sh ranch.flyboybyte.com'
# 4. Owner: DNS A record for the name -> the box. Then the certificate:
ssh -t flyboybyte 'sudo certbot --nginx -d ranch.flyboybyte.com'
```
`ranch.flyboybyte.com` is Claude's suggestion; the owner picks the name.

A packaged engine and sandbox worker both need `OP_SANDBOX_PRESETS=/opt/open-pasture/sim/ranches` to find
presets and `OPSIM_ROOT=/opt/open-pasture` to load the firmware settings catalog. The installer renders both units from the same code export. Restart an active sandbox worker after an
engine upgrade to keep the worker and engine on the same revision. Verify preset settings and reset through
`/mine` before inviting visitors.

## Looking after it
| | |
|---|---|
| Is it up | `ssh flyboybyte 'systemctl status open-pasture-engine open-pasture-sim open-pasture-agent'` |
| Logs | `ssh flyboybyte 'sudo journalctl -u open-pasture-sim -n 50'` |
| Update | steps 1-3 again |
| Owner password | `ssh flyboybyte 'sudo grep OP_PASSWORD /etc/open-pasture/env'` |
| Who visited | log in as owner, then `/api/visitors` (kept 30 days: Claude's proposal, the owner decides) |
| Stop the demo | `sudo systemctl disable --now open-pasture-sim open-pasture-agent open-pasture-engine`; remove the nginx site |
| Start the herd over | stop the sim, delete `/var/lib/open-pasture/sim/run`, start it |

## Not done yet
- No backup timer (the demo's data is simulated; the database can be rebuilt).
- No nightly reset of fences a visitor left in a bad state; the cows' collars cope (hard limits, escape state), and
  the daily strip move replaces the fence.
