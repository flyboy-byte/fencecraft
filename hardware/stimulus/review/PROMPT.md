# Independent review of a PCB before it is ordered: {rev} at commit {head}

You are reviewing a circuit board before it is ordered. You did not design it. The design and its documents were
written by Claude (an AI model) for the owner, who will pay for the order and solder part of it by hand.
Treat every conclusion in our documents as a claim to test against the files and first principles, not as fact.

**What it is:** a bench pulse board for a cattle virtual-fence collar: a Li-ion cell charges a 16.8 µF film capacitor
to ~312 V, and an SCR discharges it into an off-board output transformer. It stores ~0.8 J at 312 V: lethal-adjacent
energy on a hand-held board, so clearances, the discharge paths and the assembly files matter. Nothing has been built.

**State of this pack:** a design moves through four states: *generated* (the generators made the files), *checked*
(`checks/run_all.py` passed on them: `last_run.json`), *independently reviewed* (you, now) and *authorised* (the owner
releases with `checks/release.py` and places the order). This pack is **checked, under review**: not authorised.

**Read, in this order:**
1. `../archive/rev-a/TASKS.md`: the work list (TK1 onward), in order of value, with how to check each with and without a shell.
2. `HANDOFF.md`: what the board is, what to check first, and what is **known and accepted** (don't re-report those).
3. `INDEX.md`: every file here and where it came from. If you were given one zip, unzip it first.
4. `FINDINGS-TEMPLATE.md`: copy it to `FINDINGS.md` and fill it in.

**How to work:**
- Start now with TK1 and carry on through the list without waiting for replies. The owner reads your report later.
  Where you would ask a question, make the assumption, say so in the finding, and keep going.
- Fill in `FINDINGS.md` after every task. In a chat, put the coverage table and the findings so far in each reply.
- When about a quarter of your budget is left, stop starting tasks and write the verdict and coverage.
- Evidence is numbers: a run you made, a sum you show, or a datasheet page you name. Without one, it's a NOTE.
- Don't edit design files. Propose the smallest fix instead.
- Going beyond the list is welcome, especially circuit theory. Put it under TK99.

**The deliverable** is your `FINDINGS.md`, starting with: "Would I order these files as they are? yes / no", and
one sentence why.
