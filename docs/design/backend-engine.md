# Backend engine: built to run fast on a Pi 4 (2026-11-26)

> **Status: PROPOSED (Claude, 2026-11-26).** Owner direction: "More like the engine that we design around this and if
> it can run fast on a pi" (2026-11-26). The owner doesn't mind whether it runs on the Pi or a server (#44). So the
> engine is designed for the Pi 4 as the floor, and a server just has more room. Tags: **DOC** / **REP** / **INF**.

## 1. How big the job actually is
| Herd | Report interval | Positions/day | Rows/year (positions) | Raw size/year (~100 B/row) |
|---|---|---|---|---|
| 100 head | 10 min | 14,400 | ~5.3 M | ~0.5 GB |
| 300 head | 10 min | 43,200 | ~16 M | ~1.6 GB |

Peak ingest is well under 1 message per second (INF, arithmetic). This is a **small** database. A Pi 4 is not short of
CPU for it. The real risks are SD-card wear, memory bloat from heavy containers, and images that don't build for arm64.

## 2. What changes from the earlier baseline (#27, also a Claude proposal)
| Was | Now (proposed) | Why |
|---|---|---|
| PostgreSQL + PostGIS + **TimescaleDB** | PostgreSQL + PostGIS, **monthly native partitions + BRIN indexes** on time | 16 M rows/yr doesn't need Timescale. The official PostGIS and TimescaleDB-HA Docker images are reported **amd64-only** (REP, Docker Hub/GitHub notes 2026), so on a Pi they mean community images or custom builds. One less moving part. Timescale can come back later if it's ever needed |
| Stock postgis/postgis image | **Our own image: `FROM postgres:16` (official, multi-arch) + Debian's PostGIS package** | Same image builds for arm64 (Pi) and amd64 (server). INF: the official postgres image is multi-arch and Debian ships PostGIS for arm64; verify at the build step |
| MQTT broker between base and ingest | **No broker on the Pi.** Ingest reads the base radio's USB serial directly; for a cloud server the Pi forwards batches over HTTPS | Fewer services, less RAM, simpler failure modes. MQTT adds nothing for one base station |
| Separate services | **One Python process** for serial ingest + API (FastAPI/uvicorn, asyncio) + scheduled jobs (in-process scheduler); Postgres; a static web server for the PWA | Light on RAM; one thing to restart |

Everything else stays: FastAPI, PWA map (MapLibre), Docker Compose, the data model tables, ntfy alerts.

## 3. Shape on the Pi
```
base radio --USB serial--> [ engine (Python): ingest | API | jobs | alert rules ] --SQL--> [ Postgres + PostGIS ]
                                   |                                                      on a USB SSD, not the SD card
                                   +--> ntfy (alerts)        [ Caddy: static PWA + TLS + reverse proxy to API ]
cloud server: same Compose file; the Pi runs only the "base agent" (serial -> HTTPS batches up, one outbound WebSocket for
downlinks). No inbound ports on the ranch side, ever: Starlink/LTE are CGNAT (docs/design/system-integration.md §5)
```

## 4. Performance targets (set before building, so results can't be argued later)
_Built 2026-11-27. Laptop results (not a Pi): [engine.md](engine.md). The targets are unchanged and still need a Pi 4._

Measured on a Pi 4 with a USB SSD, using a synthetic load generator that replays **300 collars at 10-min reports, sped
up 100×** (~50 msg/s, about 100× real load). Pass all of them, or write down why with a date before changing one.

| # | Measure | Pass |
|---|---|---|
| P1 | Sustained ingest at 100× real load | No backlog growth over 10 min; p99 insert < 50 ms |
| P2 | Live map: last position of every animal | < 100 ms |
| P3 | One animal's 24 h track | < 200 ms |
| P4 | Daily grazing heat map job, 300 head, one day | < 60 s |
| P5 | Total memory, all containers, steady state | < 1 GB (fits a 2 GB Pi 4 with room) |
| P6 | One year of data at 300 head (generated) | P2-P4 still pass |
| P7 | Power cut mid-ingest (pull the plug) | Restarts clean, no lost acked messages |

## 5. Pi-specific rules
- Database and logs on a **USB SSD**, never the SD card (SD wear is the classic Pi failure, INF).
- Postgres tuned small (shared_buffers ~128-256 MB, INF), WAL on the SSD.
- Pin every image to a version that has an arm64 build. CI builds both arches.
- Heavy work is incremental: heat maps per day, appended. No full recompute.

## 6. Reuse check (decision #29)
AgOpenCollar uses FastAPI + TimescaleDB/PostGIS (AGPL, prior-art doc). Study its API and geofence lifecycle, but
don't copy code (licence). Traccar (Apache-2.0) is an option for early maps/alerts through a protocol decoder, but it's
a Java server, heavier on a Pi (INF). Not the engine.

## Sources
- Official PostGIS image amd64-only, community arm64 builds: https://github.com/ImreSamu/docker-postgis/blob/32eeb6f20e999857fbc806834c28fd111052a7bd/README.md ; https://github.com/ByteCherry/docker-postgresql-postgis-arm64
- timescaledb-ha amd64-only, community arm64 images: https://www.github.com/openremote/postgresql ; https://www.github.com/timescale/timescaledb-docker-ha ; https://hub.docker.com/r/creowave/postgres
