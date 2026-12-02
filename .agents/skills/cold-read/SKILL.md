---
name: cold-read
description: Test whether the Fencecraft docs carry the right picture - spin up a fresh agent with no memory of the conversation to read the repo cold, report what it believes the project is and what confused it, then walk the owner through the gaps with quick-choice questions. Use when the owner says "cold read", after a big build or project change, or before a docs pass.
---

# Cold read: a fresh pair of eyes on the docs

The docs are the only memory that survives compactions, and only reading them can test them; a script can't (owner,
2026-12-01). A fresh agent is in the same position as a new session.

## 1. Spin up the reader
Use the Agent tool, `general-purpose`, `model: sonnet`, `run_in_background: true`, read-only. Prompt it with:
- No prior context; the repo is at this path; **read only** (no edits, commits, network writes or deploys).
- Start at `AGENTS.md` and follow what it says to read, as a new session would; time-box to that.
- Report: (a) in 5-8 lines, what the project is, what's built, what isn't, where it is and the next step; (b) everything
  confusing, contradictory or stale, with file:line; (c) docs it would cut or merge, and why.
- Optional part 2 only if the owner asked for an outside view: is the direction sound, where effort goes vs where it
  should, top risks, one next step.
- Return the report as its final message; don't write files.

## 2. Check its claims before passing them on
Spot-check numbers and "X is missing / X is wrong" claims with a quick read or grep. Readers get things wrong (2026-12-01:
it said "Live now" was an empty header and build folders were committed; both false). Say which claims you confirmed and
which were wrong.

## 3. Walk the owner through it
Lead with whether its 5-8 line picture matches the owner's. Then use the AskUserQuestion tool (2-4 questions, options
with a recommended first) to pick which gaps to fix. Don't fix anything before the owner picks; if the fix is a cleanup
or a move, follow the `docs-pass` skill.
