# HANDOFF — open-pasture (replaced at each pause point, not appended)

Last updated 2026-11-26. Written at the end of a long scoping session, just before starting the simulator build.

## Verify first
```sh
cd ~/projects/open-pasture
git status            # expect: clean, on main, up to date with origin/main
git log --oneline -4  # 6d58136 "WIP simulator..." plus a handoff fix commit on top
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 23 tests, 0 failed
```

## Where things stand
- Scoping docs are done. **Simulator code is partly written** (see below).
- **Current plan (owner, decisions #49/#50):** ROADMAP.md Scale 0, two orders:
  1. **Build the whole simulator first and get it running well in the background** (owner's latest words: "focus on
     building the whole simulator completely and then get it running in the background and get it running good, then we'll
     look into designing the shock board"). Plan: `docs/simulator.md`.
  2. Then the pulse board: design through the pcb-design flow, order 1-2, bench test, **go/no-go on "works and
     profitable"**.
- Real hardware (power, GPS accuracy, range) only after both orders.

## The one thing in progress (updated 2026-11-26, paused mid-build)
Simulator build started. Done:
- `firmware/common`: codecs, AES-CCM (RFC 3610 vectors pass), geofence, cue state machine, pulse sequencer, collar app
  over a HAL, and the base-radio mode. Build: `cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build
  && firmware/build/op_tests` (23 tests pass).
- `firmware/sim`: libopsim.so with the sim HAL, pulse-board/power/radio models and a C ABI. It builds; not yet run end to end.
- Python: `pyproject.toml` (`pip install -e .` into `.venv`), `tools/opcodec`, `sim/opsim/{native,world,scenario}.py`.
Next: `sim/opsim/run.py` (runner + a built-in backend stand-in), a first 10-cow run, then base agent → engine → VPS.
Sim finding to carry into Order 2: the active dump and the FIRE interlock both key off the CHG node, so a charged cap
can't be held. Firmware tops it up and FIREs inside a narrow window after ARM stops. Proposed fix: give the dump its own
slower delay.

## Next steps, in order (docs/simulator.md §8)
1. `sim/opsim/run.py`: runner + built-in backend stand-in; first 10-cow run.
2. Tests for the collar app and base radio (`collar.cpp`, `base_radio.cpp` compile but have **no tests**).
3. Real base agent (`base/agent`) and engine (`server/engine`, FastAPI + Postgres/PostGIS) and a map. Only empty packages so far.
4. Fake owner through the API, 100 cows, then the long VPS run. Renode later.

## Behaviour added while coding, not yet in the specs or decisions.md (PROPOSED, Claude)
- ESCAPED clears only past zone width + 5 m inside, and the cue event is kept for 60 s of calm (stops a pulse loop).
- GPS fix interval shortens as the animal nears the zone; report slot is re-hashed every interval.
- Extra pulse limits in `limits.hpp`: charge wait of 1.5 s, idle-charged-cap fault, 15 % battery minimum for a pulse.

## Open questions, with the default being used
| Question | Default until the owner answers |
|---|---|
| Zephyr vs Arduino (#51, PROPOSED) | Write the firmware core framework-agnostic (plain C++17 + HAL interface), host build with CMake. The framework only matters for the board HAL, which comes later |
| Go/no-go criteria numbers (#50) | Claude's proposal in ROADMAP.md Order 2; owner to set them before boards arrive |
| Report interval | 10 min |
| Radio profile | SF8/BW250 in the sim; SF9/BW500 has the same airtime |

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
- **Missing:** Python packages fastapi, sqlalchemy, psycopg, numpy, shapely. Use a venv (`python3 -m venv .venv`), and
  keep `.venv/` gitignored (it already is).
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
