# HANDOFF — Fencecraft

Written 2026-12-01, late. Only what's in progress and what a new session would trip on; the direction is in
[ROADMAP.md](ROADMAP.md), next steps in [PLAN.md](PLAN.md) §3, the 60-second picture at the top of [AGENTS.md](AGENTS.md).

## In progress
- **Docs cleanup: done for now** (2026-12-01). Rooms; old audits, the idea log, on-hold cow plans, scopes of built things
  and ~75 older decision rows archived whole in `docs/history/` (decisions keeps "Live now" + the 30 rows it cites; the
  rest is `docs/history/decisions-log.md`, same numbers). Cow docs kept (cow-model holds the scoreboard's bands).
  Live docs ~91k words (from ~150k). Links checked (0 broken); full suite 205 passed after the moves.
- **Skills** in `.claude/skills/`: `/where-are-we`, `/cold-read`, `/docs-pass`. Use `/where-are-we` to start (renamed from `/resume`, which Claude Code's built-in command shadows).
- **Research saved:** engines with real software in the loop (docs/research/engine-prior-art-2026-12-01.md), how they
  organise development (engine-process-2026-12-01.md, parked as #105), livestock sim prior art.
- **Decided:** software only until the demo is spectacular, then it goes to the family who use Monil (#104).
- **Owner's order (2026-12-01):** lane A (engine E1-E4), then lane D (guided move, the merged trend design). Bar for
  the Monil demo: "impress them, needs to be complete".
- **Built and live (`28a1652`, 2026-12-01):** E1 one world (`Runner.world`), E2 sim half (collars as parts; drills
  "Break one collar strap" / "Put it back on"), E3 fault timeline (`sim/opsim/faults.py`; drills survive restarts;
  failing battery via new `leak_ma` collar-sim input), E4 first half (sandbox cow sheet "Inside the collar right
  now"). New drills and the card are tested, **not yet seen in a browser**.
- **Lane D done (2026-12-01):** guided move v6 (trends), gate passed, the map draws it; watched end to end on the live
  sandbox (5 steps, nobody left outside; a guided move needs water in the new paddock or the old-water rule holds it).
  Not built: the collar half (warn on time to the line), direction cues with no line (#97, owner's call).
- **Next:** owner's pick. Candidates: the Monil-audit demo items (training card, pulse-paused alert, rotation checks),
  or the collar half of the merged design. Off fence / Back on (#106) built
  2026-12-01: new firmware message `FENCE_OFF`; tested end to end and **seen working on the live site** (2026-12-01, headless browser: collar 1002 dropped to fence 0, safe, quiet). E4 map overlay seen too.

## Trip-wires
- Guided-move v5 (`f0c7fbd`) was reverted on main (`bbaa824`, owner, 2026-12-01) so E1 could ship; lane D builds the
  merged trend design fresh (sim/docs/guided-move.md).
- Read the pytest summary before `deploy/vps/ship.sh`; each deploy restarts sandbox collars. `test_fence_delivery_pipeline`
  flakes under heavy CPU. Full suite last: 217 passed, 8 skipped; firmware 41 (2026-12-01, guided v6).
- #103 is "openpasture is a peer, room for both": not a rule to check their code before building (owner corrected this).
- Sandbox creation from the laptop works (5 a day per address).

## Housekeeping
VPS DB dumps hold visitor IPs: never copy off; delete all `pre-*`/older dumps by 2026-12-31.
