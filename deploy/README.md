# Deploy room

How the rooms get onto a machine: Compose for anywhere, a native setup for the live VPS.

## Run it
Live box: `tools/release.sh "what changed"` (full check of HEAD, then `vps/ship.sh`: backup, install, live checks, log line). Elsewhere: Compose, below.

## Pieces
| Piece | What |
|---|---|
| `vps/` | the live demo: systemd units, install, ship.sh ([vps/README.md](vps/README.md)) |
| `compose.yml`, `compose.pi.yml`, `Dockerfile`s | Compose for a server or a Pi |
| `nginx-site.conf`, `backup.sh`, `make-env.sh` | proxy, backups, secrets |

## Talks to
Runs the engine, base agent, sim and sandbox worker.

## State (2026-12-23)
Live at demo.fencecraft.flyboybyte.com (VPS, native). Compose checked on a laptop and on GitHub's machines; never on a Pi.

## Docs in this room
| Doc | What |
|---|---|
| [demo-operations.md](docs/demo-operations.md) | running the public demo: capacity, security, data collection, PWA/TWA |

---

# Deploy

Setting up a real ranch: follow [docs/first-ranch.md](../docs/first-ranch.md). This page is the reference.

One Compose file: database, engine, and optionally a TLS proxy, a push server and a simulated ranch.
To rehearse switching between practice and an empty ranch, run `CHECK_HANDOFF=1 tools/install_check.sh`
from the repository root with Python Playwright and Chromium installed (`python3 -m playwright install chromium`).
It builds HEAD and removes its two disposable projects and volumes at the end.

**Checked 2026-12-23** from a clean copy on a laptop, on Docker's own network: `tools/install_check.sh`, also run on GitHub (server and ARM). Not tried: a real Pi, the caddy profile.

```sh
cd deploy
# Requires Python 3 on the host.
./make-env.sh                                  # random secrets into .env (kept out of git)
docker compose -p practice --profile sim up -d --build     # engine + database + a simulated ranch, kept apart from a real one
docker compose -p practice --profile sim ps
curl -s http://127.0.0.1:8790/healthz
grep OP_PASSWORD .env                          # the app's password
```
Stop practice with `docker compose -p practice --profile sim down` before starting your own server on the same port.
This keeps practice data for next time. The following proxy and alert commands are for your own server.

The engine listens on `127.0.0.1:8790` only. Put TLS in front of it:

| The machine | Do |
|---|---|
| already runs nginx (the VPS does) | copy `nginx-site.conf`, set the name, enable, certbot |
| has no web server | set `OP_DOMAIN` in `.env`, add `--profile caddy` |

Phone alerts: set `OP_NTFY_URL` in `.env` to an ntfy topic (add `--profile ntfy` to host your own), then
`docker compose up -d`. A long random topic name is the only thing protecting a public topic.

> [!NOTE]
> The public demo on the flyboybyte VPS uses its own native setup (systemd units, no Docker): **[vps/README.md](vps/README.md)**. The Compose route below is for other machines.

## On a server with Docker (not the flyboybyte VPS, which uses [vps/](vps/README.md))
1. Check Docker, memory and disk on the box, and that ports 8790/8791 are free.
2. Clone the repo, enter `deploy`, run `./make-env.sh` with Python 3 installed, then `docker compose up -d --build`.
3. DNS name, nginx site, certificate.
4. Nightly `./backup.sh /some/folder` from a timer; copy the dumps off the box.

## At a real ranch
Only the base agent runs there: `compose.pi.yml` (it connects outward, so Starlink and LTE work).

## Looking after it

Run these from `deploy`. For your own ranch keep any profiles you enabled. For example, with Caddy use
`git pull && docker compose --profile caddy up -d --build`. Never add the sim profile to a working ranch.

| | |
|---|---|
| Logs | `docker compose logs -f engine` |
| Update your own ranch | `git pull && docker compose up -d --build` |
| Backup / restore | `./backup.sh FOLDER` / `./restore.sh FILE.dump`, steps in [first-ranch.md](../docs/first-ranch.md#if-the-server-dies); keep a private copy of `.env` too |
| Update practice | `git pull && docker compose -p practice --profile sim up -d --build` |
| Stop practice and keep its data | `docker compose -p practice --profile sim down` |

Each backup uses a unique private temporary file and takes its final `.dump` name only after the dump succeeds, so
runs in the same second do not overwrite each other. `pytest tests/test_backup_snapshots.py` exercises a synthetic
ranch dump and restore into an empty disposable database with matching PostgreSQL clients, checks retained animal
notes and fence/paddock links, and verifies failure cleanup. The whole loss and restore, with collars reporting: `tools/restore_check.sh`. (These are for Compose; the VPS has its own backups, [vps/README.md](vps/README.md).)

### Rehearse an update

Run `tools/upgrade_check.sh` from the repository root with Docker Compose v2 and Git history
back to `e13861b`. It builds that revision and HEAD in separate temporary directories, keeping
the same Compose project, database volume and generated credentials. Only the database and
engine run. A synthetic base reports through the agent endpoint and an owner saves a paddock,
sends its fence and records a cow. The check compares the animal, track, active fence geometry,
version and paddock link across the engine replacement, then appends another report.
It uses disposable image names and removes the test volume at exit.

**RAN 2026-12-24** From `e13861b` to `8bd40a9` in 4 min 42 s locally. The two revisions shared
a schema. This exercises an in-place application update. Keep the schema migration tests in
`tests/test_upgrade.py` and the separate backup and restore rehearsal.
