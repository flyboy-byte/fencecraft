# Auditing Fencecraft

For any outside reviewer: another AI model (Codex, ChatGPT, Gemini, a fresh Claude), or a person. Read anything and
question anything, this page and past decisions included. Rewritten 2026-12-09 (was a 2026-12-04 map).

## 1. What kind of review is wanted
| Kind | What it answers | Who does it |
|---|---|---|
| **Direction and intent** (the main ask) | Are we building the right thing? Does the design serve a rancher? What did we miss, assume or over-build? | Outside reviewers. The owner (2026-12-09): "Reviews help direction and intent." |
| **Defect audit** | Does the code do what the docs say? Bugs, safety-rule breaks, untested paths | Welcome from anyone; must reproduce |
| **Cold read** | Do the docs give a newcomer the right picture? | A fresh agent with no context (`.claude/skills/cold-read`) |
| **Pulse board engineering** | Circuit theory, ratings, the board files | Claude, in session, with datasheets (decision #118). Outside packs for it: `hardware/stimulus/review/` |

Need a topic? [../outside-work.md](../outside-work.md) lists the open jobs.

## 2. Before you start
1. **Pin a commit:** `git rev-parse --short HEAD`. Every finding is about that commit.
2. **Read** `AGENTS.md` (read order and core design rules), then only the room you're reviewing.
3. **Known and accepted:** `docs/decisions.md`. Challenge a row if you have new evidence; don't re-report it without.
4. A finding that a core design rule (AGENTS.md) is broken is always a BLOCKER.

## 3. How to work
- **Don't edit the project.** Propose the smallest fix in the finding; the owner decides.
- **Evidence on every finding**, one of:
  - **RAN**: you ran something; give the command and the output line.
  - **READ**: you read code or a doc; give `file:line`.
  - **INFERRED**: reasoning from what you read; show the steps.
  - **UNCHECKED**: a suspicion you couldn't test. Say what would test it.
- **Severity:** BLOCKER (breaks a safety rule or loses data), BUG (wrong behaviour), RISK (could go wrong, not shown),
  NOTE (worth knowing). Direction findings use the same words: a BLOCKER there is "this won't work for a rancher".
- **Docs vs code:** where they disagree, trust what you can run, and report the doc.
- **Don't wait for answers.** Make the assumption, write it in the finding, keep going.
- **Never invent the owner's view.** Quote him (from the docs) or say you're guessing.

Checks you can run:
```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests
.venv/bin/pytest -q -m "not db and not native and not browser"   # fast Python tests
tools/check.sh                                                   # everything, ~10 min, needs Docker
tools/local-ranch.sh up 10                                       # the simulated ranch at http://127.0.0.1:8800
```

## 4. The report
- **One file:** `docs/audits/<model>-<topic>-<YYYY-MM-DD>.md`, from [TEMPLATE.md](TEMPLATE.md). **Exception, the pulse board:** it has its
  own review folder and template; follow [hardware/stimulus/review/README.md](../../hardware/stimulus/review/README.md).
- **First line:** your one-sentence verdict.
- **Then:** what you covered and didn't, then findings, most severe first.
- **How it arrives:** the owner's own agents commit it to `main`; anyone else opens a pull request with only that file.

## 5. After the report (triage)
Findings are proposals. The owner picks what gets done. Each report gets a **Triage** section at its end, filled in by
the owner or his agent, one line per finding:
- **taken** → the PLAN.md item or commit it became
- **declined** → why, in a few words
- **done** → the commit that fixed it
- **open** → not decided yet

No separate findings list: PLAN.md stays the one open list (owner, 2026-12-07). Reports filed before 2026-12-09 have no
Triage section yet.

## 6. Paste-ready prompt (for a model with the repo or a zip of it)
```
You are auditing Fencecraft, an open-source GPS virtual-fence collar for cattle (public repo, GPL-3.0). You did not
build it. It was built by the owner with AI agents (Claude, Codex). Treat every claim in its docs as a claim to test.

Read docs/audits/README.md first and follow it. Pin the commit you're reading. Your topic: {topic}.
Main question (direction and intent): {question}

Work through the topic without waiting for replies; where you'd ask, assume and say so. Tag every finding with its
evidence (RAN / READ / INFERRED / UNCHECKED) and severity (BLOCKER / BUG / RISK / NOTE). Don't edit the project.
Deliver one file in the shape of docs/audits/TEMPLATE.md, starting with a one-sentence verdict.
When about a quarter of your budget is left, stop starting new checks and write the verdict and coverage.
```

## 7. Research PRs
Outside agents research, model and audit; Claude checks and builds (owner, 2026-12-15: he favours Claude as the
implementer and wants outside work used fully, to save tokens and get other views). One question per PR. Start the PR
text with, in half a page:
1. **Question**, and the owner's words that raised it, quoted. If you don't have them, say so.
2. **Answer so far**, each claim tagged RAN / READ / INFERRED / UNCHECKED, with sources.
3. **What would prove it wrong**, and the cheapest test.
4. **What to build**, if anything, and the files it touches.

Label picks and prices PROPOSED with your name; never write them as the owner's. Claude checks the claims a decision
would rest on, fixes, merges in order and moves the findings into the room's docs. Someone else audits what Claude built.

## Past reports
This folder; older ones in `docs/history/audits/`. Each file's first line is its verdict.
