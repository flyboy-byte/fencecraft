# Open items

The one list of what is still open. Started 2026-12-04. Pick by number ("do O3"). When an item closes, move it to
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

## GPS accuracy and Gallagher parity (from M1, M2)
| # | Item | Notes |
|---|---|---|
| G2 | Bench L76K against a dual-band module on a surveyed point | needs money |
| G4 | Ask the Gallagher user the five questions | the owner; [notes](interviews/2026-12-04-gallagher-user.md); a 15-minute demo kit: [rancher-walkthrough](business/rancher-walkthrough.md) |
| G5 | Decide the warranty answer: spare collar with the herd, owner swaps, parts at cost | owner's call. The swap itself now works in the app (O57) |
| G7 | Radio range never tested; our cheap base is only an advantage if it reaches | bench T5 |
| G8 | RTK corrections over our radio | only if G1 and G2 fall short |

## Release and server
| # | Item | Notes | Basis |
|---|---|---|---|
| O1 | Block a deploy without a passing check | `ship.sh` only warns today. Say whether to allow an emergency override | checked; owner: later |
| O2 | Practise restoring a backup into a throwaway database | never done | checked; owner: later |
| O3 | Database dumps hold visitor IPs | three newest kept; the standing rule is old `pre-*` dumps gone by 2026-12-30 | checked |
| O4 | Visitors wait when the four sandbox slots are full | 6 ranches queued, 4 running. Measured 2026-12-04: see Closed; a visitor in the queue still waits | checked |
| O6 | New private-ranch features not tried on the live site | drills aimed at one cow, "Add a trial trough" (#72) | checked; 2026-12-05 tried from the laptop: "daily sandbox creation limit reached" for this address. Try from your phone, or again tomorrow |
| O7 | Longer soak: load, rate limits shared by all visitors | disk measured 2026-12-05: database 351 MB, the biggest private ranch 64 MB after ~4 days, sandbox runs 47 MB, disk 43 %. The six sandbox restarts 00:38-03:10Z were deploys | checked |
| O8 | `OP_SECRET` optional in compose | without it the session key comes from the password; revocation is done (Closed) | as recorded (compose checked) |
| O9 | No data retention job in the engine database | the agent's buffer cap is done (Closed) | as recorded |

## Product (app)
| # | Item | Notes | Basis |
|---|---|---|---|
| O10 | Shared ranch roles and invites | one owner login today; do you want it? (#68, #73) | checked |
| O11 | Herd data with no signal | the app opens offline, ranch data does not; do you want it? | checked |
| O12 | Alerts to the right people | notification delivery is thin as a daily workflow (#73) | as recorded |
| O20 | Android app: no package ID or signing key yet; not tried across phones | | as recorded |
| O21 | Manual rework: glossary and "how to check each table" | a tab-by-tab section (§0) and tonight's features added 2026-12-05 | as recorded |
| O60 | A deleted paddock's stays drop out of the grazing record (deleting clears the fences' paddock link; Codex #77) | keep a deleted paddock's name for history | checked |
| O63 | The firmware tests fail under ASan/UBSan (lab, 2026-12-06, job fwasan): `firmware/common/tests/test_core.cpp:39` passes a null pointer to memcpy-style code, then a Debug build aborts on `std::normal_distribution` with stddev 0 (a sim noise setting of 0 somewhere). Test-side or real? Find out. | read the two lines, fix or document | `lab.sh report` findings, `runs/lab/jobs/*fwasan*` |
| O64 | `--motion track` (#54) pulses animals that are standing still: the lab's first night, 64 of 98 random sim runs had `pulse_on_standing_animal` safety violations with track, 2 of 183 with doppler. Core rule says pulse only while heading outward. Find why (track window vs standing cows at the line?) before track is used anywhere **Cause found 2026-12-07:** any head movement counts as moving and GPS drift supplies the outward track; a real collar would do it too (audit [opus-lab-2026-12-07](audits/opus-lab-2026-12-07.md)). | look at `runs/lab/jobs/000008-sim-2/out/summary.json`, rerun with `lab.sh repro` | lab, 2026-12-06 |
| O65 | `tools/opcodec.decode_fence_blob` raises a bare IndexError on some malformed blobs (the lab's fuzz job: 1 in 300,000 random inputs; example `ac6a919ba8401f6c7474fc7d0e2200`); the other decoders reject with ValueError or struct.error. Low risk (blobs are CRC-protected) but it should reject cleanly | check the ring loop's bounds | lab fuzz, 2026-12-06 |
| O66 | About 8% of lab sim runs have `stim_faults` (a pulse-board fault) at every setting (42 of 505). What triggers it, and is it the sim or the firmware? **2026-12-07:** 53 of 54 such runs with a kept command had `pulse_fault` injected, so this looks like the expected response. | read one run's log; compare chg_w, level | lab, 2026-12-06 |
| O67 | The OpenCollar comparison needs our firmware with pulses off (audio only) as the fair arm: theirs has no pulse, so "inside" favours ours for that reason alone | add the arm to comparejob | docs/research/lab-first-day-2026-12-06.md **Built 2026-12-06:** compare jobs now run a third arm, ours in training mode (no pulse); read `fencecraft_audio_*` against `opencollar_*`. |
| O68 | The sim's default GPS mode (`gnss_mode 0`) uses about 295 mAh/cow/day; the paper estimate for the Wio Tracker L1 is 39-142 (`firmware/docs/battery-estimate.md`) and the sim's battery-saving mode (1) gives about 154. Battery results from before 2026-12-06 evening used mode 0 and are not representative; the lab's battery pairs now use mode 1 and record mAh. Settle which mode the sim and the docs call "the collar" (Q13) | compare mode 1 against the paper in the next lab report | lab, 2026-12-06 |
| O69 | (Lab now pairs the real cow knobs `assoc_mean` and `weak_share`, tonight 2026-12-06.) The cow `response` setting (normal vs poor) changes nothing: escapes 0.137 vs 0.142 in 338 sims, paired -0.02 +/- 0. The sim may not be able to tell a good cue from a bad one. Look at what `response` changes in `sim/opsim/cattle/` **2026-12-07:** `poor` is one `assoc *= 0.7` (audit [opus-lab-2026-12-07](audits/opus-lab-2026-12-07.md)). | read the code; recheck at 30% grass | lab-preliminary-triage-2026-12-06.md |
| O70 | A higher pulse level does not reduce escapes (marginal level 1 lowest at 0.108; paired inside noise). Cow model may lack level dependence, or escape counting includes re-entries **Cause found 2026-12-07:** the cow model has no pulse strength (`learning.pulse` takes no energy) (audit [opus-lab-2026-12-07](audits/opus-lab-2026-12-07.md)). | read the code; recheck under grass pressure | lab-preliminary-triage-2026-12-06.md |
| O71 | GPS error: 6x escapes at 6 m vs 0.5 m in the marginals, nothing in 2 pairs (floor effect). Recheck once 10+ sigma_m pairs exist at low grass **2026-12-07:** 31 pairs at 15-35% grass still have almost no escapes; the low-grass fix did not work (lab-audit-brief A1). **Cause 2026-12-07:** low grass is applied everywhere, which removes the inside/outside gradient (audit [opus-lab-2026-12-07](audits/opus-lab-2026-12-07.md)). | morning read of the paired table | lab-preliminary-triage-2026-12-06.md |
| O73 | Lab: injected faults on `big-rangeland` name a collar the run lacks, so the run is refused (8 runs) | draw the collar from the run's herd size | docs/research/lab-audit-brief-2026-12-07.md |
| O74 | Lab: compare runs with an arm under 10% inside are judged ok (35 of 181) **Cause 2026-12-07:** the herd starts outside 150 m paddocks; on clean runs ours and OpenCollar's tie on inside (0.989 vs 0.981) (audit [opus-lab-2026-12-07](audits/opus-lab-2026-12-07.md)). | find why the herd is outside; mark invalid | lab-audit-brief A4 |
| O75 | Lab: a herd-move job cut off by a restart leaves its database container running (2 found 2026-12-07, stopped, not removed: `herd-move-trial-8b7d0971`, `-f7f9a580`) | remove them; clean up on interrupt | lab-audit-brief |

## Simulator and cows (engine work is paused)
| # | Item | Notes | Basis |
|---|---|---|---|
| O22 | Warnings still rise over a week; cows avoid the strip by the line | eating-speed setting fixes the first on one seed, worsens the second; needs seeds 1-3 before adopting | checked (2026-12-04 runs) |
| O23 | Guided-move gate not passed | one cow loose on seed 3 (2026-12-02); never tried with calves, a night start or a radio outage | as recorded |
| O24 | Move system v7 and move-time report rates | sandbox only until their gates pass | checked |
| O25 | Cows with calves and yearlings never scored | a third of the demo herd is pairs | as recorded |
| O26 | Remaining score misses (rest hours, lying bouts, distance, hour pattern) | | as recorded |
| O27 | OpenCollar's short beeps vs our tone | no data on how cows respond; needs a source or your call | checked |
| O29 | Radio loss 5.8 % at 100 collars | | as recorded |

## Firmware, base and hardware (paused)
| # | Item | Basis |
|---|---|---|
| O30 | Never run on a board; none bought | checked |
| O31 | Pulse board unbuilt and unmeasured: the go/no-go (#50) | checked |
| O32 | A stuck charger switch leaves the capacitor at 250 V; no supply cut designed | as recorded |
| O33 | No remote update path for collar firmware | the version half is done (Closed) | checked |
| O35 | Never run on a Raspberry Pi; arm64 never built | checked 2026-12-05 without building: every base image (postgres:16, python:3.14-slim, caddy:2, ntfy) is published for arm64, PostGIS for Postgres 16 is packaged for arm64, and every Python dependency has an arm64 wheel for 3.14 (nothing compiles). Not built (see Q12) | checked |
| O36 | Repeater behaviour unspecified; BW250 radio setting needs a regulatory-fit choice | as recorded |
| O37 | Activity message never sent (blocks heat and calving alerts) | as recorded |
| O38 | Pulse energy: docs and code disagree (R7) | as recorded |

## Ranchers and business
| # | Item | Notes | Basis |
|---|---|---|---|
| O39 | **No rancher has tried it.** One second-hand conversation (a Gallagher user, 2026-12-04); target 5 interviews, 2 pilot sites | #73 has a three-task, 15-minute session; questions in PLAN §5 | checked |
| O40 | Before any real-ranch trial | bench tests, safety and welfare review, site survey, a named person for stop and recovery | as recorded |
| O41 | Unknowns only the outside world answers | hide impedance, collar loss rates, NRCS payment, tariffs, escape liability, neck sizes, GPS under brush (PLAN §4c) | as recorded |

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
| Q15 | **A 2-hour GPS log beside a real fence (the one measurement that most improves the sim).** Leave a phone still, under open sky, next to a fence line (ideally with trees or a building on one side), logging 1 fix a second (GPSLogger on Android, GPX or CSV), for 2 hours or longer (a full day is better). Then `python tools/gps_fit.py LOG.gpx --label "east fence"` prints the `[gps]` block the sim should use. Why: GPS error is the largest effect the lab has found (about 3x the escapes at 6 m vs 3 m or better) and the sim's numbers are assumptions. Default meanwhile: the ranch files' values. | when you next pass a fence | docs/research/lab-data-plan-2026-12-06.md |

## For later, not now
- **Contributing to OpenPasture** (owner, 2026-12-04: prep only). Notes in
  [audit #73](audits/codex-rancher-and-openpasture-readiness-2026-12-05.md). Send nothing.
  First fix drafted and rechecked 2026-12-04: [prep note](research/openpasture-first-contribution-prep.md).

## Doc cleanup
| # | Item | Notes |
|---|---|---|

## Closed
All of these are live since 2026-12-05 evening (`0b0297a`) unless a row says otherwise.

| # | Item | Date |
|---|---|---|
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
