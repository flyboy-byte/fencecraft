# What we tested, what it found, what it changes (2026-12-07)

One page for anyone, human or model, auditing Fencecraft's testing. **Everything below is simulated or software-only.**
No collar has run on a board and no real cow has worn one. The sim's cows are fitted to little real data. So read
results as *directions* (A beats B in the sim), never as predictions for a real ranch.

Raw data: the public release [runs-archive-2026-12-07](https://github.com/flyboy-byte/fencecraft/releases/tag/runs-archive-2026-12-07)
(SQLite of 94 run folders, 860 sim runs, 1068 lab jobs; data card inside). What each run folder was for:
`tools/runs_catalog.toml`. Evidence tags: **SEEN** (in records or code), **INFERRED**, **UNKNOWN**.

## The short version
| # | Result | Strength | What it changes now |
|---|---|---|---|
| 1 | Track motion mode pulses cows that are standing still (any head movement counts as walking) | SEEN, 1050 pulses, firmware logic | Keep doppler mode only; fix or drop track (O64, Q16) |
| 2 | GPS mode 1 roughly halves collar energy (worst winter collar 8 → 16 days, seed 2: 9 → 20) **but more escapes and pulses** (escapes 3 → 9 and 5 → 9, pulses +22 % and +10 %) | SEEN, sim currents, 2 seeds; the lab pairs could not see escapes (row 10) | Mode 1 trades containment for battery; decide with real GNSS current and GPS (Q13, Q15) |
| 3 | Escapes and false warnings climb steeply once GPS error passes ~3 m | SEEN, G1/G1b sweeps | Board choice must hold ≤ 3 m; a cow well inside a strip at 3 m gets ~25 warnings/day (Q11) |
| 4 | Very wide warning zones (50 m) cost escapes, pulses and battery against 5 m | SEEN, 4 of 4 pairs | Keep zones narrow |
| 5 | Against OpenCollar's open-source core: same share inside, fewer escapes (2.2 vs 3.3 a run), 45 % less audio | SEEN, 93 clean runs; ours pulses, theirs can't | Not yet a fair test: needs ours with pulse off (O67) |
| 6 | Guided (shrinking-fence) move works, slowly; one cow left loose in 1 of 3 gate seeds | SEEN, sims + your phone sandbox | Gate not passed (O23); a clear speed fix found (below, O100) |
| 7 | The radio is not in the fence loop: SF, power and path loss don't change containment | SEEN, 2-3 pairs; by design | Nothing; confirms the design rule |
| 8 | Engine pipeline survives restarts and outages; no missed real escape in soaks | SEEN, 2- and 3-day soaks | One false escape alert and one traceback to look at (soak) |
| 9 | Firmware and decoders: one sanitizer abort, one decoder crash found by fuzzing | SEEN | Fix list O63, O65 |
| 10 | **The cattle questions are unanswered**: in the sim, cows almost never push the fence, so GPS error, pulse level, cow learning and fence plans show nothing | SEEN; low-grass test was built wrong (A1) | Fix the lab's pressure test before trusting any cue-design result (O71) |
| 11 | Pulse strength has no effect on simulated cows (the cow model ignores it) | SEEN in code | Pulse level can't be tuned in the sim; it's a hardware/real-cow question (O70, Q17) |
| 12 | Radio loss at 100 collars is 11-16 % of uplinks and about 30 % of downlinks (W4, 6 h at 2-10 min reports), mostly collisions; the older 5.8 % figure is out of date | SEEN, one seed per rate | Matters at scale; the fence doesn't depend on it, but alerts and moves are slower (O29) |

Not tested at all: a real board, real GPS, a real cow, the pulse board (#50, the go/no-go), a real rancher using the app.

## Your phone's sandbox move (big-rangeland, 2026-12-07)
A guided move of 50 cows from "Money" (168 ha) back to "Starting paddock" (12 ha). Pulled read-only from the server.
- 24 h in, 11 steps, the fence is down from 168 to 96 ha. 39 of 50 cows are in the new paddock. **No escapes; 15
  pulses on 14 cows**, 12 of them in hours 10-16 while the fence sat at steps 9-10 (where on the fence is not
  checked yet). So the shrinking works, with some pressure on the way.
- **Why it stopped (SEEN):** since hour 16 every step waits. The back fence sits exactly at the old-water limit
  (`guide.py:395`): the back may not pass a trough that's in the old ground until 9 in 10 cows are in the new paddock.
  The 11 cows still out are all *past* that trough, 200-230 m toward the new paddock, grazing. They have 400 m of
  open ground behind them and nothing nudges them on, so the move waits for them to wander in on their own.
- Earlier slow parts were the cows' choice (they sat by the old trough for about 6 h), which is by design (#97).
- **Proposed fix (PROPOSED, Claude; O100):** release the old-water hold once every cow is past the trough by a margin
  (e.g. the zone + 50 m) and the new paddock has its own water. The rule exists so cows can still drink while they
  need the old trough (a 2026-12-01 trial closed past it on a hot afternoon and got escapes); cows already past it
  and heading to new water don't need it. The new paddock does have water (mark 4 is inside it; troughs 1-3 are not).
  Without the hold, the next step could move the back about 190 m at once (rearmost cow at -556 m, back at -775 m).
  Check: rerun the three gate seeds; expect a shorter move and no cow loose. Pulses may rise, since closing in is
  what pushes cows (UNKNOWN until run). This is engine tuning, which is paused (2026-12-04): your call.

Other sandboxes: a second guided move (a sandbox asleep since 2026-12-04) took 15.9 h to finish and once was cancelled
at 17.8 h; its third move is still open. Open moves elsewhere took 0.6-12 h, and two much longer (229 h, 398 h of ranch
time). Ranch time there may include sped-up stretches, so those two are not comparable.

Earlier herd-move trials agree it's slow: 6-24 h per move across 18 campaigns; the v7 gate and front-water runs left cows loose (the two v7 smoke runs did not)
(see [guided-move.md](../sim/docs/guided-move.md)).

## What each kind of test is
| Kind | What it does | Where |
|---|---|---|
| Firmware tests | the collar's real C++ on the laptop, 50 tests, plus sanitizers and fuzzing | `firmware/common/tests/` |
| Sim | the real collar firmware against simulated cows, land, GPS, radio, batteries | `sim/opsim/` |
| Cow scoreboard | checks the simulated cows against published cattle studies (28 checks, 23 pass) | `sim/docs/cow-model.md` |
| Ranch year | one ranch through four seasons: battery and pulses per cow | `tools/ranch_year.py` |
| Herd-move trials | guided vs open moves on the same seeds | `tools/herd_move_trial.py`, [guided-move.md](../sim/docs/guided-move.md) |
| Test lab | 1068 random and paired jobs, 2026-12-06/07, now off | [lab audit](audits/opus-lab-2026-12-07.md) |
| Soaks | engine + base + agent for days, with restarts and outages | `tools/soak.py` |
| App tests | engine API and phone-size screenshots | `tests/` |

## What to trust, and what not
- Trust: firmware logic findings (they happen in the real code), energy *ratios*, "A beats B" when it held on every pair.
- Don't trust: absolute battery days, escape counts (tiny numbers), anything about pulse strength or cow learning,
  any lab pair under 12 pairs, any OpenCollar comparison from paddocks 150 m wide or tall (A4).
- Results from before the cow-model change (2026-12-02) are superseded for anything about cows.

## For an outside audit
Start with this page, then [the lab audit](audits/opus-lab-2026-12-07.md), then the archive's data card. File findings
as `docs/audits/<model>-<topic>-<date>.md` (see AGENTS.md). Open work lives in [open-items.md](open-items.md).
