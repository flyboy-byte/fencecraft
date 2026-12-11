> **Archived 2026-12-11** (owner: cut the PROPOSED process layer). Never adopted. Kept whole as written; links inside are as they were.

# Self-audit framework for the pulse board

**PROPOSED (Claude, 2026-12-10), not a decision.** A toolkit for auditing a design thoroughly ourselves before money is
spent on it: audit stages, checklists, math checks and ways to split review across agents. It is a set of methods to
use, not a set of pass/block gates; nothing here approves or forbids anything, and what to do with a finding is the
owner's call. Written after four review rounds on rev A, for v1 (rev B) and later boards. If the owner adopts it, it
gets a row in [../../../docs/decisions.md](../../../docs/decisions.md). Companions: [electrical-math-workbook.md](electrical-math-workbook.md)
(the arithmetic, worked on this board) and [parts-selection-method.md](parts-selection-method.md) (choosing, checking,
ordering and second-sourcing parts). Who does what across agents: [agent-roles (PROPOSED, archived)](../../../docs/history/agent-roles-proposed-2026-12-10.md).

Evidence tags used everywhere (same as the rest of the repo, plus one):
**DOC** read in a datasheet or standard · **sim** a simulation of the *real* circuit · **phys** measured on hardware ·
**INF** inferred or arithmetic · **RECALLED** from memory of a standard or datasheet, not in the repo: verify before
relying on it. A number with no tag is a bug.

## 1. What the four rounds taught (why the stages are in this order)
| What the rounds found | Cost | So |
|---|---|---|
| Transformer that doesn't fit its core, leakage vs insulation, SCR surge margin, interwinding fault, the T4 and T8 test limits | Would have wasted the board, or failed a good one | Circuit and test-plan review comes **before layout**; layout review cannot find these |
| Rules that never fired (`NetClass == 'HV'`, `'Default'` as "LV"), DRC reporting the first error per track only | Four clean DRC runs that meant nothing | Every check is proven by a deliberate violation (§5, method 9) |
| Sim modelled the charge pump and OV cut as ideal sources | The cut and the interlock did not work on the real circuit | Model the real circuit where the doubt is (method 8) |
| Schematic with no wires; second-source parts with no footprints | Review of a drawing that was not the design | The schematic is generated and self-checked; every alternate has its own footprint check |
| Handling, voltage and energy docs disagreeing; hashes and provenance | Reviewers graded a different artifact than was built | One source per number, hashed evidence chain (§6) |
| Pass limits that would have failed a good board | A "failed" good board is a wrong decision too | Derive every pass number, with its tolerance stack (method 6, method 7) |
| Datasheet read from the listing, not the PDF (jumper 10 A max, 200 V resistor, no dv/dt rating, image-only PDF) | Stress failures found late | Stress budget from the datasheet, not the shop page ([parts-selection-method.md](parts-selection-method.md)) |

## 2. Three questions, kept apart
Every claim in a review answers exactly one of these (ChatGPT's split, adopted because it caught the provenance defect):
1. **Can it be made?** Footprints, pinouts, rotations, stock, DRC, assembly. A drawing and a part list answer this.
2. **Does the circuit do what is intended?** Needs numbers, a fault table, and sims of the real circuit. Not answered by (1).
3. **Does the hardware behave as assumed?** Only the bench answers this. Not answered by (1) or (2).

A pass at one level never closes the next. Round-4 wording to keep in every summary: *bring-up passes do not settle the
transformer, SCR surge or insulation questions.*

## 3. Audit stages
Eight stages, in the order that finds the expensive problems earliest. Each has an **author** (does the work), a
**reviewer** (a different agent, or the owner) and a **what good looks like** line: what you should be able to point to
when the audit is done. They describe evidence, not permission; the owner may skip, reorder or stop any of them and
says why when a finding is set aside. Stages overlap: 2 and 3 usually run together.

| Stage | Question it answers | Author → reviewer | What good looks like |
|---|---|---|---|
| **A1 Requirements** | What must it do, what must it never do, what can we measure with what we own? | Claude + owner → ChatGPT (intent) | Requirements written; instrument list; every bring-up test traceable to a requirement |
| **A2 Circuit** | Does it do what is intended, including under fault? | Claude → **fresh-context** Claude or Codex (numbers), ChatGPT (intent) | §4 A2 checklist complete; sims are of the real circuit; open items each name who or what settles them |
| **A3 Parts** | Is each part real, in stock, sufficient (V, I, P, dv/dt, I²t, temperature) and replaceable? | Claude → Codex (script checks), owner (cost) | Stress budget filled from datasheets actually read; second source or a stated reason there is none |
| **A4 Layout** | Does the copper implement A2 and respect creepage and loop rules? | Claude → Codex runs KiCad checks; ChatGPT reads the pack | Rules proven to fire; all DRC errors reported; loops traced pad to pad; rotations checked; hashes recorded |
| **A5 Order check** | Is what would be sent the thing we reviewed? | Claude → owner | Release output hashed; shop preview matches; BOM line-by-line against A3; money total known |
| **A6 Bring-up plan** | Can the bench tell good from bad with the instruments we have? | Claude → fresh-context reviewer | Every pass limit derived, with its tolerance stack; test-plan review (method 7) done |
| **A7 Bench results** | Does hardware behave as assumed? | Owner runs, Claude reads | Measured numbers recorded, not "OK"; surprises become LESSONS rows |
| **A8 Open-questions list** | What is still not known, and what would settle each? | Claude → owner | Each open item says what measurement or instrument closes it, and whose it is |

Which stages to spend time on is a judgement about where a mistake would be most expensive. The four rounds say: A2 and
A6 first, because that is where every costly finding was. Round-4 wording to keep in any summary: *a bench pass settles
what it measured and nothing else; for example the stage-1 bring-up does not answer the transformer, SCR surge or insulation
questions.*

Crosswalk to STATE.md's stage table (0-11): 0 → A7 (done early, on perfboard); 1 → A1; 2 → A3 (here the stress budget needs
the circuit, so A2 and A3 close together); 3 → A2; 4, 7 → owner looks inside A4; 5, 6, 8 → A4; 9 → review at A2/A4; 10 → A5;
11 → A7.

## 4. Checklists
### A1 Requirements
- [ ] Function in one sentence, plus the *never* list (pulse only after audio escalation, no OTA-settable limits, hardware energy cap; AGENTS.md "Core design rules").
- [ ] Worst credible store energy stated as a number with its source (single fault and double fault, with the real C; recompute whenever C changes. Workbook §1).
- [ ] Instruments available, written down: today a multimeter (with its Hz, duty, C and min/max modes), no scope, no HV probe. Each requirement is marked *provable here* or *needs instrument X* (§7).
- [ ] Who may be near it when energised, and what they have been told (handling sheet exists before the board does).
- [ ] Budget and quantity, including spares and the cost of a wrong order.
- [ ] Sources of every external number (vendor joules, standard limits) with the load they were measured into (500 Ω is the standard's load, not a body).

### A2 Circuit (before any layout)
- [ ] **Intent table.** One row per number: value, units, tag, source. Stored energy, voltages, currents, timings, limits.
- [ ] **First-principles pass per block** (charger, OV cut, interlock, SCR drive, dump, sense, output). The equation, the numbers, the tolerance stack (method 6).
- [ ] **Fault table.** Every part × open / short / drift; every connector off; battery pulled at each state; MCU hung with ARM running; ARM stuck high or low; FIRE stuck. For each: what is the worst energy, voltage, current, heat, and is it safe-side? (method 2)
- [ ] **Node-voltage table**, normal and worst fault, against each pin's absolute maximum and each part's working voltage (method 3).
- [ ] **Current-loop trace.** Every high-current loop named pad to pad (store → SCR → primary → return) against the sim netlist (method 4). The delivery shunt that was bypassed in the netlist is the reason.
- [ ] **Sequencing.** Power-up, power-down, brownout, battery pull, reset with the store charged (method 5).
- [ ] **Sims of the real block**, not an idealised one; each sim says what it does *not* model (loop inductance, parasitic capacitance, the transformer's real leakage).
- [ ] **Test-plan review** (method 7): for each bring-up test, can a good board fail it, can a bad board pass it, are the stimulus conditions stated, can the instrument see it.
- [ ] Open items listed with *who settles them and with what instrument*. An open item with no way to close it is a question for the owner, not a footnote.

### A3 Parts (details in [parts-selection-method.md](parts-selection-method.md))
- [ ] For each part: the datasheet PDF **read** for the stress that matters here; the stress budget row filled (value, rating, % used, tag).
- [ ] Live stock and lifecycle checked now, and again at A5.
- [ ] Footprint, pinout, rotation and 3D checked against the datasheet drawing, not only the library.
- [ ] Temperature rating covers the real range (collar: −40 °C is a requirement, not a nicety).
- [ ] Second source: pin, footprint, parametric and firmware-visible compatibility, or the reason there is none.

### A4 Layout
- [ ] Every custom rule has a case that deliberately violates it and is seen to fail. Every DRC call reports *all* errors per track.
- [ ] Voltage classes by net, creepage and clearance per class justified (workbook §6), HV gaps inside parts noted with their makers' ratings.
- [ ] Loop inductance and area for the SCR/store/primary loop and the switcher loop; sense (Kelvin) traces; decoupling at the pin.
- [ ] Back side and tall parts checked; user-handled parts reachable; test points for every §7 measurement.
- [ ] Rotation/pin-name check of the CPL against the footprints; fab files byte-stable and hashed with the runner, its config and the flags used.

### A5 Order check
- [ ] `tools`-style release produced the files; hashes in the evidence record match the files sent.
- [ ] JLC (or other) preview compared with the renders: rotations, polarity marks, silk, board outline.
- [ ] BOM re-checked against live stock the same day; every line has a stated alternate or a stated reason.
- [ ] Quantities include spares (INF rule of thumb: passives ≥ 20 % over, ICs/semis +2, anything single-sourced or already low-stock +100 % or more) and the total is inside the owner's number.
- [ ] Row in ORDERS.md with the date, the commit, the hash and what was *not* checked.

### A6-A7 Bring-up plan and results
- [ ] Test order climbs in risk: unpowered (continuity, shorts to ground, resistance of each rail) → low voltage, current-limited → partial store voltage → full voltage, each recorded before the next.
- [ ] Every pass limit is derived and written next to the arithmetic. A test that can only pass is rewritten.
- [ ] Discharge-and-measure is a step in every test, not a footnote (the handling sheet).
- [ ] Results table has the *measured number*, not "OK".
- [ ] Surprises go to LESSONS.md the same day; findings that change the circuit reopen A2.

## 5. Reasoning methods
Each is a few lines of work with a written result. If a review does not show the result, assume it was not done.

1. **First principles with units.** Write the equation, then the numbers, then the answer, then the tag. Never quote a result without its derivation within one click.
2. **Fault table (component × open/short/drift).** For each part, three rows. Columns: effect on the node, effect on the store energy, effect on the output pulse, safe-side? Add system faults (connector off, battery pull, hung MCU, stuck pins). Single faults first, then the double faults that share a cause (a cold board, a dropped solder blob, a failed TVS plus a failed cut).
3. **Node-voltage table.** Every net, its normal voltage, its worst fault voltage, and the smallest rating attached to it. Anything over 80 % of a rating (INF, §6 derating) gets a line.
4. **Current-loop trace.** Name each loop (charge, switching, discharge, return, sense). Check that the sim netlist, the schematic and the layout contain the same loop and that sense elements are *in* the loop they claim to measure.
5. **Sequencing and states.** Draw the state list (off, battery in, ARM, charged, FIRE, dump, fault, battery out) and ask what every output is in each, including the first microseconds after reset or power-up, when pins float.
6. **Tolerance stack: worst case and RSS.** Report both. Worst case sets safety (store energy, voltage under a part's limit); RSS sets expectation. A **pass limit** takes the worst case *of the good board* so that a good board cannot fail; a **fail limit** takes the worst case of the bad board. If the two overlap, the test cannot discriminate and the plan needs a different test. Workbook §3 does this for the OV cut.
7. **Test-plan review.** For each test: (a) the stimulus written down (voltage, rate, load, duration, which pins); (b) can a good board fail it (limits too tight, instrument error, loading by the meter); (c) can a bad board pass it (test is blind to the fault, e.g. a charger-load detection of a battery pull); (d) can the instrument see the quantity in the time available; (e) what does a surprise tell us. A test that is blind to its target is a defect even if it passes.
8. **Model the real circuit where the doubt is.** The sim of a block you are unsure of must contain that block's real parts and sources. An ideal source in place of the thing under question makes the pass meaningless.
9. **Prove the check by breaking something.** Every DRC rule, rule-fire, rotation or script check gets a deliberate fault in a copy; the check must fail. A check that has never failed is unproven.
10. **Provenance.** For any evidence: what file, what commit, what hash, what command, what flags, which runner. Reviewers grade the thing they were given; if it is not the thing built, the review does not transfer. Delta packs say what changed and which hashes are identical (round 4).
11. **Close with "what would change my mind".** For each open question, one sentence: the measurement that would settle it. If it needs an instrument we do not own, say whose it is.

## 6. Evidence chain (what "reviewed" means)
- One state file per board (STATE.md) and one value per number; derived values are computed from the generator, not typed twice. When a number changes (C 16.8 → 15 µF), grep for every dependent: energies, time constants, bleeder τ, stress rows, silkscreen, handling sheet, bring-up limits. (The 16.8 µF → 15 µF change left two stale figures: the handling sheet's "τ = 0.17 s" for the 10 kΩ bleeder is 0.15 s at 15 µF, and E3's double-fault energy used 16.8 µF.)
- Hash the artifacts, **the runner, its configuration and the flags**; a script that prints FAIL exits non-zero.
- Review packs say what is deliberately absent. A reviewer does not re-audit unchanged hashes.
- Each finding has an id, a severity, a tag, a smallest fix, and a result: fixed (commit), accepted (owner, reason) or open (who settles it, with what).

## 7. Reviewing with a multimeter only
The project's constraint (owner, no reference gear) is a design input, not a defect. Make it explicit per test.

| Quantity | What the meter can do | Limit | Note |
|---|---|---|---|
| Store voltage | Divider to the ADC, or meter on VCAP (÷133.8) | Meter input (10 MΩ typical, RECALLED) loads the node and discharges the store with τ = 10 MΩ × 15 µF = 150 s; negligible vs bleeders, but never put the meter directly across the store at 312 V without checking its CAT rating | Use the board's VCAP pin, not the store |
| ARM 40 kHz, ~7 % duty | Hz and duty modes on many meters | Accuracy and the minimum pulse width are in the meter's manual (not in the repo) | Round-4 note R4-2 |
| Capacitance (C6B before/after ~1000 pulses) | C range | Test current is small; film caps read near their low-field value; ±(1-3) % typical (RECALLED) | Compare *before and after on the same meter*, not to the datasheet |
| Peak voltage | MIN/MAX hold is too slow for µs pulses | None here | Needs a scope or a peak-detect circuit, which must be built and checked first |
| Pulse energy into a load | Cannot | Needs scope, or the cap's before/after voltage if the pulse is the only discharge path (½C(V₁²−V₂²), INF: includes losses in SCR, T2, shunt) | The honest figure is *stored energy delivered*, not joules at the animal |
| Insulation and creepage of T2 | Cannot with a meter | A megohm/hipot tester or a borrowed HV probe | An open question; whom to borrow it from is the owner's call |

## 8. How reviews are split (what each can verify)
Principle from [agent-roles.md](../../../docs/history/agent-roles-proposed-2026-12-10.md) (archived): split by what each can verify; the author never signs off
their own work; the owner decides what to do with findings.

| Review | Done by | Needs | Output |
|---|---|---|---|
| Intent, direction, provenance, "does this sound like validation but isn't" | ChatGPT on a pack | Pack with hashes and the three-questions framing | Findings with the question each answers |
| Circuit and test-plan review (A2) | A **fresh-context Claude** (new session, no memory of the design thread; the cold-read skill is the model) | Intent table, netlist, sims, datasheets | Findings table, with fault table and node table the reviewer rebuilt itself |
| Re-running checks, KiCad DRC and rule-fire, ngspice, rotation, hashing | Codex (if its environment has KiCad/ngspice) or the owner's machine | Tools; neither agent reviewer has had them in rounds 1-4 | A reproducible log; no design opinions |
| Scripts, generators, check infrastructure | Codex (small, tested PRs), reviewed by Claude | Tests that fail first | PR |
| Measurements that need a scope, HV probe or hipot (transformer, SCR surge, insulation) | Owner, or whoever lends the instrument | The instrument | Numbers for the open-questions list (A8) |
Order within a round: author's self-check list → check infrastructure re-run by someone with tools → fresh-context
circuit review → ChatGPT intent review → merge findings (Claude) → owner picks. Stop auditing unchanged hashes.

## 9. Findings format
`ID | severity (BLOCKER / BUG / RISK / NOTE) | where | evidence and tag | smallest fix | status`. Findings are proposals; the owner
picks. A fix names its finding id in the commit. See [../review/README.md](../review/README.md) for the board's own rules.
