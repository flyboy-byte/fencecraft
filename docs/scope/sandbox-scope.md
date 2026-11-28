# Sandbox ranches (scope, 2026-11-28)

Status: **scope**. Owner direction: the sandbox is the next chapter; scope it fully now, build later (#66). Everything
below marked PROPOSED is Claude's; the owner's choices are #64 (real-time demo stays, sandbox can change everything,
accounts and separate herds belong here), #65 (a sandbox belongs to a browser id) and #66.

Owner's words, 2026-11-28: "If not speed up, then we keep a real time demo, and a sandbox, sandbox can change
everything, and sandbox is where we scope and add the whole element of accounts and separate herds and fences" ·
"Browser id" · "Scope fully build later. This imo is the next page in this".

## 1. What the sandbox is
- **The live ranch** (ranch.flyboybyte.com today) stays one shared ranch in real time. Nothing about it changes.
- **A sandbox** is a ranch of your own: pick a starting ranch, then change anything (speed, herd, pasture, weather,
  GPS, radio, collar settings, faults, fences), break it, reset it. It is the full ranch app, not a toy view.
- It belongs to your browser (#65): no sign-up. Another browser or cleared site data means a new sandbox.
- It is also the first step to **real accounts and real ranches** (Scale 2): a sandbox is a ranch with a simulated
  herd; a real ranch is the same thing with a real base station. Built right, the second comes almost free.

Not in scope: payments, real-ranch onboarding, sheep behaviour (no sheep model yet), multiplayer in one sandbox.

## 2. What exists to build on (checked in the code 2026-11-28)
| Piece | State | What the sandbox needs from it |
|---|---|---|
| Ranch files (`sim/ranches/`, `opsim.ranchfile`) | 150 knobs, presets, checks (`load` rejects unknown keys and bad types) | A sandbox's settings are a ranch file; the knobs panel is generated from `all_knobs()` |
| Sim speed, pause | `--speed`, and live changes through `<run>/control.json` (`opsim.ui`) | Speed slider and pause without a restart |
| Save game | `--resume` from `state.npz` (every sim minute); collars report within a minute of rebooting (firmware 2026-11-28) | Sleep and wake a sandbox |
| Engine | One ranch: one clock (`meta.ranch_clock`, `db.ranch_now`), base id hard-coded `"base1"` (`api.py` 223, audit R6), one agent token, one owner password, one herd | Many ranches (§4) |
| Base agent | A separate process per ranch (~43 MB), buffers in SQLite | Something lighter per sandbox (§5) |
| Public mode | Edit limits per IP, visitor log, feedback | Limits on making sandboxes |

Measured costs: 30 cows at real time use ~30 MB and 1-2 % of a core on the VPS; on one laptop core the same ranch runs
~700x real time, so 60x is ~9 % of a core (INF from that). Engine ~90 MB. Database ~3 MB per 100 collars per ranch-day.
The VPS has 4 cores and ~6 GB free, shared with other apps.

## 3. What a visitor sees (PROPOSED)
1. On the live ranch, a button: **"Make your own ranch"**.
2. Pick a start: *Demo ranch* (30 mixed, NM), *Dry cows, NM summer*, *Yearlings (CPER)*, *Big rangeland*, or *Empty*
   (the presets in `sim/ranches/`). It's ready in seconds, running at 10x.
3. The same app as the live ranch (map, Fence, Alerts, Herd, More) plus a **Ranch** tab:
   - **Clock:** pause · 1x · 10x · 60x · (max while watching) and "skip ahead 1 day".
   - **Herd:** how many, mix of dry / pairs / yearlings, how well they respond.
   - **Pasture and weather:** size, troughs, shade, season, GPS quality, radio.
   - **Collars:** sound length, level, training mode, report interval (live, through the engine like a real owner).
   - **Trouble:** base station outage, collar resets, a bad GPS day.
   - **Reset** (same start or a new one) · **Delete**.
4. A banner says it's theirs, on this browser only, and how long it's kept.
5. The live ranch is always one tap away.

Which changes apply live and which need a reset:
| Live (no restart) | Needs a new start (reset with the new settings, history kept or cleared) |
|---|---|
| speed, pause, skip ahead · fences · collar settings · names · base outage on/off | herd size and mix · pasture · weather season · GPS and radio models · cow model knobs · firmware sim knobs |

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
- Login: the sandbox's browser id makes the visitor that sandbox's owner (collar settings allowed there); the live
  ranch keeps today's rules.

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

## 6. Browser id (#65)
- A random 128-bit id in a cookie (`HttpOnly`, `Secure`, `SameSite=Lax`, one year), made on "Make your own ranch".
- The database stores only its SHA-256, so a database leak can't be turned back into cookies.
- One browser, one sandbox (PROPOSED; several later if people want them).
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
| P4 | App: "Make your own ranch", the Ranch tab (generated from the knobs list), banner, back to live | a visitor on a phone can make, change, speed up and reset a ranch |
| P5 | Limits, retention jobs, load test on the VPS, docs | caps hold; disk and CPU inside the numbers in §7; PLAN.md and engine.md updated |
Rough size (INF): P1 M, P2 S-M, P3 M, P4 M, P5 S. Roughly two weeks of focused sessions.

## 11. Open questions (with the default until answered)
| Question | Default |
|---|---|
| Several sandboxes per browser? | one |
| Keep history on reset? | cleared |
| Show other people's sandboxes (a gallery)? | no |
| Sandbox lifetime and data kept | §7 numbers (Claude's placeholders, like the IP log's 30 days) |
| Max speed | 60x |
| Visitors on the live ranch: keep fence editing there, or make the live ranch watch-only once sandboxes exist? | keep editing |

## 12. Unknowns to measure before opening it
CPU per sandbox at 10x and 60x on the VPS · how the app's per-day counters and charts read at 60x · disk per sandbox
per ranch-day with the real cow model · start time from "Make your own ranch" to collars reporting · how many people
make sandboxes (visitor log after launch).
