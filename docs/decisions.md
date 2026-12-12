# Decisions (active)

The owner's decisions that steer work now, one short row each. Nothing is locked: to change one, change the row, add the
date and the why. Rows that are built, replaced or detail are history: the full text of every row as it stood on
2026-12-11 is in [history/decisions-to-2026-12-11.md](history/decisions-to-2026-12-11.md), older rows in
[history/decisions-log.md](history/decisions-log.md). Numbers are shared across all three files.

**Labels.** CHOSEN (owner) = his choice, build on it. LEANING (owner) = his direction, not final. PROPOSED (agent name) =
an agent's suggestion, never cited as his. OPEN = not decided. **Why:** his words in quotes, or *(inferred)*, or
*not recorded*. Never invent his reason.

## Product and business
| # | Decision | Status | Why |
|---|---|---|---|
| 70 | End goal: real collars to sell; the sim and demo are the proving ground | CHOSEN 2026-11-28 | not recorded |
| 73 | Cattle only for now; sheep later | CHOSEN 2026-11-28 | "bc more immediate data on cows" |
| 16 | Region: Texas panhandle south toward Midland, eastern New Mexico | CHOSEN 2026-11-26 | own operation, family and friends |
| 1, 9 | FOSS, commercial use allowed; whole repo GPL-3.0-or-later | CHOSEN 2026-11-30 | "i like gpl3 copyleft"; "can always change it" |
| 10 | Name: Fencecraft (code paths still say open-pasture) | CHOSEN 2026-11-30 | "Open Pasture" is another project's name |
| 8 | Hardware kits; self-hosting free; optional paid service (hosting, updates, setup, custom work). No price approved | CHOSEN 2026-12-07 | "The foss and business are different but can coexist" |
| 47 | ~$100 a collar target | CHOSEN 2026-11-26 | "Design it as cheaply as possible" |
| 50 | Go/no-go for the whole project: the pulse board must work and be profitable. Criteria not set | CHOSEN 2026-11-26 | his words |
| 115 | Evidence first; FOSS, openpasture and business are three projects; business docs public | CHOSEN 2026-12-07 | "Chatgpt is right..." |
| 110 | Three parts (FOSS, openpasture, business) in one public repo | LEANING 2026-12-07 | "how I would do it for now" |
| 103 | openpasture is a peer: room for both; we may contribute or use their code. Not a gate on our work | CHOSEN 2026-12-01 | "I'm not against my competition" |

## The road
| # | Decision | Status | Why |
|---|---|---|---|
| 133 | **Hardware is active.** Replaces #58 (no commitment to hardware) and #104 (software only). Now: pulse board v1 order and bring-up, then the Wio tracker; software and sim continue alongside | CHOSEN 2026-12-11 (question tool) | not recorded beyond the pick; follows #117, #120 |
| 117 | The pulse module is the dominant priority; other tracks are not advanced for balance's sake | CHOSEN 2026-12-08 | "the critical unresolved hardware dependency" |
| 102 | One engine that is test harness, business simulator and demo; cows only as good as collar and business need. Engine tuning paused since 2026-12-04 | CHOSEN 2026-12-01 | "test the whole business based on the simulator" |
| 120 | One pulse board order: v1, collar size; more engineering and audits first | LEANING 2026-12-10 | "commiting less money for a v1, 1 order" |
| 129 | v1 prep in three stages (design; audits and math; ready to order?), any stage can send it back | CHOSEN 2026-12-10 | not recorded |

## Collar and pulse
| # | Decision | Status | Why |
|---|---|---|---|
| 4 | Fence logic runs on the collar; the radio is never in the cue loop | CHOSEN 2026-11-26 | *(inferred)* fenced when radio or base is down |
| 6, 14 | Real pulse, purpose-built for large animals; no dog-collar 433 MHz triggering | CHOSEN 2026-11-26 | "wants a real pulse" |
| 22 | Own firmware and radio protocol, not Meshtastic | CHOSEN 2026-11-26 | *(inferred)* airtime and flooding don't scale |
| 51 | Zephyr | CHOSEN 2026-12-04 | "Pick it for testing etc" |
| 101 | Board: Seeed Wio Tracker L1 | CHOSEN 2026-12-01 | "we decided on this" |
| 2, 18 | LoRa to a Raspberry Pi base | CHOSEN 2026-11-26 | has a Pi 4 |
| 136 | Comms: LoRa collars, the base is the one cellular-connected device; settled by measuring LoRa range and LTE signal at collar height on his own pastures. Cellular-in-every-collar stays the named alternative, not built | CHOSEN 2026-12-11 (question tool) | not recorded beyond the pick; Claude's reasons: no per-head SIM fees, fits buy-once, sunk Wio/LoRa work, fence runs on the collar so comms never carries the cue |
| 112 | An escaped cow is guided home by her collar (the goal). The heading-based mechanism built for it is interim (#135) | CHOSEN 2026-12-07; mechanism OPEN | "Stop resisting pulsing animals"; numbers PROPOSED (Claude) |
| 111 | A moving fence has an outer ring: a cow through the moving line is held by the bigger fence | CHOSEN 2026-12-07 | "Yes, everywhere" |
| 123, 124 | A cow outside a newly sent fence, or escaped and still within 5 m: the way-home sound, no pulse. Interim (#135) | approved 2026-12-10; reasons Claude's | "Fix notes, then merge" |
| 135 | **Cue behaviour beyond the basic boundary rule stays OPEN until hardware is in hand** (escape, way home, new fence, pockets); **so do the dose counts** (2 per event, 20 per day, 5 s apart: PROPOSED (Claude), interim, revisit with field data). Firmware keeps today's behaviour as interim, kept simple and replaceable; no hardware decision may depend on it. Evidence and models: `firmware/docs/cue-behaviour-open.md` | CHOSEN 2026-12-11 | "I don't want to lock in hardware decisions based on something I can't simulate or don't have any knowledge about" |
| 131 | A pulse-board fault stops pulses only when the board is dangerous; other faults skip one pulse and alert | CHOSEN 2026-12-11 | "when u start not pulsing bc of a cow feelings, then the cows get out" |
| 132 | Lockout at the species energy ceiling, not the charge target; vmax and charge timeout per collar from bring-up | PROPOSED (Claude), applied 2026-12-11 on "act on assessment" | proportionality review |
| 113 | Cattle pulse: **1 J stored ceiling** with the OV cut working (worst threshold, +10 % caps); a failed OV cut falls to the TVS at ~1.6 J, accepted. Levels 0.25 / 0.5 / 1.0 J | CHOSEN 2026-12-08, clarified 2026-12-10 | "1 joul then and its math from there" |
| 113 open | Whether 1 J is per pulse or per shock. As built: per pulse; the 5 s minimum gap rules out a train by default (interim, #135). The board could recharge a 0.25 J pulse in under 1 s (sim) | OPEN ("I don't know", 2026-12-08) | |
| 116 | Pulse stage: the collar's real stage; output transformer to kV, **transformer only** (multipliers, Marx, split rail, hybrid, direct all out); ~300 V single-rail store; delivery sensed by a secondary shunt plus the store's drop; patents not an input for now; first generation must be buildable, affordable and reproducible now, no custom magnetics as a prerequisite | CHOSEN 2026-12-08/09 | "We decided on transformer right" |
| 121 | Store 10 + 5 µF KNSCHA film (15 µF) | CHOSEN 2026-12-10 | only rated parts in stock; fault case under 1 J |
| 137 | T2 path: measure a fence energiser he already has (transformer and output waveform) as the reference, alongside v1; buy nothing for it | CHOSEN 2026-12-11 (question tool) | not recorded |
| 138 | Top unit solar: design around 1 × Voltaic P123 (66 × 66, 0.6 W) with two cells; hold the 141 mm length until physical evidence says more is needed. Do not grow the unit; if anything shrink it. Other form factors are exploration only | CHOSEN 2026-12-11 (question tool) | "I'm not wanting to expand the size of this thing. If anything, shrink it." Study: `hardware/collar/README.md` |
| 139 | Collar power: work may proceed on estimates; decisions (receiver, still-gate, panel) wait for real measurements, starting with the Wio's GPS current | CHOSEN 2026-12-12 (question tool) | "Any work based on estimate and decisions based on real measurements" |
| 127, 128 | Top unit grows around v1 and T2: concept 1, 75 × 141 × 58 mm, two 18650 cells. Weights wait for real parts | CHOSEN 2026-12-10 | "plan the weights till I have ordered stuff" |

## Herd moves, cows and app
| # | Decision | Status | Why |
|---|---|---|---|
| 97 | A fence move changes the enclosure and cues, never where a cow wants to go | CHOSEN 2026-11-30 | "we cant make them move towards that" |
| 107, 109 | Keep improving the guided move; a rotation's moves are guided | CHOSEN 2026-12-02/04 | "keep working on it till it's perfected" |
| 130 | A guided move shrinks again only once the herd runs the last step (2/3 share PROPOSED) | CHOSEN 2026-12-11 | "Wait for the herd" |
| 119 | No water hold in guided moves; the move screen warns when the new paddock has no water | LEANING 2026-12-09 | "cows will follow each other too" |
| 108 | Move-mode report rate stays a setting until mesh and battery tests | CHOSEN 2026-12-02 | "shouldn't fully pick permanently" |
| 106 | Off fence / back on per animal (`FENCE_OFF`) | CHOSEN 2026-12-01 | trailer, barn, vet |
| 122 | Simulated-ranch presets run continuous GPS | CHOSEN 2026-12-10 | 29 vs 11 crossings, same seed |
| 140 | Archive used paddocks when removed from active planning; retain their history | CHOSEN 2026-12-12 | "Archive used paddocks and retain their history" |
| 141 | OpenPasture parity, first four: paddock import (KML/KMZ/GeoJSON), herd records (sold/died/culled/moved off, CSV import), chute day records (fit checks, grass heights), phone push alerts (web push, no account) | CHOSEN 2026-12-12 | "I want more parity with open pasture"; picked all four |
| 100 | Paddocks at the centre of the app; polish, not redesign (2026-12-07) | CHOSEN 2026-12-01 | "nail down paddocks way more" |
| 65, 76, 91 | Sandbox per browser id, on its own fast clock; live ranch view-only | CHOSEN 2026-11-27/30 | built; why in history |

## How work is done
| # | Decision | Status | Why |
|---|---|---|---|
| 114 | PLAN.md is the one state file; questions go through the question tool | CHOSEN 2026-12-07 | "U keep dumping questions on me" |
| 125 | Codex work arrives as one PR per task; Claude commits straight to `main` | CHOSEN 2026-12-10 | not recorded |
| 126 | Demos and results are never staged | CHOSEN 2026-12-10 | not recorded |
| 134 | Active docs hold current state only; history lives in `docs/history/` and git. Process cut to the rules in AGENTS.md | CHOSEN 2026-12-11 | "too expensive in context, maintenance and instructional complexity" |
| 142 | Depth in the physical product over breadth. Where reasoning pays: GNSS and power architecture, complete collar packaging (very high); embedded cellular base, manufacturing and component integration (high); OpenCollar reuse (moderate-high); cattle sim realism (limited until new evidence); more general software features (moderate-low); repeated v1 PCB audits (diminishing). Standing direction: smaller | CHOSEN 2026-12-12 (question tool) | "Fencecraft has substantial breadth now. What it needs next is depth in the engineering of the actual physical product." |
| 143 | The hybrid pulse stage (kV trigger coil breaks the hair, the 312 V store delivers; 1 J class, no output transformer) is its own research and development project in `hardware/hybrid/`: scoped completely, sourced, maybe built. Nothing carries into the v1 board | CHOSEN 2026-12-12 (chat) | "Make sure it doesn't carry into the existing board and its own separate entity in the repo as a deeper research project" |
| (2026-12-04) | Reason first, test last; deploy, order or post outside only on the owner's word (replaces #98, #99's deploy-without-waiting) | CHOSEN 2026-12-04 | AGENTS.md rule, owner |
