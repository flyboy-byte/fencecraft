# AGENTS.md — start here (any model, any session)

Authoritative for all agents (Claude, Codex, others). `CLAUDE.md` imports this file; edit here, not there.

## In 60 seconds (current truths, 2026-12-05)
- **What:** Fencecraft, an open-source virtual-fence GPS collar for **cattle** you buy once (self-host free; paid service optional, #8), a LoRa
  base on a Raspberry Pi, a self-hostable engine and a phone app. Owner: Logan (flyboy-byte). Public repo, GPL-3.0-or-later:
  anything pushed is published. (Code paths still say open-pasture; the product is Fencecraft.)
- **Built (software only):** collar firmware core (C++, 62 tests; builds for the Wio L1 under Zephyr, never run on a board), base agent, engine, ranch app with paddocks,
  rotations, moves, alerts and history, and a simulated ranch that runs all of it. Live: https://ranch.flyboybyte.com,
  private sandboxes at `/mine`. Live release: [PLAN.md](PLAN.md).
- **Not built:** any hardware. Board chosen (Seeed Wio Tracker L1, #101), none bought. Pulse board on paper only; it is
  the project's go/no-go (#50). **No rancher has tried it** (one
  second-hand conversation, a Gallagher user).
- **Where we are:** [ROADMAP.md](ROADMAP.md) Phase 1 (one engine, #102) has its engine pieces built; since 2026-12-04 the
  work is **audits and UI** and engine tuning is paused (owner). Where it stands and what's next: [PLAN.md](PLAN.md), the one state file (2026-12-07).
- **Repo shape:** rooms (`firmware/` collar, `base/`, `server/` engine, `app/`, `sim/`, `hardware/` pulse board,
  `deploy/`), each with its code, its own `docs/` and a README in one shape. Website: `site/` (GitHub Pages,
  https://flyboy-byte.github.io/fencecraft/, rebuilt by `.github/workflows/pages.yml` on push). Cross-room docs only in `docs/`.
- **How it works, in tables:** [docs/manual.md](docs/manual.md) (collar states, pulse rules, fences, moves, alerts, drills).
- **Decisions:** only the short "Live now" list at the top of [docs/decisions.md](docs/decisions.md) steers work. The
  other ~90 rows are history: the why behind something built, or replaced. Don't act on an old row without checking.
- **Ignore unless asked:** `docs/history/` (old plans, roadmaps, background), old audits in `docs/audits/` (dated
  snapshots), the older cow plans in `sim/docs/` (on hold under #102).

## How to work here
- To release: `tools/release.sh "what changed"` (checks HEAD in a clean worktree, then deploys; `--check-only` to skip
  the deploy). Deploy only when the owner asks.
- Build, commit straight to `main`, no PRs; deploy with `tools/release.sh` (above), which runs `tools/check.sh` for that commit and then
  `deploy/vps/ship.sh` (#99, F26). **Testing rule (owner, 2026-12-04): reason first, test last.** While building, run at most the one test file you touched, and only when you can say what result would change your next step. No suite runs, trials or sims mid-work. A failure in code you did not touch is not your task: one line in PLAN §4b, move on. The full `tools/check.sh` runs once, before a deploy the owner asked for.
- **Do, don't just record.** New direction is one line in ROADMAP.md or a decisions row, never a new direction doc.
  Sessions ship code.
- **Claude skills in this repo** (`.claude/skills/`): `where-are-we` (start of a session), `cold-read` (a fresh agent tests the docs), `docs-pass` (organise docs without breaking things), `design-review` (walk the owner through the design, one subsystem at a time; leanings, not rulings).
- **Outside audits (Codex, other models):** follow [docs/audits/README.md](docs/audits/README.md) (kinds of review, evidence and
  severity tags, [TEMPLATE.md](docs/audits/TEMPLATE.md), triage). Findings are proposals; don't rewrite decisions, ROADMAP or PLAN; the owner
  picks what to act on. Contributing (both lanes): [CONTRIBUTING.md](CONTRIBUTING.md).

- **Three agents work here (Claude, Codex, ChatGPT) plus the owner:** lanes, how work arrives and starter tasks for Codex are in
  [docs/agent-roles.md](docs/agent-roles.md) (PROPOSED, 2026-12-10). Two agents never edit one room's files at once; check `gh pr list` first.

## Where state lives (keep these current; a stale one is a bug)
| When this happens | Update |
|---|---|
| Anything ships, breaks, is found or decided | `PLAN.md`, the one state file (2026-12-07, owner): no other plan, handoff or open list |
| A decision is made or changes | also a `docs/decisions.md` row with status and Why; `SPEC.md` if it changes the system |
| A session pauses | `PLAN.md` "Last session", and offer the paste-back |
| A new doc | in its room's `docs/`, with a row in that room's README (cross-room docs: `docs/README.md`) |
| Live demo changes (deploy, restart, settings) | `PLAN.md` and the VPS's `~/security/hardening-log.md` for box-level changes |
| Owner feedback from ranchers | `docs/interviews/` (no names unless they agree) |
**Questions for the owner go through the question tool** (2-4 options, recommended first), never as a list in a reply or a doc.
Test counts, scores and dates quoted in these files must match the code; check before writing them.

## Read first (#80)
2. `ROADMAP.md`: the road, phase by phase, and the rules of the road (#102)
3. `PLAN.md`: where we are, what's next in order, and where the last session stopped
4. `SPEC.md`: one-page system spec (source of truth)
5. `docs/decisions.md`: the "Live now" list first; the rest is the why behind past choices. Nothing is locked

## Then read only your room
The repo is in rooms (#102): each room folder has its code, its `docs/` and a README in one shape (what it is · run it ·
pieces · talks to · state · docs). Index of rooms and cross-room docs: `docs/README.md`.
| Working on | Room |
|---|---|
| Simulator, cows, the one engine | `sim/` (start: `sim/docs/ranch-engine.md`) |
| Collar firmware, protocol, power, board | `firmware/` |
| Engine, API, sandboxes | `server/` |
| Ranch app | `app/` |
| Base agent | `base/` |
| Pulse board (paused) | `hardware/` |
| Enclosure, electrode, image or CAD ideas (agents with those tools) | `hardware/docs/enclosure-handoff.md` |
| Deploy, live demo | `deploy/` (`deploy/vps/README.md`) |
| Business, competitors, research | `docs/business/`, `docs/research/` (openpasture is a peer, #103) |

Outdated, don't build from these: `docs/history/background/` (predates #22, Meshtastic content), `docs/history/original-scope.md`,
`firmware/docs/phase1-bench-plan.md` (superseded in part; the Heltec kit there is a Claude option, not the owner's pick).

## Core design rules (current; changing one needs the owner and a dated why in decisions.md)
- **Fence logic runs on the collar.** The radio is never in the cue loop.
- **The pulse is never commanded over the air.** Air can only change fences/settings within hard limits.
- **Hard limits are compile-time constants** (pulse per event/day, min interval, level ceiling per species). Never make them OTA-settable.
- **Pulse only after full audio escalation, only while heading outward.** Escape state after 3 zones; an escaped animal heading further away is guided home with the same sound-then-pulse, the warnings remembered across her turns: after 2 warned turns away, the next is a 3 s beep then the pulse (#112, owner 2026-12-07). The way-home pulse is the one exception to a full rising tone. Safe state on fault, low battery, bad GPS or no valid fence.
- **Stimulus has a hardware energy cap** firmware cannot exceed. Stay far below IEC 60335-2-76 limits (5 J / 1 Hz / 10 ms); targets ~0.34 J sheep; cattle 1 J stored (#113, owner 2026-12-08), capacitors swapped from there; must be measured.
- **No dog-collar 433 MHz triggering.** Purpose-built large-animal stimulus stage.
- **Cows choose their own movement** (#97, owner, 2026-11-30). A virtual-fence move changes the enclosure and collar cues, never cow destinations or attraction toward the requested paddock.
- **Reuse first** (decision #29): check `docs/research/prior-art-github.md` and reuse/integrate where licenses allow. Watch license compatibility (AGPL/GPL/CC-NC code can't be pasted in casually).
- **Own firmware, not Meshtastic** (decision #22). Meshtastic docs in the repo are background only.

## Current tech baseline (status of each in decisions.md)
- Firmware: C++17, no heap after boot, framework-agnostic core over a HAL; host build and tests with CMake (`cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests`). Board framework: Zephyr (#51, owner 2026-12-04); board build `tools/build_collar.sh` → `firmware/collar`. Board OPEN: candidates in firmware/docs/hardware-options.md (nRF52840 boards such as the Seeed Wio Tracker L1 / RAK4631; ESP32-S3 Heltec/LilyGO as cheap bench options).
- Radio: US 915 MHz SX1262, star + max 1-2 repeater hops, GPS-time-slotted uplinks, 500 kHz (FCC single-channel case): SF9/BW500 default, SF8/BW500 tried at the range test (owner, 2026-12-08); a build setting.
- Base: Raspberry Pi 4/5, base-radio board on USB serial (COBS + CRC16), store-and-forward, home internet / Starlink / LTE.
- Backend (PROPOSED by Claude): one Python engine (serial ingest + FastAPI + jobs), PostgreSQL + PostGIS (no TimescaleDB), PWA map app, Docker Compose; must run fast on a Pi 4 (server/docs/backend-engine.md).
- Region: Texas and New Mexico, mainly the Texas panhandle south toward Midland (#16). Regulations PARKED while personal/friends only.

## Repo layout
Built: `firmware/common` + `firmware/sim` (CMake), `sim/opsim`, `base/agent`, `server/engine`, `app/web`, `deploy/`, `tools/`, `tests/` (Python, `pip install -e '.[dev]'` in `.venv`, `pytest`; engine tests start a Postgres container). No board support yet. Shape:
```
firmware/common   shared host-testable logic (codecs, crypto, geofence, state machine, log records)
firmware/boards   HAL per board
firmware/sim      simulated HAL + libopsim (built)
firmware/collar   the core on the Wio Tracker L1 under Zephyr (#51); built, not run on hardware yet
sim/              herd simulator (Python) and its web page (built)
base/             base agent (built)
server/           engine: ingest, DB, API, fences, alerts (built)
app/              ranch PWA (built)
deploy/           Docker Compose
site/             GitHub Pages website (manual built from docs/manual.md by tools/build_site.py)
hardware/         collar, stimulus, base
tools/            airtime calc, provisioning, log decoders
docs/             cross-room only: decisions, business, research, audits, history (index: docs/README.md). Each room keeps its own docs/
```

## Working with the owner
- Keep answers short and direct; owner often works from a phone.
- Don't ask about the collaborator (handled). Don't push regulations work.
- Budget-sensitive: prefer the cheapest viable option.
- Owner writes firmware with Claude's help.
- Keep the project well documented, so a later, more capable model can come through and audit and fix it (owner,
  2026-11-30): what was built, why, what was assumed, what was not tested.
- On resume, check open pull requests (`gh pr list`): another model may have filed an audit. On 2026-11-30 the owner
  had to ask whether one had been seen. Treat its findings as input to check against the code.
- **Provenance:** nothing is locked. Owner choices are CHOSEN (owner), his ideas LEANING (owner), Claude's suggestions PROPOSED (Claude). Never cite a proposal or a leaning as the owner's choice; if the owner says otherwise now, he wins and the row changes.
- **Every decision says why.** New or changed rows in `docs/decisions.md` carry a Why: the owner's words, or *(inferred)* / *not recorded*. Never invent the owner's reason.
- Don't ask questions with obvious answers (e.g. collars on lambs). Ask only when the answer changes what gets built.
- When a decision changes: update its `docs/decisions.md` row (and "Live now"), and `SPEC.md` if the system changes. IDEAS.md was retired 2026-12-01 (archived in `docs/history/`).
- Commit style: short imperative subject.

## Open items
[PLAN.md](PLAN.md) "Next" and "Later". The old full list (owner's M1-M2 at its top): [docs/history/open-items-to-2026-12-07.md](docs/history/open-items-to-2026-12-07.md). Older detail behind
older rows. Older plans and roadmaps: `docs/history/`.
