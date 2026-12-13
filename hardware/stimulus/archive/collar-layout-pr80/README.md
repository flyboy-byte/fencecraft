# Collar-size layout of pulse board A (from PR #80, sidewinderzz)

**Folded in 2026-12-10 (owner: "We can fold").** Layout work by sidewinderzz's Claude, draft PR #80 (`851b91d`, based on
`b1e2911`); his write-up follows unchanged below the line. This is the starting point for the collar layout, not an
ordered or released board. Kept: the generator, the router script, each board's KiCad files, chosen route (`.ses`),
results and check logs, and three renders per board (`renders/`). Left out as regenerable: `.dsn`, `drc.json`, the STEP
models, Gerbers and the copper/placement pictures (all still in PR #80's commit).

**Checked here (Claude, 2026-12-10), our DRC rules, KiCad 10.0.8:** 0 errors, 0 unconnected on both boards.

**Before it can be used:**
| # | What | Why |
|---|---|---|
| 1 | Re-generate from today's netlist: add **F1** (1 A fuse) and the **S5MC D4** (SMC, bigger than the SMA here) | Both came after `b1e2911` (audit E4-1, E7-1, owner) |
| 2 | Re-route with Freerouting 2.5 | His run used 2.0.1 (he says so) |
| 3 | **HV pads near the edge:** D5 1.05 mm, D4 1.30 mm, D3 2.15 mm from the board edge | Audit E8-4 asks ≥ 2.5 mm on the collar; his note named only the courtyards |
| 4 | **P1 (HV) 5.7 mm from H4's centre:** ~1.5 mm to an M3 screw head | DRC doesn't see screws: nylon screw or move the hole |
| 5 | HV on the back under the film caps: creepage and coating look | His own risk note; coating can't reach under the cap bodies |
| 6 | Move D4 to the T2/Q8 corner | Audit E9-1: shrinks the 262 A freewheel loop |

**Where it went (2026-12-10):** this layout set the direction for v1, the one board we order (#120): a merge of the
proof design (old rev A) and this collar layout, at a middle size, not the smallest. v1's generator is
`../gen/gen_board_b.py`, which starts from `gen_board_collar.py`. Items 1 and 2 above are done there (F1, S5MC D4,
Freerouting 2.5), and items 3 and 4 are now DRC rules in `../board/stimulus_b.kicad_dru` (HV 2.5 mm from the edge,
3.65 mm from the screw holes). Items 5 and 6 are engineering topics 1 and 3 in `../STATE.md`, settled before the
layout. PR #80 was closed with thanks once this was in.

**What v1 kept from his work:** film caps on the back and SB dropped to B.Cu under the square (the size saving),
edge-relative placement that re-runs at any size, the pack-by-anchor placer, the no-via strips along the edges
(Freerouting ignores the edge rule for vias near rounded corners), a via for every GND pour island, solid pads where
the pour starves a thermal, and the ~37 mm stack-height figure for the top unit. His notes that are still open: the
creepage look for HV on B.Cu, the silkscreen tidy, and the Wio L1 outline (unmeasured).

Paths: `gen_board_collar.py` finds the repo three folders up, which is still true here. Where his text below says
`fab_preview/`, those files are in PR #80 only.

---

# Collar-sized pulse board A: PROPOSAL

**PROPOSED by Claude for @sidewinderzz, 2026-12-09.** These are not Logan's decisions, and nothing here has been ordered.
Everything in this proposal sits in this folder. No file outside it was changed.

- **Base:** `flyboy-byte/fencecraft` at commit `b1e2911` (main when this was cloned; it is newer than `7673207`).
- **Circuit:** the same `hardware/stimulus/gen/gen_sch.py` XFMR netlist, with the same parts, LCSC numbers and net classes.
- **DRC rules:** `board/stimulus_a.kicad_dru` was copied unchanged next to each board.
- **What changed:** placement, outline, hand-laid HV copper, and which side the two film caps sit on.

## Result

| | Logan's board A | **S (smallest)** | **P (pod)** |
|---|---|---|---|
| Size | 95 × 83 mm (3.74 × 3.27 in) | **57 × 55 mm (2.24 × 2.17 in)** | **60 × 52 mm (2.36 × 2.05 in)**, asked for 60 × 44 (2.36 × 1.73 in), see below |
| Area | 7885 mm² | 3135 mm² (40 % of A) | 3120 mm² (40 % of A) |
| Layers | 2 | 2 | 2 |
| Vias | | 45 signal (78 including GND stitching) | 53 signal (96 including GND stitching) |
| KiCad DRC | 0 errors, 0 unconnected | **0 errors, 0 unconnected**, 122 warnings, all silkscreen | **0 errors, 0 unconnected**, 128 warnings, all silkscreen |
| Holes and corners | | 4 × M3, 3 mm radius | 4 × M3, 3 mm radius |
| Film caps C6/C6B | top | back | back |
| Stack height | | ≈ 37.3 mm (1.47 in) | ≈ 37.3 mm (1.47 in) |

**Stack height.** The board is 1.6 mm thick. The back caps are 28 mm tall: that is the JURCC C47279143 body,
31 × 16.5 × 28 mm, from `audit/E1-2026-12-09/BLOCKS.md`. I did not find the KNSCHA C55250713 height in the repo. It
uses the same 27.5 mm pitch footprint, and I assumed it is no taller. The tallest top part is C3, a 6.3 × 7.7 mm
polymer can: 7.7 mm, from its footprint size code. J3 (JST PH vertical) is about 6 mm. Adding these up: 28 + 1.6 + 7.7
≈ 37.3 mm. These are model and datasheet figures, not measurements. Putting one cap on each side does not help, because
it gives 28 + 1.6 + 28 ≈ 57.6 mm. So P keeps both caps on the back too.

### Size search

S started at 55 × 55 mm and went in roughly 2 mm steps:

| Try | Result |
|---|---|
| 55 × 55 | No place for 3 parts (Q6, U5, Q7) |
| 56 × 56 | No place for 2 parts |
| 57 × 53, 55 × 57 | No place for 1–2 parts |
| 57 × 57 | Routes clean |
| **57 × 55** | **Routes clean**: the smallest |

Two layers closed, so I did not try 4 layers. The limit is the room left after the 2.5 mm HV keep-outs, not routing.
On the 57 × 55 board, the top-side courtyards cover only 45 % of the board.

**P at 60 × 44 does not fit this layout.** At 60 mm wide, 48 and 50 mm tall leave Q7 without a place, and 52 mm routes
clean. To reach 44 mm, the HV section would need a different arrangement, not a shrink:

- The T1 secondary and its square, the chain rows, and the SCR and T2 row are stacked top to bottom, and together they
  need about 50 mm.
- The courtyards alone are 53 % of 60 × 44, or 61 % with the four hole keep-outs. On top of that come the 2.5 mm HV gaps.
  That is past the 60 % that two layers usually route.

This is a real design job. I have not started it.

## Dropped parts

These are bench-only parts.

| Part | Why it's dropped | Net left dangling? |
|---|---|---|
| J2 | Bench header | No: each of its nets still reaches J1 |
| D20, R400, R410, R420, R430 | Charged-lamp chain | No: LC1–LC3 and LEDA leave with them |
| J4 | SCR/D4 swap pads | No: GND |
| J5 | SCR/D4 swap pads | No: its net GO still joins R32, R33, C13 and Q8 |

No part had to be kept to avoid a dangling net. As in `gen_board_a.py`, T1B and C4B (the second-source charger) are
not fitted.

## What moved, compared with gen_board_a.py

- **HV trunk.** A straight trunk runs from D3 down the right side to T2 P1. D4, D5 and D6 sit in a column to the right
  of it:
  - D4 has pin 1 down, so D4 and D5 meet on HV.
  - The column is spaced so that the GND pads are 2.5 mm clear of HV.
- **SB lead.** It drops to B.Cu next to T1 and comes up under the polarity square. Logan's version ran a 10 mm loop on
  F.Cu around the square. This puts some HV copper on the back under the cap bodies.
- **Chain rows.** The rows move up under the square. The dump row (R16, R17, Q4) sits under them. DG keeps Logan's
  locked stub away from DMPD.
- **SCR and wire pads.** T2's wire pads (S2, P2, P1), E2 and the SCR (tab over P2) run along the bottom edge.
  - R35 stands upright left of Q8.
  - When the board is short, R35 drops just enough to keep its GND pad 2.5 mm from DMPD, and SCRK takes a short jog.
- **J1 and J3.** J1 (JST GH) sits on the left edge with its mouth out. J3 (battery) is top left.
- **C6/C6B.** Both are on the back, between the trunk and the left side. C6B ends above the T2 wire pads, so their
  joints stay reachable.
- **Other parts.** Every other part is packed by `pack()` in `gen_board_collar.py`, group by group, as close as it fits
  to the pins it wires to. The packer stays clear of fixed parts, the holes and the HV/MV class gaps.

**Finishing steps:** these are Logan's `prune`, `stitch`, `pours`, `drc_prune` and `finish_routes`, unchanged in
behaviour, plus four additions, which live only in this folder:

- 1 mm no-via strips run along the edges.
- A GND pour island with no via gets one, never in an SMD pad.
- GND pads that the pour reaches with fewer than 2 spokes are set to a solid connection: S R29.2; P R10.2, R15.2,
  Q6.2, C20.2. These are small pads, and JLC reflows them.
- Router GND tracks that break the edge rule are dropped when the pours carry GND anyway.

## Logan's checks

I ran Logan's checks from a scratch copy of `hardware/stimulus` with KiCad 10.0.8. The full logs are in
`boards/*/checks.txt`.

| Check | S 57 × 55 | P 60 × 52 |
|---|---|---|
| `checks/kicad_check.py drc` (error level) | PASS, 0 errors | PASS, 0 errors |
| `checks/rules_fire.py`: the custom HV/MV rules fire on deliberate breaks, and the unbroken board has 0 clearance errors | PASS, all cases | PASS, all cases |
| `checks/drc_record.py`: every severity | PASS: 0 errors, 0 unconnected, 122 silk warnings | PASS: 0 errors, 0 unconnected, 128 silk warnings |
| `checks/via_in_pad.py` | PASS, 0 | PASS, 0 |
| `checks/jlc_rotation.py`: EasyEDA rotation, origin and pin names | PASS: 79 parts, 0 problems | PASS: 79 parts, 0 problems |

`drc_record` notes "no courtyard: C6, C6B". The KiCad `C_Rect` footprint has none once it is flipped to the back. The
pads are still checked. I did not apply the following checks to these boards:

- The sims and `stress.py`: the circuit is unchanged.
- `gen_sch.py`: Logan's netlist, unchanged.
- `fab_a.py --check` and `gen_sch_kicad_a.py --check`: both are tied to board A's own files.

## Files

```
gen_board_collar.py       copy of gen_board_a.py, changed as above (place / finish)
run_variants.py           8 Freerouting copies at once, one cost model each; best by KiCad DRC, then fewest vias
boards/S_57x55/           collar.kicad_pcb/.kicad_pro/.kicad_dru, route.ses (the chosen route), route_runs.json
boards/P_60x52/           (all 8 runs), drc.json, result.json, checks.txt
fab_preview/<board>/      PREVIEW ONLY, NOT AN ORDER: render_top/bottom/3q.png, placement.png, copper_top/bottom.png,
                          collar_<board>.step, gerbers/ (copper, mask, paste, silk, edge, drill)
```

To rebuild:

1. Run `hardware/stimulus/gen/gen_sch.py`.
2. Run KiCad 10's python: `python gen_board_collar.py finish S 57 55 boards/S_57x55 boards/S_57x55/route.ses`.
3. To route again, run `run_variants.py S 57 55 OUTDIR --copies 8`. It needs Java 21 and the patched Freerouting 2.0.1
   jar in `FREEROUTING_JAR`.

The kept boards come from `finish` on the chosen `.ses` with the committed code. `route_runs.json` records each run as
scored during the search.

**Routing:** 8 copies at once with via cost 30–100:

| Board | Best run | Time for 8 copies |
|---|---|---|
| S | Run 3, via 50 / direction 2.5 | ~80 s |
| P | Run 3, via 50 / direction 2.5 | ~80 s |

## Tools

All of this ran on sidewinderzz's Lenovo Yoga laptop (Windows 11, ARM64):

- KiCad 10.0.8 ARM64, installed per-user with winget, with its bundled Python 3.11 and pcbnew.
- Microsoft OpenJDK 21.0.12.
- Freerouting 2.0.1, patched: `freerouting-2.0.1-nvt.jar` with `stall_passes=8`. This is not Logan's 2.5.0.

As a check of the setup, Logan's own `gen_board_a.py` ran unchanged in a temp copy. It gave 1 error (a starved thermal
on U1 pad 3) and 1 unconnected, where his committed board has 0 and 0. I put that down to the router version
(2.0.1 against his 2.5.0).

## Assumptions

- **The collar envelope is unknown.** S is simply the smallest that routes. P's 60 × 44 is the counterweight footprint
  from the brief.
- **The Wio L1 is unmeasured.** Nothing here is placed against it.
- **T2 (the output transformer) is off-board,** as in Logan's design. Only its three wire pads are on the board.
- **The caps are on the back,** so HV goes through the board:
  - C6/C6B pins, the trunk junction and the SB via.
  - The back caps are THT and "not for reflow" (BLOCKS.md), so they are hand-soldered after JLC assembly.
- **The silkscreen has not been tidied:** all 122 and 128 DRC warnings are silk overlaps.

## Risks

- **Any change to the circuit means placing and routing again.**
  - The placement is generated, so re-running it is cheap.
  - The HV hand routes are written for this geometry, though. A new HV part or net needs a new hand route.
- **HV now crosses the board and runs on B.Cu** under the cap bodies (the SB lead, the cap pins). A creepage review on
  the back is needed, including whether the cap body touches copper and the conformal coating plan.
- **D5's and D6's courtyards reach the board edge.** The pads and bodies sit inside the board.
- The board is still single-sourced on the same parts as board A. Nothing in this proposal re-checks stock.
- The router is 2.0.1, not 2.5.0. Logan should re-route with his own tools before relying on these boards.
