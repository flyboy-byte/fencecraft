# Base agent, engine and ranch app: as built (2026-11-27, sandbox 2026-11-30)

The scope ([app-backend-scope.md](../../docs/history/scopes/app-backend-scope.md)) pieces 1-7 are built and run against the simulator; piece 8
(deploy) runs on the VPS as the public demo since 2026-11-27 ([deploy/vps](../../deploy/vps/README.md)); piece 9 (TWA) is not started. The owner asked for the build
(decision #55); the technical choices inside it are still **PROPOSED (Claude)** and can change.

## The pieces
```
base radio (or opsim --base-port)  --USB / TCP-->  base agent  --HTTPS + one WebSocket, outward-->  engine --> Postgres+PostGIS
                                                    SQLite buffer                                    |--> ranch app (PWA)
                                                                                                     |--> ntfy (alerts)
```
| Piece | Code | Run |
|---|---|---|
| Base agent | `base/agent` | `op-base-agent --radio /dev/ttyACM0 --engine https://…` (token in `OP_AGENT_TOKEN`) |
| Engine | `server/engine` | `op-engine` (settings: `config.py`) |
| Ranch app | `app/web` (served by the engine) | open the engine's address |
| Simulated ranch | `sim/opsim/bridge.py` | `opsim --base-port 7700 --engine http://…` ([sim/README.md](../../sim/README.md)) |

## Sandbox ranches (`OP_SANDBOX=1`)
| Piece | As built |
|---|---|
| Storage | One schema per ranch (`sbx_…`); the live ranch is in `ranch_live`; visitor, feedback and sandbox registry tables in `public` |
| Which ranch | `X-Ranch: mine` plus the browser's `op_sandbox` cookie (only its hash is stored). The live ranch is view only for visitors |
| Worker | `python -m engine.sandbox_runner`: runs the simulator, the real firmware and a base agent in one process for every ranch |
| Slots | 4 at once on the live unit (`--max-awake 4`; code default 2). A watched ranch keeps its slot at least 5 minutes when others wait; one nobody watches gives it up at once; waiting ranches show "Waiting for a free simulator" |
| Sleep, expiry | Unwatched ranches keep running, capped at 60x; beyond the slots they queue; deleted 14 days after the last visit |
| Failures | Retried after 5 s, 30 s and 2 min, then stopped until reset; a safety violation stops at once |
| Database changes | Applied to every unexpired sandbox at engine and worker start, one transaction each, waiting at most 1 s for a lock. One that is busy is left alone (its app gets "being updated") and retried by the engine's jobs and the worker; one that can't take the change is stopped and offers a reset |
| Upgrade, rollback | The first start moves the old live tables to `ranch_live`; back with [`rollback-live.sql`](../../deploy/vps/rollback-live.sql) ([steps](../../deploy/vps/README.md)) |

## Run it all on one computer
`tools/local-ranch.sh up` does all of the below (app on http://127.0.0.1:8800; `up-lan` for a phone on the same
network; `status`, `down`, `reset`). By hand:
```sh
.venv/bin/pip install -e '.[dev]'
docker build -t openpasture-db -f deploy/db.Dockerfile deploy
docker run -d --name op-db --network host -e POSTGRES_PASSWORD=dev openpasture-db -p 5433 -c listen_addresses=127.0.0.1
export OP_DB=postgresql://postgres:dev@127.0.0.1:5433/postgres OP_PASSWORD=pick-a-password OP_AGENT_TOKEN=pick-a-token
.venv/bin/op-engine &                                                              # http://127.0.0.1:8000
.venv/bin/op-base-agent --radio tcp://127.0.0.1:7700 --db runs/agent.db &
.venv/bin/opsim --base-port 7700 --engine http://127.0.0.1:8000 --cows 30 --days 2 --plan shift --resume --out runs/ranch
```
The app is meant for real time. The simulator can run faster (`--speed 60`); the app then shows the simulated clock.

## What can be lost, and what can't
| Event | What happens |
|---|---|
| Agent killed or power cut | Events heard while it was away were never ACKed, so collars send them again. Stored ones are on disk before the radio is told to ACK |
| Base radio restarts or is replugged | Agent sends back the time, the frame counters it kept and every unfinished download |
| Internet or engine down | Agent buffers in SQLite and uploads in order afterwards. Capped at 200,000 messages (~40 MB, about two weeks of 100 collars, `base/agent/store.py`, 2026-12-04): over it the oldest collar reports and base status go first; collar events and fence acknowledgements are kept; the engine raises "Base dropped old reports" |
| Same batch uploaded twice | Engine skips sequence numbers it has; a collar's resent event is stored once |
| One unreadable message | Logged and skipped, so it can't block the queue |
| Simulator restarts | `--resume`: collar flash, cows, grass and fences come back from `state.npz` (saved every sim minute) |

## Fences
- Checked in the collar's own coordinates (rounded to 0.1 m): 3-64 corners, up to 8 keep-outs inside and apart, no
  self-crossing, at least 2 x zone + 5 m wide, zone 5-50 m, within 30 days. Warnings need a second tap: animals that
  would be outside or in the zone, a zone too narrow for the sound length, a keep-out close to the edge.
- A fence that leaves out every water mark gets the warning "no water inside this fence" (never a block). Water inside
  a keep-out counts as outside. With no water marked on the ranch, nothing is said. Gates are not checked.
- Golden cases shared with the firmware (audit finding 14): `tests/test_fence_fixtures.py` and
  `firmware/common/tests/test_fixtures.cpp`.
- Delivery per collar: **running** (it says so), **stored** (it ACKed), **waiting**. A collar with neither the running
  fence nor a scheduled next one is sent the running one first.
- **Herd fence and own fences** (2026-11-30): a collar holds the newest herd fence unless it has one of its own. See
  below. Settings still go to every collar. Groups (`groups.py`, `/api/groups`) give a set of collars their own fence.

## Different cows on different fences (2026-11-30, engine only)
Step H1 of [herd-move-scope](../../docs/history/scopes/herd-move-scope.md). Only **Move herd** (below) makes such a fence, with
`fences.create(..., collars=[ids])` and `fences.assign(conn, version, ids)`; the app and API offer no other way.

| Rule | Where |
|---|---|
| `fence.herd` false marks a fence made for some collars; `collar_fence` says which collar holds which, with the ranch time it was given | `schema.sql` |
| The herd fence is the newest with `herd` true: map, `state.fence.current`/`next`, hourly fence changes, playback | `fences.herd_fence` |
| A collar is sent its own fence, else the herd fence | `fences.desired_downlinks` |
| A new herd fence ends every own fence at once | `fences.create` |
| A collar with no fence at all is sent the running herd fence before a later one. One already holding an own fence is never put back on an older herd fence that way | `desired_downlinks` |
| Changing a collar's fence forgets its earlier "stored" answer for that version | `fences.assign` |
| Delivery counts, a fence's collar list and the late-fence alert count only the collars meant to hold it | `fences.FOR_FENCE`, `alerts.fence_behind` |
| A pulse shows the fence from that collar's newest report or switch before it; failing both, the herd fence then | `api.PULSES` |
| `state` adds `fence.own` (each own fence with its collars and delivery) and `collars[].own_fence` | `api.get_state` |

No firmware change: a collar takes any fence version that differs from what it holds (`collar.cpp`, FENCE_COMMIT).

Known limits: the map draws only the herd fence and, during a move, the new paddock; playback does the same, even when
following a cow with her own; `tools/vps-pull.sh` and its report don't tell the two kinds apart. **Before rolling back to a
release from before this one, send a herd fence**: an older engine takes the newest fence, whoever it was for, as
everyone's.

## Move herd (2026-11-30)
Steps H2-H3 of [herd-move-scope](../../docs/history/scopes/herd-move-scope.md) (#87, #89, both Claude's proposals). It replaces the
sandbox's staged move between saved fences. Code: `server/engine/moves.py`, `app/web/move.js`.

| Stage | What the engine does | Ends when |
|---|---|---|
| opening | Sends the current paddock, any lane and the new paddock as one herd fence, due two report intervals ahead (or later, as asked) | it is due |
| waiting | Counts who is **across**: her **last two** positions since the switch inside the new paddock by the warning zone plus 5 m (two since 2026-11-30: the fence reaches her only at her next report, and one position just inside let a cow wander back out in the trials, audit M3) | the share asked for (9 in 10) of the cows heard lately is across, at least half the herd is heard, **and one report interval has passed since the switch** (audit M1) |
| closing | Gives each cow across the new paddock as her own fence; later ones as they arrive | every active collar says it runs it |
| complete | Makes that fence the herd fence (`fences.promote`); nothing new is sent | |

| Rule | Detail |
|---|---|
| Heard lately | A position newer than 3 report intervals, and from after the opened fence was due. Others are "not heard": left out of the share, listed, and keep the move from finishing |
| A cow wandering back | Keeps the new fence. If she is outside it when it switches on, the firmware gives her no cues until 5 m inside (not new; she shows as "outside the new fence") |
| After 24 h | Alert `move_waiting` names those not across. The move keeps waiting |
| A cow given the new fence goes silent | Not running it and not heard for 3 report intervals: named in `move_waiting` at once ("given the new paddock but not heard lately"); the move waits for her (audit M2). The alert's text follows who is late (audit M4) |
| Close now | The new paddock becomes the herd fence at once; the confirm says how many would be outside it |
| Cancel | At least one report interval before the switch everyone is sent the old fence, later the opened one, **always as a new version**. A collar answers "already have it" to the fence it is running and keeps any later one it stored (`collar.cpp`, FENCE_COMMIT), so only a new fence is sure to replace what it holds ([audit](../../docs/history/audits/current-state-audit-2026-11-30.md)) |
| Another fence sent | The move stops; the new fence goes to everyone |
| The sandbox's own fence rotation | Held back while a move runs, and stops for good once the visitor sends a fence, a paddock or a move (`meta.visitor_fenced`, audit S4) |
| Going to a saved paddock | `paddock_id` (#90): its shape, zone and name. The fences made for it carry `paddock_id`, so the app says "the herd is in East" when it finishes. Refused if the herd is already in that paddock |
| Joining the shapes | `moves.join`: gaps under 0.5 m closed, both paddocks' keep-outs kept, straightened by at most 1 m to fit 64 corners. It must pass the ordinary fence check, so a lane needs 2 x zone + 5 m of width (35 m by default). The new paddock needs 2 x (zone + 5 m) |
| Who runs it | Sandbox worker (not while paused); on the live ranch the engine's own jobs |
| Storage | `meta` keys `herd_move` (the one move) and `herd_move_log` (last 20, for playback). No new table |

API: `GET /api/move`, `POST /api/move/preview`, `POST /api/move`, `POST /api/move/close`, `POST /api/move/cancel`;
`state.move` (with `running_new`: collars running the new paddock's fence, not only given it); `history.moves`. On the live ranch it is a fence change (owner only while sandboxes are on). `history`
sends at most 200 fence changes; when it leaves older ones out, `fences_from` says from when they are complete and
playback draws no fence before that.

Tested: `tests/test_herd_move.py` (collars played by hand: stages, silence, cancel, close, alerts, access),
`tests/test_herd_move_sim.py` (real firmware and radio; cows placed by hand), `tests/test_herd_move_phone.py` (phone
width), `tools/herd_move_trial.py` (whether simulated cows walk it; results in [herd-move-scope](../../docs/history/scopes/herd-move-scope.md) §5a).

Limits: one move at a time and one whole herd; no schedule or chain of moves; a paddock saved with a lane can't be
picked as lane; the preview's "already there" counts anyone inside the new paddock, edge included; nothing checks that
calves (no collar) are across; the live demo's own daily fence would end a move there ([old PLAN](../../docs/history/plan-to-2026-12-01.md) §7 step 7,
[demo-rotation-scope](../../docs/history/scopes/demo-rotation-scope.md)).

## Saved paddocks (2026-11-30, #90)
The owner's choice after finding Move herd confusing on a phone. `server/engine/paddocks.py`, table `paddock`, column
`fence.paddock_id`. A paddock is a named shape checked by the collar's rules when saved; **saving sends nothing**. The
herd is "in" a paddock when the running herd fence came from it (`POST /api/paddocks/{id}/send`, "Put the herd here
now", or the end of a move). Each fence keeps its own copy of the shape: editing or deleting a paddock never changes a
fence already sent. A sandbox starts with its starting paddock saved and the herd in it.

API: `GET /api/paddocks` (also `state.paddocks`, each with `herd_here`), `POST /api/paddocks/validate`, `POST
/api/paddocks` (`herd_fence: true` = "Save as paddock" for the fence running now), `POST /api/paddocks/{id}` (edit),
`DELETE /api/paddocks/{id}`, `POST /api/paddocks/{id}/send`. Names are unique per ranch, ignoring case; 100 a ranch.

App (Fence tab): "The herd is in …", the paddock list with **Move herd here** and **Edit**, **+ Draw a paddock**, marks,
and, folded away, "Advanced: send a fence straight to the collars". Move herd starts from a paddock and asks for a lane
only when the two don't touch. Tests: `tests/test_paddocks.py`, `tests/test_herd_move_phone.py`.

## Sandbox clock (2026-11-30, #91)
A sandbox runs on its own clock: new ones start at 2026-06-01 07:00 MDT (a summer morning, matching the presets'
weather), and the app shows its times as "Day 3, 7:15 AM" in ranch time (`ui.js` `setDayOne`, from `GET
/api/sandbox` `day_one`). Speeds 1x to 240x; fast-forward runs at 240x. Measured 2026-11-30 for 30 cows on one core:
about 610x on the laptop, 410x on the server, before the engine's share; the worker runs every awake ranch in one
process, so two awake ranches share that. The live ranch stays real time (#92).

## Paddock size and marks (2026-11-30)
**Size** (`fences.measure`): grazing area (keep-outs taken out) and the length of the outer line, worked out in the
collar's own metre frame. `fences/validate` returns it for any outline that is a usable shape, sendable or not, and every
fence in `state`, `fences` and `history` carries it as `size`. The app shows acres, then feet under half a mile and
miles above, and updates while a corner is dragged (a few `validate` calls a second).

**Marks** (`server/engine/marks.py`, table `mark`): water, gate or other, with a name; at most 200 a ranch. Added and
deleted on the Fence tab; drawn on the map; sent with `state`. They are notes: no collar sees them and the simulator's
cows drink at drawn water (a real trough since `727991d`; `opsim/bridge.py`, `run.py use_map_water`). On the live ranch only the owner changes them; a sandbox's belong to its browser. The simulator marks
its own troughs once per ranch (`POST marks/seed`, flag `marks_seeded` in `meta`), so a deleted trough stays deleted
until a sandbox reset.

Limits: a mark can't be moved or renamed (delete and add); marks are not in the GeoJSON export; the area is on a sphere
(within 0.1 % of the ellipsoid for the test paddock; the test allows 1 %).

## Alerts (thresholds PROPOSED)
| Alert | Raised | Closes |
|---|---|---|
| Escaped | ESCAPE event, or an ESCAPED report, with her fix outside the fence that report names (or unknown: then a later fix replaces it, Codex #77). An ESCAPE older than a later report or RETURN is history | RETURN, or a later report in another state |
| Cues stopped at the line | ESCAPE event with her fix inside her running fence; turns into Escaped when a report still ESCAPED is outside | the same |
| Outside new fence | event, or a report in that state alone | a later report in another state |
| Pulse board fault, misfire, collar off | event | when marked seen |
| Low battery | LOW_BATT event | report with 20 % or more |
| Too hot | event | report under 55 C |
| No GPS | no valid position for over 1.5 report intervals | a valid position |
| Many pulses | 5 in a day (`OP_PULSES_PER_DAY`) | next day |
| Not heard | 45 min or 4 intervals (`OP_SILENT_MIN`), counted only while the base has been hearing others (not across a gap in listening) | heard again |
| No collar heard | the same time with nothing at all from any collar: one alert, not one per animal | anything heard |
| Base offline / radio unplugged | 3 min | back |
| Base dropped old reports | the agent's outbox hit its cap and dropped routine reports (O9) | when marked seen |
| Fence not on every collar | around its start time; a collar that stored it but still runs the old one after its start + grace counts (2026-12-02) | all have it |
| Not everyone has moved | 24 h into a move (names those not across), a silent cow given the new paddock, a guided move stalled 6 h or giving up | the move ends, or (guided) the next step |
| Hasn't moved | a collar still for 8 h while 85 % of the herd moved 100 m+ | it moves |
| Rotation needs you | a rotation step can't start (no lane, a move under way) | the step starts |

**Ranch clock** (`OP_RANCH_CLOCK`, Codex #92 F2): silence and other time-based rules run on the ranch clock. `wall` (the compose default for a real ranch) is the engine's own UTC, so a backlog uploaded after an outage keeps its old times and can't wind the clock back. `radio` (the default outside compose, used by the public demo) takes it from the newest message, because the simulated ranch runs on its own clock. Sandboxes use the simulator's clock either way.

`OP_NTFY_URL` turns on pushes. Messages hold animal names and numbers, never positions. The queue goes most urgent
first. Up to five at once go one by one; more: escapes still go alone (up to five), the rest as one message that names
every alert (`alerts.bundle`). Each alert's `phone` in `/api/alerts`: off, muted, sent, unsent (cleared first), failed,
retrying, waiting. Switching a kind back on sends its open, unsent ones.

## API
Owner: `POST /api/login` returns a token and sets a cookie. `GET /api/state`, `collars/{id}`, `collars/{id}/track`,
`events`, `alerts`, `fences`, `fences/{v}`, `config`, `stats/hourly`, `stats/animals`, `heatmap`, `history` (positions,
pulses and fences for playback; long stretches thinned to about 1000 positions per animal; `collars/{id}/track` also
lists that animal's pulses with the fence in force at each),
`collars/{id}/days`, `export/{reports.csv,events.csv,fences.geojson,grazing.csv[?paddock=]}`, `marks`, `spares`, `lanes`
(in state), `training`, `rotation`; `POST collars/{id}`, `collars/{id}/replace` (a spare takes her record, `swap.py`),
`alerts/{id}/ack`, `fences/validate`, `fences`, `config`, `marks`, `marks/seed`, `lanes/validate`, `lanes`,
`training/start|stop`, `rotation`, `logout`, `logout/everywhere` (every session token stops working); `DELETE marks/{id}`,
`lanes/{a}/{b}`. Tracks break after a no-fix report or 3 of the longest report interval ever set (`gap_s`). Public demo mode (`OP_PUBLIC=1`): anyone may view, and edit fences and names within a per-visitor limit;
`POST /api/feedback` is open, `GET /api/feedback` and `/api/visitors` are owner only; collar settings stay owner only.
Base agent (its own token): `POST /api/agent/ingest`, WebSocket `/api/agent/ws` (the engine pushes the whole
list of what each collar should have). `GET /api/agent/downlinks` returns the same list with an ETag (304 when
unchanged), for a base that polls (`firmware/base_agent/`).

## Security as built
One owner password, one agent token, both required (8+ characters). Login is rate limited. Session cookie is HttpOnly,
SameSite=Strict, Secure over TLS. The engine holds no radio keys. It listens on this computer only unless told
otherwise. Not built: user accounts and roles, encryption at rest, an audit log.

## Speed (laptop, 2026-11-27; **not** a Pi 4)
`tools/loadgen.py`, 300 collars, a year of data (15.8 M reports, database 2.1 GB):

| # | Target ([backend-engine.md](backend-engine.md) §4) | Laptop |
|---|---|---|
| P1 | 100x real time, no backlog, p99 < 50 ms | kept up; p99 47 ms per message |
| P2 | Live map < 100 ms | 18 ms |
| P3 | One animal's day < 200 ms | 6 ms |
| P4 | Heat map, one day < 60 s | 0.07 s |
| P5 | All containers < 1 GB | engine 91 MB, database about 150 MB plus file cache |
| P7 | Power cut | not tried |

Also: history by animal takes 0.6 s over 4 days and 2.4 s over 31 days. P1 has little room: expect a Pi to miss it at
100x (real load is 1x).

## Soak results (laptop, 2026-11-27, `tools/soak.py`, 100 cows, 60x real time)
| | Clean, 3 sim days | Restarts and outages, 2 sim days |
|---|---|---|
| Crashes | none | none (one logged error when the database was cut mid-query, on purpose) |
| Events heard by the radio / stored / doubled | 941 / 941 / 0 | 694 / 694 / 0 |
| False alerts | 2 of 8 | 1 of 9 (one more was caused by an injected outage) |
| Escapes over 15 m for 10 min with no alert | 0 (none happened) | 0 (none happened) |
| Engine / agent memory, growth per day | 92 / 43 MB, flat | 91 / 43 MB, flat |
| Database growth | 2.9 MB per day (about 1.1 GB a year) | 2.4 MB per day |
| Sim run folder growth | 24 MB per day | 23 MB per day |

Made with the first cow model, at commit 9b75816. 60x tests growth per message, not weeks of wall time: a real-time
run of days is still to do (`--speed 1`).

Fixed because of it: an alert per animal after the agent restarted; "radio unplugged" raised at once instead of after
3 minutes; a failed request after the database dropped its connections; "not heard" at 35 min fired on three lost
reports in a row (now 45 min).

Findings still open:
- **Radio loss 5.8 % with 100 collars**, mostly collisions (2,425 of 47,115 uplinks), despite time slots. Not looked into.
- **GPS error at the line causes false alerts:** two "escaped / outside" alerts were for cows truly inside. The collar
  also declares ESCAPED after three ignored warnings (firmware-spec), so that alert doesn't always mean "past the fence". **Changed 2026-12-04 (O14):** an ESCAPE whose fix is inside
  the fence raises "Cues stopped at the line" instead, until a report shows her outside. "Outside the new fence" is unchanged.

## Known gaps
- ACTIVITY, LOG_REQUEST, LOG_CHUNK and TIME_BEACON messages are in the protocol but not built (checked 2026-11-28).
- Never run on a Pi; arm64 images never built.
- The agent has only met the simulator and a pseudo-terminal, never a real radio board.
- No data retention job. Paddocks with rest days (`paddocks.py`), rotations (`rotation.py`), strips (`strips.py`), groups
  (`groups.py`), guided moves (`guide.py`, [guided-move.md](../../sim/docs/guided-move.md)) and Off fence (#106,
  `fences.set_off_fence`) are built (2026-11-30 → 12-02); this doc covers them only in passing.
- The map background is aerial imagery from the USGS National Map (public domain, USA only) or openstreetmap.org
  (light personal use only), or plain. Whichever is on sees which area is viewed.
- One animal per collar at a time; a spare takes the animal's record (`swap.py`, 2026-12-04), and the earlier collars stay linked.

### Hosted fast-forward completion

The sandbox runner writes a checkpoint and publishes the completed ranch time before clearing a fast-forward
request. If either write fails, the request remains pending and the runner retries completion. The conditional
clear preserves a more recent operator request. Filesystem checkpoints and Postgres are separate durability
boundaries. Recovery of a checkpoint captured between their writes still needs explicit time reconciliation.

## Simulated land boundary (2026-11-30)

The simulator refreshes `sim_land` in the ranch meta table through `/api/marks/seed` alongside its one-time water marks.
`/api/state.land` returns that polygon (or null without a simulator). The app draws a brown dashed perimeter and a
Land boundary control. Saving/sending paddocks and preparing moves rejects shapes outside known simulated land,
including the opened lane. The simulator expands grass and movement bounds with `Pasture.margin` and aligns saved
pasture grass when the margin changes. Details and verification: [land fix](../../docs/history/scopes/sim-land-scope.md).
