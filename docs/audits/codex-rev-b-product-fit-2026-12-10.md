The v0 shell and BOM are useful tracker references. Rev B already exceeds the available section with either transformer envelope under discussion.

Reviewed by Codex at `2a34940`. PROPOSED product and packaging review for the first hundred collars. Read CAD construction history, routed outline, backside package geometry, engineering state and quote inputs. Ran the BOM. Fit arithmetic assumes orthogonal placement. Physical fit, balance, sealing and service time await samples.

### F1 · RISK · The strap floor leaves 29 mm, including the space for mounts

**READ / INFERRED.** In `hardware/collar/cad/top-unit-v0.json:25`, base height is 36 mm. Features “Shell” and “Floor over strap” put the inside floor at 2.5 + 4.5 = 7 mm. The 4 mm lid sits above the base. Straight-wall maxima are consequently 81 × 75 × 29 mm before corners, cells and board mounts. Even the earlier 40 × 40 × 30 mm transformer target exceeds the clear height by 1 mm. The provisional 45 mm cube exceeds it by 16 mm. W6 in `hardware/stimulus/STATE.md` leaves the fit open.

**Independent placement check.** Open `hardware/stimulus/board/stimulus_b.kicad_pcb`, display Edge.Cuts and B.CrtYd, and measure in board coordinates (mm). The outline spans x=50..118, y=50..110. C6 is at (108.3,77.4), rotated 180°. Its 32 × 15.5 courtyard spans x=78.55..110.55, y=69.65..85.15. A 45 × 45 axis-aligned square wholly inside the board cannot avoid C6: the largest side strip is 28.55 mm and the largest end strip is 24.85 mm. This is true even before C6B. Check the same argument with the 31.5 × 15 package body and the conclusion holds. Partial overlap extending beyond the board is still worth drawing. Compare it against a simple 113 × 60 or 68 × 105 mm side-by-side layout. A stack with T2 on the opposite face from the ~26 mm store starts at 45 + 1.6 + 26 = 72.6 mm locally.

**Proposal.** Preserve the 44.45 mm bought strap interface and rounded exterior as working goals. Make two inert sections at actual size using the same panel, cells and Wio envelopes. Include the gland, lead bends, lid fasteners and hand access for a swap. Record finished projection and lid-removal path. Keep the more compact variant only if it still opens and closes around the actual harness. Repeat with the supplier sample before investing in tooling.

### F2 · RISK · The counterweight comparison changes sign before adding the board

**RAN / INFERRED.** Run `python hardware/collar/bom.py`: “top 243 g, counterweight 315 g, strap 125 g”. The v0 margin between top and bottom is 72 g. A provisional 100 g potted transformer alone makes the top 343 g, 28 g heavier than the bottom, before the rev B assembly and extra housing. This does not predict roll: the restoring moment depends on mass times distance from the rotation axis, and strap contact and friction matter. Check the proposed sample mass against STATE, “v1 topic 4”.

**Proposal.** On a neck-shaped fixture compare the two loaded mock-ups using the same strap, tension and disturbance. Record resting angle, panel orientation after displacement, and protrusion when the collar rolls. A heavier counterweight carries a mass penalty on every animal. First try moving existing mass. The fixture ranks concepts; animal comfort needs independent field evidence.

### F3 · RISK · The first-100 margin uses a tracker cost

**RAN / READ.** The BOM prints approximately $99 finished at volume with 13 of 15 lines lacking a published basis for at least one input. Its module docstring explicitly excludes the pulse stage. `tools/ranch_quote.py:45` uses that cost for the kit and warranty calculation. The closing caveat discloses the omission. The headline margin is sensitive to it: with 100 head, 5% spares and 8% warranty reserve, each additional $10 of finished unit cost consumes $1,130 of modeled hardware margin. That calculation uses the quote's own reserve convention. A 25-minute assembly assumption also means each extra ten minutes costs $5 per attempt at the modeled $30/h, before yield.

**Proposal.** Carry the missing assembly as an explicit unknown in any customer-facing costing decision. For a pilot, time assembly, closing, functional check and rework separately. Price the field-replaceable unit and count the spares a ranch actually receives. A pilot can settle service access and assembly repeatability while the shell is still economical to change.

### Triage

F1–F3 open for owner review.
