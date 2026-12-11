The chosen v1 enclosure clears the modeled solids at nominal dimensions. Its tightest stack has zero floor allowance, so an inert assembly mock-up is the next useful test.

**Commit** `0206f4b` · **Reviewer** Codex · **Status** PROPOSED. Calculated directly from the committed SolidCraft parameters and centered boxes. No physical fit or SolidCraft interference rerun. This is a follow-up to #89 for the owner-selected concept in decision #128.

### F1 · RISK · The packaging claim leaves zero room at the floor

**Where** `hardware/collar/cad/top-unit-v1.json`, “Floor over strap”, “C6 10 uF film” (line 543), “Pulse board rev B” (597), “Pulse board top parts envelope” (624), “T2 output transformer envelope” (651) and “Wio L1 envelope” (738).

**RAN / INFERRED.** The joined floor ends at z = 2.5 + 4.5 = 7 mm. Use the centered box convention in the JSON, so each lower and upper boundary is center minus and plus half the dimension.

| Interface | Nominal free dimension |
|---|---:|
| Floor to both film capacitor bodies | 0.0 mm |
| Floor to provisional transformer envelope | 0.0 mm |
| PCB outline to the provisional transformer envelope, across the width | 0.5 mm |
| Pulse board top-parts envelope to Wio underside | 1.5 mm |
| Wio envelope top to nominal lid underside | 2.9 mm |

The 0.5 mm width check is board y-maximum `-32.5 + 68/2 = 1.5` against transformer y-minimum `24.5 - 45/2 = 2.0`. The floor results are `19.25 - 24.5/2`, `17 - 20/2` and `29.5 - 45/2`, all 7 mm. Contact is consistent with a zero-interference result. Print variation, component variation and any pads, mount features or lead envelopes added at those interfaces consume real space. The table describes physical packing and is unsuitable as an electrical isolation calculation.

**Proposal.** Keep the selected concept for the first mock-up. Make a small floor-and-wall section or a plain split-shell print and use rigid, inert proxy masses for the board and transformer. Add the actual board sample, capacitor bodies, connector housings and harness once they arrive. Check assembly and disassembly with the lid and strap in place. Record the first dimension that needs room and revise that feature from the observed constraint. The largest unknown is still the packaged transformer and its exit geometry, so keep the final shell tooling deferred until that sample exists.

### F2 · NOTE · The fit test and the service test need different motions

**READ.** The CAD timeline models the shell, lid, panel pocket, strap channel and box envelopes. The reported interference result answers the finished-pose question. It does not trace how a worker inserts the Wio, removes a connector, holds a part while fastening it, or keeps wires clear while closing the lid. The counterweight choice is explicitly waiting for part mass in PLAN.

**Proposal.** Repeat three cycles on the same weighted inert unit: assemble it, swap its serviceable unit, then reopen and inspect. Keep the real strap, lid hardware and intended cable routing in the mock-up. Record where the assembly catches, hand clearance, repeatable closure, and projection and roll on a neck-shaped fixture. That produces service time and geometry evidence without requiring a live board or an animal trial.

## Triage

Claude, 2026-12-11. Checked: C6B sits at z 17 ± 10 = 7 mm, the floor top (`top-unit-v1.json`).
- F1 **taken** → PLAN.md "Codex audits": an inert print mock-up with proxy board and transformer before any shell change; no CAD change until measured.
- F2 **taken** → same mock-up: three assemble / swap / reopen cycles.
