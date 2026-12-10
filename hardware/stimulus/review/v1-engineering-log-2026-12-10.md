# v1 engineering stretch, 2026-12-10: what was decided, on what evidence, and where it could be wrong

Written for audit sessions (owner, 2026-12-10: "I feel there was room for error, note it for auditing sessions").
Claude (Opus 5.5) and the owner, one session. Every decision below is in `../STATE.md` "Decisions" or
`../../../docs/decisions.md`; this file adds the reasoning trail and the weak points. Tags: DOCUMENTED (datasheet or
maker's document), SIM, REPORTED (third party), INFERRED (Claude's reasoning), OWNER (his words).

## What was decided

| # | Decision | Status | Evidence it rests on |
|---|---|---|---|
| D1 | v1 = the one board we order, letter B; it merges the proof design (old rev A, 95 × 83 mm, never ordered) with PR #80's collar layout | LEANING (#120) | OWNER |
| D2 | Middle size, not the smallest that routes ("too much and we have errors also, especially with hv") | OWNER | First v1 route at 59 × 56 mm: 24 DRC errors, 6 unconnected (not chased) |
| D3 | Keep the J2 bench header and the charged lamp | OWNER | Bench bring-up first (multimeter, no scope) |
| D4 | Reason before choosing one layout; reasoning time is fine, extra board orders are not | OWNER | — |
| D5 | Power feed splits at the cell: thick pair cell → J3; J1 carries signals + ground | LEANING, **deferred** (after E1 the owner asked "Is it a big thing to decide now"; no: the board keeps J3 and J1's VBAT pin either way; decide with a Wio in hand) | See error E1 below: the stated why was overstated |
| D6 | Store = KNSCHA 10 µF 500 V + KNSCHA 5 µF 600 V = 15 µF (C6B was JURCC 6.8 µF) | CHOSEN (#121) | DOCUMENTED (both KNSCHA datasheets: 65 V/µs, box sizes); SIM (system sim XFMRC, 15 µF) |
| D7 | Architecture A: pulse board, store and T2 in the collar's top unit | LEANING | REPORTED (4 makers put the pulse generator in a top housing); OWNER photo |
| D8 | Electrodes Monil-style: a short metal bar on the inner face of each strap side, a little below the module; no chains, nothing at the bottom | LEANING | OWNER field photo (circled); REPORTED (Farmers Journal: Monil collars are "fitted with electrodes") |
| D9 | PR #80 closed with a thank-you comment; its content on main in `../collar/` | done (owner OK) | — |

## Where this stretch could be wrong (check these first)

**Desk status 2026-12-10 (stage 2, Claude):** E3 closed by reasoning, E5 superseded, E6 closed (#93), E11 stale, E13 confirmed with a new RISK (ARM on an NFC pin): see `../audit/FINDINGS-B-round1-claude-self-2026-12-10.md`.

| # | Weak point | Why it matters | How to check |
|---|---|---|---|
| E1 | **D5's why compared peak switch current with a connector rating.** I said "the charger draws up to ~1 A" against the Wio's "3.7V — 1A" battery connector. The 0.6-1.0 A figures are Q1's switch peaks; the charger sim's **average battery current is 0.12-0.40 A** (`sim/out/charger.json`, `ibat`, 3.0-4.2 V). With the Wio's own load (radio TX ~0.12 A, INFERRED) the total stays under 1 A. | The split may still be right (charger noise and ground current stay out of the Wio's path; the Wio's battery path and protection are unknown), but not for the reason given. Owner should re-confirm D5 knowing this. | Re-read the charger sim; with a Wio in hand, measure its battery path |
| E2 | **"1 J" was read as the worst case.** I computed 16.8 µF as the most that keeps 1 J at the 345 V worst OV cut and treated the old store's 1.11 J (with +10 % tolerance, single fault) as over. #113 says "1 J stored" without saying nominal or worst case. | D6's "the fault case falls under 1 J (0.98 J)" is a benefit only under my reading. | **Answered 2026-12-10:** ≤ 1 J with the OV cut working (worst threshold, +10 % caps): 0.98 J, met. A failed cut falls to the TVS at ~1.6 J, accepted; no second OV cut. The owner first answered "Worst-case ceiling (Recommended)" to my question, which did not separate a working cut from a failed one: the framing was mine; re-asked with the ~1.6 J case shown. Lesson: name every case a "worst case" covers before asking |
| E3 | **Peak currents still come from 16.8 µF sims.** `checks/stress.py` keeps IPRI = 207 A and the E7 freewheel figures (188/262 A, Q8 I²t) from 16.8 µF runs as conservative bounds; only the system sim (XFMRC) was re-run at 15 µF. | A smaller store gives smaller peaks (conservative), but nobody re-derived them. | Re-run `sim/system.py --variant XFMRC` T-series and the E7 freewheel sim at 15 µF |
| E4 | **Delivered energy 0.394 J into 400 Ω rests on an assumed T2** (1:40, 12 µH leakage); T2 does not exist and is undesigned (`../options/transformer-inquiry.md`). | Every delivered-energy and HIT figure moves with the real T2. | Bench, with a real T2 |
| E5 | **The cap search was not exhaustive.** JLC's snapshot (stock ≥ 10) plus Mouser/DigiKey by exact part number (TDK B32774X, Vishay MKP1848C; all 0 stock). LCSC-only parts, Faratronic, Panasonic EZP-E, KEMET C4AQ were not searched. | A rated, in-stock 6-7 µF may exist, which would keep 0.82 J. | One more search pass before ordering |
| E6 | **IPC-2221B figures quoted from memory** (B2: 2.5 mm for 301-500 V; above 500 V, 0.005 mm/V). TVS fault voltage "~400-442 V" assumes the charger's mA leave the TVS near breakdown (INFERRED); FR4 "holds many kV" through 1.6 mm (typical, not checked). | The 2.5 mm HV rule and the HV-on-B.Cu reasoning lean on them. | Read IPC-2221B Table 6-1; SMBJ180A datasheet V-I curve |
| E7 | **Ground bounce "10 nH × 200 A/µs ≈ 2 V"** is illustrative: both numbers are INFERRED; the real di/dt is set by T2. | Sets how hard the J1/J3 single-point ground matters. | Bench (needs a scope the owner does not have) |
| E8 | **Electrode geometry is scaled from a phone photo**: "short bar, a few cm, a little below the module". Whether a lead runs inside the strap, the bar material and the gap between the two bars at the module are INFERRED. My first reading ("long strips running down the strap") was wrong and was corrected after the owner circled them. | Sets T2's secondary routing, the anchor spacing (24 kV surface flashover/tracking, INFERRED "a few cm with ribs") and the contact area (load resistance; the sims assume 400-500 Ω). | A Monil collar in hand; a measured electrode-to-hide resistance |
| E9 | **The collar research is partial.** Nofence's manual returned 403 (facts are from search snippets); the eShepherd guide was read as text, mostly images unread; no Monil or Halter technical documents found. | D7/D8 rest on few sources. | `../../../docs/research/collar-electrodes-2026-12-10.md` lists what was and wasn't read |
| E10 | **Question-tool answers can be mis-taps.** The owner's "Bottom pod" answer was a fat finger ("I fat fingered that question"); it was re-asked and corrected the same hour. | An answer that contradicts the last few answers should be confirmed before it is recorded. | — |
| E11 | **The v1 draft board (`../gen/gen_board_b.py`, `../board/stimulus_b.*`) is a first route only**: 24 DRC errors, 6 unconnected; its first HV-screw rule hit SMD pads (fixed to NPTH only); the HV-screw distance 3.65 mm assumes an M3 head radius of 2.75 mm (INFERRED) + 2.5 mm. | It is not a candidate: the layout waits for the engineering topics. | — |
| E12 | **Board A's fab files were regenerated** for the new C6B so the 13 checks stay green; board A is the proof design and is not to be ordered. | Someone reading `gen/out/fab_a` could take it for v1. | — |

| E13 | **Wio L1 pads and pin functions come from Seeed's outline drawing labels; the nRF52840 mapping (02 = AIN0, 29 = AIN5, 09/10 = NFC) is from memory**, and the drawing is the full L1 (OLED/e-ink connectors), not the Lite we chose (#101). Units of the DXF taken as inches. | The pulse board takes all 4 pads; if any mapping is wrong, a pin is missing. | nRF52840 product spec pin table; a Wio Lite in hand |
| E14 | **T2 size is a first-principles estimate**: ~~volt-seconds 312 V × 20-30 µs~~ (overstated; corrected the same day to V₀√(LC) = 4.2 mV·s, `../docs/t2-core-2026-12-10.md`), usable ΔB ~0.22 T ferrite / ~1.0 T EI steel (typical values, not a datasheet), "~45 mm cube, ~100 g potted" is a guess from core families. | It sets the top unit's size and mass and the counterweight. | A wound sample, or a measured donor energiser transformer |

## Corrections made during the stretch
- My "3.0 mm HV gap" suggestion was margin, not a requirement (the TVS fault voltage stays in the 2.5 mm band): retracted the same hour.
- "Long metal strips down the strap" → short bars just below the module (owner's circled photo).
- "Bottom pod" (mis-tap) → architecture A.
- D5's why: see E1 (found while writing this log).

## Still open after this stretch
Topic 4 (wires and edges: J1, J3, T2 leads, electrode lead entries on one edge), topic 5 (size). T2 part and size,
electrode material and anchor design. The cold cell at 1 A peaks (audit TK6). Re-confirm D5 (E1) and #113's meaning (E2).
