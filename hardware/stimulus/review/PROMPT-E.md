# Engineering audit {rev} of a pulse circuit, from first principles (pack commit {head})

You are auditing the electrical engineering of a circuit before any board is ordered. You did not design it. The design
and every document here were written by Claude (an AI model) for the owner. The owner has decided the board is **not
ordered until its engineering has been audited** (2026-12-09). This is not a layout or file review (four of those are
done) and nothing will be powered for it: it is theory.

**What it is:** a pulse stage for a cattle virtual-fence collar. A Li-ion cell (3.0-4.2 V) charges a 16.8 µF film
capacitor to ~312 V through a small flyback; an SCR then discharges it into an off-board step-up transformer that drives
two electrodes on the animal. About 0.8 J is stored. The project's own rules: the pulse is never commanded over the air,
there is a hardware energy cap firmware cannot exceed, and the stimulus must stay far below IEC 60335-2-76 (5 J, 1 Hz,
10 ms). Nothing is authorised for use on animals.

**Read, in this order:**
1. `HANDOFF.md`: what this audit covers and the questions.
2. `TASKS.md`: the work list, in order of value.
3. `INDEX.md`: every file here and where it came from. Datasheets are in `datasheets/`, named `<LCSC number>_<part>.pdf`.
4. `FINDINGS-TEMPLATE.md`: copy it to `FINDINGS.md` and fill it in.

**How to work:**
- Treat every number in our documents as a claim. Re-derive it, or check it against the datasheet in the pack and
  name the page and table or figure.
- Worst case: tolerances, a cell from 3.0 to 4.2 V, -40 °C to +60 °C, ageing where it matters. Say if a range is wrong.
- For each part in scope, think open, short and drift: what happens, could anyone be hurt, is the store left charged,
  and does anything notice?
- Severity: BLOCKER = must change before ordering; BUG = wrong, must be fixed; RISK = could bite, state the condition;
  NOTE. Evidence is numbers: a derivation you show, a sim you ran, or a datasheet page. Without one, it's a NOTE.
- Start with TK1 and carry on without waiting for replies. Where you'd ask a question, make an assumption, say so in
  the finding, and keep going. Fill in `FINDINGS.md` after every task.
- Don't edit the design. Propose the smallest fix. Going beyond the list is welcome (TK99), especially circuit theory.

**The deliverable** is your `FINDINGS.md`, starting with: "Is this circuit sound enough to build a bench board of? yes /
no", and one sentence why.
