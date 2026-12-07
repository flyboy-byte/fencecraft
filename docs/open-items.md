# Open items

The one list of what is still open, and since 2026-12-07 the whole backlog (the unformed plan goals are made from). Started 2026-12-04. Pick by number ("do O3"). When an item closes, move it to
"Closed" with the date; don't delete it. Detail and history stay in [PLAN.md](../PLAN.md).

**Checked** = looked at in the code or on the server on 2026-12-04. **As recorded** = copied from an older doc and not
re-checked.

## Owner's list
Yours, in your words. Add anything; an agent logs it here before working on it.

| # | Item | Added |
|---|---|---|
| M1 | **Gallagher is the benchmark.** "~300 per collar, 2 bucks a month, amazing warranty, accuracy around 3 feet. I have no idea how to match or be equal to that" ([notes](interviews/2026-12-04-gallagher-user.md)). "This needs to be addressed" | 2026-12-04 |
| M2 | "GPS accuracy... Can we even do that with mesh? And how do we get accuracy? Gallagher apparently is about 3 feet and how do we compete with that" | 2026-12-04 |

**M1 and M2 detail and the parity table:** [research/gps-and-gallagher-parity-2026-12-04.md](research/gps-and-gallagher-parity-2026-12-04.md).

## Backlog: all the work (unformed plan, 2026-12-07)
Every piece of work still to do, gathered from this list, PLAN §3-§4, ROADMAP, HANDOFF and the audits on 2026-12-07.
**Not ordered into goals yet**: grouped by area only. Size: S (hours), M (a day or two), L (more). Needs: **owner**
(a decision or an action of yours), **money** (hardware), **paused** (engine/sim tuning, paused since 2026-12-04 unless you
say). "As recorded" = copied from an older doc, not re-checked.

### 1. Collar firmware
| # | Work | Detail and next step | Size / needs |
|---|---|---|---|
| O64 | **Track motion mode (#54) pulses standing cattle; a real collar would too.** `TrackFilter` (`firmware/common/src/cue.cpp:51-71`) counts any accelerometer movement in 3 s as moving, and a grazing cow's head moves all the time; GPS drift then supplies the 3 m outward track over 45 s. 1050 pulses on standing cows in 111 runs, all track, none doppler. Breaks "pulse only while heading outward". Default is doppler (`collar.hpp:25`), so no shipped path uses it | Q16; if kept, require walking evidence (step cadence or a GNSS speed floor) and add a firmware test: still cow, IMU busy, 4 m drift outward in 45 s, expect no PULSE ([audit](audits/opus-lab-2026-12-07.md) A2) | S-M; owner (Q16) |
| O63 | Firmware tests fail under ASan/UBSan: `firmware/common/tests/test_core.cpp:39` passes a null pointer to memcpy-style code, then a Debug build aborts on `std::normal_distribution` with stddev 0 (a noise setting of 0). 9 of 10 sanitizer jobs | read the two lines, fix or document (lab fwasan jobs) | S |
| O65 | `tools/opcodec.decode_fence_blob` raises a bare IndexError on some malformed blobs (about 2 in 300,000 fuzz inputs, 9 of 17 fuzz jobs; e.g. `2cae77bc6c32e66698c25ee0e20a00`); other decoders reject with ValueError. Low risk (CRC-protected) | check the ring loop's bounds (lab fuzz) | S |
| O76 | 3 pulses came after about 10 s of audio when 15-20 s was set, days into a run with the config already working (e.g. `000888-sim-542`, collar 18 at 79.8 h; its other pulses had 15 s). No reboot or temporary config found. Unexplained | re-run that one job with a trace of collar 18's config and buzzer ([audit](audits/opus-lab-2026-12-07.md) A3) | S |
| O33 | Remote update path for collar firmware (the version half is done) | blocks any fleet | L |
| O37 | Send the ACTIVITY message (heat and calving alerts need it, #62) | new firmware, or work from positions | M, as recorded |
| O38 | Pulse energy: docs (~0.7 J cattle, 0.34 J sheep) and code (450 / 340 mJ) disagree (R7) | pick one source of truth | S; owner |
| O36 | Specify repeater forwarding, timing and loops; pick the radio setting (BW250 is outside the FCC 500 kHz case; SF9/BW500 after T5) | before any repeater | M, as recorded |
| O85 | Events from before a reset (and one already sent) are still undated: a gap in the welfare log | PLAN §4b; dating by the first fix landed 2026-12-05 | S, as recorded |
| O86 | Phase 2: run the real nRF52840 binary in Renode (E6) inside the engine | ROADMAP phase 2 "Next" | L |

### 2. Test lab (off since 2026-12-07; fix before it runs again)
Audit: [lab audit](audits/opus-lab-2026-12-07.md). Data local only: `runs/lab/` (sorted: `runs/lab/audit/triaged.csv`, rebuild with `python tools/lab/triage.py`).
All results are simulated: directions, not real-world numbers.
| # | Work | Detail and next step | Size / needs |
|---|---|---|---|
| O71 | **The "low grass" pressure condition lowered pressure.** `biomass0` scales grass everywhere (`sim/opsim/world.py:63-64`), inside and outside the fence; cows go by grass *differences*, so they roam less. The 31 "pressure" pairs carry no fence information, and the GPS-error, cue, level and cow-knob questions are all still at the floor (containment about 0.999) | pair base: grass inside the first paddock x0.25-0.5, outside left at 1 (as `tools/herd_move_trial.py:117` does); check one pair shows escapes well above 0.01/cow-day ([audit](audits/opus-lab-2026-12-07.md) A1) | S-M |
| O74 | **Compare herds start outside small paddocks.** `comparejob.py` never passes `start_box`; the herd starts in the default 5-200 x 5-395 m box (`simulation.py:150`), the paddock is drawn from `kinds.py:145`. All 35 dead runs have a 150 m tall paddock. On the 93 clean runs inside is a **tie** (ours 0.989, OpenCollar core 0.981); ours has a third fewer escapes and 45% less audio, and pulses | pass `start_box` = the paddock shrunk 10 m; mark the 88 runs with a 150 m side invalid ([audit](audits/opus-lab-2026-12-07.md) A4) | S |
| O67 | The fair OpenCollar arm (ours with pulses off) is built and works (0 pulses in 7 runs) but has only 7 runs | after O74, run it enough to compare escapes with theirs (lab) | S (runs) |
| O80 | Judges pass bad setups silently (herd-move crash, fence plan sized for the wrong paddock, O74). Each kind needs a setup sanity check: herd starts inside, asked sim hours ran, all arms alive | add to `tools/lab/kinds.py` judges ([audit](audits/opus-lab-2026-12-07.md) A7) | S-M |
| O81 | Records don't say which harness made them: `kinds.py` changed several times while running, so pairs of one setting mix conditions; pair base conditions are only in each job's `spec.json`, and per-level folders are deleted when a pair finishes | store a harness hash and the pair base in each record; keep per-level `summary.json` (brief "Traps") | S |
| O73 | Injected faults on `big-rangeland` name a collar the run lacks, so the run is refused (8 runs) | draw the collar from the run's herd size (lab) | S |
| O75 | A herd-move job cut off by a restart leaves its database container running: `herd-move-trial-8b7d0971` and `-f7f9a580` found 2026-12-07, stopped, not removed (Q18) | clean up on interrupt (lab) | S; owner (Q18) |
| O82 | Herd-move trials: only 4 valid runs (26 crashed at the older commit); 2 of 4 left 2 cows loose (see O23) | rerun once the lab runs again (lab) | runs |
| O83 | Read the 15 low-containment sims (`F6` in `triaged.csv`; worst doppler runs `000585-sim-376` shapes plan on nm-dry-cows 0.746, `000775-sim-487` demo at 6 m GPS 0.761): the few runs where cows really left | read their `events.csv`; no runs needed (triage) | S, reading only |
| O84 | Before any restart: the O71, O74, O80, O81, O73 and O75 fixes; re-pin to the new commit; drop track from the random draw if Q16 says so; `sudo loginctl enable-linger logan` (or it stops at logout); measure what the hourly Haiku notes cost; the units are in `runs/lab/systemd-disabled/` (`lab.sh install-service` reinstalls) | owner says go (this list) | owner (Q19) |

### 3. Simulator and cows (paused)
| # | Work | Detail and next step | Size / needs |
|---|---|---|---|
| O70 | **Simulated cows feel every pulse the same**: `learning.pulse(h, i)` (`sim/opsim/cattle/learning.py:163`) takes no level or energy, so pulse level can only change battery, never behaviour | Q17; until then report `level` as battery only ([audit](audits/opus-lab-2026-12-07.md) A5) | M; paused, owner (Q17) |
| O69 | The cow `response` switch (normal/poor) is one `assoc *= 0.7` (`herd.py:121`) and changes nothing measurable. The real knobs are `assoc_mean` and `weak_share`; their 7 pairs ran under the broken low-grass condition (O71), so they say nothing yet | rerun under a grass gradient ([audit](audits/opus-lab-2026-12-07.md) A5) | after O71 |
| O79 | Cows on poor range stop looking for better grass: a patch must be 0.08 better in absolute terms (`movement.py:115`), so when all grass is low almost nothing qualifies. A relative threshold would keep them choosy (INFERRED) | a cow-model change; with O71 ([audit](audits/opus-lab-2026-12-07.md) A1) | S-M; paused |
| O78 | More GPS error gives more battery left (6 of 6 `sigma_m` pairs: lowest charge +0.04 to +0.08, mAh used -22 to -43). A battery model that rewards bad GPS is suspect. Guess: bad fixes push collars into the GPS-bad safe state, where continuous GNSS or warnings stop | compare `need_continuous_gnss()` and safe-state time between one pair's levels ([audit](audits/opus-lab-2026-12-07.md) A6) | S |
| O77 | The safety monitor's `pulse_without_full_audio` check compares with the commanded audio time (`sim/opsim/scenario.py:285`), but a collar fires on its own default (10 s) until the config downlink lands: 11 of 14 such flags were in the first 15 minutes and aren't firmware faults | check against the config the collar has acknowledged, or start scoring after config acks ([audit](audits/opus-lab-2026-12-07.md) A3) | S |
| O68 | The sim's default GPS mode (`gnss_mode 0`) uses about 295 mAh/cow/day against 39-142 on paper (`firmware/docs/battery-estimate.md`); mode 1 about 154 (pairs: -129 mAh, 5 of 5). Battery results before 2026-12-06 evening (including the first-day "1500 mAh too small") used mode 0 and are not representative | settle which mode is "the collar" (Q13) (lab) | owner (Q13) |
| O22 | Warnings still rise over a week; cows avoid the strip by the line (F8: B2, B4, G1 off-band) | eating-speed setting fixes the first on one seed, worsens the second; needs seeds 1-3 before adopting | M; paused |
| O23 | Pass the guided-move gate (F1): v6 against an open move on the same cows and seeds, no cow loose | one cow loose on seed 3 (2026-12-02); never tried with calves, a night start, a lane or a radio outage | M (runs); paused |
| O100 | Guided move stalls at the old-water hold when the last cows are already past the trough (phone sandbox 2026-12-07: stuck 8 h at 39 of 50 across) | release the hold once every cow is past the trough by zone + 50 m and the new paddock has water; check on the 3 gate seeds ([test-results](test-results.md)) | S; engine paused, owner call |
| O24 | Move system v7 and move-time report rates (F24): sandbox only until their gates pass | [guided-move.md](../sim/docs/guided-move.md) "Move system v7" | L; paused |
| O25 | Score cows with calves and yearlings (C, D) | a third of the demo herd is pairs | M; paused |
| O26 | Remaining cow-score misses: rest hours (A2), lying bouts (A4), mothers walk no less (C3), held-out distance, resting step, hour pattern (E2, E5, E8); seeds 2-3 of F2; E not re-run since the 19 L water change | scoreboard 72/81 | M; paused |
| O27 | OpenCollar's short timed beeps against our rising tone: how much weaker? (F2 of §3F) | no data; needs a source or your call; also blocks a fair compare | owner |
| O87 | Finish one world, two cores (F3): OpenCollar timed-sound calibration, a late end-to-end transport report, app transport | PLAN §3 "December 5 audit follow-up" | M |
| O29 | Radio loss at 100 collars: 11-16 % uplinks, ~30 % downlinks in W4 (2026-12-02, 2-10 min reports; older 5.8 % figure out of date), mostly collisions despite slots | matters at scale | M, as recorded |
| O88 | Radio fidelity, later (F28): more than one base, a fixed repeater, flash writes that fail, mixed firmware | Phase 2 | L |

### 4. The business in the engine (ROADMAP phase 3)
| # | Work | Detail and next step | Size / needs |
|---|---|---|---|
| O89 | Business-plan numbers from engine runs, not guesses: cost per head per year against the market, support load per week, bases per ranch, battery margin by season | `tools/ranch_year.py` first cut 2026-12-04; battery numbers wait on O68/Q13; ROADMAP phase 3 "done when" | L |
| O90 | Battery life is set by paddock size (GPS on 1 Hz within 3 zones of the line; worst winter collar 8 days at mode 0, 16 at mode 1) | decide the firmware default (Q13); PLAN §4b | owner |

### 5. Ranch app and engine
| # | Work | Detail and next step | Size / needs |
|---|---|---|---|
| O10 | Shared ranch roles and invites (#68, #73) | one owner login today; do you want it? (Q7) | L; owner |
| O11 | Herd data with no signal | the app opens offline, ranch data does not (Q6) | M; owner |
| O12 | Alerts to the right people: delivery is thin as a daily workflow (#73) | Q8 | M, as recorded |
| O20 | Android app: package ID and signing key; try it across phones | | M |
| O60 | Keep a deleted paddock's name so its stays stay in the grazing record (Codex #77) | deleting clears the fences' paddock link | S |
| O91 | GPS error near the line raises false "escaped / outside" alerts | rancher-facing; Q11 asks whether to smooth in firmware | M; owner (Q11) |
| O92 | After close-now the move note says 1 "outside or unconfirmed" beside "2 not confirmed active": two facts that read as a clash | PLAN §3 A5 leftover | S |
| O93 | Say in the app that a fence takes up to one report interval (~10 min) to reach every collar | expected by design | S |
| O94 | "Hasn't moved" alert fires on cows resting through the dusk bout (8 of 30 live, rule tightened once) | the cows lie still too long (A2/A4) | S-M |
| O95 | Rotation: a lane must exist from an earlier move (no lane editor in the plan); calendar dates are optimistic (days count from the herd being in) | `rotation.py` | S-M |
| O96 | Snapping never seen working in a browser (logic unit-tested); lanes in Move herd don't snap | `app/web/snap.js` | S |
| O97 | Paddock chips crowd the map at 50+ paddocks: no clustering | `map.js`, when it shows | S |
| O98 | Sandboxes: the checkpoint and database clock can diverge after a crash (needs a checkpoint timestamp); all ranches run in one process, so one native crash stops them all | `sandbox_runner.py`, `state.py` | M |

### 6. Release and server
| # | Work | Detail and next step | Size / needs |
|---|---|---|---|
| O1 | Block a deploy without a passing check (`ship.sh` only warns); say whether to allow an emergency override | owner: later | S; owner |
| O2 | Practise restoring a backup into a throwaway database | never done | S; owner: later |
| O3 | Delete old database dumps holding visitor IPs by 2026-12-30 | three newest kept | S |
| O4 | Visitors wait when the four sandbox slots are full | 6 queued, 4 running (2026-12-04) | M |
| O6 | Try the new private-ranch features live (drills aimed at one cow, "Add a trial trough", #72) | 2026-12-05 blocked by the 5-a-day limit for the laptop's address (Q14) | S; owner |
| O7 | Longer soak: load and rate limits shared by all visitors | disk 43 % on 2026-12-05 | M |
| O8 | Make `OP_SECRET` required in compose (without it the session key comes from the password) | | S, as recorded |
| O9 | A data retention job in the engine database (Q4) | keep everything until you say | S; owner |
| O35 | Build and run the base on a Raspberry Pi (arm64) | all images and wheels exist for arm64 (checked 2026-12-05); not built (Q12) | M; owner |

### 7. Hardware (needs money)
| # | Work | Detail and next step | Size / needs |
|---|---|---|---|
| O30 | Buy a board and run the firmware on it (Wio Tracker L1, #101); bench T1-T7 | none bought | L; money |
| O31 | Build and measure the pulse board: the go/no-go (#50) | | L; money |
| O32 | A supply cut for a stuck charger switch (cap stays at 250 V) | not designed | M; money |
| G2 | Bench the L76K against a dual-band GPS on a surveyed point | | M; money |
| G7 | Test radio range (bench T5): the cheap base is only an advantage if it reaches | | M; money |
| G8 | RTK corrections over our radio | only if G1 and G2 fall short | L |
| (Q15) | A 2-hour GPS log beside a real fence (a phone is enough): the one measurement that most improves the sim | see Q15 under "Waiting on your answer" | S; owner |

### 8. Ranchers and business (ROADMAP phase 4)
| # | Work | Detail and next step | Size / needs |
|---|---|---|---|
| O39 | **Get ranchers to try it**: 5 interviews, 2 pilot sites; none yet (one second-hand conversation) | 15-minute kit: [rancher-walkthrough](business/rancher-walkthrough.md); questions in PLAN §5 | L; owner |
| G5 | Decide the warranty answer: spare collar with the herd, owner swaps, parts at cost (Q9) | the swap itself works in the app (O57) | S; owner |
| G4 | Ask the Gallagher user the five questions | [notes](interviews/2026-12-04-gallagher-user.md) | S; owner |
| O40 | Before any real-ranch trial: bench tests, safety and welfare review, site survey, a named person for stop and recovery | | L; money |
| O41 | Unknowns only the outside world answers: hide impedance, collar loss rates, NRCS payment, tariffs, escape liability, neck sizes, GPS under brush | PLAN §4c | owner |
| O99 | A write-up and portfolio polish; something useful offered to openpasture (e.g. our herd driving their collar protocol) | ROADMAP phase 4; first fix drafted: [prep note](research/openpasture-first-contribution-prep.md), send nothing yet | M |

### 9. Docs
| # | Work | Detail and next step | Size / needs |
|---|---|---|---|
| O21 | Manual rework (F25): the app screen by screen, sandbox vs live ranch, the fault timeline, a glossary, "how to check each table" | tab-by-tab section and 2026-12-05 features added | M |

## Waiting on your answer
| # | Question | Default until answered |
|---|---|---|
| O42 | Which safety rules are "dumb", and why (#30-#35) | rules unchanged |
| O43 | What "believable cows" must cover (#77) | warnings flat plus on-screen oddities |
| O44 | What "really autonomous" must cover on the live ranch (#69) | recover a bad fence, say when down, backups |
| O45 | Sandbox rules: keep history on reset, lifetime, speed, daily moves (#66) | as built |
| O46 | How long to keep the visitor IP log | 30 days |
| O47 | Rest target of 30 days (Claude's guess) | 30, a ranch setting |
| ~~Q1~~ | ~~Release the batch~~ DONE 2026-12-05: owner said deploy; live `4dcceda`, then `0b0297a`. Was: release the batch (O8-O59 and the 2026-12-05 work; check passed on `797a69f`)? | not deployed until you say |
| ~~Q2~~ | ~~Merge~~ DONE 2026-12-05 (owner: merge; #74-#77 merged). Was: merge Codex audit PRs #74, #75, #76 (report files; findings already fixed) | left open |
| Q3 | Remove the 5 leftover `openpasture-test-*` database containers on the laptop | left running |
| Q4 | How long the engine keeps collar reports (no retention job, O9) | keep everything |
| Q5 | Which collars count as spares: today any collar with no name, tag or group (an unnamed cow's collar looks the same) | that rule; the owner picks by number |
| Q6 | Do you want herd data offline on the phone (O11)? | no |
| Q7 | Shared ranch roles and invites (O10)? | one owner login |
| Q8 | Who should get which alerts (O12)? | every pushed alert to the one ntfy topic |
| Q9 | The warranty answer (G5): spare with the herd, owner swaps, parts at cost? | not offered |
| Q10 | Pick for the Gallagher user (G4): the five questions in the interview notes | not asked |
| Q11 | G1b: with 3 m GPS error a cow well inside a strip gets ~25 warnings a day she can't make sense of. Worth a firmware change (smoothing, or judging by the error estimate) before buying better GPS? Touches cue rules (#33) | no change; better GPS is the cleaner fix |
| Q12 | Install `docker-buildx` and `qemu-user-static` on the laptop so the Pi (arm64) images can really be built here? Or build on the Pi 4 you have | not installed |
| Q13 | GPS mode 1 doubles winter battery life (2 seeds); escapes rose 8 → 18 over both, extra pulses not established. Make it the firmware default (#33), keep it simulator-only, or first try a faster fix rate in the outer band? | firmware default stays 0; the simulated ranches use 1 (your 2026-12-04 call) |
| Q14 | Private-ranch limits (`server/engine/sandbox.py`): 5 new ranches a day per address, 32 on the server, 50 cows each, 240x top speed. They keep one public box from being filled by strangers or a script. Want a way past the daily 5 for yourself (an owner pass on the server, or clear your address by hand when asked)? | limits as they are |
| Q15 | **Owner 2026-12-07: wait for the hardware** (log from the collar board, not a phone). **A 2-hour GPS log beside a real fence (the one measurement that most improves the sim).** Leave a phone still, under open sky, next to a fence line (ideally with trees or a building on one side), logging 1 fix a second (GPSLogger on Android, GPX or CSV), for 2 hours or longer (a full day is better). Then `python tools/gps_fit.py LOG.gpx --label "east fence"` prints the `[gps]` block the sim should use. Why: GPS error is the largest effect the lab has found (about 3x the escapes at 6 m vs 3 m or better) and the sim's numbers are assumptions. Default meanwhile: the ranch files' values. | when you next pass a fence | docs/research/lab-data-plan-2026-12-06.md |
| Q16 | Track motion mode (#54) pulses standing cattle (O64). Drop it, or fix it with walking evidence? | doppler only; track stays in the code, unused |
| Q17 | Give simulated cows a response to pulse strength (O70)? It's a cow-model change while engine tuning is paused, with no real data on how cattle respond by energy | no change; pulse level is judged on battery only |
| Q18 | Remove the two stopped lab containers `herd-move-trial-8b7d0971` and `herd-move-trial-f7f9a580` (O75)? | left stopped |
| Q19 | Run the lab again after the O84 fixes? | off |

## Closed
All of these are live since 2026-12-05 evening (`0b0297a`) unless a row says otherwise.

| # | Item | Date |
|---|---|---|
| O66 | Stimulus faults in 8% of lab sims: explained. All 54 runs had `pulse_fault` injected (one's saved command was missing; its spec has it), so it's the collar answering an injected fault | 2026-12-07 |
| O72 | Lab: a stop from the app did not stick (`Restart=always` brought it back in 16 s); now restart only on failure, and the night-watch leaves a clean stop alone. Lab not run since | 2026-12-07 |
| G3 | Gallagher's warranty page read (3 years, defects only). No ES-1 study with a method found; see the research doc | 2026-12-04 |
| G6 | Dual band looked up: module about $11 and 33 mA (ours 29 mA); antenna and real accuracy unknown | 2026-12-04 |
| G1 | GPS error simulated: containment and pulses hold from 1 to 3.6 m CEP; warnings deep inside the line rise. See the research doc | 2026-12-04 |
| O15 | Training card lists each cow's warnings and pulses since full cues began (seen in a browser at 390 px) | 2026-12-04 |
| O14 | An escape whose fix is inside the fence is now "Cues stopped at the line" until a report shows her outside. "Outside the new fence" unchanged | 2026-12-04 |
| O16 | Snapping seen in a browser on the live paddocks: corner and edge snap, a far tap doesn't. Lane corners in Move herd now snap too | 2026-12-04 |
| O50 | Training card ran off the right edge on a phone (Stop and the counts hidden); fixed | 2026-12-04 |
| O17 | The rotation plan offers **Draw lane** for each pair that needs one; checked like a move's lane, saved both ways (`POST /api/lanes`). Seen in a browser | 2026-12-04 |
| O51 | Saved lanes show orange on the map and in each paddock's sheet, with Delete (`DELETE /api/lanes/a/b`). Seen in a browser | 2026-12-04 |
| O48 | PLAN §4b: F6, F7, F11, F20, F22, F27, F29 marked done, each with the commit that built it | 2026-12-04 |
| O9a | Base agent buffer capped at 200,000 messages; drops oldest routine reports, keeps events and acks; engine alerts once per loss | 2026-12-04 |
| O8a | Sessions can be ended on every device (More tab, `POST /api/logout/everywhere`); survives a restart | 2026-12-04 |
| O4a | Live ranch freshness with 4 sandboxes running (2026-12-04 night, 2 min, read only): base heard every 1-12 s, median collar report 4-5 min old, oldest 16 min (10-min reports); server load 0.15-0.3, 5.6 GB memory free. Fresh | 2026-12-04 |
| O18 | A hand move during a rotation stay used to stall the plan silently (still "running", never moving on). Now: into the next paddock carries on, anywhere else pauses with the reason | 2026-12-04 |
| O52 | Codex #75: the training card credited sound-only warnings to full cues when a report spanned the switch; now only reports wholly after it count, the rest shown as "around the switch"; counts, no ranking | 2026-12-04 |
| O53 | Codex #76: a late FENCE_ACTIVE (or older STATUS) rolled back the running fence; evidence now ordered by collar time (`collar.fence_seen_at`) | 2026-12-04 |
| O54 | Codex #76: a report alone (escaped, fix outside) raised no alert; the newest report now decides, against the fence that report names; a late older ESCAPE changes nothing; unknown fix or fence says so | 2026-12-04 |
| O55 | Codex #76: more than five phone alerts were bundled with an escape left out of the body but marked sent; escapes go alone, the bundle names every alert (`alerts.bundle`). Muted alerts now stay apart from sent; each alert says if it was muted, failed or is still sending to phones (2026-12-05) | 2026-12-04 |
| O56 | Codex #74: a GPS gap was a straight walk on the cow's page and map and 0 m in the herd report; every view now breaks after a no-fix report or 3 report intervals of silence and counts covered stretches only | 2026-12-04 |
| O57 | Codex #74: a spare collar started as a blank animal; now "Put a spare collar on her" moves her record, group and fence to it, retires and links the old one. 2026-12-05: the number prompt replaced by a tap list, newest collar first; seen in a browser at 390 px | 2026-12-04 |
| O13 | A grazing record to share: `export/grazing.csv` (More tab, and per paddock on its page): every stay with in/out, days, rest before, head, warnings, pulses, escapes, water, notes. Not a compliance form | 2026-12-05 |
| O58 | Phone status per alert (muted / failed / sending) and fence confirmation age on the cow page (Codex #76 leftovers) | 2026-12-05 |
| O34 | Events queued before the first GPS fix are dated by that fix (firmware `date_untimed`; 50 firmware tests pass). Still undated: one already sent, ones from before a reset | 2026-12-05 |
| O33a | Each collar says its firmware build in its BOOT event (`kFirmwareVersion`, now 2); the cow page shows it | 2026-12-05 |
| O19 | Paddock chips that would overlap hide until you zoom in (herd's first, then bigger paddocks); seen in a browser on the live paddocks | 2026-12-05 |
| O28 | GPS mode 1, ranch year, 2 seeds: worst winter collar 8 → 16 and 9 → 20 days from full, net charging outside winter. Pulses +22 % / +9.6 % (not established); escapes 8 → 18 over both seeds. Table: firmware/docs/battery-estimate.md | 2026-12-05 |
| O59 | Spare-collar drill in private ranches: "Collar dies" stops a collar for good; "Fit a spare collar" puts a new one (next number, blank, full battery) on the same cow, which then shows under Put a spare collar on her. Tested end to end (sandbox → spare → swap → herd fence on the spare); not seen in a browser | 2026-12-05 |
| O61 | A day with no covered step reads "not enough positions to tell distance", not 0 km (Codex #77) | 2026-12-05 |
| O62 | Codex #77 (audit at `dc6b1ad`), all 8 findings acted on: a late older ESCAPE after a RETURN changes nothing; an outside-on-activation report raises its notice alone; a fix after an unplaced escape says where she is; urgent phone alerts go first (urgency before the 200 cap), cleared-before-sent says so, switching a kind back on sends its open ones; a spare keeps her off-fence state and her place in the training week; the training card says counts, not turn-backs; the rotation checks the walk from the herd's paddock to step 1 and "Start without them" really starts; the spare drill only replaces a dead collar and every spare is listed; track gaps use the longest interval ever set, a lone fix shows; grazing CSV columns say what they measure (O60 left: deleted paddocks) | 2026-12-05 |
| O5 | An unwatched private ranch rests live: the 10x one (`sbx_57e40993917bb2ee`) went to "resting" by 09:31Z, as expected | 2026-12-05 |
| O49 | HANDOFF replaced with a short current one | 2026-12-04 |
