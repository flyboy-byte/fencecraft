**Prototype order readiness: conditionally yes for a small engineering lot.** The released B upload files agree. Close the supplier preview and hand-parts availability checks against this exact package before payment. The lot buys board assembly and bench evidence. Integrated collar and animal-use readiness remain open.

Reviewed by Codex at `0206f4b`, Mode B. Fab release `dcd34dc`. This pass follows the stage 3 order work in [PASS.md](../review/PASS.md) and covers the manufacturing handoff and acceptance evidence. KiCad 9.0.2 returned “Failed to load board” on the KiCad 10 file. ngspice was unavailable. Results reported by the release runner are cited as existing evidence.

| Task | Status | Evidence |
|---|---|---|
| TK1–TK4 electrical layout | PARTLY | Board, project and rules unchanged from release. Read recorded checks. Independent re-DRC and electrical review pending. |
| TK5 assembly split | OK | 47 BOM lines expand to 85 unique designators. Exact set match to 85 Top CPL rows. Four owner-fitted designators and eight non-fitted entries are disjoint from the placement set. |
| TK6 mechanical | PARTLY | Gerber outline measured at 68.00 × 60.00 mm. Fit with the physical transformer, harness and strap remains open. |
| TK7 release | FINDING B-R1 | All five declared upload file hashes match. ZIP passes its CRC test. Published error-only DRC attachment is outside the manifest. |
| TK8 order and post-order evidence | FINDING B-R2, B-R3 | Supplier preview and fresh stock absent in reviewed evidence. Bring-up is a documented multimeter plan with separately unresolved integrated behavior. |

### B-R1 · NOTE · Published DRC evidence can drift independently of the five upload files

**RAN.** Read `fab/B/RELEASE.json` and compare its five declared hashes with the files from Git. All match. The sibling `drc-report.json` reports KiCad 10.0.8, zero included errors, and zero unconnected. It declares error-only severity and is absent from the hash list. The manifest includes a separate recorded all-severity check on the board source. The older `board/stimulus_b.kicad_pcb.drc.json` is a different snapshot with 139 warnings, including an older dangling-track warning. The recorded later release check reports 137 warnings. Sorting these by provenance avoids using the older report to judge the current artwork.

**Proposal.** Attach the current all-severity record with the board/project/rules hashes when freezing the supplier upload. Review remaining silkscreen warnings against the actual JLC preview, especially polarity and terminal labels. This is an evidence improvement. The verified upload payload is usable for that preview today.

### B-R2 · RISK · A clean assembled-board order still leaves parts needed for the first bench result

**READ.** `fab/B/README.md` calls out the end-of-life C45783, the inconsistent listing text on C6B, and the off-board T2. `fab/B/owner-parts.csv` includes four parts assembled separately. `ORDERS.md` records no completed order. The checked package provides a specific shopping list and a good point to get an actual quote. It does not give evidence of current vendor stock, a checked placement preview, or a delivered transformer sample.

**Proposal.** Freeze the five verified files for a small lot only after the vendor preview shows the expected parts and orientation. Record the exact part numbers, quantities and cost of the owner-fitted parts alongside the board quote. Run transformer sourcing alongside board procurement. The multimeter plan can establish part of board behavior with a qualified bench setup while the transformer decision remains open. A full product lot depends on actual assembly, integration and test results.

### B-R3 · RISK · Stage 1 evidence can be overstated at the collar integration gate

**READ.** `docs/bringup-v1.md:49` explicitly couples loss of battery input with manually commanding the external bench driver to stop. Passing T8 establishes the dump response under that paired condition. It does not establish that the installed controller and battery architecture actually withdraw drive during abrupt brownout. The same plan at line 60 excludes transformer behavior, secondary waveform and delivered energy. The Wio's committed StimHal is stubbed at `firmware/collar/src/board_hal.hpp:63`. The ESP32 bench drive and Wio integration are separate configurations.

**Proposal.** Label the first result “board sequencing with bench driver” and record the board, driver and load configuration. Keep the integrated controller reset/power-loss behavior and measured delivered output as explicit subsequent evidence. That allows the small board order to move forward without attaching a broader product claim to the first meter readings.

## Repeat the file checks

From `hardware/stimulus/`, extract only the released Edge_Cuts member and use the released positions:

```sh
unzip -t fab/B/stimulus_b-gerbers.zip
unzip -p fab/B/stimulus_b-gerbers.zip stimulus_b-Edge_Cuts.gm1 > /tmp/fc-b-edge.gbr
python checks/gerber_outline.py /tmp/fc-b-edge.gbr fab/B/stimulus_b-cpl.csv
(cd fab/B && sha256sum stimulus_b-gerbers.zip stimulus_b-bom.csv stimulus_b-cpl.csv not-fitted.csv owner-parts.csv)
```

Compare the first 12 hash characters with the manifest. Cross-check the comma-separated designator lists as sets and verify that hand-fit and excluded references do not appear in the CPL.

## Triage

Claude, 2026-12-11 (owner asked: triage to apply). Hashes re-checked: gerbers, BOM and CPL match `fab/B/RELEASE.json`.
- B-R1 **taken** → PLAN.md "Codex audits": put the all-severity DRC record with board/project/rules hashes into the release manifest at the next release.
- B-R2 **done** → `ORDERS.md` v1: same-day stock check, preview, owner-parts cost next to the quote, T2 sourced alongside.
- B-R3 **done** → `docs/bringup-v1.md`: results are labelled board sequencing with the bench driver; Wio brown-out and delivered output stay separate.
