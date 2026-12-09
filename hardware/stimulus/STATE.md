# STATE — Open Pasture pulse board

Status (2026-12-08): Stage 1, collar pulse stage, **six output options + MARXE, none chosen, nothing built**. Where each option stands: `options/README.md` (start there). Shared front end and history: BLOCKS.md. Requirements: DESIGN.md (note: 1 J per shock vs per pulse is unresolved, see options/interface.md). Checks: `checks/checks.json` (charger, system sim for A, schematic self-check, D system sim advisory).
Revision in progress: none yet   Revisions used (never reused): none
Review pages: none yet

## Stages
Mark a stage done only when its exit condition is true. Strike through, don't delete.

| # | Stage | Exit condition | Done |
| --- | --- | --- | --- |
| 0 | Perfboard proof (PROPOSED, `SCOPE.md` §5) | Bench circuit hits V_MAX, fires into 500 Ω, abuse tests T3-T9 pass on the multimeter | |
| 1 | Requirements | `REQUIREMENTS.md` answered by the owner; breakout/perfboard ruled out | |
| 2 | Parts | Every part in `parts_research.md` with pinout, land pattern, temp rating, stock, source URL; real 3D model seen for user-handled and tall parts | |
| 3 | Schematic | Generated from code; netlist self-check passes | |
| 4 | Fit check | Artifact page with the to-scale picture and size table (mm + in) approved by the owner | |
| 5 | Placement | Fixed parts and critical loops locked; back side checked | |
| 6 | Routing | Best run chosen by DRC count, not router score; vias out of SMD pads | |
| 7 | 3D and mechanical | Access check done for every user-handled part; renders looked at, then published and approved by the owner | |
| 8 | Fab files | `checks/run_all.py` all PASS (DRC included, nothing skipped) on the current design | |
| 9 | Audit | `AUDIT.md` round with no open BLOCKER or BUG; earlier fixes re-confirmed | |
| 10 | Order | `checks/release.py` released `fab/<rev>/`; committed the same day; row in `ORDERS.md` | |
| 11 | Bring-up | Bring-up tests from `REQUIREMENTS.md` run and recorded below; RISK items checked; lessons in `LESSONS.md` | |

## Decisions already made (do not re-ask)
- **2026-12-08 (owner, #116):** the collar pulse stage, not a bench board; **output transformer to kV**; ~~600 V~~ **~300 V single-rail storage** (reversed same day after Claude's correction);
  patents not a design input for now. 1 J per shock as 3-4 pulses (owner, after the output sweep); voltage multipliers
  (charger to 600 V, or transformerless output) set aside on Claude's reasoning only, not ruled out.
- **1 J stored for cattle** (owner, 2026-12-08, decisions #113): 33 µF at 250 V is the 1 J fit; caps swapped bigger or smaller
  from there. Firmware ceiling 1000 mJ. Cattle only: the sheep variant in `DESIGN.md` is dropped.
- **Mechanical waits for hardware** (owner, 2026-12-08): enclosure, strap, electrodes and the board's place on the collar are
  not decided until there is working hardware. So rev A is a bench board and depends on none of them.
- **No welfare trial, no "independent validation" gate** (owner, 2026-12-08: that wording was ChatGPT's). Bench evidence is a
  spark, a fence tester and stored energy from the cap voltage; no scope purchase.
- **No hardware rate limit** (owner, 2026-12-08): firmware limits are enough; a frozen MCU stops the ARM wave, which stops charging.
- **Levels 0.25 / 0.5 / 1.0 J** (owner, 2026-12-08), firmware `LEVEL_ENERGY_MJ`.
- **Skip perfboard; rev A is a JLC-assembled bench PCB** (owner, 2026-12-08), replacing stage 0 (#48 LEANING).
- Topology idea (SCR capacitor discharge, fence-charger style, dialed back) is the owner's leaning (#43 LEANING). Topology idea (SCR capacitor discharge, fence-charger style, dialed back) is the owner's leaning, **not a final choice** (`docs/decisions.md` #43 LEANING). Don't treat it as decided.

- 2026-11-26 Owner leans hard toward SCR + storage cap with the §8 trigger, and delegated the detailed design to Claude ("keep deciding best design"). Claude's choices: `DESIGN.md` (PROPOSED, not owner choices).

## ~~Sprint: rev A bench board (planned 2026-12-08, PROPOSED (Claude))~~ dropped 2026-12-08 (owner, #116): design the collar's real pulse stage, not a bench prototype. Kept below as history; the rules that still hold (HV clearances, fault-injection pads, current-limited charge, freezer run) carry into the collar design.
**Goal:** fab files for a board that charges a swappable cap to 250 V from one Li-ion cell, driven by an L1's ARM and FIRE,
and fires through an off-board transformer into a 500 Ω load or spark gap. A bench board, not the collar board.

**Rev A rules** (why in brackets):
- Bench size, ~60 × 80 mm (2.4 × 3.1 in) est, 2 layers, 4 corner holes (mechanical isn't decided; room to probe).
- Storage cap **through-hole**, 5 and 7.5 mm pitch pads, 18 mm keep-out: swapped by iron, 10-47 µF (owner: "swap bigger or
  smaller caps"). Default fit: AISHI EWH2WM330L20C36T, 33 µF 450 V, 16 × 20 mm, -40..105 °C, LCSC C2923779, $0.38, 2,263 in
  stock (JLC live, 2026-12-08).
- **Transformer off-board** on screw terminals: kV never on the PCB, and any transformer can be tried.
- HV net class with KiCad clearance and creepage rules (≥ 2.5 mm at 265 V, est from IPC-2221B uncoated, to confirm), a slot
  between the HV and logic sides.
- Logic header to the L1: VBAT, GND, ARM, FIRE, VCAP_SENSE. Multimeter pads: VCAP through a safe divider, CHG, DONE.
- A "charged" LED on the cap side (bench safety).
- **Charge current limited so the collar never browns out** (owner, 2026-12-08: "reliable, slower charge" over a fast one):
  ~2-3 s to 1 J est, plus a bulk cap on the collar supply. Firmware timing must follow the measured charge time:
  `ARM_LEAD_MS` 2000 + `FIRE_GRACE_MS` 1500 and `CHARGE_TIMEOUT_MS` 3000 (`limits.hpp`) would fault a 3 s charge.
- Solder jumpers and pads to inject faults without cutting traces (ARM held high, feedback open, cap out, SCR shorted):
  every fault must end in no pulse and a firmware fault, never a bigger pulse (T3-T9).
- Bench procedure includes a freezer run (~-18 °C): charge time and spark, cold vs warm.
- JLC places the SMD parts; the owner fits the cap, terminals and header (owner profile).

**Days:**
| Day | Who | Work | Exit |
| --- | --- | --- | --- |
| 1 | Claude | Refresh `DESIGN.md` (cattle, 1 J, the charger below); ngspice: charge time from 3.0-4.2 V, OV cut, dump, discharge into 500 Ω through a transformer model (delivered vs stored, INF); every part with live JLC stock | Sims run as `checks/`; no part under 100 in stock |
| 2 | Claude | Schematic generated from code (wideband-work's generator as the start), ERC 0; pin map to the L1; placement, routing with Freerouting 2.5.0 (and pcbcraft if the owner OKs running it) as attempt rows; DRC 0 with the HV rules; 3D render; fit page | `run_all.py` all PASS |
| 3 | Claude, then a 2nd model | `audit_pack.py` → Codex audit → fixes; `release.py` → `fab/A/`; bench procedure (discharge first, spark gap, fence tester, T1-T9) | Audit with no open BLOCKER/BUG |
| order | **owner** | JLC order (money) | Row in `ORDERS.md` |
| bring-up | owner + Claude | T1-T9 on the multimeter, spark, fence tester, an L1 driving ARM/FIRE, GPS watched while it fires | Results below |

## Open questions (with Claude's proposed default)
- ~~**Charger chip**~~ DECIDED day 1 (2026-12-08, PROPOSED (Claude)): **discrete flyback** on a TDK ATB322524 xenon-flash
  transformer, peak-current cut in hardware, frequency from firmware; LT3751 not needed. Sim passes (`sim/charger.py`).
  Pass marks changed once after the first runs, with why in the script: peak current 1.0 → 1.2 A (TDK DC-bias curve),
  charge-time gate at 3.0 → 3.5 V (the collar never pulses below 15 % battery). At 3.0 V the charge is 3.3 s and the
  firmware's 3 s timeout skips the pulse.
- (history) **Charger chip (found 2026-12-08):** the v0 pick LT3750 has **3 in stock** at JLC ($10.74, live 2026-12-08). LT3751 is in
  stock (C671369, 2,438, $11.68, HTSSOP-20) but needs VCC ≥ 4.75 V, so a 5 V boost beside it. Third way: a discrete flyback
  whose MOSFET is driven by the AC-coupled ARM wave itself (no wave, no charging; cheapest; charge control in firmware,
  ceiling still in the cap + OV cut). Default: decide on day 1 by simulation, lean discrete if the sim is clean.
- Pulse transformer: the long-pole part; owner unsure (2026-12-08, "idk"), so Claude picks on day 1 and says why. Default for the bench: a small battery fence energiser's output transformer, the
  energiser also a reference to measure with the same fence tester. A scooter CDI coil (v0 pick) likely steps up too far.
- Board size and place on the collar: waits for hardware (owner).

- 2026-12-08: first board file `gen/gen_pcb.py` -> `gen/out/stimulus_all.kicad_pcb` (all six variants' 325 footprints, 248 nets,
  zoned by voltage, unrouted; sizes in BLOCKS.md B9). Not a layout: no DRC check until routed.

## Checks
<!-- checks:start -->
| Check | Result | Summary | Date | Files (sha256/12) |
| --- | --- | --- | --- | --- |
| charger sim, current design: 0.33 J to ~312 V on 6.8 uF (ngspice) | PASS | PASS charger sim | 2026-12-08 | `charger.py` ecd197371331 |
| system sim: whole stage through 7 safety sequences (ngspice, averaged charger) | PASS | PASS system sim | 2026-12-08 | `system.py` 5961220bb6d6, `charger.py` ecd197371331 |

Written by `checks/run_all.py` at commit 2053fc0. Don't edit by hand.
<!-- checks:end -->

## Bring-up results
| Test | Board # | Reading | Pass? | Date |
| --- | --- | --- | --- | --- |

## Firmware tested on
| Board revision | Firmware commit | Result |
| --- | --- | --- |

## Open
- **First-generation candidate: A** (PROPOSED, Claude, 2026-12-08, owner asked for convergence): [CANDIDATE.md](CANDIDATE.md), ready for
  independent electrical review. Not authorised for fabrication or animal use. Store now 10 + 6.8 µF on the board (XFMR variant).
- **Sourcing check, all 62 LCSC parts (jlc_get_parts, 2026-12-08; lifecycle from DigiKey/Mouser via pcbparts):** none gone.
  - Fixed: 1 nF C0G Samsung C1791 is End of Life (Mouser) → Yageo CC0805JRNPO9BN102 C62774, 619k stock.
  - TDK ATB322524 (C249001) NRND, 641 stock: the XR6014D second source (C52766632, 998 stock, not fitted) stays the fallback.
  - 22 µF 25 V X5R Samsung C45783 marked Obsolete (DigiKey) but a JLC basic part with 4.1 M stock; kept. Fallback
    Samsung CL21A226MAYNNNE C602037 (250k) or HRE C6119899 (626k, no datasheet).
  - Thin stock (< 1500): film caps C47279117 (90, SPLIT), C47279143 (131, XFMR store), C47279112 (793, Marx),
    C47279082 (900); 2 W 2512 C2075262 (904, MARXE); LM4041 HGSEMI C42421636 (1367). The JURCC film line is the
    supply risk: every architecture's store is one maker's thin stock. A second film maker is the next sourcing job,
    sized once the store capacitance follows the energy research assumption (`options/energy-decision.md`).
  - **Second film maker found** (jlc_search, ≥ 4.7 µF ≥ 400 V film, 2026-12-08): KNSCHA polypropylene, same 27.5 mm
    pitch as JURCC: 10 µF 500 V C55250713 (1390, $0.85), 10 µF 800 V C55250710 (1157), 5 µF 600 V C55250715 (1722,
    $0.38); CRC 10 µF 500 V C47089334 (50); JURCC 10 µF 600 V C47279075 (383). KNSCHA and CRC list no datasheet on JLC:
    box size, dv/dt and pulse current unconfirmed. For A at the 0.45 J research assumption (~16-17.5 µF): two 27.5 mm
    positions, fitted 10 + 10 µF (20 µF; firmware charges to ~283 V) or 10 + 5 µF (15 µF, ~0.41 J at 312 V). Catch:
    20 µF at the 330 V OV cut stores 1.09 J and 1.76 J at the TVS's 420 V, over the 1 J stored hard cap: the cap rule
    and the OV cut must be re-set together if the store grows. Schematic unchanged (still 6.8 µF) until then.
  - UMW MOC3052SM (C3014301) states only VISO 5 kV, no VIORM: rating question already in `options/B-marx.md`.
