**Verdict: the hardware protections are proportionate and mostly independent; the excess is in firmware diagnostics treated as hard limits, a bench aid carried on the ordered board, and a review process that has passed the point where desk work can settle what is left. Nothing here argues against ordering v1.**

# Proportionality of Fencecraft's protections and review practice

Claude, 2026-12-11, at 40a6fb5. **Self-review, not independent:** Claude wrote much of what it judges, including the firmware
sequencer and many audit rounds. An assessment only: nothing was changed or removed. Evidence tags as in
[README.md](README.md): RAN / READ / CALCULATED / INFERRED. Findings are proposals; the owner decides.

## 1. Four questions, kept apart

| Question | What answers it | Where it stands | Proportionate effort from here |
|---|---|---|---|
| **A. Buy the prototype?** ~$100-150 at JLC (Codex #115), one bench board | will it build and show charge, hold, fire, dump on a meter | 3 independent Codex passes (#114-#116) say yes-after; none found a copper defect | small: the owner's order call and JLC's placement preview. More desk review has little left to find (§5) |
| **B. Is the manufacturing data correct?** | DRC, footprints, pinouts, rotations, polarity, BOM stock, release hashes | checked by 20 scripted checks and the release gate (`hardware/stimulus/checks/`); R35's land is a known compromise | done for v1; the gate and checks carry to the next revision cheaply |
| **C. What does the real board do?** T1's winding capacitance, charge time, OV cut point, ADC accuracy, interlock start-up, delivered energy | only a built board and a meter (later a scope) | **nothing measured.** Every firmware timing constant and `vmax_mv` waits on it | the bring-up sheet (`hardware/stimulus/docs/bringup-v1.md`), then setting firmware numbers from it |
| **D. Is a collar ready for cattle?** | output transformer (doesn't exist), electrodes, enclosure, field GPS behaviour, animal response, containment rate | far off: v1 drives a dummy load | out of scope for v1; nothing in A-C should be judged against it |

Much of the friction in recent sessions came from asking D-level and C-level questions about an A-level purchase.

## 2. Protections by hazard

Class: **E** essential safety (stops harm with firmware wrong) · **R** operational recovery · **D** diagnostic ·
**P** precautionary development practice.

### H1 · Too much energy in one pulse (animal harm; IEC 60335-2-76 allows 5 J)
| Protection | Class | Evidence | Independent of | Cost to function / power |
|---|---|---|---|---|
| Store size, 15 µF: 0.73 J at 312 V | E | READ `gen_sch.py`; CALCULATED | everything (it's physics) | none: it sets the product's energy |
| OV cut, U2 (TP2021) on its own 0.1 % divider, from VBAT, cuts the charger at 322-345 V (0.78-0.89 J) | E | READ; sim; **not measured**, and T4★ cannot prove it acts (Codex #115 C1) | firmware, VCAP sense divider, ARM pump | ~8.8 mW of bleed at 312 V (its divider); a few parts |
| TVS pair D5/D6, 400-442 V (≤ 1.47 J) | E (backup) | READ datasheet ratings | OV cut and firmware | none in normal use |
| Firmware ceiling: cattle 1 J → 365 V, capped at `vmax_mv` 312 V | E (soft) | READ `collar.cpp`, `limits.hpp` | not hardware | sets the default top |

**Assessment:** three layers, each independent, the worst case (1.47 J) still under a third of the IEC limit. Proportionate;
no layer is decorative. The weak spot is evidence, not design: the OV cut is the only layer with a tolerance band, and no bench
test proves it acts (C1).

### H2 · A pulse nobody asked for
| Protection | Class | Evidence | Independent of | Cost |
|---|---|---|---|---|
| ARM AC-coupled (C4/R1): a held or floating level never switches the charger | E | READ; T3 tests it | firmware | none |
| Dump, Q4 self-biased from the store, held off only while the ARM pump (CHG_SLOW) is up | E | sim; T4/T7 test it | firmware; **shares the ARM pump with the interlock** | 9.8 mW gate-feed bleed at 312 V; **forces fire-within-~140-250 ms of ARM stopping** (see P6) |
| FIRE AC-coupled one-shot (C12/R290/R29), R28 pull-down: one edge, one gate pulse | E | sim; bring-up T5 | firmware | none |
| FIRE interlock, Q6 holds FIRE's node low while CHG_FAST is up | E (backup) | sim; settled only; start-up gap of tens of µs in the first ~5 ms (Codex #116 S1) | firmware; **not of the dump** (same pump) | none |
| Firmware sends FIRE only in SETTLE, ≥ 80 ms after ARM stops | E (primary) | READ `stim.cpp`; host tests | hardware | none |
| UNCOMMANDED latch: store falls below 30 % of the last reading with no FIRE | D treated as E | READ; latches until reset (#131 kept it) | hardware | one false trip silences the collar until reset |

**Assessment:** proportionate. The common cause (ARM pump feeds both dump and interlock) fails toward "no charge" for the dump
(it dumps while charging), which is noticeable, but toward "FIRE allowed while charging" for the interlock, which is silent;
the firmware ordering is the real first line and the interlock a backstop. Fine for v1. The UNCOMMANDED latch is a
diagnostic with E-level consequences: C11 (100 nF on the VCAP pin, τ ≈ 8 ms) filters single-sample glitches, so the false-trip
risk is small (INFERRED), but it is the one latch whose trigger is an inference from a reading rather than a measured danger.

### H3 · Too many pulses (welfare; owner's rules #31, #35)
| Protection | Class | Evidence | Independent of | Cost |
|---|---|---|---|---|
| Per event 2, per day 20 (rolling, saved before FIRE), 5 s apart | E (owner's rule) | READ `cue.cpp`, host tests | hardware | can withhold a pulse on a determined animal |
| Charger power: ~2 s to recharge | E (implicit) | sim (`charger.py`) | firmware | none: it is just the charger |
| Every FIRE edge spends the budget (#113) | E | host test | — | a misfiring board uses its budget faster |

**Assessment:** the hardware gives an implicit rate limit (≤ ~1 pulse per 2 s) that nobody claims; the day cap is firmware-only,
which the core rules accept. Proportionate.

### H4 · A pulse in the wrong place or direction (wrong position, or the cow walking home)
Gates, all in series (READ `collar.cpp:347-352`, `cue.cpp`): a valid fence · fix grade (HDOP < 2.0, ≥ 6 satellites, ≤ 5 s
old) · moving ≥ 0.3 m/s · outward component ≥ 0.5 of speed over 2 fixes · zone 1-2 (zone 3 = escaped, guided home #112) ·
battery ≥ 15 % · ≤ 60 °C · the sequencer in band inside its grace time.
Class: the fence/zone/direction rules are the owner's (E); the fix-grade numbers are PROPOSED values (D/E).
**Assessment: see P4.** Each gate is defensible alone; in series their product is the containment rate, which is unmeasured.

### H5 · People at the bench (312 V on a bare board)
| Protection | Class | Cost |
|---|---|---|
| Dump (as H2) and passive bleed (4 dividers, 1.88 MΩ, τ ≈ 28 s) | E | the bleed is 52 mW at 312 V (CALCULATED) |
| Charged lamp D20 on its own 4 MΩ chain | P (bench aid) | **24 mW, 47 % of all bleed at 312 V** (CALCULATED 312²/4 MΩ); see P1 |
| Stage 1 at 130 V until coated; handling sheet; staged bring-up | P | time only |

### H6 · Battery and charger damage
| Protection | Class | Cost |
|---|---|---|
| 0.8 A peak cut (R3 + Q2) | E and **functional**: it sets each charger cycle | none extra: the charger needs it |
| F1 1 A fuse | E | ~0.1 V drop at peak (INFERRED) |
| Battery ≥ 15 % to pulse; SAFE below 10 % | R | withholds pulses on a low cell |

## 3. Where complexity creates failure modes or costs function

**P1 · RISK · A bench aid sits on the margin that decides the top voltage.** The lamp chain is 47 % of the HV bleed. At the
top of the charge the bleed is ~25 % of the charger's output with T1 at 8 pF, and more than all of it at 40 pF
(`readiness-v1.md` row 8). On a potted collar nobody sees the lamp. Removing it does not rescue the 40 pF case (row 8; kept
on v1 by the owner's delegation), so it is right on a bench board and **wrong on a production collar**. More generally the
four HV dividers together (each with a purpose) cost the charger 52 mW at the top; higher-value chains are a next-revision
trade against ADC source impedance and leakage. PROPOSED: no lamp on the collar variant; decide divider values from T4's curve.

**P2 · BUG (low) · An OVERVOLT latch inside the hardware's normal range.** `stim.cpp` latches OVERVOLT whenever a reading
exceeds the ceiling + 15 V (327 V), in any state, and `arm()` latches if the store reads over the ceiling before charging.
At level 3 the target is the ceiling (1 J → 365 V, capped at 312 V), so an overshoot over 15 V after ARM stops latches
the collar silent until reset, while the SETTLE branch a few lines later treats overshoot as normal and waits for it to drain.
The hardware already bounds the store at 345 V (0.89 J). By the owner's rule in #131 (lock out only when the board is
dangerous), a reading of 327-345 V is not dangerous: the OV cut is doing its job. Likelihood: low (INFERRED; per-cycle
energy near 312 V is small), unmeasured. PROPOSED: latch only above the OV cut's top (345 V plus the reading error),
skip-and-alert below it.

**P3 · RISK · Diagnostic thresholds are compile-time "hard limits".** The core rule makes pulse energy, count and interval
compile-time. `limits.hpp` applies the same form to about a dozen board-timing numbers taken from simulation:
`CHARGE_TIMEOUT_MS` 3000, `CHARGE_RISE` 50 V in 300 ms, `ARM_OFF_SETTLE_MS` 80, `FIRE_GRACE_MS` 1500,
`OVERSHOOT_DRAIN_MS` 600, `VCAP_BAND` 15 V, `VCAP_DROP` 50 V, `HIT_SEEN` 150 mV, `UNCOMMANDED` 0.3. None protects the
animal (energy is capped in hardware, count in the budget); they classify and recover. Each is a way to withhold a pulse
when the real board differs from the model, and each needs a firmware build to change. #131 made most of them fail soft.
PROPOSED: split `limits.hpp` into true hard limits and board calibration set at provisioning (inside fixed bounds),
filled from bring-up.

**P4 · RISK · Containment is the product of a dozen gates, and nobody measures it.** Every H4 gate is a reason not to pulse a
breaching cow; the escape path only begins after zone 3. Under trees or a cut bank the fix grade alone (HDOP < 2, 6 sats)
can keep a collar audio-only. There is no number for "fraction of breaches that got a pulse", or for which gate blocked the
rest. PROPOSED, cheap and hardware-free: count in the sim (and later in the collar's status) which gate blocked each withheld
pulse. That turns the welfare-versus-containment argument into data.

**P5 · NOTE · Common cause between dump and interlock** (H2). Acceptable for v1; T6 tests the settled interlock once at
bring-up. Not worth new copper now.

**P6 · NOTE · The dump shapes normal operation.** Because the store dumps ~140-250 ms after ARM stops, a charged store cannot
be held: the firmware must charge just in time (`ARM_LEAD_MS` 2 s), top up in HOLD and skip when late. That is where most of P3's
timing constants come from. The energy cost is negligible (an aborted charge is ~0.73 J stored against tens of kJ in two
18650 cells, INFERRED); the cost is complexity, and it is the price of an excellent safety property (an idle collar holds no
charge). Keep it; know that it is the source.

## 4. Redundancy that earns its place (don't strip)
- The three energy layers (H1): independent, cheap, and the only thing between a firmware bug and an animal.
- AC-coupled ARM plus the dump: together they make "MCU dead or hung = no energy".
- Budget saved before FIRE: the day cap survives a reset; it costs one flash write per pulse (20 a day).
- Firmware FIRE ordering plus the hardware interlock: two different mechanisms for the same rule, one of them a backstop.

## 5. Review practice
**READ (git, 2026-12-05 to 12-11):** 245 commits touched `hardware/stimulus`, 57 of them named audit, triage, review or Codex;
31 files in `audit/`, 13 rounds in `AUDIT.md`, 12 simulation scripts, 20 release checks; three models plus the owner.

| Practice | Value | Assessment |
|---|---|---|
| Release gate, file hashes, rebuild recipe, DRC / rotation / pin-name checks | catches the errors that waste an order (B) | **high value per cost; keep.** Runs in minutes |
| Independent audit of copper before an order | caught real defects in early rounds (Q1 swap, R35 land, P1-P3 pump/OV) | proportionate up to now; the last three passes found no copper defect |
| Desk audits of physical unknowns (T1 capacitance, ADC error, interlock start-up, OV point) | sims with guessed parasitics | **past diminishing returns**: only the board settles them (C). The gate rule in the owner's own `CLAUDE.md`: move by doing what the gate requires |
| Self-review by the designing model | fast | produced false confidence that later passes had to undo (lamp "47 %", Q1 "full on", "every unknown has an iron fix"); worth less than it costs unless labelled |
| Bench apparatus built for the reviews | ESP32 sketch with its own watchdogs, then retired the same week (owner, 2026-12-11) | a cost of reviewing the bench instead of the product |
| One number in many files | OV window, stage-1 stop, store size repeated across STATE, readiness, bring-up, handling, BLOCKS, DESIGN | **a failure mode the process created:** stale copies (pinmap "TBD", T5 at 150 V, `DESIGN.md` still describing a 6.8 µF store) needed their own audit findings |

**Overall:** for a ~$150 bench board the review has run past what the purchase alone warrants. Part of that was deliberate:
the owner prefers reasoning over orders, and the same review covers a design that will go on animals. The marginal round now
mostly finds wording and drift that earlier rounds created. Proportionate from here: order (A), bring-up (C), then review
again on measured numbers.

## 6. Proposals, ranked (none applied)
1. Order v1; stop desk audits of questions only the board can answer.
2. After bring-up, set `vmax_mv` and the P3 timing numbers from T4/T4★, as calibration, not compile-time limits (P3).
3. Move the OVERVOLT latch above the hardware OV cut's top (P2): one line and one test.
4. Count which gate withheld each pulse, in the sim first (P4).
5. Collar variant: no lamp; divider values from the measured charge curve (P1).
6. One home per number (each fact in one file, others link to it) when the docs are next touched.

## Acted on (2026-12-11, owner: "act on assessment, not just save them")
Owner's frame for this: containment is a requirement, not a secondary objective; no restriction without evidence, no
established protection weakened to improve containment.

| Item | Done | Evidence both ways |
|---|---|---|
| P2 | **Changed.** The latch now sits at the species energy ceiling (#113: 1 J on 15 µF = 365 V for cattle), not at target + 15 V. Between them: no new charge, and an overshoot that won't drain ends that pulse with an alert. `arm()` refuses (no latch) a store still charged above the target | Hazard: the energy limit is #113's 1 J; the board's OV cut (322-345 V) holds the store below 365 V, and a reading 5 % high still reads under 365 V at 345 V. Not weakened: a dump that never drains still latches, via IDLE's PRECHARGED (2 s); over 1 J still latches; with no energy value given the old rule stands. Test `sequencer_latches_at_the_energy_ceiling_not_the_target`; the overshoot test now checks PRECHARGED follows |
| P3 | **Changed in part.** Charge timeout per collar (`CollarIdentity::charge_timeout_ms`), and a `cal <vmax V> <timeout ms>` console command stores vmax and the timeout from bring-up (bounds 100-345 V, 1-10 s); `main.cpp` no longer hard-codes 312 V | Bounds: above 345 V the target is never reached; past 10 s a dead charger goes unseen. The energy ceiling still caps any vmax. The other timing constants stay compiled until bring-up measures them: changing them now would be another guess |
| P4 | **Built and run.** `CueEngine` counts each due pulse not given by its first blocking gate (`op::Withheld`); in the collar's `status`, the sim's output and `run.py`'s hourly line | RAN 1 sim day, 10 cattle, seed 1: containment 1.0, 131 audio cues, 5 pulses, **0 withheld by any gate**. The sim's GNSS model is open sky (INFERRED: no trees or terrain), so this shows the gates cost nothing there, not in the field |
| P1 | Recorded for the collar version in `hardware/stimulus/STATE.md` "Open"; v1 unchanged | — |
| P5, P6 | No change: justified as they are (§2, §4) | — |
| 1 (order) | The owner's call | — |
| 6 (one home per number) | Not done: a docs pass, not a safety change | — |

## Not checked
No hardware. Containment rates (P4) not simulated. Nordic SAADC error not re-read. BOM cost per protection not totalled.
Codex and ChatGPT were not asked to review this assessment.
