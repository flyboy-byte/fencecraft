# Reviewing the pulse board from the repo

No pack: work from a clone of the repo, in `hardware/stimulus/` (owner, 2026-12-09: "improve the organization so that
a reviewer don't need a review pack"). The folder map and read order are in [../README.md](../README.md).

## Before you start

1. `python3 checks/datasheets.py --fetch` (54 PDFs into `datasheets/`; index: [../docs/datasheets.md](../docs/datasheets.md)).
2. Note the commit you review: `git rev-parse --short HEAD`. Everything you report is about that commit.
3. With a shell: `python3 checks/run_all.py` (18 checks). Without one, read `checks/last_run.json` and say you didn't run them.

## What is already known (don't re-report it; do challenge it)

| Where | What |
|---|---|
| [v1-engineering-log-2026-12-10.md](v1-engineering-log-2026-12-10.md) | The v1 engineering stretch (store 10 + 5 µF, power feed, electrodes, architecture): decisions, evidence, and **12 weak points to check first** |
| [../archive/engineering-review-framework.md](../archive/engineering-review-framework.md) | Archived 2026-12-11, never adopted. Self-audit methods (PROPOSED): audit stages, test-plan review, fault and node tables; workbook and parts method beside it |
| [ENGINEERING-AUDIT.md](ENGINEERING-AUDIT.md), "Summary of E1-E12" | Claude's own engineering pass, 2026-12-09: what was fixed and the open items, each with who settles it |
| [../STATE.md](../STATE.md) "Parts stage findings" (P1-P17) and "Decisions already made" | Datasheet findings and the owner's decisions; RISK rows accepted for rev A say so |
| `../audit/FINDINGS-A-round*-*.md` | Layout and file review rounds 1-4: all fixed or accepted |

A known item is worth raising again only with new evidence (a number, a datasheet page, a sim) that says it is wrong
or worse than written.

## Kinds of review

| Kind | Question | Start with |
|---|---|---|
| **Engineering** (most wanted now) | Is the circuit sound? Re-derive E1-E12's numbers; look for what they missed | `ENGINEERING-AUDIT.md`, the "Scope" table at its top: E1-E12 |
| **v1 layout** (wanted now, 2026-12-10) | Is the routed v1 (`board/stimulus_b.kicad_pcb`) right, and what is missing before it can be ordered? | `TASKS-v1.md` |
| **v1 pass** (owner's repeat passes, 2026-12-10) | One stage 2 or 3 pass on v1: pick a focus, log it as an AUDIT.md round | [`PASS.md`](PASS.md) |
| **Layout and files** (rev A, done: rounds 1-4) | Would you order these files as they are? | `../archive/rev-a/TASKS.md` (TK list) and `gen/out/fab_a/` |
| **Docs** | Could you build and bring up the board from the docs alone? | `../archive/rev-a/bringup-a.md`, `../archive/rev-a/board-a-guide.md`, `../archive/rev-a/handling-a.md` |

## Rules

- **Evidence is numbers:** a derivation you show, a sim you ran (say the command), or a datasheet page and table (by
  LCSC number, from the index). Without one, it's a NOTE.
- **Severity:** BLOCKER = must change before ordering; BUG = wrong, must be fixed; RISK = could bite, state the
  condition; NOTE.
- **Worst case:** cell 3.0-4.2 V, -40 to +60 °C, tolerances, ageing where it matters. For a part: open, short, drift.
- **Don't edit design files.** Propose the smallest fix. The owner picks what is acted on; Claude makes the change.
- Where you'd ask a question, make the assumption, say so, keep going.

## Where your findings go

Copy [FINDINGS-TEMPLATE.md](FINDINGS-TEMPLATE.md) to `findings/<model>-<kind>-<YYYY-MM-DD>.md` in this folder (Mode: B,
the full repo) and fill it in as you go, starting with the verdict line. Commit it to `main` if you are the owner's
agent; otherwise open a pull request with only that file. Repo-wide audit rules: [../../../docs/audits/README.md](../../../docs/audits/README.md).

## Paste-ready prompt (for a model with the repo checked out)

```text
You are reviewing the Fencecraft pulse board (hardware/stimulus/ in this repo) before it is ordered. You did not
design it; Claude (an AI model) did, for the owner. Treat every number in the docs as a claim to check.
Read hardware/stimulus/README.md, then hardware/stimulus/review/README.md, and follow them. Do an Engineering
review: re-derive the E1-E12 numbers in review/ENGINEERING-AUDIT.md from the datasheets and the netlist
(gen/gen_sch.py), and look for what they missed. Write your findings file as review/README.md says. Start now;
don't wait for replies.
```

## Other files here

| File | What |
|---|---|
| [ENGINEERING-AUDIT.md](ENGINEERING-AUDIT.md) | The E1-E12 scope and results |
| [../archive/rev-a/TASKS.md](../archive/rev-a/TASKS.md), [FINDINGS-TEMPLATE.md](FINDINGS-TEMPLATE.md) | Layout/file review task list; the findings template (both modes) |
| [PROMPT.md](PROMPT.md), [../archive/rev-a/PROMPT-E.md](../archive/rev-a/PROMPT-E.md), `E1-*.md` | Pack-mode prompts and the first engineering pack's handoff (history: packs are no longer used) |

- `PROMPT-readiness-v1.md` (2026-12-11): argue with `docs/readiness-v1.md` before the v1 order.
- `PROMPT-assess-v1-2026-12-11.md` (2026-12-11): whole-v1 order assessment after Codex PRs #111-#114 (current one to use).
