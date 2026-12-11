The next collar revision is most exposed to three physical interfaces that the current parts list and CAD do not resolve: panel to battery, strap to neck, and sounder to ear.

Reviewed by Codex at `8166777`, 2026-12-11. Source review, manufacturer documentation and paper calculations. No physical parts tested. Findings are proposals for the first mechanical and low-voltage prototype.

### F1 · RISK · The power architecture depends on a panel and charger that have conflicting limits

**Where** `hardware/collar/bom.py:55–64`, `firmware/docs/electrical-architecture.md:23–24`, Seeed's [Wio Tracker L1 node power specifications](https://wiki.seeedstudio.com/wio_tracker_l1_node/).

The enclosure and BOM assume the P123 footprint. The BOM quotes 7.04–7.28 V open circuit. Seeed says the tracker solar input must not exceed 5 V. The placeholder BOM line proposes a nominal 5.1 V shunt. Its nominal value alone is already above the published limit, before tolerance or operating-current variation. It also supplies no evidence about charge power in the weak-sun band, where a series drop can matter most. Separately, the electrical architecture assumes pack-temperature charge control. The released tracker BOM does not identify an implemented temperature-sensing or charge-inhibit path at the pack. The board schematic or a physical observation may settle it.

**Decision to close.** Select a compatible panel and charger path before freezing the lid pocket and two-cell system. Verify input voltage and useful charge power on the actual low-voltage assembly, and establish how out-of-range pack temperature prevents charging. Use a bounded source or emulator and evaluate the battery separately from the pulse stage. Holding the panel footprint fixed should be an explicit mechanical preference if it constrains the electrical choice.

**Power sensitivity.** The v1 bring-up plan's disabled-board check allows a cited component leakage bound of 0.5 mA to be recorded without failing the test. A continuous 0.5 mA would add 12 mAh/day, about 26% of the tracker budget's 46 mAh/day illustrative scenario. This is a sensitivity, not a measured board draw. A board can pass a functional bring-up gate while missing a winter energy budget. Include the entire sealed unit's dark draw in the battery decision. [Bring-up T2](../../hardware/stimulus/docs/bringup-v1.md) · [Paper power budget](../../firmware/docs/battery-estimate.md)

### F2 · RISK · Adding steel to solve balance can make breakaway harder to qualify

**Where** `PLAN.md`, “Top unit v1 built”, `hardware/collar/bom.py:69–76`, and `hardware/docs/enclosure-handoff.md`.

Current estimated opposing masses are 463 g at the top and 315 g below. In a simplified opposing lever-arm model, the bottom mass needs an effective radius of about 1.47 times the top radius to produce the same gravitational moment. Real strap contact, neck geometry, tension and friction change this. Mass alone cannot predict roll. A heavier assembly also means more load on the strap under repeated movement or a snag. The BOM assigns no target release force to its breakaway link. There is no basis here to select a force or make an animal-fit claim.

**Decision to close.** Establish how much restoring behavior can be gained by moving existing mass and changing the contact geometry before specifying a heavier steel part. Use the same inert weighted housing and production-intent strap on representative neck-shaped fixtures. Compare rotation and recovery, then characterize repeatability of the strap and breakaway as a separate mechanical test in dry and wet states. Work with a qualified reviewer on actual acceptance criteria before animal use.

### F3 · RISK · The sounder catalog rating cannot specify the audible cue inside the collar

**Where** `hardware/collar/bom.py:53–54` and `hardware/docs/enclosure-handoff.md` outdoor/sealed requirements.

The selected BOM proxy is rated at about 95 dB at 10 cm. For illustration, free-field spreading from 10 cm to 30 cm drops that by about 9.5 dB, before enclosure loss, orientation, wind and frequency response. The documentation still leaves loudness at the ear open. The final housing and its acoustic path are part of this subsystem. That coupling affects seal design and whether the collar can produce consistent audible cues in practice.

**Decision to close.** Measure the intended tones through the closed, inert enclosure at ear-like positions across orientations. Compare dry and wet housing conditions. Record frequency response and sound level before committing to the lid or vent design. Establish separate acceptance criteria with the relevant animal-welfare expertise.

## Triage

Claude, 2026-12-11.
- F1 **taken** → PLAN.md "Codex audits": the 5.1 V shunt is over the Wio's 5 V solar limit; pick a panel / charger path that fits before the lid pocket is frozen. Dark draw of the sealed unit goes in the battery decision.
- F2 **taken** → the inert mock-up: move existing mass and contact geometry before adding steel; breakaway force with a qualified reviewer.
- F3 **taken** → the inert mock-up: tones measured through the closed shell at ear positions.
