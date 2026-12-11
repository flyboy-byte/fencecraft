> **Archived 2026-12-11** (docs simplification, owner). A verbatim snapshot: engineering evidence and reasoning as written then. Links inside are as they were. Not current: read the live file instead.

# Who does what: Claude, Codex, ChatGPT and Logan

PROPOSED (Claude, 2026-12-10), for the owner to accept or change. Nothing here is a decision until it has a row in
[decisions.md](decisions.md). Written because three AI agents now work on Fencecraft at once and need lanes that let them
think in parallel without editing the same files or grading their own work.

## The principle
Split by **what each can verify**, not by presumed strengths. Whoever has the tools runs the checks; whoever wrote a
thing does not sign it off; the owner decides intent, budget and what to do with findings. (From the round-4 review,
`reviews/ROUND4-MERGED-PACKAGE-2026-12-09.md` in the project files, section 5.)

## The roles
| Who | Does | Does not |
|---|---|---|
| **Logan (owner)** | Intent, budget, when to order and bench, anything physical or outward-facing; all decisions | |
| **Claude Code** | Design and engineering reasoning; circuit and firmware design; the pulse board (decision #118); keeps PLAN.md, decisions and docs true; large cross-room changes; deploys on the owner's word | Grade its own pulse-board work without a fresh-context review |
| **Codex** | Well-scoped code tasks with a test: bug fixes from audit findings, test gaps, tools, sim and engine changes inside one room, doc/number checks; reproduces findings by running things; runs KiCad/ngspice or other tools if its environment has them (neither reviewer has had them so far) | Pulse-board architecture or any stimulus number; decisions; deploys; editing PLAN/ROADMAP/decisions beyond one line saying what it did |
| **ChatGPT** | Independent intent and direction reviewer: "are we building the right thing", provenance, scope discipline, wording that sounds like validation but isn't (it found the round-1 provenance defect and kept the three questions apart: can it be made, does the circuit do what is intended, does hardware behave as assumed). Works from packs, no repo access | Edit the repo; sign off energising a board; stand in for a qualified human on hazardous bench work |

Pulse-board self-audit stages (which agent authors, which reviews, and the fresh-context circuit review before layout) are in
[hardware/stimulus/docs/engineering-review-framework.md](../hardware/stimulus/docs/engineering-review-framework.md) §3 and §8 (PROPOSED).

Overlap that is deliberate: Claude and ChatGPT both review the pulse board, independently, and merged findings go to the
owner (rounds 1-4: ChatGPT found provenance and scope problems, Claude found circuit and test-plan defects). Overlap
that is not wanted: two agents editing the same room at once, or an agent reviewing its own change.

## Lanes (keeps parallel work from colliding)
| Room | Claude | Codex |
|---|---|---|
| `hardware/stimulus/` (pulse board) | owns | read-only; may run the checks and report |
| `firmware/` | design and anything touching limits, fence logic or the cue loop | tests, host-side fixes, a bug with a repro, board build upkeep |
| `server/`, `app/`, `base/` | features | bug fixes from audits, tests, tools |
| `sim/`, `tools/` | model design (cows, GPS, radio choices) | harness, reports, runners, trials, speed |
| `docs/`, PLAN.md, decisions.md | owns (one writer, so state stays true) | numbers and links that drifted; its own report file |
Two agents never work in one room's same files at the same time. Before starting: `git fetch`, `gh pr list`, read the
PLAN.md "Last session" block, and pick a task nobody has an open PR on.

## How work arrives
- **Branch per task**, named `codex/<topic>` or `claude/<topic>`. Rebase on `main` before asking for merge so it
  fast-forwards (the owner's preference); one topic per PR, small, finished. Codex works this way, not straight to main
  (#125, CHOSEN owner 2026-12-10) (#99 covers Claude; Codex was already merged through PRs, e.g. #71).
- PR body: fill the template ([.github/pull_request_template.md](../.github/pull_request_template.md)): what and why, which
  room, the command that proves it. Say what you did **not** run.
- Anything an agent suggests that looks like a decision is marked PROPOSED (agent name), never as the owner's choice.
- Findings from a review are proposals; the owner picks. A fixed finding names the finding id in the commit.
- The reviewer of a change is a different agent (or the owner) from its author.

## Rules every agent reads first
All of [AGENTS.md](../AGENTS.md) "Core design rules" and [CONTRIBUTING.md](../CONTRIBUTING.md) §4. The ones agents trip over:
1. **Cows choose their own movement** (#97). Nothing in code, sim or docs moves a cow toward a paddock; a move changes the
   enclosure and collar cues only.
2. **Demos and results are never staged.** No scripted herd, no hand-placed cow, no tuned seed shown as typical, no
   number that wasn't produced by the real firmware and engine on a run you can name. (#126, CHOSEN owner 2026-12-10.)
3. **Pulse limits are compile-time constants.** Never OTA-settable, never raised to make a test pass.
4. **No deploys, orders, posts to openpasture, or GitHub comments outside your PR** without the owner's word. The repo is
   public: whatever is pushed is published.
5. **Never skip, delete or loosen a test to get green.** A failure in code you didn't touch is one line in PLAN §4b.
6. **State what you ran.** Test counts, dates and scores quoted in docs must match the code. "Not run" is a valid entry.

## Codex quick start
```sh
git fetch --all && gh pr list                                    # who is working on what
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 62 tests, 0 failed checks
python -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q tests/<file>.py                               # the one file you touched (owner's rule: reason first, test last)
.venv/bin/pytest -q -m "not db and not native and not browser"    # fast set, no Docker
tools/check.sh                                                    # full check, ~10 min, Docker; once, as a PR's last step
firmware/web/build.sh                                             # WebAssembly collar for the phone pages (needs clang and wasm-ld)
tools/overnight.py bench                                          # unattended experiment runner, see its docstring (lands with PR #81)
```
Read next: AGENTS.md "In 60 seconds", PLAN.md "Next" and the newest "Last session", then only your room's README.
`docs/audits/README.md` if the task is a review rather than a change.

## Starter tasks for Codex (each is small, has a test, touches one room)
Pick one; say so in the PR title. All are PROPOSED (Claude) and checked against `main` at `3002d00`.
1. **Collar event queue writes flash twice per event** (PLAN "Later"): `save_events()` in `firmware/common/src/collar.cpp`
   rewrites the whole queue on enqueue (around line 144) and on ACK (around line 531). Append records instead of
   rewriting. Test first in `firmware/common/tests/test_collar.cpp`: events survive a reset at every write point, and
   count the `nv_save` calls per event. Does not touch pulse limits or fence logic.
2. **Simulator radio still models SF8/BW250.** `firmware/sim/sim.cpp` (`Params`: `sf = 8, bw_hz = 250000`) disagrees with
   the collar default SF9/BW500 (PLAN "Radio: 500 kHz"); `tools/battery_budget.py` already uses 0.077 s a frame. Make the
   sim's airtime and sensitivity follow the build setting, then report before/after for one fixed seed. Needs the owner to
   read the change in results; do not retune anything else.
3. **Numbers in docs match the code.** A small script (`tools/doc_numbers.py`) that fails when a quoted firmware test
   count, pytest count or PR number in AGENTS.md, PLAN.md, README.md and CONTRIBUTING.md has drifted from what the code
   reports. Starts by fixing the ones it finds.
4. **Independent reproduction of the pulse-board checks.** If your environment can install KiCad and ngspice, run
   `hardware/stimulus/checks/` (DRC, rules-fire, rotation) and report whether you get the project's recorded results. No
   reviewer so far has had the tools. Report only; do not edit the board (`docs/audits/TEMPLATE.md`).
5. **Audit-finding repros.** Take an open finding from `docs/audits/` or `docs/test-results.md` that has a repro and turn
   it into a failing test, then the fix, one finding per PR.
Not for Codex yet: the 250 m "lost cow" rule (a Logan question still open), anything in `hardware/stimulus/`, running the
overnight runner on the owner's laptop (his call), and anything that changes a cue, a pulse or an alert threshold.

## When this file is wrong
Change it in the same PR that shows it's wrong, and mark the new text PROPOSED. If the owner disagrees, he wins and the
row changes (AGENTS.md "Provenance").
