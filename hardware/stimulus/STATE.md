# STATE: Fencecraft pulse board

Status (2026-12-22): **v1 (file letter B) ORDERED from JLCPCB 2026-12-15, 5 boards all assembled, $228.38 paid (`ORDERS.md`). Letter B is now used for good. JLC's placement check approved 2026-12-21 (Claude, owner's OK): 85/85 parts, only U2 revised by JLC (pin 1 bottom-left, matches the board), pin 1 of all 25 polarised parts matches `board/stimulus_b.kicad_pcb`. In assembly 2026-12-23 (bare boards passed JLC's electrical test), not shipped. Next: bring-up when they arrive (`docs/bringup-v1.md`).**
Earlier status (2026-12-11): v1 in stage 3, released to `fab/B/` at d5a124e.
**Re-released at d5a124e (2026-12-11): the Fencecraft logo and project text added to the back silkscreen, silk only (`gen/patch_b_logo.py`, AUDIT round 9).** Before that, at 83bd3d4, after sidewinderzz PR #117 (AUDIT round 8): GND pour back to 2.5 mm from D4/Q4's 345 V pads (was 0.20), front DANGER label moved onto the board, a 17 mm dangling track deleted (`gen/patch_b_2026_12_11b.py`). DRC 0 / 0, 132 warnings.
Manufacturing data checked; an experimental bench build; full voltage unproven until T1's winding capacitance is measured
(readiness: `docs/readiness-v1.md`). Codex PRs #111-#116 merged and triaged, every BUG/BLOCKER fixed, no new copper
needed. Rebuild: dcd34dc board + `gen/patch_b_2026_12_11.py` (`checks/board_b_recipe.py`). Bring-up drive: a Wio running
the collar firmware (`docs/bringup-v1.md`). The outside
assessment (`review/PROMPT-assess-v1-2026-12-11.md`) is done: Codex PRs #115 and #116, both yes-after, conditions triaged.

Everything before 2026-12-11 (parts findings P1-P17 with their evidence, layout runs L1-L9 and H1-H13, the dropped rev A
sprint, the waiting list W1-W6, sourcing checks, rev A notes): [archive/STATE-to-2026-12-11.md](archive/STATE-to-2026-12-11.md),
verbatim. A citation like "STATE.md P13" in code or docs means that file's "Parts stage findings" table. Older:
[archive/STATE-history.md](archive/STATE-history.md).

Talking to the owner: call this board **v1** (owner, 2026-12-10). "B" is only the file letter; never say "rev B" to him.
Revision in progress: none   Revisions used (never reused): A (bench 95 × 83, designed 2026-12-09, never ordered), B = v1 (collar 68 × 60,
fab/B/ at d5a124e, ordered 2026-12-15). Any change to the board is a new letter.
Pictures of v1 as released (d5a124e): `renders/B/README.md`, from the board file and from the released Gerbers. Older fit-check page (before fab files): https://claude.ai/artifact/7A2Fz4iuQvjQhPrMqwPymR (2026-12-10, source `renders/B/index.html`)

## v1 prep: three stages (owner, 2026-12-10, CHOSEN, #129): finished with the order on 2026-12-15
1 Design (done 2026-12-10) → 2 Audits, engineering, math (done 2026-12-10, hardware-only weak points E1/E4/E7/E8/E9/E14
and F-B7 go to bring-up) → 3 Ready to order? (ordered). Any stage can send it back to the previous one; record each step
back here with the date and why. Exit conditions PROPOSED (Claude): stage 3 = fab files built and checked,
`checks/release.py` passes, owner says order.

## Decisions in force (owner; why in `../../docs/decisions.md` or the archive)
- **Transformer output only** (#116, 2026-12-09); ~300 V single-rail store; delivery sensed by a secondary shunt + VCAP drop.
- **1 J stored ceiling** with the OV cut working, ~1.6 J on a failed cut accepted (#113). Levels 0.25 / 0.5 / 1.0 J.
- **Store 10 + 5 µF KNSCHA film = 15 µF** (#121): 0.73 J at 312 V; 0.98 J worst case with the cut working (345 V, +10 % C); ~1.6 J if the cut fails (TVS 442 V).
- **OV cut raised:** R10 41.2 kΩ 0.1 %, cut 333 V nominal, 322-345 V worst case; TVS 2 × SMBJ180A (400-442 V); silk "DANGER 345 V".
- **VCAP scale:** R27 82.5 kΩ, store = 133.8 × VCAP (312 V reads 2.33 V; 418 V fault reads 3.12 V).
- **Fixes applied:** TP2021 OV cut on VBAT, lighter pump, R290 on FIRE (P1-P3); D4 = S5MC (E7-1); F1 1 A fuse on the
  charger branch (E4-1); Q1 AO3422 and R35 full-terminal land (Codex CP3/CP4, 2026-12-11).
- **No hardware rate limit** (2026-12-08): firmware limits are enough; a frozen MCU stops the ARM wave, so charging stops.
- **Lockout at the species energy ceiling, not the charge target;** vmax and charge timeout set per collar from bring-up
  (PROPOSED (Claude), applied 2026-12-11 on "act on assessment"; proportionality review).
- **T2 reference first:** measure the owner's own fence energiser (transformer and output) alongside v1; buy nothing for it
  (owner, 2026-12-11).
- **v1 keeps the bench header J2 and the charged lamp** (2026-12-10). C1/C2 keep C45783 (2026-12-10).
- **T2 never a jumper:** a stand-in transformer must give ≥ 7 µH series inductance (SCR 50 A/µs at 345 V, E2-2), else
  an air-core coil in the primary lead. T2 core: EI steel and nanocrystalline both open (2026-12-10).
- LEANING (owner, 2026-12-10): pulse stage and T2 in the top unit, electrodes down the strap; Monil-style electrode
  bars, no chains; power feed split at the cell (deferred to a Wio in hand; the board keeps both J3 and J1 VBAT);
  assembled count probably 5 (decide at the order).
- Time is fine, board orders are not (2026-12-10): reason longer, order once.

## Open
- **J1 can't be used in the collar as laid out** (mock-up, 2026-12-23): it opens toward T2, 0.5 mm away. v1: wire the Wio to J2 (same six signals, faces up). Next letter: J1 facing up or on another edge.
- **T1 winding capacitance** (pre-mortem PM-3): 40 pF in sim never reaches 312 V; only a board shows it.
- CP2 HIT sim still 0.5 Ω (NOTE). (`pinmap.csv` has HIT and the Wio pads since A4, 2026-12-11.)
- Wio pads (02, 29, 09, 10) INFERRED from Seeed's drawing: verify on a Wio in hand.
- R36 0.1 Ω shunt peak 3.9 W on ~50 µs pulses (P15, RISK accepted for v1).
- **HIT at stage 3 (2026-12-12, `audit/FINDINGS-B-math-claude-2026-12-12.md`):** T2's secondary must be phased so S2 swings positive (M1), and 0.1 Ω may miss deliveries above ~1-2 kΩ (M2): 0.33 Ω spares on the buy list. Nothing for the order.
- **Collar version, not v1:** no charged lamp (47 % of the HV bleed, unseen in a sealed collar; proportionality review
  P1); collar-size layout from PR #80 in `archive/collar-layout-pr80/` (never built) needs F1, S5MC D4, re-route with 2.5 mm, see its README;
  cost ideas in `docs/cost-v1-2026-12-11.md`.
- T2 part and size (estimate 2026-12-13: 150-300 g, 45-58 mm; insulation for the 24.5 kV open-air peak sets it,
  `docs/t2-core-2026-12-10.md` "Size and mass"); electrode anchor design. T2: measure the owner's energiser first (#137), sheet `docs/t2-energiser-reference.md` (2026-12-12). Maker spec for quotes `docs/t2-spec.md` and how to ask (Alibaba step by step, a message per kind of maker) `docs/t2-rfq.md` (2026-12-12). First inquiry sent by the owner 2026-12-16, waiting: `audit/t2-quotes/tianwang-ee57.md`.

## Later: still true, not needed before the order
Found in the 2026-12-11 cross-check of v1 against every audit and decision (Claude, PROPOSED). None of these changes the
copper or blocks the order. Each row says when it starts to matter; move it to Open then, or delete it once done.

| Item | Where | Matters when |
| --- | --- | --- |
| `checks/release.py` counts any change in the whole repo (app, server, site) as a design change since the audited commit, so a re-release needs a fresh audit round or a gate limited to `hardware/stimulus/` | `checks/release.py` `design_changes` | next release |
| C1/C2 C45783 Obsolete at DigiKey (JLC holds 4.2 M, 2026-12-12): pick a replacement 22 µF 0805 | BOM | next release |
| BOM labels: C1/C2 read "16V" and C3 "6.3V" though the parts are rated higher; R40's footprint label (known; the part fits) | `fab/B/stimulus_b-bom.csv` (hashed: fix only in a new release) | next release |
| Release manifest lacks the all-severity DRC record and source hashes (B-R1); `drc.json` predates PR #117 | `checks/release.py`, `fab/B/` | next release |
| H1/H2 reference text prints up to ~1 mm past the top edge (cosmetic, JLC trims it) | silkscreen | next release |
| Thin HV gaps inside T1, Q4, D3 and Q8 (0.65-2 mm, under the 2.5 mm class) are exempted in DRC | `stimulus_b.kicad_dru` "inside" rules | before any ★ test: coat first (handling step 4) |
| T4★ alone can't prove the OV cut acted (Codex #115 C1); `run` now stops above 365 V if it doesn't | `docs/bringup-v1.md` T4★ | stage 2 |
| T1 winding capacitance may stall the charge below 312 V | Open, above | first board on the bench |
| ARM on an NFC pin (pad 09) at ~45 kHz; R35 joint; Q1 at a low cell | `docs/bringup-v1.md` v1 notes, T0 | first board on the bench |
| Stale text: Status names only the first patch (the recipe runs all three) | Status above | next docs pass |
| CP2 HIT sim still uses 0.5 Ω; it also has a diode across the SCR (DSCRB) where the board has D4 across the store (findings M3) | Open, above; `sim/system.py` | a decision that rests on HIT levels or the post-pulse tail |
| Collar audits (product fit F1-F3, Wio field evidence F1-F3 incl. the GPS supply) are about the collar, not this board | `docs/audits/` | collar version |

## Checks
<!-- checks:start -->
| Check | Result | Summary | Date | Files (sha256/12) |
| --- | --- | --- | --- | --- |
| charger sim, rev A store: 0.33 J to ~312 V on 6.8 uF (ngspice); v1's 10 + 5 uF store is the system-sim check below | PASS | PASS charger sim | 2026-12-11 | `charger.py` ecd197371331 |
| system sim: whole stage through 7 safety sequences (ngspice, averaged charger) | PASS | PASS system sim | 2026-12-11 | `system.py` 34d8d55874b4, `charger.py` ecd197371331 |
| system sim, store 10 + 5 uF (15 uF, 12 uH): T1-T8 (ngspice) | PASS | PASS system sim | 2026-12-11 | `system.py` 34d8d55874b4, `charger.py` ecd197371331 |
| schematic self-check: every variant's netlist (connectivity, required nets, LCSC) | PASS | PASS schematic self-check | 2026-12-11 | `gen_sch.py` 7b34df7bcf48 |
| board A: DRC, error level (HV/MV/LV clearances from board/stimulus_a.kicad_dru) | PASS | DRC 0 errors (report checks/out/stimulus_a-drc.json) | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67, `stimulus_a.kicad_pro` c947f157af90, `stimulus_a.kicad_dru` ce2dee7d6fe7 |
| board A: the custom DRC rules fire (deliberate breaks in a copy: HV-LV, HV-PWR, HV-MV3, a foreign track inside Q4, MV1-LV, HV-HV, edge) | PASS | rules fire: all cases PASS | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67, `stimulus_a.kicad_dru` ce2dee7d6fe7, `rules_fire.py` a40935f2b6bd |
| board A: DRC record, every severity, tied to the board's sha256; no exempt part without a courtyard | PASS | drc record: 0 errors, 0 unconnected, 55 warnings; no courtyard: none; board 4812ee137c67 | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67, `stimulus_a.kicad_pro` c947f157af90, `stimulus_a.kicad_dru` ce2dee7d6fe7, `drc_record.py` cd35559845b0 |
| board A: no via drill in an SMD pad | PASS | via in pad: 0 new, 0 baseline | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67 |
| board A: JLC rotation, origin and pin names from each part's EasyEDA footprint | PASS | jlc rotation: 85 parts measured, 12 need a correction, 0 problem(s) | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67, `jlc_rotation.py` 4de4085607c6, `netlist_XFMR.json` 07580693a8d5 |
| board A: fab files (refuses unless DRC clean and rotation check passes) | PASS | fab files: match the board | 2026-12-11 | `stimulus_a.kicad_pcb` 4812ee137c67, `fab_a.py` 5ace331f5ef8, `stimulus_a-gerbers.zip` 92d8507ae02b, `stimulus_a-bom.csv` 81cda1eb029e, `stimulus_a-cpl.csv` 518eda6afe90, `not-fitted.csv` 94394cc9be6c, `owner-parts.csv` 588b91b1c376 |
| board A: drawn schematic matches the netlist, pin for pin (gen/gen_sch_kicad_a.py --check) | PASS | schematic self-check: 56 nets, 0 problems | 2026-12-11 | `netlist_XFMR.json` 07580693a8d5, `gen_sch_kicad_a.py` 762c39e882df, `B1.kicad_sch` 8cd36d81ccd0, `B2.kicad_sch` ba59e345172f, `B3.kicad_sch` d9e7a7d9fd94, `B4.kicad_sch` c1a5015f1960, `B5.kicad_sch` f9577d651137, `B6.kicad_sch` 671601d71b8d, `B7.kicad_sch` 27f47de5b767, `B8.kicad_sch` 2e87f823c76a, `B9.kicad_sch` 66bc02f5775e, `B11.kicad_sch` d17ecad6702b |
| board B (v1): DRC, error level (HV/MV/LV clearances from board/stimulus_b.kicad_dru) | PASS | DRC 0 errors (report checks/out/stimulus_b-drc.json) | 2026-12-11 | `stimulus_b.kicad_pcb` 92a5cab44468, `stimulus_b.kicad_pro` 745ede3c8c66, `stimulus_b.kicad_dru` 7001259c6b7e |
| board B (v1): no via drill in an SMD pad | PASS | via in pad: 0 new, 0 baseline | 2026-12-11 | `stimulus_b.kicad_pcb` 92a5cab44468 |
| board B (v1): the custom DRC rules fire (same deliberate breaks as board A, in a copy) | PASS | rules fire: all cases PASS | 2026-12-11 | `stimulus_b.kicad_pcb` 92a5cab44468, `stimulus_b.kicad_dru` 7001259c6b7e, `rules_fire.py` a40935f2b6bd |
| board B (v1): DRC record, every severity, tied to the board's sha256; no part without a courtyard (front or back) | PASS | drc record: 0 errors, 0 unconnected, 132 warnings; no courtyard: none; board 92a5cab44468 | 2026-12-11 | `stimulus_b.kicad_pcb` 92a5cab44468, `stimulus_b.kicad_pro` 745ede3c8c66, `stimulus_b.kicad_dru` 7001259c6b7e, `drc_record.py` cd35559845b0 |
| board B (v1): JLC rotation, origin and pin names from each part's EasyEDA footprint | PASS | jlc rotation: 85 parts measured, 12 need a correction, 0 problem(s) | 2026-12-11 | `stimulus_b.kicad_pcb` 92a5cab44468, `jlc_rotation.py` 4de4085607c6, `netlist_XFMR.json` 07580693a8d5 |
| board B (v1): fab files (refuses unless DRC clean and rotation check passes) | PASS | fab files: match the board | 2026-12-11 | `stimulus_b.kicad_pcb` 92a5cab44468, `fab_a.py` 5ace331f5ef8, `stimulus_b-gerbers.zip` 19abfb13a63f, `stimulus_b-bom.csv` 81cda1eb029e, `stimulus_b-cpl.csv` 789fd6ea7ed9, `not-fitted.csv` 110375689c26, `owner-parts.csv` 8ce7ed713eea |
| parts: stress budget, every fitted part against its ratings at 345 V (normal) and 442 V (fault), -40..85 C | PASS | PASS stress budget | 2026-12-11 | `stress.py` 61a25c3335ac, `netlist_XFMR.json` 07580693a8d5 |
| datasheet index: docs/datasheets.md lists every fitted part's datasheet (for reviewers working from the repo) | PASS | PASS datasheet index: 54 parts | 2026-12-11 | `datasheets.py` 03c32b6e2d13, `gen_sch.py` 7b34df7bcf48, `datasheets.md` c5f25c20143b |
| board B (v1): rebuildable from code: the board released at dcd34dc + gen/patch_b_2026_12_11.py + gen/patch_b_2026_12_11b.py = the committed board | PASS | PASS board recipe: dcd34dc + gen/patch_b_2026_12_11.py, _11b.py, patch_b_logo.py = the committed board (97 footprints, 1049 tracks/vias) | 2026-12-11 | `board_b_recipe.py` d88352650577, `patch_b_2026_12_11.py` 7635a9ecf675, `patch_b_2026_12_11b.py` e355ec41a9d1, `stimulus_b.kicad_pcb` 92a5cab44468, `R_2512_FOJAN_L.kicad_mod` a0d549f669f0 |

Written by `checks/run_all.py` at commit 33b943a. Don't edit by hand.
<!-- checks:end -->

## Bring-up results
| Test | Board # | Reading | Pass? | Date |
| --- | --- | --- | --- | --- |

## Firmware tested on
| Board revision | Firmware commit | Result |
| --- | --- | --- |
