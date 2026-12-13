---
name: docs-pass
description: Organise and update the Fencecraft docs after a big build or project change - list what a cleanup could break, narrow it with the owner through quick-choice questions, then make the moves with links rewritten and checked. Use when the owner asks to clean up, organise, merge or update the docs or the repo layout.
---

# Docs pass: update and organise without breaking things

Owner's rules: be self-aware of where cleanup can break things; do, don't just record; restate the owner's words without
adding to them (2026-12-01). Ask only on a real gray area: "We don't really need to ask me unless it's a real gray area"
(2026-12-12; replaces the 2026-12-01 "always ask with questionnaires").

## 1. Know the shape
- Rooms: `firmware/` (collar), `base/`, `server/` (engine), `app/`, `sim/`, `hardware/` (pulse board), `deploy/`; each
  has its code, its own `docs/` and a README in one shape (what it is, run it, pieces, talks to, state, docs).
- `docs/` holds only cross-room things: `decisions.md` (active decisions only), `business/`, `research/`, `audits/` (current
  only), `history/` (superseded, kept whole).
- Reading path: AGENTS.md → PLAN → decisions → the room.
- A cold read (`cold-read` skill) is the best way to find what's stale.

## 2. List what it could break, before touching anything
For each proposed move or cut, say what it touches:
- links in other docs and plain paths in code comments, tests, scripts and ranch files;
- anything that reads a doc at runtime (check: `grep -rn "open(\|Path(" ... docs`), packaging (`pyproject.toml`);
- public URLs: the repo is public, so moved files 404 for anyone holding an old link;
- other agents' notes and the owner's memory vault (`~/brain`), session notes, Codex audits mid-flight;
- numbers quoted in docs (test counts, live commit, scores) that must match the code.

## 3. Ask only on a real gray area
Most moves have an obvious right answer: make it and say what you picked in the report. Ask (AskUserQuestion, 2-4
options, risk stated, recommended first) only when the owner's own docs don't settle it and the answer changes what
gets built. Read answers literally: "idk" means park it, not pick the default. A direction goes in ROADMAP as one line,
or in `docs/decisions.md` only if it is a real decision (its top says what counts), never a new doc.

## 3b. Audit the decisions
At every docs pass, walk `docs/decisions.md` row by row as its top says: keep what still steers work; move built,
replaced or merged rows whole to `docs/history/` with where they went; settle conflicts the newer row already settles.

## 4. Do it
- Move with `git mv`, rewriting every markdown link and plain repo path in one scripted pass (map old → new; resolve
  each link from the file's old place, write it relative to its new place). Leave `docs/history/` content as written.
- Superseded docs go to `docs/history/`, not deleted. Done items are removed from PLAN (the archived
  copy keeps them).
- After: check every relative link resolves (0 broken), grep for leftover old paths, and run the tests that could
  notice (`pytest tests/test_engine.py tests/test_web_js.py`; the full suite if code comments or tests changed).
- Update the room README if its map changes. Commit to `main`, short imperative subject.

## 5. Report
What moved, what was checked (links, tests with the summary line), what could still be broken that can't be checked
from here (old public links, other agents' notes), and what was left for later.
