# Public demo ranch on the flyboybyte VPS

Status 2026-11-30: **live** at https://demo.fencecraft.flyboybyte.com, sandbox on at `/mine`. Root steps need `sudo` on the box
(`vps-sudo`). A deploy restarts the engine, the agent and the sandbox worker. The sim keeps running unless what it runs
changed (`sim-hash.sh`: simulator, ranch files, firmware, radio codec, dependencies, its unit) or `FORCE_SIM=1` is set; a
sim restart shows "Check collar" for 1-3 minutes. On the box since `33917cc` (2026-11-30). Check with
`systemctl show -p ActiveEnterTimestamp open-pasture-sim` before and after.

Built to the box's own pattern (`~/projects/extraction/docs/flyboybyte-vps-architecture.md`): a `pasture` system
user, code in `/opt/open-pasture`, state in `/var/lib/open-pasture`, secrets in `/etc/open-pasture/env` (root:pasture
640), sandboxed system units, nginx in front. No Docker: the box has none, and the docker group would be root.

| Piece | Where |
|---|---|
| Postgres 16 + PostGIS | Ubuntu packages (the box had none; checked read-only 2026-11-27). 128 MB buffers |
| Engine (API + app), public mode on | `open-pasture-engine.service`, `127.0.0.1:5763` (5762 is reserved for ffbackend) |
| Simulated ranch: 30 cows, real collar firmware, real time, strip grazing | `open-pasture-sim.service`, state in `/var/lib/open-pasture/sim` (resumes after restarts) |
| Base agent | `open-pasture-agent.service` |
| Sandbox worker | `open-pasture-sandbox.service`, state in `/var/lib/open-pasture-sandbox` |
| nginx site | 10 requests/s per address; `/api/` also 40/s and 24 connections for all visitors together; `/api/agent/` closed from outside |

Box at the time of checking (2026-11-27, read-only): Ubuntu 24.04, 4 cores, 7.7 GB RAM (6 GB available), 44 GB disk
free, Python 3.12, g++, no cmake. The code was tested on Python 3.12.

## Deploy
**Usual update (2026-12-01):** `deploy/vps/ship.sh "what changed"` from a clean, pushed main does push, backup,
install, live-commit check and the hardening-log line in one go (sudo needs no password from the laptop). The steps
below are the first install and what ship.sh does underneath.
```sh
# 1. Laptop: copy the committed code to ~/open-pasture on the box (no sudo)
deploy/vps/push.sh
# 2. Owner, own terminal: open a sudo window (~20 min)
vps-sudo
# 3. Install or update (safe to repeat; never touches the secrets or the database)
ssh flyboybyte 'bash ~/open-pasture/deploy/vps/install.sh demo.fencecraft.flyboybyte.com'
# 4. Owner: DNS A record for the name -> the box. Then the certificate:
ssh -t flyboybyte 'sudo certbot --nginx -d demo.fencecraft.flyboybyte.com'
```
The owner chose the domain `fencecraft.flyboybyte.com` on 2026-12-11: the website is at the apex, the demo at `demo.fencecraft.flyboybyte.com`. The old name `ranch.flyboybyte.com` was retired 2026-12-12 (DNS record, vhost and certificate removed; the vhost is saved at `/var/backups/open-pasture/nginx-ranch.flyboybyte.com.retired-20261212`). The rate-limit zones now live at the top of the demo vhost.

## Sandbox
A ranch per browser at `/mine`, run by `open-pasture-sandbox.service` (2 awake at once, 320 MB cap). Switching it on
also makes the live ranch view only (#76). The units set `OP_SANDBOX_PRESETS` and `OPSIM_ROOT`; `install.sh` stops
the worker before changing the code and starts it again only if the env file has the line `OP_SANDBOX=1`.

First time, after step 3:
1. Switch it on. Append only; never print the file:
   `echo OP_SANDBOX=1 | sudo tee -a /etc/open-pasture/env >/dev/null`, then run step 3 again (it restarts the engine
   and enables the worker).
2. nginx. `install.sh` never overwrites an existing site (certbot edits it). Save a copy outside `sites-enabled`:
   `sudo cp /etc/nginx/sites-available/NAME /var/backups/open-pasture/nginx-NAME.before-sandbox`. Then edit the site
   by hand from `deploy/vps/nginx-site.conf`: the two new `*_zone` lines at the top; in the TLS server block the new
   limits, timeouts, `proxy_set_header` lines and the `/api/`, `assetlinks.json` and `^~ /api/agent/` locations;
   keep every `# managed by Certbot` line. `sudo nginx -t && sudo systemctl reload nginx`.
3. Check on the public address: make a ranch in two browsers, neither sees the other's; the live ranch refuses edits;
   the owner can still edit; `/api/agent/ingest` is 404.

Leave `OP_DEMO_RESEARCH` unset (research collection stays off).

To switch it off: gate `/mine` first if the live ranch must stay view only, because `OP_SANDBOX=0` with `OP_PUBLIC=1`
lets anyone edit the live ranch again. Then `sudo systemctl disable --now open-pasture-sandbox`.

## Rolling back
**To a release that already has the sandbox (`33fd433` or later):** nothing moves in the database. Do only steps 3 and 4
below, without stopping or disabling anything. A release before `33917cc` restarts the sim on every install.

**To a release from before the sandbox (`6564171` or earlier):** all four steps.

**To a release from before saved paddocks** (no `server/engine/paddocks.py`, e.g. `876c135`): steps 3 and 4 only. The
`paddock` table and `fence.paddock_id` stay and are ignored. The simulator's code differs, so `install.sh` restarts the
sim (collars show "Check collar" for 1-3 min), and the older sim's fake owner starts its strip again from 200 m: its
next daily move pulls the fence back (the bug fixed in this release). Rehearsed: `tools/rehearse/rehearse_paddocks.py`.

**To a release from before Move herd** (no `herd_move` in `server/engine/moves.py`): first cancel any running move
(the Fence tab shows it), then send the herd a fence. An older engine ignores the move and would leave collars on
different fences.

**To a release from before per-collar fences** (any without `collar_fence` in `server/engine/schema.sql`): first, with
the new release still running, send the herd a fence if any animal has one of its own (the Fence tab says so). An older
engine treats the newest fence as everyone's.

The engine from before the sandbox expects the live tables in `public`; the new one keeps them in `ranch_live`.
Starting the old engine on the new layout shows an empty ranch, so move the tables back first.

`ship.sh` keeps the three newest `pre-*` dumps, pruning only after a deploy whose services are up and whose base
is reporting (it is not logged otherwise). A restore has not been rehearsed. Before an upgrade: dump the database on the box (it holds visitor addresses: it never leaves the box) and keep the
running release, `cp -a ~/open-pasture ~/open-pasture-<commit>`, before `push.sh` replaces it.

1. `sudo systemctl stop open-pasture-sandbox open-pasture-agent open-pasture-sim open-pasture-engine`
   (and `sudo systemctl disable open-pasture-sandbox`).
2. `sudo -u postgres psql -p <port> -d openpasture -v ON_ERROR_STOP=1 < ~/open-pasture/deploy/vps/rollback-live.sql`
   (port: `pg_lsclusters`). It changes nothing if it fails.
3. `rsync -a --delete ~/open-pasture-<commit>/ ~/open-pasture/` and run `install.sh` (step 3 above).
4. Compare collars, fence version and new reports with what was there before.

If an old engine already ran on the new layout and stored data, both the script and the new engine stop with a message
naming the tables. Nothing is lost: decide which copy to keep, then remove the other by hand.

## Looking after it
| | |
|---|---|
| Is it up | `ssh flyboybyte 'systemctl status open-pasture-engine open-pasture-sim open-pasture-agent open-pasture-sandbox'` |
| Logs | `ssh flyboybyte 'sudo journalctl -u open-pasture-sim -n 50'` |
| Update | steps 1-3 again |
| Owner password | `ssh flyboybyte 'sudo grep OP_PASSWORD /etc/open-pasture/env'` |
| Who visited | log in as owner, then `/api/visitors` (kept 30 days: Claude's proposal, the owner decides) |
| Stop the demo | `sudo systemctl disable --now open-pasture-sim open-pasture-agent open-pasture-engine`; remove the nginx site |
| Change the live ranch file | set `SIM_RANCH` (live: `sim/ranches/live.toml` since 2026-12-02) in the env file, then run `install.sh` with `FORCE_SIM=1` |
| Paddocks and rotation on the live ranch | `tools/seed_live_demo.py` (F13): run line in its header; safe to re-run |
| Start the herd over | stop the sim, delete `/var/lib/open-pasture/sim/run`, start it |

## Not done yet
- No backup timer (the demo's data is simulated; the database can be rebuilt).
- No nightly reset of fences a visitor left in a bad state; the cows' collars cope (hard limits, escape state), and
  the daily strip move replaces the fence.
