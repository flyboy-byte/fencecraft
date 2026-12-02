# HANDOFF — Fencecraft

Written 2026-12-01, late. Only what's in progress and what a new session would trip on; the direction is in
[ROADMAP.md](ROADMAP.md), next steps in [PLAN.md](PLAN.md) §3, the 60-second picture at the top of [AGENTS.md](AGENTS.md).

## In progress
- **Docs cleanup** (owner: "keep going with cleanup"): rooms done; old audits, IDEAS.md, on-hold cow plans and outdated
  research moved to `docs/history/`; PLAN trimmed to live items. Possible next cuts: decisions.md log into history
  (keep only "Live now" + the rows it cites), sim/docs consolidation (cow-model + cow-fitting into one).
- **Engine research done:** docs/research/engine-prior-art-2026-12-01.md (BabbleSim's radio medium, PX4's HITL bridge,
  Gazebo's ordered systems, Factorio's determinism), linked from sim/docs/ranch-engine.md. Folding the 8 patterns into
  the E1-E6 steps is not done yet.
- **Order decided (#104):** software only for now; build until the demo is spectacular, then send it to the Monil family.
  Cleanup stopped on the owner's word. A research agent is reading how PX4, ArduPilot, Gazebo, Zephyr/BabbleSim, CARLA
  and Renode organise development (order they grew in, how features are added, CI, getting started, deploys, docs),
  to set our process before any big sim move.

## Trip-wires
- Live is `62d29df`. `main` also has `f0c7fbd` (guided-move v5), **not to be deployed as is**: no faster in trials, 3
  cows briefly outside (sim/docs/guided-move.md).
- Read the pytest summary before `deploy/vps/ship.sh`; each deploy restarts sandbox collars. `test_fence_delivery_pipeline`
  flakes under heavy CPU. Full suite last: 205 passed, 8 skipped (2026-12-01, after the doc moves).
- #103 is "openpasture is a peer, room for both": not a rule to check their code before building (owner corrected this).
- Sandbox creation from the laptop works (5 a day per address).

## Housekeeping
VPS DB dumps hold visitor IPs: never copy off; delete all `pre-*`/older dumps by 2026-12-31.
