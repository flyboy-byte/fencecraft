# Contributing to Fencecraft

For people and for AI agents alike. Start with [AGENTS.md](AGENTS.md) ("In 60 seconds"), then [ROADMAP.md](ROADMAP.md)
and [PLAN.md](PLAN.md). The repo is public and GPL-3.0-or-later: what you push is published under that licence.

## Set up and check
```sh
python -m venv .venv && .venv/bin/pip install -e '.[dev]'      # Python: engine, base agent, sim, tools
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # C++ firmware
.venv/bin/python -m pytest -q                                   # all Python tests (~8 min; engine tests start Postgres in Docker)
tools/local-ranch.sh up 10                                      # a whole simulated ranch on this machine: http://127.0.0.1:8800
```

## Where things go
- **Rooms:** `firmware/` (collar), `base/`, `server/` (engine), `app/`, `sim/`, `hardware/` (pulse board), `deploy/`.
  Code and docs for a room stay in that room; its README lists its pieces and docs. Tests: `tests/` (Python),
  `firmware/common/tests/` (C++).
- **Cross-room docs** only in `docs/`: decisions, business, research, audits, history.
- **A decision** is a row in `docs/decisions.md` with a status and a why; if it steers work, add it to "Live now".
- **What's next** is PLAN.md §3; the order of phases is ROADMAP.md. Don't start a new plan document.

## Rules that don't bend
1. Fence logic runs on the collar; the radio is never in the cue loop.
2. A pulse is never commanded over the air; hard limits are compile-time constants.
3. Pulse only after the full audio escalation and only while heading out; safe state on any fault.
4. Cows choose their own movement: a fence move changes the enclosure, never a cow's destination (#97).
5. Label provenance: the owner's choices are CHOSEN/LEANING (owner); anything an agent suggests is PROPOSED (its name).
   Never write a proposal as the owner's decision, and never put words in the owner's mouth.
6. No secrets in the repo; no visitor data off the server.

## Later, not yet (#105)
When the engine is one world: one command to run it, scenario tests per part, tests on every push, a failing test
before each fix, design notes only for interface changes. Details and sources: `docs/research/engine-process-2026-12-01.md`.

## Commits
Short imperative subject; commit to `main` (no PR ceremony for the owner's agents, #99). Numbers quoted in docs (test
counts, scores, dates) must match the code. Strike through finished items with the date instead of deleting them.

## Audits from outside models
Welcome. Write one file, `docs/audits/<model>-<topic>-<YYYY-MM-DD>.md`, and add a row to the audits table in
`docs/README.md`. Each finding: file:line, what's wrong, how to see it, how sure you are. Findings are proposals: don't
rewrite decisions, ROADMAP or PLAN, and don't refactor while auditing. The owner picks what gets done.
