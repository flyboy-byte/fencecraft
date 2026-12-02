# Simulator gaps: what stands between this sim and one we can trust (2026-11-30)

The owner's direction (decision #93, 2026-11-30): *"If we can nail the simulator, then I feel like the rest of the app
comes together … I don't have money for hardware … the simulator is useful to the other open pasture repository."*
This is the simulator's own gap list: every known shortfall in one place, each with why it matters, what would close
it and how big it is. It points at the detail (cow-model, cow-fitting, cow-expansion-plan) instead of repeating it.

**Evidence tags:** *measured* (a run or a test, source given), *read* (in the code), *inferred* (reasoned, not seen),
*owner* (the owner said so). Everything under "Order" is PROPOSED (Claude).

**Owner constraint, 2026-11-30 (#97):** a virtual-fence move must not set cow goals, direct them along the lane or add attraction to the destination. C7 is an investigation of natural behaviour and evidence, not permission to feed the app’s intended move into cow decisions. A cow taking time to discover an opening is not itself a bug.

## 1. What the simulator is for
It earns its keep only by supporting decisions. Each gap below names the one it blocks.

| Use | Needs | Today |
|---|---|---|
| **Firmware rules and safety** (cue timing, pulse caps, escape state) | Cows that meet the line the way cattle do: how often, how fast, what they do on a sound | Fence learning 5 of 8 targets; B2 (warnings double over a week) unexplained |
| **The ranch app and engine** (alerts, moves, paddocks) | Believable positions, report timing and radio loss | Good enough for engine work (cow-expansion-plan §4 gates) |
| **The demo and sandbox** | Cows that look right to a rancher at a glance, and fast enough to watch | 240x since 2026-11-30; not yet looked at by a rancher (#77) |
| **Numbers quoted outside** (battery, alert rates, fence performance) | A second dataset that is not Colorado steers; classes scored | Not reached |
| **Other projects**: the owner means [OpenCollar](https://openpasture.dev/opencollar) (openpasture, [github.com/open-pasture/opencollar](https://github.com/open-pasture/opencollar)), an open-hardware virtual-fence collar, sheep first | A sim that runs without this repo's engine, speaks OpenCollar's own protocol, documented, with a compatible licence | Independent NumPy-only package and cue interface built on PR #46; GPL-3.0-or-later (#9); OpenCollar adapter not built |

## 2. Scoreboard (where each target set stands)
| Set | What | Last result | Source |
|---|---|---|---|
| A | Behaviour, dry cows, NM summer (20 targets) | 15 of 20 after the fit (20 of 20 before it) | cow-model §9 *measured* 2026-11-27 |
| B, G | Virtual fence learning (8) | 5 of 8: B2 2.29 (band 0.5-1.3), B4 1.46, G1 0.11 miss | cow-model §9 *measured* 2026-11-27 |
| C, D | Cattle classes: pairs, yearlings, calves (9) | **never scored** | cow-model §9 |
| E | Against real steers, held-out (9) | 6 of 9: E2, E5, E8 miss | cow-fitting *measured* 2026-11-27 |
| F | Breeding states | targets only; heat is a walking bump | cow-model §4F |
| Moves | Herd walking to a new paddock | 8 engine trials, all finished; one cow loose 4 min; timing **unfitted** | herd-move-scope §5a *measured* 2026-11-30 |

PR #46 adds `opsim-score` for A/C/E with source/configuration provenance and prior-run comparison, plus a separate
engineering smoke profile. B/G/D remain in the integrated calibrator. No new full baseline was completed in this
PR; T1 is partial until that evaluation is recorded.

## 3. The gaps

### Cows: what they do
| # | Gap | Why it matters | How to close | Size |
|---|---|---|---|---|
| C1 | **Warnings double over a week** on a fixed fence (B2); studies show them flat or falling | The fence is the product: if the sim teaches that warnings grow, every tuning decision is skewed | The cheap test first: switch off the outside-grass pull (the guess: the paddock grazes down while the far side stays tall) and see if B2 moves. Then a "knows hot wire" trait (cow-expansion 1.1, 1.2) | M |
| C2 | Cows avoid the strip by the line far more than steers avoid a real fence (G1 0.11 vs 1.37) | Too timid near the line means too few warnings near it, the opposite of C1: the sim may be wrong in two directions at once | Fit the remembered-warning spot (20 m, half-life 2 days, `params.py:75-77`) against CPER fence-strip use (`realdata fence`, already built) | M |
| C3 | Cows differ too little (B4 1.46 vs ≥1.8) | The rancher's real problem is the few cows that test the fence; the sim has no real troublemakers | A wider spread of `persist` and `bold`, scored on B4 without breaking E6 | S |
| C4 | **Pairs and yearlings never scored** (C, D) | A third of the demo herd is pairs. Calves can pull a cow over a line | Run `calibrate --classes`; list misses; fix C3 (calf pull) | S to run, M to fix |
| C5 | The fit cost the dry cows 5 targets (A2, A4, A8, A11, A14) | The fit changed every cow to suit Colorado steers | Re-run A with fit settings rolled back one at a time (cow-expansion 0.1) | M |
| C6 | Daily rhythm: no midday taper, low dusk peak, no long walking days (E2, E8) | Visible on the demo's charts; changes when cows meet the fence | cow-fitting "What is still wrong" 1-3 | M |
| C7 | **Moving to a new paddock**: a cow finds it only by grass she can see (6-90 m), herd pull and thirst. She knows nothing of gates, lanes or fresh feed, nobody calls or drives her, and the old line repels her for days (remembered warnings) | Every Move herd timing, the 24 h alert and step 7 rest on it (*read*, `movement.py`, `learning.py`). Cattle used to rotation often walk to fresh feed quickly (*inferred*) | (a) "Knows the routine": cows that have moved before head for the new paddock once the fence opens, scaled by experience. (b) Calling or driving as an owner action. (c) A silent pass across an old line wipes its memory faster once the fence is gone. Each needs a target first: find published move times (none gathered yet) or the owner's own herd | M-L |
| C8 | No leaders or followers: the herd moves as a cloud | Real herds string out behind lead cows on the way to water and through lanes | Cow-expansion 3.x; Movebank herd data for synchrony | M |
| C9 | Breeding states (F): heat, calving, weaning | Heat and calving alerts are what commercial apps sell (#62) | Cow-expansion phase 2 | L |
| C10 | Startles (vehicle, dog, thunder) | A fence has to survive them; usual cause of breakouts | **Owner's rule: sim cows are trained and don't bolt or trot.** Only with his OK | M |

### The world around them
| # | Gap | Why it matters | How to close | Size |
|---|---|---|---|---|
| W1 | **Flat ground** | Real fence lines run over slopes; cows keep to flats, water and shade sit high or low. A flat field looks like a toy to a rancher | A public elevation grid for the demo site; climbing cost; slope use from the literature | L |
| W2 | Grass: one number per 10 m cell, regrows 1 % a day toward full, all year (*read*, `world.py:29`) | Rotation, rest periods and paddock moves depend on regrowth; no season, rain or drought | Season- and rain-driven growth; plant height vs quality; trampling and dung avoidance | M |
| W3 | Paddock is a rectangle inside a real outer fence | No real ranch map; no import of a fence line or pasture outline | Load a GeoJSON pasture (and paddocks) into the sim; the sandbox's paddocks (#90) already hold the shapes | M |
| W4 | Water: troughs that never run dry or fill slowly | Water is the strongest pull a cow has; a dry trough is a real-world alarm | Trough capacity and refill rate; tank level as an engine alert later | S-M |
| W5 | Weather is a season name, not a place and date | Heat drives shade-seeking and water; a winter preset still has June sun if the start is June | Pick weather from the start date and place; or record the mismatch in the ranch file | S |

### The collar's senses and the radio
| # | Gap | Why it matters | How to close | Size |
|---|---|---|---|---|
| S1 | GPS: a still cow's fixes wander ~4 m (CPER collars ~2 m: E5) | False "outside" alerts near the line (PLAN §4b) depend on GPS error | Owner's call: move the E5 band or fit `sigma_m`/`tau_s` to CPER resting fixes | S |
| S2 | GPS knows lying and trees, not terrain or canopy density | Matters once terrain (W1) exists | With W1 | S |
| S3 | Radio: loss from collisions and distance; no terrain shadow; repeater not simulated (C6 in PLAN Track C) | Range and repeater choices for real ranches | Terrain shadow with W1; repeater hop | M |
| S4 | Power figures are guesses (*INF*) | Battery life claims | Bench numbers: needs hardware (paused, #58) | blocked |

### The simulated owner
| # | Gap | Why it matters | How to close | Size |
|---|---|---|---|---|
| O1 | Plans are strip, shift, shapes and static; no rotation between paddocks | Step 7; and the most common real grazing pattern | [demo-rotation-scope](../../docs/history/scopes/demo-rotation-scope.md) 7a-7c | S-M |
| O2 | ~~Owner forgot its fence on restart; random edits 60x too rare~~ | | Fixed 2026-11-30 (audit S1, S2) | done |
| O3 | No rancher activity: feeding hay, checking cows, moving them on a horse or ATV | Each changes where cows go; feeding is a strong daily pull in winter | One owner action at a time, after C7 | M |

### Tooling: knowing whether a change helped
| # | Gap | Why it matters | How to close | Size |
|---|---|---|---|---|
| **T1** | **Partial (PR #46, 2026-11-30):** A/C/E scoreboard with provenance/comparison and smoke profile built; full baseline pending; B/G/D/moves remain separate | A fix to one set can quietly break another (the fit did exactly that, C5) | One command (`python -m opsim.score`) that runs every set at a fixed seed list, writes `runs/score/<commit>.json` and a table, and compares with the last one. A short version runs in the test suite | M |
| T2 | Only one real dataset (CPER steers, Colorado) | Overfitting; nothing for cows with calves or TX/NM | Cow-expansion §4: Moonitor steers, Movebank herds; ask for the USDA cow-calf study | M per dataset |
| T3 | Runs are slow for fitting (a 40-cow week at 1 s is ~13 min) | Each fit is hours | The full herd distance matrix every 2 s grows with n² (`herd.py` `_social`); a neighbour grid and 5 s steps where results allow | M |
| T4 | Move trials only tried two touching paddocks and dry cows | Step 7 and any move claim | Trial layouts: lane, demo three-paddock, pairs (demo-rotation-scope §5) | S |
| T5 | No regression test that a resumed run carries on the same way | The owner bug (O2) went unnoticed for days | A test: run, save, resume, compare to an uninterrupted run | S |

### Using it elsewhere
| # | Gap | Why it matters | How to close | Size |
|---|---|---|---|---|
| U1 | ~~No licence~~ GPL-3.0-or-later since 2026-11-30 | OpenCollar's code is Apache-2.0 (hardware CERN-OHL-W-2.0, docs CC BY 4.0); without a licence here, they may not legally take any of the sim | **GPL-3.0-or-later**, applied 2026-11-30 (#9). OpenCollar can then run the sim as a separate tool; copying its code into their Apache-2.0 firmware would make that part GPL. Apply with a LICENSE file once the owner says go | owner |
| U2 | ~~The sim is tied to this repo's firmware library and engine API~~ Independent world/package built on PR #46, 2026-11-30; Fencecraft adapter optional | OpenCollar has its own firmware (Zephyr on nRF Connect SDK, nRF9151 LTE-M, u-blox M10 GPS; a LoRa relay collar in its README) and its own collar protocol. Our C++ core and LoRa protocol are not theirs | A "cows only" layer they can use directly: herd, pasture, weather and GPS error as a Python package with positions, activities and fixes out, and a hook where *their* collar logic decides cues. Our firmware tier stays optional | M |
| U3 | ~~Which "other open pasture repository"~~ | | OpenCollar (owner, 2026-11-30) | done |
| U4 | **Sheep**: OpenCollar is sheep first; our cows are cattle only (sheep changes only collar limits) | Most of what OpenCollar needs first isn't modelled | A sheep model with its own targets and data (cow-expansion phase 4.1; Essex sheep data listed there) | L |
| U5 | Their position cadence and link (LTE-M reports, not our LoRa slots) | Our radio model wouldn't describe their collar | Make the link model pluggable: report interval, loss and delay as settings | S-M |

## Cow-development work packet (PROPOSED, Codex, 2026-11-30)

[cow-development.md](../../docs/history/sim/cow-development.md) turns the animal gaps into baseline/measurement gates and independent
behaviour experiments. It preserves the existing bands and separates cow truth from observation errors. ROADMAP.md (#102)
holds the recommended order; the earlier ordering below is historical.

## 4. Earlier order (PROPOSED, Claude; superseded by #96 where it conflicts)

**2026-11-30:** the owner chose an independent cattle simulator (#96). Current order: ROADMAP.md (#102);
the [standalone assessment](../../docs/history/audits/standalone-cattle-sim-assessment-2026-11-30.md) separates core gaps from
Fencecraft integration gaps. The earlier order below is retained as history.
1. **T1 scoreboard**, then run it once on today's code: every later step is judged by it.
2. **C1 and C2** (the fence learning gaps), with **C4** scored alongside: these decide whether the sim can tune the
   fence at all (cow-expansion gate "cows good enough for fence tuning").
3. **C7 moving cows** and **T4 trials**, with **O1** (step 7): the visible demo feature.
4. **C5, C6**: the behaviour misses, judged by T1 so nothing slides back.
5. **W2 grass and W4 water**, then **W1 terrain** (the largest, and what makes it look like a real ranch).
6. **U2 packaging** for OpenCollar (licence settled, U1). **No sheep for now** (owner, 2026-11-30: "no sheep no"):
   U4 waits; cattle first stays (#73).

Not now: S4 (needs hardware), C9 (large; after the classes pass), C10 (owner's rule).

## 5. Gates (from cow-expansion-plan §4, unchanged)
| Gate | Rule |
|---|---|
| Cows good enough for alert and engine work | Reached, with caveats |
| For fence tuning | Phase 0 done and B2 explained (C1) |
| To quote numbers outside the project | Phases 0 and 1, classes scored, a second dataset |

## 6. Questions for the owner
- ~~Which other repository (U3)?~~ OpenCollar (owner, 2026-11-30). Sheep ahead of the cows? "no sheep no" (owner, 2026-11-30).
- A licence for the repo or just the simulator (U1, #9)? Apache-2.0 would match OpenCollar's firmware.
- What would make a herd move look wrong to you on the demo (C7)? How fast does a herd used to rotation walk to a
  fresh paddock when the gate opens?
