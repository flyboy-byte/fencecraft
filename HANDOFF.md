# HANDOFF — Fencecraft

Written 2026-12-01, late. Live is `62d29df` (four services active). `main` is ahead only by docs, the guided-move v5
commit (`f0c7fbd`, **not deployed on purpose**: it didn't help, see sim/docs/guided-move.md) and the doc merge.

**Read [ROADMAP.md](ROADMAP.md) first** (the road, rewritten today, #102), then [PLAN.md](PLAN.md) (where we are,
Phase 1 steps, open items). The old PLAN and ROADMAP are whole in `docs/history/`.

## Direction (owner, 2026-12-01, #102, #103)
- **One ranch engine** = test harness + business simulator + demo/portfolio, same code. No hardware money, so test
  the collar and the business in the engine; real parts plug in later (Wio Tracker L1 chosen, #101).
- **Don't perfect the cows** past what the collar and the business need (72/81 is enough unless a test says otherwise).
- **Rooms:** the repo is in rooms (firmware=collar, base, server=engine, app, sim, hardware=pulse board, deploy), each
  with its code, `docs/` and a README in one shape (index: docs/README.md). Code folders kept their names (owner picked
  docs-only move, 2026-12-01). Python tests are still all in `tests/`.
- **Do, don't just record:** no new direction docs; ship code.
- **openpasture is a peer** (#103): room for both (different region, different approach); later we may contribute to
  theirs or use their code where it's better, and should stay aware theirs may be better.

## Next (PLAN §3, Phase 1)
1. **E1**: `opsim.run.Runner` holds an `opsim.simulation.Simulation` instead of its own world (design:
   sim/docs/ranch-engine.md). The sandbox worker and the live ranch use Runner; the viewer and scoreboard use
   Simulation. Start by listing what Runner's world does that Simulation lacks (land boundary from the engine,
   troughs from map marks, fake owner, drills, checkpoint in `state.py`).
2. Guided move, merged trend design (sim/docs/guided-move.md, "Merged design"), trial before shipping.
3. E2-E4 after E1.

## Done 2026-12-01 (this session)
Monil-rancher audit (docs/audits/monil-rancher-audit-2026-12-01.md) and fixes (rotation won't enter a dry paddock;
"learned the fence" = pulses ≤ 10 % of the week's warnings: live 23 learned / 7 learning, was 5 / 25); battery estimate
(firmware/docs/battery-estimate.md, tools/battery_budget.py); board #101; business plan; where-it-stands; openpasture
comparison (their sim read in source); ranch-engine design; docs merged (#102).

## Known
- `test_fence_delivery_pipeline` flakes under heavy CPU. Full suite last run: 204 passed, 8 skipped (before the learned
  rule and v5 commits; engine tests 25/25 after).
- Read the pytest summary before `ship.sh`. Each deploy restarts sandbox collars: batch.
- Sandbox creation from the laptop works (5 a day per address).

## Housekeeping
VPS DB dumps hold visitor IPs: never copy off; delete all `pre-*`/older dumps by 2026-12-31.
