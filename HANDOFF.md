# HANDOFF — open-pasture (replaced at each pause point, not appended)

Last updated 2026-11-27, at a pause before compacting. Simulator built and running; app/backend scoped only.

## Verify first
```sh
cd ~/projects/open-pasture
git status && git log --oneline -3   # clean, main = origin/main
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 37 tests, 0 failed
.venv/bin/python -m pytest -q        # herd behaviour vs published studies, ~2 min, 1 passed
.venv/bin/python -m opsim.ui         # sim page on http://127.0.0.1:8787 (sim/README.md)
```
A live run (`runs/live`, 30 cows, real time, fixed fence, started 2026-11-27) may still be going; `cat runs/live/status.json`.
`runs/` is gitignored.

## The owner's plan (in order; nothing locked)
1. Simulator decent (done enough, see below). 2. **Real ranch app + backend, driven by the sim** (scoped:
`docs/app-backend-scope.md`; owner said scope, **don't build** yet). 3. Leave it running on its own on the VPS (maybe the
Pi, "prob the vps"). 4. Then the pulse board: design, order 1-2, bench, go/no-go on "works and profitable" (#50).
Owner also wants: a sim he can leave running himself, fence experiments (shapes, sizes, edits, watch relearning), and
decisions made from comparing settings in the sim.

## What exists (where to look)
| Area | State | Read |
|---|---|---|
| Firmware core + collar app + base radio | 37 host tests. Restart/replay recovery, Pi-confirmed alert ACKs, alerts survive resets, base fits an nRF52840 | `firmware/`, docs/codex-response.md |
| Simulator | Fast and live modes, web page (map, pause/speed, start runs, fence edits, relearn chart), fence plans, scenarios (outage, reboots, poor herd), raw CSV data, side-by-side comparisons | sim/README.md |
| Cow model | Trained cows stop on the sound, turn on a pulse, react to herd mates, remember warning spots, walk back unless far out; herd rhythm, leaders, group water trips, shade | docs/cow-model.md (owner's answers + study evidence) |
| Movement strategy (#54, OPEN) | doppler (current) beat the first track strategy on every herd; info only | docs/movement-strategies.md |
| Codex PRs #1-#3 | Merged 2026-11-26; every finding tracked | docs/codex-audit.md, docs/codex-response.md |
| App / base agent / engine | **Scoped, not built** | docs/app-backend-scope.md |

## Open findings (not fixed)
- Battery: ~350 mAh/cow/day in the sim, nearly all GPS near the fence. Tied to #54 (owner: figure out later).
- Pulses per warning ~0.6-4 % vs ~5 % in studies; most cue-response numbers are guesses.
- Grazing cows can creep across the line unwarned under doppler (small: under 1 min/cow/day in the sim).
- Events with no time/position (audit 13); fence round-trip fixtures (14); trial checklist (11).
- Raw cattle GPS tracks not yet compared (only published daily figures); owner's GPX walks would help.

## Behaviour added while coding (PROPOSED, Claude; not in the specs or decisions.md)
- ESCAPED clears only past zone width + 5 m inside; the cue event is kept for 60 s of calm.
- GPS fix interval shortens near the zone; report slot re-hashed every interval.
- Pulse limits in `limits.hpp`: 1.5 s charge wait, idle-charged-cap fault, 15 % battery minimum, overshoot may drain 600 ms.
- Low-battery SAFE has hysteresis (enter <10 %, leave ≥13 %). GPS-bad clears only on a new good fix.
- Collar saves the last base counter and its unsent alerts to flash; event numbers start from the boot frame counter.
- Base radio: ACKs an event only after the Pi confirms it stored it; USB_RESTORE gives back counters after a restart.
- Track movement strategy exists in firmware as an option (`motion_mode`), default off.

## Open questions, with the default being used
| Question | Default |
|---|---|
| Zephyr vs Arduino (#51, PROPOSED) | Framework-agnostic core, CMake host build |
| Go/no-go criteria (#50) | Claude's proposal in ROADMAP.md Order 2; owner sets them before boards arrive |
| Report interval / radio | 10 min / SF8 BW250 |
| App/backend questions | Defaults in docs/app-backend-scope.md |

## Facts a cold session would otherwise re-derive
- **Decision log has no locks.** Statuses: CHOSEN (owner), LEANING (owner), PROPOSED (Claude), OPEN, PARKED; every row has
  a Why. Never cite a proposal or a leaning as the owner's choice. Never invent his reason.
- Pulse board proposal: 250 V max with an independent 265 V cutoff, LT3750 charger, BT151D SCR, SMD electrolytic (10 µF
  cattle / 6.8 µF sheep), ARM = square wave via a charge pump, FIRE = AC-coupled one-shot, an interlock, an active dump
  (`hardware/stimulus/DESIGN.md`). Owner *leans hard* toward SCR + cap with that trigger (#43).
- Backend proposal: one Python engine, Postgres + PostGIS, no TimescaleDB, no MQTT, must run fast on a Pi 4
  (`docs/backend-engine.md`). Ranch side is outbound-only, because Starlink can't port-forward (#45).
- Cost: ~$102 per collar at 5, ~$74 at ~50; owner target ~$100 (#47).
- Owner bench: multimeter + iron only. No scope, no bench supply (pcb-design owner profile).

## Tool notes (checked 2026-11-26 on this machine)
- Available: g++ 16, clang++, cmake, ninja, python 3.14, docker (running), PlatformIO (`~/.local/bin/pio`), psql. 12 cores,
  14 GB RAM.
- `.venv` (gitignored) has the Python packages; the project is installed editable. Each sim run loads its own copy of
  libopsim.so, so rebuilding is safe. Screenshots: Playwright in `~/projects/disc-tracker/node_modules` + system Chrome.
- On the VPS: the official postgis image is amd64, so it works there. Root/Docker work needs the owner to run `vps-sudo`
  first.
- The `pcbparts` MCP works for JLC part lookups. Its parametric query parser misreads free text: search by exact part
  number or by subcategory + spec filters.

## Do not re-raise
- Collars on lambs; a collar mass "decision"; species-over-the-air (all called pointless by the owner).
- Heltec as the owner's pick (it never was).
- The box/enclosure and collar layout (deferred: "a long ways from now").
- Regulations work (parked), the collaborator (handled).
- Where the server runs (owner: either Pi or server, doesn't matter; the stack must run on both).
- Scale 4 and big-picture business planning (owner: "thinking too big"; the roadmap is Scales 0-3).
- The sim's cows are assumed trained (owner); they don't bolt or trot (owner).
