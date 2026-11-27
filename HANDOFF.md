# HANDOFF — open-pasture (replaced at each pause point, not appended)

Last updated 2026-11-27, at a pause before compacting. Simulator, base agent, engine and ranch app built and working
together. Not deployed. **Next: complete the simulator (owner, #56).**

## Verify first
```sh
cd ~/projects/open-pasture
git status && git log --oneline -3   # clean, main = origin/main
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 39 tests, 0 failed
.venv/bin/python -m pytest -q        # 16 passed, ~5 min (needs docker, or OP_TEST_DB)
```
Run the app against the sim: `tools/local-ranch.sh up` (http://127.0.0.1:8800, password in runs/ranch/password). Sim-only page: `.venv/bin/python -m opsim.ui` (:8787).
An older stand-in live run (`runs/live`) and its page may still be running (`pgrep -af opsim`); `runs/` is gitignored.

## The owner's plan (in order; nothing locked)
1. ~~Simulator decent~~. ~~Real ranch app + backend, driven by the sim~~ (built, #55).
2. **Complete the simulator** (owner, 2026-11-27, #56: "we're going to complete the simulator first"): now.
3. Leave it running on its own on the VPS (maybe the Pi, "prob the vps").
4. Pulse board: requirements, design, order 1-2, bench, go/no-go on "works and profitable" (#50).

His earlier words on what the sim is for: "accurate and useful cattle on ranch simulator, something I could let run
myself for a time"; tweak the border, shapes and sizes and watch cows relearn; "an engine that we can actually make some
decisions from"; "the sim's purpose is to test the firmware, and gathering data, we can't program perfect cows".

## Next: what "complete" could cover (PROPOSED, Claude; he hasn't defined it or seen this list)
Show him this in a few lines, then start from the top unless he changes it.

| # | Piece | Where it stands | Done when |
|---|---|---|---|
| S1 | Long unattended ranch run through the real app | 10-30 cows for hours; 100 only with the stand-in | 100 cows for days: no crash, no false alerts, memory and disk growth measured |
| S2 | Cow realism | Pulses per warning 0.6-4 % vs ~5 % in studies; cue-response numbers are guesses; only published daily figures compared | Checked against raw cattle GPS tracks (open sets; his GPX walks would help) and tuned openly (docs/cow-model.md) |
| S3 | Decision reports | `opsim.compare` compares settings; no summary over seeds for audio length, zone width, level, training, strip size, report interval; docs/cow-model.md §7 lists what a run should report | One command gives a readable answer with the spread across seeds |
| S4 | Movement (#54, his to decide) | doppler beat the first track rule; "audio-only for slow creep" not built; battery ~350 mAh/cow/day, nearly all GPS near the fence | Strategies compared and written up in docs/movement-strategies.md; nothing locked |
| S5 | Faults and awkward cases | Outage, base restart, collar resets built; pulse-board faults exist in the library but have no command-line option; no terrain or weather | Each fault runnable from the command line, safety rules still hold |
| S6 | Seeing truth next to the app | `opsim.ui --runs runs/ranch` should show the local ranch's truth (not tried); the two pages are separate | He can compare where cows are with what the app says |

Not in it unless he says: Renode (needs the board framework, #51), the VPS long run (step 3).

## What exists
| Area | State | Read |
|---|---|---|
| Firmware core, collar app, base radio | 39 host tests | firmware/, docs/codex-response.md |
| Simulator | Fast/live, web page, fence plans, scenarios, `--base-port` ranch mode, `--resume` | sim/README.md, docs/cow-model.md |
| Base agent, engine, ranch app, alerts | Built; chain test kills the agent and reboots the radio | docs/engine.md |
| Deploy | Compose + nginx example + env/backup scripts; laptop only | deploy/README.md |
| TWA (#53) | Not started (needs the public https address) | |
| Movement strategy (#54, OPEN) | doppler beat the first track strategy | docs/movement-strategies.md |

## For the VPS step, later
Deploy per deploy/README.md. Needs from the owner: `vps-sudo`, and a hostname. The box runs nginx with other apps (read
`~/projects/extraction/docs/flyboybyte-vps-architecture.md` first); the Compose engine binds 127.0.0.1:8790. Not
checked: whether Docker is installed there, its free memory and disk.

## Running on the laptop now (2026-11-27)
The local ranch (`tools/local-ranch.sh status`, app on :8800, pasture on rangeland at 34.30,-104.95) and an older
stand-in run (`runs/live` with `opsim.ui` on :8787). A reboot stops both.

## Pulse board (waits)
Stage 0/1: `hardware/stimulus/STATE.md`; design is Claude's proposal, no schematic, requirements unanswered. His to
decide then: how to measure the output (meter only on his bench), perfboard first or straight to an ordered board
(#48 leaning vs the roadmap), go/no-go criteria (#50).

## Open findings (not fixed)
- Battery ~350 mAh/cow/day in the sim, nearly all GPS near the fence (#54).
- Pulses per warning ~0.6-4 % vs ~5 % in studies; most cue-response numbers are guesses.
- Grazing cows can creep across the line unwarned under doppler (under 1 min/cow/day).
- Events with no time/position (audit 13); trial checklist (audit 11).
- Raw cattle GPS tracks not compared; owner's GPX walks would help.
- Engine: P1 load target has little room on the laptop (p99 47 of 50 ms); 31-day per-animal stats take 2.4 s; no data
  retention; one herd only; collar warning counter caps at 255/day. Full list: docs/engine.md "Known gaps".
- Agent restore after a radio restart assumes under 512 downlinks went unreported (`FC_MARGIN`).

## Behaviour added while coding (PROPOSED, Claude)
Firmware: see the earlier list in git history of this file, still true: ESCAPED clears past zone + 5 m inside; 1.5 s
charge wait; low-battery and GPS-bad hysteresis; collar keeps base counter and unsent alerts; base ACKs after the Pi
stores (now also a late confirmation, next window); track strategy optional. Backend: alert list and thresholds,
fence-width and warning rules, "running fence first" delivery, one password + one agent token (docs/engine.md).

## Open questions, with the default being used
| Question | Default |
|---|---|
| Zephyr vs Arduino (#51) | Framework-agnostic core |
| Go/no-go criteria (#50) | Claude's proposal in ROADMAP.md Order 2 |
| Report interval / radio | 10 min / SF8 BW250 |
| Who logs in / map background | One owner password / USGS aerial, OpenStreetMap as a choice |
| VPS hostname | None chosen: ask at deploy |

## Facts a cold session would otherwise re-derive
- Decision statuses: CHOSEN, LEANING (owner), PROPOSED (Claude), OPEN, PARKED; every row has a Why. Never cite a proposal
  as the owner's choice; never invent his reason.
- Pulse board proposal: `hardware/stimulus/DESIGN.md`; owner leans SCR + cap with that trigger (#43). Bench: multimeter
  and iron only. Cost ~$102 per collar at 5 (#47).
- Laptop 2026-11-27: kernel updated without a reboot (running 7.3.5, installed 7.3.6), so Docker port publishing and
  container name lookup fail. Use `--network host` until a reboot. PostGIS isn't installed natively: use the image from
  deploy/db.Dockerfile.
- Foreground `sleep` is blocked in Claude Code: poll from inside a script. `pkill -f` with a pattern from the same
  command line kills the shell.
- Screenshots: Playwright from `~/projects/disc-tracker/node_modules` + system Chrome. A large box-shadow over the map
  canvas blanked the map in headless Chrome: the sheet uses a border.
- The `pcbparts` MCP: search by exact part number or subcategory + spec filters.

## Do not re-raise
Lambs; collar mass; species over the air; Heltec as the owner's pick; enclosure/collar layout; regulations; the
collaborator; where the server runs; anything past Scale 3. Sim cows are trained and don't bolt or trot (owner).
