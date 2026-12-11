> **Archived 2026-12-11** (docs simplification, owner). A verbatim snapshot: engineering evidence and reasoning as written then. Links inside are as they were. Not current: read the live file instead.

# ROADMAP: the road, in order

Last updated 2026-12-04 (#102; plan redone around audits and UI). **Read this first, then [PLAN.md](PLAN.md)** (where we are on the road, the next steps
of the current phase, open items). This file says *the order of the phases*; PLAN says *what's next inside the current
one*. Everything older is in [docs/history/](docs/history/).

## The idea (owner, 2026-12-01, #102)
Fencecraft is a virtual-fence collar for cattle you buy once (#70, #73, #8). There is no money for hardware yet, so the
work goes into **one ranch engine** that is three things at once:
- a **test harness**: the real collar firmware, the base, the engine and the app run in it, with pass/fail scenarios;
- a **business simulator**: a ranch-year in the engine answers what hardware money would otherwise buy: battery life,
  radio coverage, collar failures, support load, welfare numbers, cost per head;
- a **demo and portfolio**: the same engine is the public ranch and the visitor sandboxes, impressive enough to show.

When the money comes, real parts plug into the same engine one at a time (a Wio Tracker L1 first, #101), so nothing
built now is thrown away.

## Rules of the road
1. **The engine serves the collar and the business.** Cows are good enough when collar and business numbers can be
   trusted (scoreboard 72/81 today). Cow work happens only when a collar or business test needs it (#102).
2. **One engine, three faces.** Harness, business sim and demo share the same code and world; no separate demo build.
3. **Hardware-shaped.** Every simulated part has the real part's interface (the Wio L1's GPS, radio, buzzer, battery),
   so a real one can replace it.
4. **The collar decides alone.** Fence logic on the collar, pulse never sent over the air, hard limits in firmware,
   cows choose their own way (#97). Unchanged at every phase.
5. **openpasture is a peer** (#103). Room for both of us; their code may be better in places, and later we may
   contribute to theirs or use theirs.
6. **Rooms, and docs stay linear.** The repo is in rooms (collar, base, engine, app, sim, pulse board, deploy), each
   with its code, its own `docs/` and a README in one shape; the sim room runs them all together. Read ROADMAP → PLAN →
   the room. A new doc goes in its room; a superseded one moves to docs/history/.
7. **Do, don't just record.** Direction lives here in one line per idea; work sessions ship code. No new direction doc
   unless the owner changes the road.

## The phases
| # | Phase | What it delivers | Done when | State |
|---|---|---|---|---|
| 0 | **Software half** | Collar firmware core (C++ tests), engine, base agent, ranch app with paddocks, rotations, moves, alerts and history; simulated ranch live at ranch.flyboybyte.com with sandboxes; cows fitted to USDA steer collars (72/81) | done | ✅ 2026-11-26 → 12-01 ([what shipped](docs/history/plan-to-2026-12-01.md)) |
| 1 | **One engine** | The two simulators become one world with collars, radio, bases and faults as parts; the viewer, sandboxes, live ranch and trials all run it ([ranch-engine.md](sim/docs/ranch-engine.md) E1-E4). E1-E4 done; now finishing the work queue in PLAN §3 (moves, cows, protocol gaps, ranch manager) | one checkpoint, one clock; a viewer shows collars; drills survive restarts | E1-E4 done; **now: audits and UI** (PLAN §3, redone 2026-12-04); engine work paused |
| 2 | **The collar as it will ship** | Firmware split into core + board layer for the Wio L1 (#101) with a simulated board under it; the firmware's own GPS/sleep power policy instead of the sim's; Renode running the real nRF52840 binary (E6) | the same firmware, board layer and all, runs in the engine; power comes from the firmware's policy | **started 2026-12-04**: Zephyr chosen (#51); the core plus a Wio L1 board layer builds (`firmware/collar`); GPS power already from the firmware's policy. Next: Renode |
| 3 | **The business in the engine** | Ranch-year runs: a scenario (ranch, herd, season, faults) gives a report: containment and pulses per head, battery margin by season, bases needed for the land, collar faults and alerts per week (support load), cost per head per year against the market | the numbers in the [business plan](docs/business/business-plan.md) come from engine runs, not guesses | **first cut 2026-12-04**: `tools/ranch_year.py`, a year from four season samples (cues, pulses, containment, battery by season, radio loss); **2026-12-04 later:** bases needed (`tools/bases_needed.py`, also a line in the report) and a faulted run per season (`--faults`); support load from alerts and cost per head not yet |
| 4 | **Show it** | Demo and portfolio polish; the link to ranchers (the Monil family first) with four questions (G1); a write-up; something useful offered to openpasture (e.g. our herd driving their collar protocol) | 5+ interviews, 2+ pilot ranches willing | any time; best after 3 |
| 5 | **Hardware, when there's money** | Wio L1 boards in the engine over USB (E5), bench T1-T7, the pulse board on perfboard and measured (#50, the go/no-go), then a herd (T8-T9) | one collar works end to end; pulse board passes #50 | paused (#58) |
| 6 | **Scales 1-3** | Own herd → friends' ranches (~$74 a collar at 50) → a small business with a hosted service | see below | later |

**Parked for later (#105):** a growth order and practices copied from PX4, ArduPilot and Zephyr (one command, scenario
tests, tests on every push, real board last): [engine-process research](docs/research/engine-process-2026-12-01.md).

## What each phase keeps from today
- **Phase 1** reuses `opsim.simulation` (world, cows, fences, gates, checkpoints) and `opsim.run` (firmware, radio,
  base, faults): the work is joining them, not rewriting either.
- **Phase 2** reuses the firmware core as is; `firmware/sim` becomes the simulated board.
- **Phase 3** reuses the fleet tools (`tools/fleet.py`, hourly logs), the scoreboard and `tools/battery_budget.py`.
- **Phase 4** reuses the live ranch, sandboxes and the audits.

## Scales, once hardware exists (from the [older roadmap](docs/history/roadmap-to-2026-12-01.md))
| Scale | What it is | Collar cost |
|---|---|---|
| 0 Bench | Boards on the desk, pulse perfboard, bench tests | ~$102 each at 5 (INF) |
| 1 Own herd | 10-50 head, one base | same |
| 2 Friends | a handful of ranches, batches of ~50, one engine for all | ~$74 (INF) |
| 3 Small business | tens of ranches, merged custom board, hosted service, support | ~$45-60 at a few hundred (INF) |
The pulse board is the hardest part and the gate for all of it (#50).
