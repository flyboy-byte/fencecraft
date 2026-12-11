**Verdict: no new BLOCKER or BUG reproduced in the two-part layout/assembly delta; R35 is a custom land compromise, not a datasheet-recommended or tolerance-complete land. This is not whole-board functional approval.**

# Board B release delta — Codex, 2026-12-11

**Design reviewed:** `92ce20b`, against `dcd34dc`. **Reviewer:** Codex, independent of the patch author.
**Scope:** Q1 HL2310A → AO3422/C37130 and R35 `R_2512_6332Metric` → `R_2512_FOJAN_L` only.
No design, firmware, thresholds, release payloads or state/decision files changed by this review.

## Source identity matters

The board at `92ce20b` hashes to `ce8f9ffdc9673035a95ab67f1e574d3ae4648d42b2b5f9ed4b79270201ac0eba`.
The baseline board at `dcd34dc` hashes to `5b03e952a5b02cea2a7919f624447996e5fc4fab3704bc4b36007a2158b194d5`.

**READ / RAN:** `fab/B` *inside commit `92ce20b`* still has the previous BOM: `HL2310A 60V,Q1,SOT-23,C7420347`,
and the old R35 package. The re-release is committed afterward at `e0fd2e8`; its manifest identifies `92ce20b` as its
source design. I checked that later payload, as present at `277b35c`, against the exact `92ce20b` board. Do not
checkout `92ce20b` and upload its stale `fab/B`. This is a snapshot distinction, not an unfixed defect in the later release.

## Checks and results

| Check | Evidence | Result |
| --- | --- | --- |
| Track/via delta | RAN: load both committed boards with `pcbnew`; compare sorted class, net name, endpoints, width/diameter, layer, and via drill/layer pair/type | All **1,050** track/via objects identical; no reroute or via geometry change |
| Footprint delta | RAN: compare references, values, footprint IDs, positions, angles and pad positions/sizes/nets/layers | Only Q1's value and R35's footprint/pad geometry differ in these fields; R40 unchanged |
| R35 net attachment | RAN / READ: exact board and patch | Pad 1 remains SCRK, pad 2 GND; centre `(85.8, 93.41)` mm and rotation 90° unchanged |
| R35 neighbouring copper | RAN: geometric pad-to-track/via/pad distances on front copper, plus filled-zone DRC; READ: fresh front-copper/mask/fab render | No new short/clearance error. Nearest foreign explicit copper to SCRK pad is R36.2/GND, **0.900 mm** away; to GND pad it is the other R35 pad, **2.200 mm** away. Zone clearance covered by DRC, not these explicit-object distances |
| Q1 pin assignment | READ: AO3422 datasheet p1 top/bottom-view drawing; cached C37130 footprint pin names; board pad nets | Gate/source/drain pairing agrees: board 1 GATE, 2 SRC, 3 DRAIN; no pad/net swap |
| Q1 assembly rotation | RAN: fresh `checks/jlc_rotation.py` measurement, output redirected to scratch | C37130 needs **180°** correction from KiCad 0°; released CPL is `(71.3000, -62.6000)`, Top, **180°**. Fit residual 0.283 mm, origin offset 0.071 mm; no position shift required by the checker |
| Released BOM | READ: later `fab/B/stimulus_b-bom.csv` | `AO3422 55V,Q1,SOT-23,C37130`; R35/R40 grouped as C7420017, quantity two. Group package label is `R_2512_FOJAN_L`, although R40 still uses the old board land; correct common purchased part, not evidence R40 was re-landed |
| Released CPL | READ / RAN: fresh placement measurement | R35 `(85.8000, -93.4100)`, Top, 90°; agrees with board and measured 90° correction result. Q1 and R35 centres match the board |
| Released artwork/drills | RAN: fresh KiCad export from exact target board versus later released ZIP | All **9 Gerber layers**, PTH drill, NPTH drill and job file match after removing creation-time comments only; copper, mask, paste, silk, outline and drills covered |
| Release integrity | RAN: SHA256 each of the five payloads against `fab/B/RELEASE.json` | All five match their recorded hash prefixes; ZIP `d919c6159359`, BOM `81cda1eb029e`, CPL `789fd6ea7ed9` |
| Fresh DRC on both revisions | RAN: KiCad 10.0.8, same committed project/rule files beside each scratch board, zones refilled | Both **0 errors, 0 unconnected, 137 warnings**: 71 silk-over-copper, 61 silk-overlap, 4 silk-edge-clearance, 1 dangling track. Warning descriptions and item positions also identical; no warning-count/type increase |

These are file/geometry checks. The rotation checker compares cached EasyEDA part geometry rather than a live JLC order
preview. No physical assembly, factory placement preview or solder joint was inspected.

## D1 — RISK: nominal terminal coverage does not cover the full dimensional envelope

**Evidence: READ / RAN / INFERRED.** Sources: `datasheets/C7420017.pdf`, p4, dimension and recommended-pad tables;
`lib/fencecraft.pretty/R_2512_FOJAN_L.kicad_mod`, pads 1/2; actual R35 pads at `92ce20b`.

The FOJAN 2512-L drawing gives body length **6.4 ±0.2 mm**, width **3.2 ±0.2 mm**, terminal length
**2.1 ±0.25 mm**. Its recommended land is **3.1 ±0.1 mm** long per pad, **4.0 ±0.1 mm** wide, with
**1.3 ±0.1 mm** inner gap. The new land is **2.475 × 3.35 mm** per pad, inner gap **2.2 mm**.
These correspond to 0.0974 × 0.1319 inches per pad and a 0.0866 inch gap. It is explicitly a custom compromise.

At nominal size and perfect centring, terminals extend along the part's local x axis from **1.1 to 3.2 mm** from the
centre on either side. Pads extend from **1.1 to 3.575 mm**: the entire nominal terminal has copper underneath it,
with 0.375 mm outer extension and 0.075 mm extension on either side across its nominal width. This independently
confirms the intended improvement over the old land's approximately 0.85 mm longitudinal terminal contact.

However, for the conservative allowed combination L=6.2 mm and A=2.35 mm, the inner terminal edge is
`L/2 - A = 0.75 mm`; copper starts at 1.1 mm. **0.35 mm of terminal length lacks underlying pad copper** even
before placement error. W=3.4 mm also exceeds the 3.35 mm pad width by 0.05 mm. The dimensional table does not
specify correlations between these extremes, so this is an envelope check, not a claim every part has that geometry.
Most of each terminal still contacts copper; this is not a reproduced open circuit or short.

**Why it matters:** “whole terminal” is true nominally, not across published tolerances. The patch comment must not
be treated as manufacturing validation for this high-current shunt. DRC checks copper separation; it does not approve
solder fillets, placement tolerance or pulse-current joint performance.

**Smallest proposal:** describe the land as nominal-terminal-covering, retain its explicit deviation from FOJAN's
recommended land, and obtain assembly acceptance/inspect the resulting joints before treating the change as qualified.
A redesign to the recommended pad requires a fresh routing/clearance review; this audit does not prescribe that change.

## Reproduction and limits

Boards and matching `.kicad_pro` / `.kicad_dru` were extracted using `git show <revision>:<path>` into separate scratch
folders. No generator or in-place patch was run against the working design. Targeted checks used:

```sh
kicad-cli pcb drc --refill-zones --all-track-errors --severity-all --format json \
  -o /tmp/fc-pcb-delta/target-drc.json /tmp/fc-pcb-delta/target/stimulus_b.kicad_pcb
# Repeat with base/ extracted from dcd34dc.
kicad-cli pcb export gerbers \
  --layers F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts \
  -o /tmp/fc-pcb-delta/gerbers/ /tmp/fc-pcb-delta/target/stimulus_b.kicad_pcb
kicad-cli pcb export drill --format excellon --excellon-separate-th --excellon-units mm \
  -o /tmp/fc-pcb-delta/gerbers/ /tmp/fc-pcb-delta/target/stimulus_b.kicad_pcb
```

The rotation module was imported with the target board as its argument and `OUT` redirected to
`/tmp/fc-pcb-delta/rotation.json` before `main()`, preserving checked-in reports. Direct geometry comparison and
nearby-copper probes are saved in the session scratch folder `/tmp/fc-pcb-delta/compare.py` and `nearby.py`.
Distances use rectangular SMD lands and buffered track/via geometry, omit zones, and are supplemented by filled-zone DRC.
PDF pages and a fresh SVG copper render were rendered and visually inspected locally.

**Not rerun:** whole-project tests, full board check manifest, circuit simulations, prior board-wide engineering audit,
physical switching/thermal/pulse measurements. This pass does not qualify AO3422 operation below its specified 2.5 V
gate-drive test point or demonstrate charger performance. Those existing uncertainties remain outside this narrow delta.

## Triage (owner/designer)

| Finding | Status | Where it went / why |
| --- | --- | --- |
| D1 | accepted (Claude, 2026-12-11) | Wording corrected to "nominal terminal" in readiness-v1.md, AUDIT round 7, gen_fp.py and the patch. The land stays (FOJAN's own shorted nearby copper); inspect R35's joints on the assembled board (bring-up visual check) |
