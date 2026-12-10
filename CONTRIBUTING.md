# Contributing to Fencecraft

For people and AI agents alike. The repo is public and GPL-3.0-or-later: what you push is published under that licence.
Reviewing rather than changing code? Go to [docs/audits/README.md](docs/audits/README.md).

## 1. Pick your lane
| You are | How your work arrives | Where you start |
|---|---|---|
| **The owner's own agents** (Claude Code, Codex sessions he runs) | Claude: straight to `main`, no PRs (#99). Codex: a `codex/<topic>` branch and a PR rebased to fast-forward (#125, [agent-roles.md](docs/agent-roles.md)) | [AGENTS.md](AGENTS.md), then PLAN.md "Next" (take the top open item) |
| **Anyone else** (a person, or an AI agent acting for one) | Fork and open a pull request; the template asks the questions | This page, then an issue labelled `good first issue` or `help wanted`, or open one first for anything bigger than a fix |

Owner's agents share one checkout: run `git status` before you start, and never overwrite another agent's uncommitted
work or its notes.

## 2. Before you write code
1. Read [AGENTS.md](AGENTS.md) ("In 60 seconds"), [ROADMAP.md](ROADMAP.md) and [PLAN.md](PLAN.md).
2. Read only the room you're working in (its README): `firmware/` (collar), `base/`, `server/` (engine), `app/`,
   `sim/`, `hardware/` (pulse board), `deploy/`. Cross-room docs live in `docs/` (index: `docs/README.md`).
3. Check [docs/research/prior-art-github.md](docs/research/prior-art-github.md) before building something that might
   exist (reuse first, #29). Mind licences: AGPL or non-commercial code can't be pasted in.

## 3. Set up and check
```sh
python -m venv .venv && .venv/bin/pip install -e '.[dev]'      # Python: engine, base agent, sim, tools
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # C++ firmware
.venv/bin/pytest -q -m "not db and not native and not browser"  # fast Python tests
tools/check.sh                                                   # everything (~10 min; engine tests need Docker)
tools/local-ranch.sh up 10                                       # a whole simulated ranch: http://127.0.0.1:8800
```
While building, run only the test file you touched (owner's rule, 2026-12-04: reason first, test last). The full
check runs once, before a deploy or as a PR's last step.

## 4. Rules that don't bend
1. Fence logic runs on the collar; the radio is never in the cue loop.
2. A pulse is never commanded over the air. Hard limits (pulses per event and per day, minimum interval, level ceiling)
   are compile-time constants, never settable over the air.
3. Pulse only after the full audio escalation and only while heading out; safe state on any fault, low battery, bad
   GPS or no valid fence.
4. The stimulus has a hardware energy cap the firmware can't exceed (cattle 1 J nominal, #113). No dog-collar 433 MHz
   triggering.
5. Cows choose their own movement: a fence move changes the enclosure, never a cow's destination (#97).
6. Provenance: the owner's choices are CHOSEN, his ideas LEANING; anything an agent suggests is PROPOSED (its name).
   Never write a proposal as the owner's decision, and never put words in his mouth.
7. No secrets in the repo; no visitor data off the server. No hardware has been built or tested on animals yet.

Changing one of these needs the owner and a dated row in `docs/decisions.md`.

## 5. Done means
- [ ] It works, and the test that proves it is named (or why there's no test).
- [ ] The touched test file passes; for a PR, `tools/check.sh` passes too.
- [ ] The room's README or docs say what changed, if behaviour changed.
- [ ] Numbers quoted in docs (test counts, scores, dates) match the code.
- [ ] PLAN.md updated if something shipped, broke or was decided (owner's agents only; for a PR, say it in the PR).
- [ ] A decision got a row in `docs/decisions.md` with its status and a why (the owner's words, or *not recorded*).
- [ ] Finished items are struck through with the date, not deleted.

## 6. Commits
Short imperative subject. Say if an AI agent wrote the change (a `Co-Authored-By` line is enough). One topic per commit.

## Later, not yet (#105)
When the engine is one world: one command to run it, scenario tests per part, tests on every push, a failing test
before each fix, design notes only for interface changes. Details: `docs/research/engine-process-2026-12-01.md`.
