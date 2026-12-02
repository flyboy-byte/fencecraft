# Brief for Codex: full audit, 2026-12-02 (owner asked; run tonight)

Claude ran the same audit today: `docs/audits/claude-full-audit-2026-12-02.md`. Do yours **without reading it first**,
then compare at the end (a short "agrees / disagrees / new" section). Two independent reads are the point.

**Rules (AGENTS.md "Outside audits"):** one report, `docs/audits/codex-full-audit-2026-12-02.md`, findings as proposals
(file:line, what's wrong, how to check, tag REPRODUCED / DOCUMENTED / INFERRED). Don't change code, decisions, ROADMAP,
PLAN or HANDOFF. Commit the report to `main` (no PR). Don't deploy. The owner picks fixes.

**Start:** `git status` (Claude may be mid-edit in this checkout), AGENTS.md, HANDOFF.md, PLAN.md §2–4.
Skip what your own audits already hold: `codex-engine-moves-2026-12-01.md`, `codex-collar-base-recovery-2026-12-02.md`.

## Four areas
1. **Built vs promised.** Every "built / done / works" claim in AGENTS.md, SPEC.md, ROADMAP.md (Phase 1), PLAN.md, room
   READMEs and `sim/docs/` against the code and a test that covers it. Counts and numbers must match (pytest, firmware
   `op_tests`). Promised and missing; built and undocumented.
2. **Does it work.** A rancher on a phone (412 px), end to end on https://ranch.flyboybyte.com/mine: orientation, map,
   collar sheet, paddock drawing, open move, guided move (needs a water mark in the destination), alerts from drills,
   Off fence / Back on, rotation, history, reload mid-move. **Sandbox creation is capped at 5 a day per address:
   create at most one and reuse it.** API calls need header `X-Ranch: mine`.
3. **The cows** (`sim/opsim`). Plausible cattle behaviour (distance a day, grazing/rest split, water visits, herd
   cohesion, heat, cue response and learning); sourced vs invented numbers; determinism; save/restore; tick-size
   dependence; nothing pulls cows toward a requested paddock (#97).
4. **The engine.** The one-world Runner (state.npz, FaultBook, drills, collars as parts, `collar_truth`) and
   `server/engine` (moves, guided move v6 + your guards, off fence #106, alerts, sandbox isolation between visitors,
   restart mid-move, input validation).

Don't raise: licence, sheep, regulations, the collaborator, PR workflow, board (#101), hardware purchase (#104), #105,
direction cues with no line (#97, owner's call). Hardware not being built is known.
