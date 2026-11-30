# Sandbox ranches (scope, 2026-11-27)

Status: **scope, expanded; owner answers #67-#69 folded in 2026-11-27** (§2a, §4.1-§4.6, §5.1-§5.4, §3a, §10a, §13 added; checked against the code at 2d31c19). Owner direction: the sandbox is the next chapter; scope it fully now, build later (#66). Everything
below marked PROPOSED is Claude's; the owner's choices are #64 (real-time demo stays, sandbox can change everything,
accounts and separate herds belong here), #65 (a sandbox belongs to a browser id) and #66.

Owner's words, 2026-11-27: "If not speed up, then we keep a real time demo, and a sandbox, sandbox can change
everything, and sandbox is where we scope and add the whole element of accounts and separate herds and fences" ·
"Browser id" · "Scope fully build later. This imo is the next page in this".

## Implementation status

**Live since 2026-11-30** (owner's go, #84). As built: [engine.md](../design/engine.md#sandbox-ranches-op_sandbox1).
Changed before the deploy: a watched ranch keeps its simulator slot at least 5 minutes and others queue; failures retry
three times; each visit extends the 14 days; four settings refuse zero. Checked on the VPS with three test visitors
(about 55 MB for two ranches, live data reads 8 ms median); no long soak or crowd test.

The engine initializes a dedicated live ranch schema and migrates the original live tables and report partitions
in one transaction on startup. Visitor, feedback, and browser registry tables live in `public`. Back up the database
before deploying this schema change.

The sandbox lifecycle API is available for testing with `OP_SANDBOX=1`. It supports create, status, reset, and delete.
Use `X-Ranch: mine` on ranch app requests to select the sandbox associated with the browser cookie. Creating a sandbox
allocates its own schema and records the selected preset. Reset starts an empty schema with the current or selected
preset. Sandboxes expire 14 days after their last visit. Engine maintenance reclaims up to four expired schemas per pass, even with
sandbox creation disabled. A successful create can reclaim the same bounded batch. Active or locked schemas
are skipped. New schemas are also subject to a per-IP creation limit and a total sandbox cap.

Start the experimental runner separately from the engine with the same database configuration and
`OP_SANDBOX=1 python -m engine.sandbox_runner` from the repo root after building the native simulator. It steps
the existing simulator and uses the base agent's durable outbox and the engine ingest and fence pipeline. The
sandbox status endpoint keeps the ranch awake. Empty ranches are ready for fence drawing immediately and use no simulator slot. After five minutes without a status check, the runner checkpoints
the herd and stops stepping it. The clock endpoint supports pause and speed from 1× to 60×. The runner defaults
to two awake ranches, with up to 50 cattle each, and uses a lock so only one runner serves a database. The `empty`
preset does not start cattle. With the sandbox enabled, the app serves `/mine` for browser-owned ranches, and
anonymous visitors can watch the live ranch. The Ranch tab has speed, pause, preset reset, and deletion. The
live ranch owner retains edit access. The Ranch tab can fast-forward at up to 60× and restore the chosen speed
and pause state once it reaches the target. Open **Advanced settings** from the Ranch tab to browse or search
the full ranch-file catalog, filter to custom values, and apply overrides when resetting. Hosted scenarios have shared-runner limits, including cattle-only simulation and no raw
truth-track file. Set `OP_SANDBOX_PRESETS` to the ranch preset directory when the engine is installed as a wheel.

The move preview counts cattle inside or outside the target using recent collar fixes and calls out animals without
a recent fix. The sandbox's separate movement view shows model activity and destinations. Monil's useful workflow
reference is the distinction between assigning a destination fence and the animals physically entering it.
[Monil guide](https://www.monil.com/us/support/moving-animals-between-virtual-fences)

The map overview links animal exceptions to a filtered herd list and fence readiness to individual collar statuses.
In the sandbox the Fence tab can run a staged move through two to six saved fences. The runner sends one stage
at a time, gives the collars two report intervals of lead time, and starts the full stage hold after every active collar confirms.
If confirmation is lost, the hold restarts once the current stage is confirmed again. Stopping the move keeps the fence already sent. This verifies fence changes over
simulated radio. Animal locations still need separate review.

The hosted clock advances with completed simulator steps. With the last heartbeat more than five seconds old,
the app labels the last known state, preserves fence drafts, and waits for a fresh report before enabling timed
fence commands or fast-forward. A local forced-process-exit test covers a pending fence and restart. The live ranch
clock keeps its existing behavior.

Guided herd movement, account sharing, and a sustained VPS load test remain pending.

## 1. What the sandbox is
- **The live ranch** (ranch.flyboybyte.com today) stays one shared ranch in real time. Nothing about it changes.
- **A sandbox** is a ranch of your own: pick a starting ranch, tune the settings in §3a (owner, #68), move fences,
  reset it. It is the full ranch app, not a toy view.
- It belongs to your browser (#65): no sign-up. Another browser or cleared site data means a new sandbox.
- It is also the first step to **real accounts and real ranches** (Scale 2): a sandbox is a ranch with a simulated
  herd; a real ranch is the same thing with a real base station. Built right, the second comes almost free.

Who it's for (owner, #71): when realism and fun clash, a rancher judging virtual fencing wins. Cattle only (#73). It
is part of proving the product before real collars (#70), and one of the month's three goals (#72).

Not in scope: payments, real-ranch onboarding, sheep behaviour (no sheep model yet), multiplayer in one sandbox.

## 2. What exists to build on (checked in the code 2026-11-27)
| Piece | State | What the sandbox needs from it |
|---|---|---|
| Ranch files (`sim/ranches/`, `opsim.ranchfile`) | 150 knobs, presets, checks (`load` rejects unknown keys and bad types) | A sandbox's settings are a ranch file; the tuning settings (§3a) are a subset of `all_knobs()` |
| Sim speed, pause | `--speed`, and live changes through `<run>/control.json` (`opsim.ui`) | Speed slider and pause without a restart |
| Save game | `--resume` from `state.npz` (every sim minute); collars report within a minute of rebooting (firmware 2026-11-27) | Sleep and wake a sandbox |
| Engine | One ranch: one clock (`meta.ranch_clock`, `db.ranch_now`), base id hard-coded `"base1"` (`api.py` 223, audit R6), one agent token, one owner password, one herd | Many ranches (§4) |
| Base agent | A separate process per ranch (~43 MB), buffers in SQLite | Something lighter per sandbox (§5) |
| Public mode | Edit limits per IP, visitor log, feedback | Limits on making sandboxes |

Measured costs: 30 cows at real time use ~30 MB and 1-2 % of a core on the VPS; on one laptop core the same ranch runs
~700x real time, so 60x is ~9 % of a core (INF from that). Engine ~90 MB. Database ~3 MB per 100 collars per ranch-day.
The VPS has 4 cores and ~6 GB free, shared with other apps.

## 2a. Every single-ranch spot in the engine (checked in the code at 2d31c19)
| Where | What assumes one ranch | Change for option B |
|---|---|---|
| `db.py` `Database.__init__` | applies `schema.sql` once, to the default schema | apply per schema: at sandbox create, and for every schema at engine start (§4.3) |
| `db.py` `ensure_partitions` | `self.partitions` cache and `report_YYYY_MM` names are global | key the cache by schema; names stay unqualified (they resolve through `search_path`) |
| `db.py` `ranch_now` / `set_ranch_clock` | extrapolates at **1x** between messages | store speed and paused with the clock (§4.2). **A real bug at 60x**, not just a refactor |
| `api.py` 183 `is_agent` | one `OP_AGENT_TOKEN` | live ranch keeps it; the runner gets its own token and names the ranch per request (§4.4) |
| `api.py` 223 `ingest(d, "base1", ...)` | base id hard-coded | base id from the ranch (`base1` inside each schema is fine: schemas don't share rows) |
| `api.py` 228 agent WebSocket, `state["rev"]` | one global revision counter, one downlink channel | `rev` per ranch; one socket per ranch, or one runner socket that carries several ranches (§5.2) |
| `api.py` 98-114 `jobs` / `run_jobs` | one `alerts.tick` and one `send_pending` | loop over awake ranches; skip `send_pending` for sandboxes (no ntfy) |
| `alerts.py` `tick` | "base offline" uses wall time against `base_station.last_seen` | skip it while a sandbox is paused or asleep, or it raises a false alert (§4.2) |
| `api.py` 192 login, `config.py` `password` | one owner password, one cookie | live ranch unchanged; in a sandbox the browser id is the owner (§4.4) |
| `sim/opsim/bridge.py` | the fake owner logs in with the owner password | the runner hands it a per-ranch token, or the fake owner is off in sandboxes (§11) |
| `public.py` `Visitors` | edit limit per IP | stays in `public`; sandboxes get no edit limit (it's yours), only the create limit |

## 3. What a visitor sees (PROPOSED)
1. On the live ranch, a button: **"Make your own ranch"**.
2. Pick a start: *Demo ranch* (30 mixed, NM), *Dry cows, NM summer*, *Yearlings (CPER)*, *Big rangeland*, or *Empty*
   (the presets in `sim/ranches/`). It's ready in seconds, running at 10x.
3. The same app as the live ranch (map, Fence, Alerts, Herd, More) plus a **Ranch** tab: pause, skip ahead a day,
   the tuning settings of §3a, **Reset** (same start or a new one) and **Delete**.
4. A banner says it's theirs, on this browser only, and how long it's kept.
5. The live ranch is always one tap away.

Which changes apply live and which need a reset:
| Live (no restart) | Needs a new start (reset with the new settings, history kept or cleared) |
|---|---|
| speed, pause, skip ahead · fences · collar settings · names | herd size · herd training level · GPS quality · warning zone width · radio link |

## 3a. Original short tuning list (superseded by #82)
The table below records the original operator priorities. Owner, 2026-11-27: "all the knobs dont need to be exposed. just parts that would tune it so that we could attempt to
match commerical geofencing apps and their ui's". So there is no expert panel and no list of all 150 knobs. The
tab shows only the settings that make the system behave like a commercial one, so a visitor can compare. Proposed
set (Claude), each mapped to what the competitor sheet publishes (`docs/research/ref/virtual-fence-collars.md`,
PLAN.md §4):
| Setting | Knob(s) | Why it matters for matching |
|---|---|---|
| Report interval | `collar.report_min` | cellular collars report on their own schedule; the map's freshness is the first thing a rancher sees |
| Fence delivery speed | `collar.report_min` plus `firmware.sf`/`bw_hz` as "link: fast / normal / long range" | how fast a moved fence reaches the herd (ours "within about 10 minutes") |
| Warning sound length | `collar.audio_scale` | vendors differ in how long the sound runs before a pulse |
| Pulse level | `collar.level` (inside the compile-time caps) | published caps differ by vendor; ours never exceed the hard limits |
| Training mode | `collar.training` | Halter and Monil train over 7-10 days (PLAN.md §5) |
| Warning zone width | `fence.zone_w` | how far before the line the sound starts |
| Herd training level | `herd.response` | a fresh herd against a trained one: shows the learning curve |
| GPS quality | `gps.*` preset good / average / poor | false escapes near the line (an open finding of ours) |
| Herd size | `run.cows` (≤ 50) | the map and lists at scale |
| Speed | `run.speed` (≤ 60x) | see a week of learning in an evening |
Plus pause, skip a day and reset. Everything else stays at the preset's value. "Match their UI" is mostly app
work, not knobs: views like groups, schedules and days-since-grazed (PLAN.md §4 gaps) are Track rows, and the
sandbox is where they get tried first. No vendor names or branding in the public page: settings are worded plainly
("reports every 15 min"), so nothing reads as another company's product.

## 3b. What the sandbox app takes from commercial apps (owner, #74 LEANING, #75)
- Best of each, from public pages. **Not researched yet:** the repo has hardware and price data on vendors, nothing on
  their app screens. Next scoping step: public app-store pages, help centres and videos for Halter, Nofence, Monil,
  eShepherd and Vence; list screens and flows, mark what our app lacks, copy ideas and no artwork, names or layouts
  pixel for pixel.
- First new feature: **walking the herd** (#75): draw a destination paddock, pick a time span, and the fence steps there
  on a schedule. Design not written. The collar already holds a current and a scheduled next fence (firmware-spec §4).

## 4. How the engine serves many ranches (options; recommendation PROPOSED)
| | Option | Change | Good | Bad |
|---|---|---|---|---|
| A | `ranch_id` column on every table | every query, index and partition | the textbook way | touches all of `api.py`, `ingest.py`, `alerts.py`, `fences.py`, tests; easy to leak one ranch's rows into another |
| **B** | **A Postgres schema per ranch** (`ranch_live`, `sbx_<id>`) with today's tables unchanged; the engine sets `search_path` per request | a request → ranch lookup, a per-ranch connection setting, jobs looping over ranches | **almost no query changes**; one ranch can't see another's rows; delete = `DROP SCHEMA`; the live ranch is just the first schema; the same path serves real ranches later | many schemas (fine to thousands); migrations run per schema |
| C | An engine process per sandbox | none | simplest code | ~150 MB+ each; 20-30 at most on this VPS |
**Recommendation: B.** The live demo moves into `ranch_live` with no behaviour change first, so the refactor is proven
before any sandbox exists.

Engine changes for B:
- A `public.ranch` table: id, kind (live / sandbox / real), name, browser id hash (sandboxes), created, last seen,
  preset, settings (the ranch file as JSON), state (awake / asleep), speed.
- Every request resolves its ranch: the live ranch by default; a sandbox from the browser's cookie; later, an account's
  chosen ranch. `SET LOCAL search_path` inside its transaction.
- The ranch clock is already per-schema (`meta` lives in the schema), so each ranch keeps its own time and speed.
- Jobs (alert tick, ntfy, retention) loop over awake ranches; **ntfy is off for sandboxes**.
- Agent ingest and the agent WebSocket carry a ranch id (one token per ranch, or the runner's own token).
- Who may do what: §4.4 (visitors never log in; the browser id is their identity).

### 4.1 Which ranch a request is for (PROPOSED)
The cookie says who you are; it must not silently decide what you're looking at, or someone with a sandbox can't
watch the live ranch. So:
- Same subdomain (owner, #67): `/` is the live ranch, `/mine` is your sandbox (same app files; the page sets `ranch` from the path).
- API: the app sends `X-Ranch: live` or `X-Ranch: mine`. `mine` resolves through the browser-id cookie to a
  `public.ranch` row; no cookie or no row → 404 "no sandbox". Never a raw schema name from the client.
- The engine maps the row to its schema name (`sbx_` + 12 hex chars it generated itself) and runs
  `SET LOCAL search_path = <schema>, public` in the request's transaction. One FastAPI dependency does this, and
  `db.connection()` takes the schema, so no handler can forget it.
- Tests: a request with `X-Ranch: mine` and another browser's cookie never sees the first browser's collars.

### 4.2 The clock at any speed
`ranch_now` today is "newest ranch time + wall time since", which is right only at 1x. Change the stored clock to
`{ranch, wall, speed, paused}`. The sim already knows its speed (`run.py` `self.speed`, `self.paused`). It tells
the engine through the agent's batch stats, or the runner writes it directly. Then
`ranch_now = ranch + (0 if paused else speed * (wall_now - wall))`. Alerts that use wall time ("base offline",
`base_offline_s` 180 s) are skipped while paused or asleep. "Not heard" alerts already use ranch time, so they stay
right at 60x. Skip-ahead-a-day = run the sim at max speed until ranch time + 86400, then return to the chosen speed.

### 4.3 Making a schema and keeping it current
- Create: `CREATE SCHEMA sbx_x`, then run `schema.sql` with `search_path` set to it. `schema.sql` is already all
  `IF NOT EXISTS` (checked), so the same file is both create and migrate. `visitor` and `feedback` move out of it
  into a `public.sql` that runs once.
- Version: `meta.schema_version` per schema. Engine start migrates `ranch_live` first, then sandboxes lazily on wake.
  Many sleeping schemas then cost nothing at start.
- Delete: `DROP SCHEMA sbx_x CASCADE` plus the run folder. One transaction for the row and the schema.
- Partitions: monthly `report` partitions per schema, as now. A sandbox at 60x makes a month in 12 h, so the
  60-ranch-day cap (§7) means at most 3 partitions per sandbox; the retention job drops the oldest.

### 4.4 Who may do what (visitors never log in; the admin login stays, #69)
Anyone who finds the site can make a sandbox; no sign-up, no login (#65). The browser id is the only identity.
| | Live ranch | Your sandbox |
|---|---|---|
| Watch | anyone | only the browser that made it |
| Fences, names | view only once sandboxes launch (owner, #76); until then anyone, within the edit limit | that browser, no edit limit |
| Collar settings | the admin only (as built) | that browser, within the ranges |
| Speed, settings, reset, delete | nobody (real time) | that browser |
| Agent ingest / WebSocket | `OP_AGENT_TOKEN` | the runner's token plus the ranch id |
The admin (owner, #69, leaning) logs in as today and can edit the live ranch, including after it becomes view only for
visitors (#76). The ranch should otherwise run on its own (PLAN.md A12).

### 4.5 New API (PROPOSED)
| Call | Does |
|---|---|
| `POST /api/sandbox {preset}` | make one (sets the cookie if missing; per-IP limit; 409 if you already have one) |
| `GET /api/sandbox` | yours: preset, settings, speed, state, needs-reset, created, expires |
| `POST /api/sandbox/clock {speed?, paused?, skip_s?}` | live changes, through the runner to `control.json` |
| `PATCH /api/sandbox/settings {knob: value}` | checked against `ranchfile.load` plus ranges; says which need a reset |
| `POST /api/sandbox/reset {preset?, keep_history?}` | stop the sim, new settings, clear the schema or keep it, start |
| `DELETE /api/sandbox` | gone now: schema, run folder, row; the cookie is cleared |
| `GET /api/sandbox/knobs` | the tuning settings of §3a with help text, ranges, live/reset column |
| `GET /api/sandbox/export.toml` | the ranch file |
Everything else (`/api/state`, fences, alerts, stats, exports) is today's API under `X-Ranch: mine`.

### 4.6 Engine load
Every app poll now names a ranch, so the hot paths (`/api/state`, the agent WebSocket's `current()` every 10 s)
run per awake ranch. With 8 awake that is ~9x today's job load. The pool `max_size=8` (`db.py`) probably needs
raising to ~16. To be measured in P3, not guessed.

## 5. Running the sandboxes (PROPOSED)
One **sandbox runner** service (`open-pasture-sandboxes`) owns every sandbox sim:
- Starts `opsim --ranch <generated file> --resume --out /var/lib/open-pasture/sandboxes/<id>` per awake sandbox.
- The base agent's job (radio frames in, engine out) runs inside the runner as a library call (`base/agent/core.py`
  is 110 lines), not a process per sandbox; or the sim posts to the engine directly in sandbox mode. Either way the
  firmware and protocol stay in the loop, which is the point of the project.
- Sleep: no viewer for 30 min → stop the sim (it has saved itself). Wake: next visit starts it with `--resume`; the
  collars boot and report within a minute.
- Speed and pause go through `control.json`, live.
- Crash: restart with backoff; three crashes in an hour → the sandbox shows "stopped, reset it".

### 5.1 Process layout
- One systemd service, `open-pasture-sandboxes`, running a small Python supervisor (`sim/opsim/runner.py`, new).
- Each awake sandbox is a child `opsim` process (the C++ firmware lives in libopsim, so a crash stays in one child).
  Its folder is `/var/lib/open-pasture/sandboxes/<id>/` with `ranch.toml`, `state.npz`, `control.json`,
  `live.json`, the CSVs and the agent's SQLite store.
- Radio link: the sim's `--base-port` TCP stream today. Per sandbox, the runner either gives each one a port from a
  private range (127.0.0.1:7710-7799) or adds a `--base-unix PATH` option. Unix sockets are PROPOSED: no port
  clashes and nothing else on the box can connect.
- Resource fence: the service runs in its own systemd slice with `CPUQuota=100%` and `MemoryMax=1G` (PROPOSED,
  matching §7), at `Nice=10`, so the live ranch, the other apps and nginx win any contest.

### 5.2 The agent inside the runner
`base/agent/core.py` `Agent(store, radio_write, clock)` is already socket-free (checked). The runner makes one
`Agent` per sandbox with its own SQLite store and feeds it the sim's bytes. Uploads go to the engine in one batched
call per tick for all awake sandboxes (`POST /api/agent/ingest` with a ranch id per batch). Downlinks come back over
one runner WebSocket that carries `{ranch, downlinks}` messages. So it's one connection, not eight. The firmware,
frames, AES-CCM and store-and-forward all stay in the path, which is what makes the sandbox honest.

### 5.3 Sleep and wake
- Sleep: no `X-Ranch: mine` request for 30 min → `{"stop": true}` in `control.json` (already read by `run.py`) →
  the sim exits. It saves `state.npz` every sim minute, not on stop (checked), so P3 adds a save on stop; the
  agent store stays on disk.
- Wake: the next request marks it waking. The runner starts `opsim --resume`. The app shows "waking up, collars
  booting" until the first reports come in (measured on the live ranch: about 1-3 min, firmware 2026-11-27). The ranch
  clock is paused while asleep, so the cows don't skip time.
- Over the awake cap: the longest-idle awake sandbox goes to sleep first; if all 8 are in use, the visitor waits in
  a queue with their place shown.

### 5.4 Failure handling
Child exits non-zero → restart with `--resume` after 5 s, 30 s, 2 min. Three in an hour → state "stopped", the app
offers reset. A broken `state.npz` (resume fails) → offer a fresh start from the same settings. Runner restart →
it reads `public.ranch` and wakes only sandboxes that were awake and have had a viewer in the last 30 min.

## 6. Browser id (#65)
- A random 128-bit id in a cookie (`HttpOnly`, `Secure`, `SameSite=Lax`, one year), made on "Make your own ranch".
- The database stores only its SHA-256, so a database leak can't be turned back into cookies.
- One browser, one sandbox (PROPOSED; several later if people want them).
- Made only on the "Make your own ranch" tap, never on a plain visit, so watchers of the live ranch get no cookie.
- Lost cookie = lost sandbox (it ages out after 14 days). The banner says so in one line.
- Cookie name `op_sbx`, path `/`, separate from the owner login cookie. Rotating it isn't needed: it grants only
  one sandbox.
- Optional later (not decided): "copy a link to move this ranch to another device".

## 7. Limits and lifecycle (proposed defaults; each a setting)
| Limit | Default | Why |
|---|---|---|
| Cows per sandbox | 50 | CPU and radio realism (the protocol is sized for ~100 per base) |
| Awake at once | 8 | ~1 core at 60x (INF from §2) |
| Max speed | 60x (higher only while nobody else is awake) | CPU; the app's "today" counters need time to mean something |
| New sandboxes per IP per day | 3 | abuse |
| Sleep after no viewer | 30 min | CPU |
| Delete after unvisited | 14 days | disk and privacy |
| Ranch days kept per sandbox | 60 (oldest reports dropped) | disk: ~2 MB per 30 cows per ranch-day |
Disk at the caps: a few hundred sandboxes × ~120 MB worst case is too much; the 60-day cap and 14-day delete keep it
to a few GB at most (INF). To be measured in the load test.

## 8. Safety, abuse and privacy
- **Per-knob range table** (new, `sim/opsim/knob_ranges.py` PROPOSED): min/max or allowed values for every knob a
  sandbox may set, e.g. `run.cows` 1-50, `run.speed` 0.1-60, `pasture.width` 100-3000 m. Knobs missing from the
  table are not settable from a sandbox. A test fails if a new knob is added without a range or an explicit "not
  settable". `ranchfile.load` checks names and types; the table checks sizes.
- Firmware hard limits are compile-time and identical in every sandbox; no knob reaches them (AGENTS.md).
- Every knob goes through `ranchfile.load` checks (unknown keys, types) plus per-knob ranges for the sandbox.
- A sandbox can't touch the live ranch or another sandbox (separate schemas; ranch resolved server-side only).
- No ntfy, no email, no outbound calls from sandboxes.
- Stored per sandbox: settings, sim state, the ranch's own data; the browser id only as a hash; no IP with it (the IP
  only counts toward the per-day limit, in the visitor table with its own retention).

## 9. Accounts later (Scale 2), on the same path
A ranch is a schema; an account is a login that owns ranches. A sandbox can be "claimed" into an account (keep it
across devices); a real ranch is a ranch of kind *real* fed by a real base agent with its own token. Nothing in §4-§6
has to be redone, which is the reason to prefer option B over a sandbox-only shortcut.

## 10. Build phases (for later; each ends with something that works)
| Phase | Work | Done when |
|---|---|---|
| P1 | Schema per ranch: engine resolves a ranch per request; the live ranch moves to `ranch_live` | all engine tests pass against `ranch_live`; the live demo unchanged after a redeploy |
| P2 | `ranch` registry, browser-id cookie, create / reset / delete, per-IP limit | a sandbox can be made and deleted through the API (tests) |
| P3 | Sandbox runner: start, sleep, wake, speed, crash handling; in-process agent | 8 sandboxes awake at 60x for an hour on the laptop: no crash, CPU and memory measured |
| P4 | App: "Make your own ranch", the Ranch tab (the §3a settings), banner, back to live | a visitor on a phone can make, change, speed up and reset a ranch |
| P5 | Limits, retention jobs, load test on the VPS, docs | caps hold; disk and CPU inside the numbers in §7; PLAN.md and engine.md updated |
Rough size (INF): P1 M, P2 S-M, P3 M, P4 M, P5 S. Roughly two weeks of focused sessions.

## 10a. Phase task lists (PROPOSED; tests named so "done" is checkable)
**P1, schema per ranch, live only**
1. `public.sql` (visitor, feedback, ranch registry); `schema.sql` stays per ranch.
2. `Database.connection(schema)` sets `search_path`; partition cache keyed by schema.
3. Install: move today's tables from `public` to `ranch_live` (`ALTER TABLE ... SET SCHEMA`, one transaction,
   engine stopped ~10 s; sim and agent buffer meanwhile). Back up with `pg_dump` first.
4. Clock with speed and paused (§4.2); "base offline" skipped while paused.
5. Tests: whole engine suite run against `ranch_live`; a test that two schemas never see each other's rows; the
   clock at 60x and paused.
6. Deploy; `tools/vps-pull.sh` before and after; the reports match.

**P2, registry and lifecycle via API**: `public.ranch`, cookie, §4.5 calls without the runner (the schema is made,
no cows yet); per-IP create limit; tests for create / 409 / reset / delete / another browser gets 404.

**P3, runner**: `runner.py`, unix-socket radio option in `run.py`, in-process agents, the multi-ranch ingest and
WebSocket, sleep/wake, crash backoff, systemd slice. Test: 8 sandboxes at 60x for 1 h on the laptop; record CPU,
memory, engine latency, DB growth into this doc.

**P4, app**: `/mine` route, `X-Ranch` header in `api()`, "Make your own ranch", the Ranch tab (the §3a settings from `/api/sandbox/knobs`), banner, waking screen, export/import. Test: on a phone, make, speed to 60x,
move a fence, change a knob that needs a reset, reset, delete.

**P5, caps and launch**: retention job (60 ranch-days, 14-day delete, partition drops), the load test on the VPS,
docs (`engine.md`, `PLAN.md`, `HANDOFF.md`), a hardening-log entry, then the owner says go before the button
appears on the live ranch; the same release makes the live ranch view only (#76).

## 11. Open questions (with the default until answered)
| Question | Default |
|---|---|
| Several sandboxes per browser? | one |
| Keep history on reset? | cleared |
| Show other people's sandboxes (a gallery)? | no |
| Sandbox lifetime and data kept | §7 numbers (Claude's placeholders, like the IP log's 30 days) |
| Max speed | 60x |
| ~~Visitors on the live ranch: keep fence editing, or watch-only?~~ | answered: view only once sandboxes exist (#76) |
| The fake owner (daily strip moves) on in a new sandbox? | on for the Demo preset, off for the rest |

## 12. Unknowns to measure before opening it
CPU per sandbox at 10x and 60x on the VPS · how the app's per-day counters and charts read at 60x · disk per sandbox
per ranch-day with the real cow model · start time from "Make your own ranch" to collars reporting · how many people
make sandboxes (visitor log after launch).

## 13. Risks (PROPOSED, with the plan for each)
| Risk | Plan |
|---|---|
| P1 breaks the live demo | backup first, tests against `ranch_live`, before/after `vps-pull`; rollback = `SET SCHEMA public` back |
| A handler forgets the schema and reads the wrong ranch | the schema is set inside `db.connection()`, not by handlers; cross-ranch test in CI |
| CPU starves the other apps on the VPS | systemd slice quota, Nice, awake cap; measured in P3 before launch |
| Disk growth | 60-day cap, 14-day delete, partition drops; measured in P5 |
| Abuse (scripts making sandboxes) | create limit per IP (3/day), cookie needed, nginx `limit_req` 10 r/s already in front (`deploy/vps/nginx-site.conf`) |
| 60x makes the app's "today" numbers jumpy | measure in P3 (§12); if bad, cap the simple slider at 30x |
| The sim's radio model at 60x behaves differently than at 1x | it runs in sim time, so it shouldn't; check radio loss at 1x vs 60x in P3 |
