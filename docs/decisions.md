# Decisions (active)

The owner's decisions that steer work now, one short row each. Nothing is locked: to change one, change the row and add
the date and the why. Older text: [history/decisions-to-2026-12-11.md](history/decisions-to-2026-12-11.md) (every row as it
stood on 2026-12-11), [history/decisions-moved-2026-12-12.md](history/decisions-moved-2026-12-12.md) (rows taken out in the
2026-12-12 audit, with where each went), [history/decisions-log.md](history/decisions-log.md) (older). Numbers are shared
across all of them, so an old citation still resolves. The next new row is **#147**.

**Labels.** CHOSEN (owner) = his choice, build on it. LEANING (owner) = his direction, not final. PROPOSED (agent name) =
an agent's suggestion, never cited as his. OPEN = not decided. **Why:** his words in quotes, or *(inferred)*, or
*not recorded*. Never invent his reason.

## How this file works (owner, 2026-12-12)
- **What belongs here:** a choice the owner made, or a question only he can settle, that changes what gets built or where
  effort goes and that the code can't tell you. **Not here:** part values, test steps, wording, working rules or built
  features. Those live where the work is: the room's `STATE.md` or README, `AGENTS.md` for how agents work, git for what
  was built. Small things are not enforced by decision number (owner, 2026-12-12).
- **Applying one:** in the same turn, change what it touches and add or edit its row with the date and his words. State
  the rule plainly where the work is; cite a number only where a reader needs the why.
- **Auditing:** at every docs pass, check each row. Still true and still steering work: keep it. Built, replaced or
  merged: move it whole to `history/` with where it went. Two rows in conflict: fix the wording if the newer one settles
  it. Agents do this without asking; ask the owner only on a real gray area ("We don't really need to ask me unless it's
  a real gray area", 2026-12-12). Aim for a list that reads in two minutes.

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
| 115, 110 | Evidence first; FOSS, openpasture and business are three projects, kept in one public repo for now; business docs public | CHOSEN 2026-12-07 (one repo: LEANING) | "Chatgpt is right..."; "how I would do it for now" |
| 103 | openpasture is a peer: room for both; we may contribute or use their code. Not a gate on our work | CHOSEN 2026-12-01 | "I'm not against my competition" |

## The road
| # | Decision | Status | Why |
|---|---|---|---|
| 133 | **Hardware is active.** Replaces #58 (no commitment to hardware) and #104 (software only). Now: pulse board v1 order and bring-up, then the Wio tracker; software and sim continue alongside | CHOSEN 2026-12-11 (question tool) | not recorded beyond the pick; follows #117, #120 |
| 117 | The pulse module is the dominant priority; other tracks are not advanced for balance's sake | CHOSEN 2026-12-08 | "the critical unresolved hardware dependency" |
| 142 | Depth in the physical product over breadth. Where reasoning pays: GNSS and power architecture, complete collar packaging (very high); embedded cellular base, manufacturing and component integration (high); OpenCollar reuse (moderate-high); cattle sim realism (limited until new evidence); more general software features (moderate-low); repeated v1 PCB audits (diminishing). Standing direction: smaller | CHOSEN 2026-12-12 (question tool) | "Fencecraft has substantial breadth now. What it needs next is depth in the engineering of the actual physical product." |
| 120 | One pulse board order: v1, collar size; more engineering and audits first | LEANING 2026-12-10 | "commiting less money for a v1, 1 order" |
| 102 | One engine that is test harness, business simulator and demo; cows only as good as collar and business need. Engine tuning paused since 2026-12-04 | CHOSEN 2026-12-01 | "test the whole business based on the simulator" |

## Collar and pulse
| # | Decision | Status | Why |
|---|---|---|---|
| 4 | Fence logic runs on the collar; the radio is never in the cue loop | CHOSEN 2026-11-26 | *(inferred)* fenced when radio or base is down |
| 6, 14 | Real pulse, purpose-built for large animals; no dog-collar 433 MHz triggering | CHOSEN 2026-11-26 | "wants a real pulse" |
| 22 | Own firmware and radio protocol, not Meshtastic | CHOSEN 2026-11-26 | *(inferred)* airtime and flooding don't scale |
| 51 | Zephyr | CHOSEN 2026-12-04 | "Pick it for testing etc" |
| 101 | Board: Seeed Wio Tracker L1 | CHOSEN 2026-12-01 | "we decided on this" |
| 2, 18 | LoRa to a Raspberry Pi base: the house base. A remote base is still open; the LTE bench board is #144 | CHOSEN 2026-11-26 | has a Pi 4 |
| 136 | Comms: LoRa collars, the base is the one cellular-connected device; settled by measuring LoRa range and LTE signal at collar height on his own pastures. Cellular-in-every-collar stays the named alternative, not built | CHOSEN 2026-12-11 (question tool) | not recorded beyond the pick; Claude's reasons: no per-head SIM fees, fits buy-once, sunk Wio/LoRa work, fence runs on the collar so comms never carries the cue |
| 145 | Simulated ranches (live demo, sandboxes, presets) run **battery-saving GPS** (`gnss_mode = 1`) again; replaces #122 | CHOSEN 2026-12-21 (question tool: "Fix battery-saving GPS") | Continuous GPS ran the live demo flat (median 13 %, 15 of 30 in safe mode). Rechecked on 2026-12-21 code with `tools/ranch_diag.py`, seeds 1-3, 4 days, 50 head: battery-saving 5 escapes, 60 crossings; continuous 9 and 72. #122's 4-vs-0 no longer holds |
| 144 | LILYGO T-SIM7670G S3 is the **bench board** for an LTE base: one board, bought after an LTE band check at the pasture. The final remote-base board stays open. Plan: `base/docs/lilygo-bench.md` | CHOSEN 2026-12-16 (question tool) | not recorded beyond the pick |
| 146 | First bench and range units run on **one 18650 in a holder, charged over USB with the box open**. No solar panel until a collar goes on a cow. The panel choice in #138 stands for then | CHOSEN 2026-12-23 | "I feel like the solar panels aren't needed until we put them on a cow"; "we can make it simpler" |
| 139 | Collar power: work may proceed on estimates; decisions (receiver, still-gate, panel) wait for real measurements, starting with the Wio's GPS current | CHOSEN 2026-12-12 (question tool) | "Any work based on estimate and decisions based on real measurements" |
| 138, 127, 128 | Top unit: concept 1, 75 × 141 × 58 mm, two 18650 cells, grown around v1 and T2; solar from 1 × Voltaic P123 (66 × 66, 0.6 W). Hold the 141 mm length until physical evidence says more is needed; do not grow the unit, if anything shrink it. Weights wait for real parts; other form factors are exploration only | CHOSEN 2026-12-10/11 | "I'm not wanting to expand the size of this thing. If anything, shrink it."; "plan the weights till I have ordered stuff". Study: `hardware/collar/README.md` |
| 116 | Pulse stage: the collar's real stage; output transformer to kV, **transformer only** (multipliers, Marx, split rail, hybrid, direct all out); ~300 V single-rail store; delivery sensed by a secondary shunt plus the store's drop; patents not an input for now; first generation must be buildable, affordable and reproducible now, no custom magnetics as a prerequisite. (The hybrid goes on only as separate research, #143.) | CHOSEN 2026-12-08/09 | "We decided on transformer right" |
| 113 | Cattle pulse: **1 J stored ceiling** with the OV cut working (worst threshold, +10 % caps); a failed OV cut falls to the TVS at ~1.6 J, accepted. Levels 0.25 / 0.5 / 1.0 J | CHOSEN 2026-12-08, clarified 2026-12-10 | "1 joul then and its math from there" |
| 113 open | Whether 1 J is per pulse or per shock. As built: per pulse; the 5 s minimum gap rules out a train by default (interim, #135). The board could recharge a 0.25 J pulse in under 1 s (sim) | OPEN ("I don't know", 2026-12-08) | |
| 131 | A pulse-board fault stops pulses only when the board is dangerous; other faults skip one pulse and alert | CHOSEN 2026-12-11 | "when u start not pulsing bc of a cow feelings, then the cows get out" |
| 135 | **Cue behaviour beyond the basic boundary rule stays OPEN until hardware is in hand** (escape, way home, new fence, pockets); **so do the dose counts** (2 per event, 20 per day, 5 s apart: PROPOSED (Claude), interim, revisit with field data). Firmware keeps today's behaviour as interim, kept simple and replaceable; no hardware decision may depend on it. Interim today includes the way-home sound with no pulse for a cow outside a newly sent fence or escaped and within 5 m (was #123, #124). Evidence and models: `firmware/docs/cue-behaviour-open.md` | CHOSEN 2026-12-11 | "I don't want to lock in hardware decisions based on something I can't simulate or don't have any knowledge about" |
| 112 | An escaped cow is guided home by her collar (the goal). The heading-based mechanism built for it is interim (#135) | CHOSEN 2026-12-07; mechanism OPEN | "Stop resisting pulsing animals"; numbers PROPOSED (Claude) |
| 111 | A moving fence has an outer ring: a cow through the moving line is held by the bigger fence | CHOSEN 2026-12-07 | "Yes, everywhere" |
| 143 | The hybrid pulse stage (kV trigger coil breaks the hair, the 312 V store delivers; 1 J class, no output transformer) is its own research and development project in `hardware/hybrid/`: scoped completely, sourced, maybe built. Nothing carries into the v1 board. Kept as a prototype (2026-12-12) | CHOSEN 2026-12-12 (chat) | "Make sure it doesn't carry into the existing board and its own separate entity in the repo as a deeper research project"; "Keep it as a prototype" |

## Herd moves, cows and app
| # | Decision | Status | Why |
|---|---|---|---|
| 97 | A fence move changes the enclosure and cues, never where a cow wants to go | CHOSEN 2026-11-30 | "we cant make them move towards that" |
| 107, 109, 130, 119 | Keep improving the guided move; a rotation's moves are guided. A guided move shrinks again only once the herd runs the last step (2/3 share PROPOSED). No water hold; the move screen warns when the new paddock has no water (LEANING) | CHOSEN 2026-12-02 to 2026-12-11 | "keep working on it till it's perfected"; "Wait for the herd"; "cows will follow each other too" |
| 100 | Paddocks at the centre of the app; polish, not redesign (2026-12-07) | CHOSEN 2026-12-01 | "nail down paddocks way more" |

How agents work (one state file, questions through the tool, commits, nothing staged, current-only docs, reason first,
the owner's word for deploys and money) is in [AGENTS.md](../AGENTS.md).
