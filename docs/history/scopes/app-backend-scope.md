# Ranch app and backend: scope

> **Update 2026-11-27:** the owner said to build it ("Sure let's keep building this all out fully", #55). Pieces 1-7
> are built, 8 is live on the VPS (2026-11-27), 9 is not started. What was actually built, and where it differs:
> [engine.md](../../../server/docs/engine.md). The text below is the scope as written before building.

> **Status: PROPOSED (Claude, 2026-11-27). Scope only.** Owner: "Scope it sure. But don't build." Nothing here is
> decided. It builds on the earlier proposals in [backend-engine.md](../../../server/docs/backend-engine.md),
> [data-model.md](../../../server/docs/data-model.md), [system-integration.md](../../system-integration.md) and [features.md](../../../app/docs/features.md), and
> doesn't repeat them.

## Why now, and the end goal (owner, 2026-11-27)
Get the simulator decent, then build the **real app UI and real backend using the sim as the ranch**, get it working
well enough to **leave running on its own on the VPS** (maybe the Pi, probably the VPS), and **then start the shocker
board** (Order 2).

## What exists already
| Piece | State | Becomes |
|---|---|---|
| `firmware/` collar app + base radio mode | Built, host-tested; base radio speaks the USB protocol (COBS + CRC16) | Unchanged. The backend talks to it exactly as it will to a real base radio |
| `sim/opsim/backend.py` | **Stand-in** for the Pi: decodes uplinks, confirms stored events, restores counters after a base restart, queues fences, tracks running/stored/unknown per collar | Its jobs move to the real base agent and engine, then it's retired |
| `sim/opsim/ui.py` + `ui.html` | Simulator control page (map with sim truth, pause/speed, fence experiments) | Stays as the **sim console**. It is not the ranch app |
| `firmware/sim` + Python world | The "ranch": collars, cows, GPS, radio, base radio | Stays. Gains a way to expose the base radio's USB stream (below) |

## The pieces to build, in order
Sizes are rough effort (S/M/L), not dates.

| # | Piece | What it does | Done when | Size |
|---|---|---|---|---|
| 1 | **Sim exposes the base radio port** | `opsim.run --base-port 7700`: the base radio's USB byte stream on a local TCP socket (or a pty), instead of the in-process stand-in | The base agent can't tell the sim from a real base radio on USB | S |
| 2 | **Base agent** (`base/agent`) | Reads the base radio (serial or the sim's socket); writes every uplink to a local durable buffer, **then** sends USB_EVENT_STORED (audit finding 4); keeps counters for USB_RESTORE (finding 5); pushes batches up over HTTPS; holds one outbound WebSocket for downlinks (no inbound ports: Starlink CGNAT, #45) | Kill and restart it mid-run: no event lost or doubled, collars keep being heard | M |
| 3 | **Engine** (`server/engine`) | One Python process: ingest from agents, FastAPI, jobs, alert rules; Postgres + PostGIS with monthly partitions (backend-engine §2). Tables from data-model.md | Sim run of 100 cows for a week ingested; P1-P7 targets measured | L |
| 4 | **Fence pipeline** | Draw/edit/schedule a fence; validate it in the collar's own coordinates (golden fixtures, audit finding 14); encode; queue per collar; show **target / stored / running** per collar (finding 3) | A fence drawn in the app reaches every sim collar; partial delivery is visible | M |
| 5 | **Ranch app** (`app/`) | Phone-first PWA map (MapLibre): herd now, one animal's track, draw/move fences, alerts, collar health (battery, last heard), warnings and pulses per animal, the relearn chart | The owner can run the sim ranch from his phone through the real app | L |
| 6 | **Alerts** | ntfy push for escape, collar fault, base offline, stale telemetry | An escape in the sim reaches a phone within a minute | S |
| 7 | **Fake owner through the API** | The sim's fence plans call the engine's API instead of the stand-in | Same experiments as today, now end to end | S |
| 8 | **Deploy** | One Docker Compose file: engine + Postgres + Caddy (+ the sim as the "ranch" container); arm64 and amd64 images | Runs on the VPS unattended for days; restarts clean after a reboot | M |
| 9 | **TWA** | The PWA wrapped as an Android app (#53, owner leaning, later) | Installs from a link | S |

## How the sim plugs in
```
sim (cows, GPS, collars, base radio)  --TCP "USB" stream-->  base agent  --HTTPS / WebSocket-->  engine + Postgres
        ^ sim console (opsim.ui): truth, speed, experiments                                         ^ ranch app (PWA)
```
The sim console shows the truth (where every cow really is); the ranch app shows only what the radio told it. Seeing
both side by side is how to check that the app is honest.

## Open questions (only ones that change the build; each has a default)
| Question | Default until the owner answers |
|---|---|
| First target: VPS or Pi | VPS (owner: "prob the vps"); keep images arm64-clean so the Pi works too |
| Who logs in | One owner account to start; ranch/user roles from data-model.md later |
| Map background | OpenStreetMap tiles to start; satellite imagery needs a provider with acceptable terms (check before use) |
| Base agent's local buffer | SQLite file on the Pi's SSD (small, durable, no server) |
| data-model.md says TimescaleDB hypertables | Superseded by backend-engine.md's proposal (plain partitioned Postgres) unless the owner says otherwise |

## Not in this scope
Payments, multi-ranch hosting, grazing recommendations, regulations (parked), the collar enclosure (deferred).
