# What to print first for the cattle collar


> **Merged as documentation only (owner, 2026-12-12).** The CAD correction in PR #121 (cavity, R6 corners) was not
> merged: the generator, saved design and STEP on main still have the solid base and R14 corners described below.
Independent investigation at b8c6cc94, 2026-12-11. PROPOSED (Codex). Keep the 75 × 141 × 58 mm design envelope, P123 and two cells. The PR now corrects the solid base in the full-collar generator and export. Print a saddle and an electronics section before an assembly trial, because the remaining component and service allowances below are still open.

## Baseline defect and correction

**RAN.** In Open CASCADE, the exported base encloses 546,440 mm³. Its intersection with the 24,200 mm³ Wio placeholder is 24,200 mm³. The entire tracker lies inside solid housing material. The source explains why. The top-unit timeline shells the base, but the whole-collar generator deletes that body, extrudes a fresh rounded block, and cuts the strap recess only. This is consequential for quoting an MJF shell, printing an assembly trial, or calculating ballast. A low-infill appearance print could feel plausible while representing an arbitrary mass. The earlier 72 g BOM shell comes from v0. Reproduce from the repository root with the command in [probe.tcl](probe.tcl). [Export](../../../hardware/collar/cad/collar-v1-full.step) · [Generator](../../../hardware/collar/cad/gen_collar_full.py) · [Original feature timeline](../../../hardware/collar/cad/top-unit-v1.json)

**Corrected model (2026-12-12).** The generator cuts an electronics cavity from z=7 to the lid, with 2.5 mm walls and a 7 mm floor above the open strap channel. The 75 × 141 × 58 mm envelope and component positions stay fixed. Plan corners return to R6, with an R4 inset lid. The prior R14 styling consumes space required by the board and transverse cell. This is a proposed styling adjustment for review.

The cavity's hand-calculated volume is `(70 × 136 − (4 − π) × 3.5²) × 47 = 446,946 mm³`. SolidCraft measures the resulting base at 106,910.48 mm³ and the independent OCCT STEP reader reports 106,910 mm³. The probe checks the shell volume and intersections against all eight declared electronics envelopes. It rejects the original solid export and passes the corrected one. The top section below shows the open cavity.

![Top section through the corrected enclosure](fit-cavity-top.png)

This is a geometric correction for the existing placeholders. The tracker still uses its old 8 mm height and the panel still uses the 0.9 mm appearance placeholder. The full protected battery pack, fasteners, gasket, vent, lead exits, strain relief and removal access remain unresolved. The current script's `--step` outputs remain shape studies. Existing website renders show the earlier styling.

Rebuild the corrected export from `hardware/collar/cad` using the existing generator and input design.

```sh
python3 gen_collar_full.py --no-neck
solidcraft-cli run collar-v1-full-noneck.json --in top-unit-v1.sc \
  --save collar-v1-full.sc --out collar-v1-full.step
python3 gen_collar_full.py
```

| Interface | Evidence and consequence for a build |
|---|---|
| Panel and lid | The full model cuts a 66.6 mm square pocket, 0.9 mm deep. Voltaic specifies 66 ± 1 mm each way and 3.1 ± 0.5 mm thick. A conforming panel can exceed the pocket width by 0.4 mm. On a flat seat its maximum thickness stands 2.7 mm proud before adhesive. Sinking it flush into the 4 mm lid would leave just 0.4 mm beneath its thickest section if cut uniformly. The stepped laminate, rear pads, wire exit, adhesive and seal need a section drawn from the actual panel. [Voltaic drawing, p. 3](https://voltaicsystems.com/content/P123_ds.pdf#page=3) |
| Tracker stack | CAD puts an 8 mm Wio box between z=43.1 and 51.1, above a parts envelope ending at 41.6, under a lid beginning at 54. A published drawing gives 52 × 50 × 12 mm. Keeping the lower face fixed would put the top at 55.1. The entire gross bay is only 12.4 mm tall. The smaller footprint could allow the high spots to interleave. A rectangular maximum envelope flags the problem but cannot establish collision between actual components. Locate the joystick, connectors, plugs and coax bends on both faces before choosing standoffs. [SKU drawing, p. 3](https://www.berrybase.ch/en/product-datasheet/019de3272b45717a95b20e4f8df38581/create#page=3) |
| Length and curvature | The 141 mm axis runs along the neck. The strap supports only 44.45 mm of it at the middle, leaving about 48 mm projecting beyond each strap edge. A transverse rubbing load of 10 N at the end gives 0.48 N·m about the nearest strap edge as an illustrative cantilever case. Actual load sharing depends on contact with the neck. Shortening or tapering an end can reduce this leverage even if the tallest part stays. Against the modeled cross-section, the drop at x=37.5 is about 4 mm, from 175 × [1 − (1 − (37.5/118)^2.5)^(1/2.5)]. Neck geometry is photo-inferred. |
| Strap and ballast | Recess width minus dry strap width is 1.55 mm total. At the crest the modeled strap consumes its full 4.5 mm depth. This open-bottom recess needs separate retention. The STEP lower weight is 38.54 cm³ or about 303 g if solid steel. The 683 g BOM includes a different shell and omits the released electronics and their off-board transformer. Weigh the built upper assembly with all leads before selecting the real counterweight. |

A commercial comparison puts the thickness in context. The Nofence C2.5 housing is approximately 153 × 145 × 54 mm, with about 1.45 kg on the animal and a 72 Wh battery. Fencecraft’s concept is narrower and already slightly thicker. Total mass or box volume alone cannot tell whether a 58 mm projection rocks on a narrow crest. Nofence's ingress rating belongs to its specific assembly. [Nofence C2.5 specifications](https://account.nofence.no/webpage/nofence-for-cattle/product-and-pricing/)

## The physical comparison that could change the design

Use a dry, unpowered saddle on measured neck profiles or padded forms. Fit real webbing and buckle. Put removable dummy masses at the measured component centers. Compare flat and curved contact faces with the same total mass. Record roll after release from either side, end lift under the same applied force, pressure witness marks, and strap migration dry and wet. Repeat with a second circumference. Friction can hold an unbalanced module upright until the animal moves. Under a simple circular pivot the restoring moment is proportional to bottom mass × radius minus top mass × radius. Raising the upper center of mass or adding a heavy component changes the required ballast. A steel weight chosen by equal mass alone can increase total load without fixing rocking. An inert fit result supports shape selection only.

In parallel, use a cutaway with the pack maker's full protected-pack envelope, harness, real panel, fasteners, and the qualified workstream’s dummy transformer. Include the assembly sequence: insert the pack, close the lid without trapping leads, then remove the tracker without pulling on an antenna connector. The two CAD cells have 65 mm bodies with no allowance explicitly allocated to protection, tabs, wiring, insulation or removal. The current bilateral strap contacts also invalidate the v0 assumption of a completely passive, wire-free strap unless a separately engineered connection is provided. Reserve its mechanical path, strain relief and service boundary with inert leads. Keep the breakaway path effective in the assembled harness.

Compare a shallow external panel seat with a locally recessed window in the same outer envelope. The former is easier to seal but exposes the edge to rubbing. The latter moves material inward over already busy space. Move bosses and antenna to clear roof zones before considering a perimeter increase. A 66 mm central panel leaves about 37 mm of nominal roof length at either end, before screw bosses, rounded corners and wire bends. Measure GNSS acquisition and radio delivery with lid off and with the intended antennas under the closed, wet lid. Keep the saddle loads out of the gasket joint. Test resealing after opening, water at wire exits, condensation after temperature cycles, and sound transmission with the chosen vent or membrane before assigning an ingress or acoustic specification.

**Recommendation.** Authorize a fit coupon when actual parts or dimensional stand-ins are available. Keep the tall center until the transformer is sourced and measured. A stepped cell end is worthwhile if it reduces rubbing or end lift on the same fixture. A shorter electronics carrier earns a redesign only if it clears a measured obstruction. The owner’s hardware order and eventual choice of a field-replaceable unit remain separate decisions.
