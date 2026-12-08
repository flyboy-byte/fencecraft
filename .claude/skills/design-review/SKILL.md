---
name: design-review
description: Run an interactive engineering design review of Fencecraft with the owner - one subsystem at a time, in chat, so he understands and shapes the product rather than approving it. Use when the owner asks to review, understand, walk through or challenge the design (collar, power, GNSS, radio, base, enclosure, manufacturing, repair, business), or after a big design change.
---

# Design review: the owner develops the product with you

The owner wants to understand the product deeply. He does not want to approve recommendations blind, and he does not
want to micromanage. The first review (2026-12-08, `docs/design-review-2026-12-08.md`) is the model; he called it
"amazing" and asked to keep the approach.

## Before
Read `PLAN.md`, the latest `docs/design-review-*.md`, and only the room docs for the subsystems in play
(`hardware/collar/`, `firmware/gateway/`, `firmware/base_l1/`, `tools/ranch_quote.py`, `firmware/docs/battery-estimate.md`).
Don't re-ask what the last review already leaned on unless new evidence changes it: say what changed.

## During: one subsystem per turn, in chat
Typical order: how the collar talks to the ranch → brain board → power → GNSS → physical collar and manufacturing →
repair and support → business. Lead with the one that drives the others.

For each subsystem:
1. **What is selected and why**, in a few lines.
2. **Credible alternatives in a table**, with real parts, sizes, prices and who in the industry does what. Every
   figure carries its source and date; estimates say "est".
3. **Separate facts, assumptions and preferences**: measured / published / assumed / my preference.
4. **Argue against your own design.** Say plainly where you now think it's wrong; don't defend what you already built.
5. **Who decides**, in a table: the owner's call / yours / needs a test / needs a specialist.
6. **End with one question only he can answer** (local knowledge, how ranchers think, what he can do or afford), through
   the question tool, 2-4 options, a recommendation only when you have one. Then say what his answer changes, and
   move on.

Show, don't describe: a dimensioned drawing from the CAD numbers (SVG sent to him) beats a paragraph. Keep it
phone-readable: short lines, tables.

**Don't modify the project or write docs during the review.** If two or more decisions pile up, use the
`decision-slideshow` skill (in `~/.claude/skills`) instead of a list of questions.

## After
Close with: his answers and what each changes; where you changed your own position; the cheapest tests that settle
the most, in order, with cost. Then, **only if he wants it recorded**, write `docs/design-review-<date>.md`:
- his answers as **LEANING (owner)**, your calls as **PROPOSED (Claude)**, unknowns as **OPEN (test)** or
  **OPEN (specialist)**;
- per subsystem: lean, why, against it, what settles it;
- **no rows in `decisions.md` and nothing in its "Live now" list**: reasoning, not rulings. A lean becomes a decision
  only when he says so.

Add a row to `docs/README.md` and a short pointer section in `PLAN.md`.
