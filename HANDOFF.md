# HANDOFF — open-pasture (replaced at each pause point, not appended)

Last updated 2026-11-26. Simulator runs end to end, with a basic web page.

## Verify first
```sh
cd ~/projects/open-pasture
git status            # expect: clean, on main, up to date with origin/main
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 32 tests, 0 failed
.venv/bin/python -m opsim.run --cows 10 --days 1 --out runs/check    # ~1 min, exit 0 = no safety violations
.venv/bin/python -m pytest -q         # cow movement test, ~1 min
.venv/bin/python -m opsim.ui          # web page on http://127.0.0.1:8787 (see sim/README.md)
```

## Where things stand
- **Current plan (owner, decisions #49/#50):** ROADMAP.md Scale 0, two orders:
  1. **Build the whole simulator first and get it running well in the background** (owner: "focus on building the whole
     simulator completely and then get it running in the background and get it running good, then we'll look into
     designing the shock board"). Plan: `docs/simulator.md`. Owner also asked for **a basic UI for the sim** (done,
     first version) and for work to stay on the sim rather than drifting into other firmware.
  2. Then the pulse board: design through the pcb-design flow, order 1-2, bench test, **go/no-go on "works and
     profitable"**.
- Real hardware (power, GPS accuracy, range) only after both orders.

## Simulator state
Done: firmware core + collar app + base radio (32 host tests), `firmware/sim`, Python world, fake owner, safety
invariants, `opsim.run`, `opsim.ui`. `sim/opsim/backend.py` is a **stand-in** for the base agent and engine.

**Two modes (owner, #52):** fast, and `--live` (real time, 2 days). A live run named `live` (20 cows) was started
2026-11-26 about 19:18 local and ends about 2 days later unless the machine reboots; the page server runs on
127.0.0.1:8787. Check with `cat runs/live/status.json` (written each sim hour) or the page.

**Cow movement was wrong until late 2026-11-26** (73 % walking, ~56 km/day). Fixed: ~44/39/18 % rest/graze/walk,
~7 km/day (`tests/test_world.py`). Any result from before that is void.

**Cow model rebuilt 2026-11-26 from the owner's correction** (`docs/cow-model.md`, checked against studies): cows start
trained, stop on the sound then move off, just turn on a pulse, herd mates react to each other, a cow that's out
walks back to the herd unless far out. Calibration target: ~5 % of warnings end in a pulse (REP). Now 1.3 %.

**Movement strategy (#54):** owner wants strategies tested in the sim. `opsim.run --motion doppler|track`;
`opsim.compare` runs variants side by side; `--world NAME=VALUE` sweeps cow-model constants. First result in
docs/cow-model.md: the first track strategy is worse than doppler on every herd. Next: doppler + audio-only slow-creep.

**The sim's purpose (owner, 2026-11-26):** test the firmware and gather data; the cow model shouldn't be tuned toward
perfection. Raw data per run: `track.csv`, `pulses.csv`, `events.csv`.

Current results and the Codex audit status: **`docs/codex-response.md`** (all 3 Codex PRs merged 2026-11-26).

Bugs found by the sim or audit, fixed: false "uncommanded discharge" after an aborted pulse; capacitor overshoot latched
as over-voltage; GPS-bad flapping in and out of SAFE; low-battery flapping; a maximum-size fence never reached a collar;
base ACKed events it couldn't queue.

Open findings:
- **Battery:** 20 cows x 3 days used ~346 mAh/cow/day, nearly all GPS (on 58 % of the time; 99 % of samples when within
  45 m of a fence, 14 % beyond). 64 % of GPS-on samples were a near-fence cow under 0.05 m/s. How the collar processes movement is OPEN and deferred
  (owner, #54): don't push it. Claude's idea: relax 1 Hz near the fence while the accelerometer says still. The sim's accelerometer counts all grazing as
  motion, and whether a real one can tell grazing from walking needs data.
- Receiver counter state isn't saved on either side (audit finding 5, a real protocol bug).
- Base ACKs before the Pi has stored the event (finding 4).
- ~8 % of pulses landed while the cow had truly turned back (GPS heading error).
- Base radio tables are far too big for an nRF52840.

## Next steps (Claude's suggested order, 2026-11-26; owner picks)
Behaviour (docs/cow-model.md, docs/movement-strategies.md):
1. ~~Group behaviour~~ DONE 2026-11-27 (rhythm, leaders, group water trips, shade; tests/test_world.py vs studies).
2. ~~Fence changes and relearning~~ DONE 2026-11-27 (--plan, page fence editing, relearn metric).
3. Check against real cattle GPS tracks (summary stats done; raw public datasets and the owner's GPX walks not yet).
4. More strategies: doppler + audio-only creep; settings sweeps (audio length, zone width, strip size); 3+ seeds.
Pipeline:
5. Real base agent + engine (FastAPI + Postgres/PostGIS) + ranch map replacing the stand-in; fake owner through the API.
6. VPS run; TWA later (#53).
Firmware/protocol leftovers: events with unknown time/position (audit 13), fence round-trip fixtures (14), trial
checklist (11). Renode later.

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
- `.venv` (gitignored) has the Python packages; the project is installed editable. Don't rebuild `firmware/build` while
  a run is using `libopsim.so`. Screenshots: Playwright in `~/projects/disc-tracker/node_modules` + system Chrome.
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
