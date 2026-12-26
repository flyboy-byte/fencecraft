# ROADMAP: the road, in order

Updated 2026-12-22 (#133: hardware is active; pulse board v1 in production). This file gives the order of phases; [PLAN.md](PLAN.md) gives what is
next inside them. Older roadmaps: [docs/history/](docs/history/).

## The idea
A virtual-fence collar for cattle you buy once (#70, #73, #8). The software half (collar firmware, base, engine, app)
runs today on a simulated ranch that doubles as test harness, business simulator and demo (#102). Hardware now plugs in
one part at a time, starting with the part that decides the whole project: the pulse board (#50, #117).

## Rules of the road
1. **The collar decides alone** and the pulse rules hold at every phase: AGENTS.md "Core design rules".
2. **The pulse module comes first** (#117). Other tracks continue but are not advanced for balance's sake.
3. **Hardware-shaped software.** Every simulated part has the real part's interface, so a real one replaces it.
4. **Order once, after reasoning** (#120): one board order done right beats several cheap ones.
5. **openpasture is a peer** (#103).

## The phases
| # | Phase | Done when | State (2026-12-11) |
|---|---|---|---|
| 0 | Software half: firmware core, engine, base agent, app, live demo with sandboxes | done | ✅ 2026-12-01 |
| 1 | One engine: the simulators as one world with collars, radio, bases and faults as parts | one checkpoint, one clock; drills survive restarts | E1-E4 done; tuning paused since 2026-12-04 |
| 2 | **Pulse board v1** (#50, #117, #120): order, bring-up on a Wio, measured against the go/no-go | it charges, fires and is measured; #50's criteria set by the owner | **now:** ordered 2026-12-15 |
| 3 | Collar as it will ship: firmware core + Wio L1 board layer under Zephyr (#51), on real boards | the same firmware runs on a Wio with GPS, radio and pulse | GPS and radio run on a Wio and a T096 (bench walk, 2026-12-25); the fence rules and the pulse have not run on a board |
| 4 | Real-world evidence: Wio tracker GPS/range/current, phone collar walks, ranchers see the demo | measured numbers replace the sim's assumptions; 3-5 rancher interviews | phone app released; nothing measured |
| 5 | Business in the engine: ranch-year reports (containment, battery, bases, support load, cost per head) | business-plan numbers come from runs | first cut (`tools/ranch_year.py`, `tools/bases_needed.py`) |
| 6 | Own herd → friends' ranches → small business | see scales | later |

Phases 3-5 run alongside phase 2 where they don't take effort from it.

## Scales, once hardware works
| Scale | What | Collar cost (inferred) |
|---|---|---|
| 1 Own herd | 10-50 head, one base | ~$102 at 5, before the pulse stage |
| 2 Friends | a handful of ranches, batches of ~50 | ~$74 + pulse stage |
| 3 Small business | tens of ranches, custom board, hosted service | ~$45-60 + pulse stage |
