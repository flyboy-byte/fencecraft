# Outside work: jobs to pick up

2026-12-24. 36 jobs for AI models and contributors. The owner: "find all areas we can delegate outside work, not just codex", and "throw more eggs inside it".
Vets, ranchers, engineers and paid help: [outside-people.md](outside-people.md). What is next overall: [PLAN.md](../PLAN.md).

**The goal these serve** (owner, 2026-12-23): when the hardware arrives, plug it in and it works, with "minor debugging only".

## Pick a job
1. Look at the open pull requests, by number **and subject**. An open PR claims its job.
2. Take one from **Start here**, or any job whose size and needs fit you.
3. Read `AGENTS.md`, then only the files the job starts at. How to report: [audits/README.md](audits/README.md) §3-4 for a check, §7 for research.
4. One job, one pull request, titled `OW-33: ...`, from a branch named `yourname/ow-33-topic`.

**Several at once:** jobs in different tracks touch different files, so they can run side by side. Inside tracks A to E take one at a time, or expect to rebase. Track F jobs never collide.

**Size:** S about an hour of agent work, M an afternoon, L several sittings (split it, one PR per piece). Sizes are guesses. **Needs:** "none" means the repo alone. "Simulator" means the
firmware built on your machine (`CONTRIBUTING.md`).

**No time to write code?** Leave a computer running: [background-runs.md](background-runs.md).

### Where each part stands
| Part | Works today | Not proven | Jobs |
|---|---|---|---|
| Collar firmware | the rules run in the simulator and build for two real boards | GPS and radio run on both boards (2026-12-25); the fence rules not yet | OW-19, 7, 34, 47 |
| Base | Raspberry Pi agent, tried on computers; a Pi-free version in an emulator | radio firmware starts on a real T096 (2026-12-25); nothing on air, no real Pi | OW-39, 40, 2, 6, 24 |
| Engine | fences, guided moves, alerts, logins, backup and restore; live on the demo | real collars, a year of real data | OW-30, 31, 32 |
| Planner | drafts paddocks with water, finds how many fit, runs the rotation | herds stay on shared lanes; gates | OW-50, 51, 52, 25 |
| App | every screen on a phone, no app store | no rancher has used it | OW-13, 41, 42, 45, 53 |
| Pulse board and case | v1 being assembled; case drawn, first box about to be printed by the owner | everything electrical | OW-46, 28, 49 |

All cattle results are from simulated cows.

### Start here
| Order | Job | Why now | Fit |
|---|---|---|---|
| 1 | **OW-50** | with a shared water lane, herds spend 63-76 % of a four-day stay on the lane (simulated). The planner now ranks lanes last; nobody has fixed them | Codex |
| 2 | **OW-9** | how long does a real cow's neck stay still? The dropped-collar alert and the GPS rest both hang on it | any agent with web and Python |
| 3 | **OW-30** | a rancher's first welfare question: who hasn't been to water | any agent with Docker |
| 4 | **OW-27** | the cost and the design both leave these parts out | ChatGPT or Gemini |
| 5 | **OW-13** | Claude walked it 2026-12-24 and fixed the worst; a fresh pair of eyes is still wanted | a model that can drive a browser |

## A · Alerts and the herd (server)
Touches: `server/engine/alerts.py`, `api.py`, `schema.sql`. Fit: Codex, or any agent that can run Docker.

| Job | Size | Needs | What | Start at | Done when |
|---|---|---|---|---|---|
| **OW-30** | M | Docker, simulator | **Who hasn't been to water.** Work it out from reports near a water mark; show it on her page, alert after a time the owner sets | `server/engine/marks.py`, `alerts.py`, `api.py` (`collars/{cid}/days`) | right against where the simulated cows truly were, with the miss rate at a 10-minute report; says "not known" across a gap |
| **OW-31** | M | Docker, simulator | **Two welfare alerts:** a cow pressed at a line again and again; one far from the herd for hours | `server/engine/alerts.py`, `server/docs/engine.md` | caught in simulation, and false alarms a day for 30 cows over a week |
| **OW-32** | M | Docker, simulator | **Hours grazing, resting and walking,** from positions alone | `server/engine/api.py`, `sim/docs/cow-model.md` | error against the simulator's true activity, by class; shown as an estimate, or a clear "10-minute reports can't tell" |

## B · Planner and herd moves
Touches: `server/engine/planner.py`, `guide.py`, `moves.py`, `app/web/planner.js`. Fit: Codex (owner, 2026-12-21).

| Job | Size | Needs | What | Start at | Done when |
|---|---|---|---|---|---|
| **OW-50** | L | Docker, simulator | **Get the herd off the water lane, or drop lanes.** Try one idea at a time: close the lane between drinks, a gate at the trough, a lane only as wide as the walk, or none. Measured 2026-12-24: 63 % of the time on the lane with twenty cows, 76 % with six | `server/docs/ranch-planner.md`, "Destination grazing after a move"; raw runs in `docs/research/planner-stays/` | feeding on new ground near the no-lane figure (34 % of the time) on seeds 1-12 at 6 and 20 cows, warnings and pulses no worse, no cow kept from water; or a case for removing lanes |
| **OW-51** | L | Docker, simulator | **Gates and real fences in the route:** when the next paddock lies across a physical fence, name the gate to open, or say there is none (was OW-5 piece 5) | `server/engine/planner.py` (`crossing_lines`), `server/engine/moves.py` | a rotation across a drawn fence names its gate before it starts; one without a gate is refused, in words |
| **OW-52** | S | Docker, browser | **How many paddocks fit?** "Find the most that fits" tries one count at a time. Show the options at once: count, days of rest, acres each | `app/web/planner.js` (`findFit`), `server/engine/planner.py` | one tap gives the choices for a small, a long and an L-shaped pasture; time for each request stated |
| **OW-25** | M | Docker, simulator | **Why warnings climb in a small paddock:** the demo went from ~0.6 to ~2.5 an hour per cow in 4.3 ha. Use a simulated copy | `tools/ranch_diag.py`, `sim/ranches/live.toml` | size, grass and battery varied one at a time on the same seeds, and which one does it |

## C · Collar firmware
Touches: `firmware/common/`, `firmware/collar/`. Fit: Codex, or an embedded contributor.

| Job | Size | Needs | What | Start at | Done when |
|---|---|---|---|---|---|
| **OW-19** | M | C++, simulator | **Make the GPS rest mode safe to consider** (`gnss_mode` 2): notice a motion sensor stuck on "still", and wake in time for a trotting cow. Stays off | `firmware/common/src/collar.cpp` (`still`, `handle_gnss`), `docs/audits/gemini-direction-and-gaps-2026-12-22.md` F1, F2 | tests for a dead sensor and a 3 m/s wake at 10 m and 15 m zones; the saving that is left |
| **OW-7** | M | C++ | **Stop rewriting ~1 KB of flash twice per event:** append, and notice a failed write | `firmware/common/src/collar.cpp` (`save_events`) | no event lost across a power cut at any write; flash written per event, before and after |
| **OW-34** | L | Zephyr, Renode | **Run the real collar image on an emulated board.** Renode runs nRF52840 programs without the hardware | `firmware/collar/README.md` ("Not done yet"), `tools/build_collar.sh` | the Wio image boots, answers `identify` and `provision`, and restarts with its identity; or exactly what the emulator lacks |
| **OW-47** | M | C++ | **Try to break the pulse limits.** Make the core pulse too often, too hard, or with no warning first, using any sequence of inputs | `SPEC.md` §7, `firmware/common/include/op/limits.hpp`, `firmware/common/src/stim.cpp`, `cue.cpp` | a failing test, or a description of what millions of random sequences covered. Report only; the limits are the owner's |

## D · Install and base
Touches: `deploy/`, `base/`, `firmware/base_host/`, `tools/install_check.sh`. Fit: any agent that can run Docker.

| Job | Size | Needs | What | Start at | Done when |
|---|---|---|---|---|---|
| **OW-39** | S | Docker | **The https option has never been tried** (`--profile caddy`) | `deploy/compose.yml`, `docs/first-ranch.md` part 1 | log in, live updates and the base's connection work over https with a local test certificate; the guide corrected |
| **OW-40** | M | Docker | **Is a Pi 4 big enough?** 300 collars and a year of reports, with memory and processor held to a Pi's | `tools/loadgen.py`, `server/docs/backend-engine.md` §4 | each target met or missed, the slowest screen named. Say plainly that a limited PC is not a Pi |
| **OW-2** | S | none | **The rest of the base failure table:** storage full or corrupt, SIM data cap, clock lost after a reboot offline, and a column for the Pi-free base | `docs/audits/gemini-direction-and-gaps-2026-12-22.md` F5, `base/docs/base-options.md` | each new cell backed by a run or `file:line` |
| **OW-6** | L | Zephyr | **HTTPS for the Pi-free base** | `firmware/base_host/README.md` | a wrong certificate is refused on native_sim, and the RAK5010 build still fits (RAM is at 70 % before this) |
| **OW-24** | L | Docker | **First proof for a collar with no base:** a cellular client on a computer against a throwaway ranch | `base/docs/direct-lte.md`, "First proof", step 1 | that step's checks pass. No modem, nothing on the live service |
| **OW-26** | S | C++, Docker | **A test that failed once:** `tests/test_e2e.py::test_sim_agent_engine`, on a busy machine. Lead (INFERRED, 2026-12-24): it passed in 190 s at load 13, and each wait inside gives up at 240 s of real time | `tests/test_e2e.py` (`wait_for`) | the cause found and fixed, or how many runs under load without it. A rerun that passes is not an answer |

## E · The app, as a rancher sees it
Touches: `app/web/` (not `planner.js`), `docs/`. Fit: a model that can drive a browser; a technical writer.

| Job | Size | Needs | What | Start at | Done when |
|---|---|---|---|---|---|
| **OW-13** | M | Docker, browser | **A stranger's walk** at 390 and 412 px, having read nothing. Claude did Alerts, More, Herd and the planner on 2026-12-24 (phone alerts first, feet and miles, 40 px buttons, long lists folded). Not walked: strip grazing, groups, training week, chute day, logins, and any screen with a real alert open | `tools/local-ranch.sh up 10` | screenshots, and the first five things that confuse, worst first |
| **OW-53** | S | Docker, browser | **Metric units, for ranchers who want them.** The app now says feet and miles; the engine keeps metres. Add a ranch setting | `app/web/ui.js` (`distance`, `miles`, `inFeet`), `server/engine/alerts.py` (`in_feet`) | one setting changes the app, phone alerts and the weekly report; no sentence mixes units, square metres included |
| **OW-41** | M | Docker, browser | **Gloves, sunlight, one hand:** button size, contrast, text size, and what a screen reader says | `app/web/app.css`, `app/web/ui.js` | a measured list (sizes in px, contrast ratios) and fixes for the worst ten |
| **OW-42** | M | Docker, browser | **A rancher's one-page guide:** move the herd, a cow is out, a collar is quiet, swap a spare. No jargon, with pictures | `docs/manual.md`, the demo | one printable page someone outside the project can follow; every step tried in the app |
| **OW-43** | M | Android SDK | **Package the app for Android,** unsigned | `deploy/docs/demo-operations.md`, `tools/twa-assetlinks.py` | an unsigned build that opens the app full screen, and the exact steps left for the owner. No store account, no signing key |
| **OW-45** | M | web, browser | **Maps with no signal:** save the ranch's aerial pictures on the phone | `app/web/map.js`, `app/web/sw.js` | the USGS terms quoted, a size limit, and the map still there in aeroplane mode. Not for OpenStreetMap's servers, unless its rules allow it |

## F · Research (each adds one new file, so any number can run at once)
Touches: `docs/research/` or `docs/audits/`, a new file each. Fit: ChatGPT, Gemini, or any model with good web search.

| Job | Size | Needs | What | Start at | Done when |
|---|---|---|---|---|---|
| **OW-27** | M | web | **Parts the collar list leaves out:** electrodes and a sealed way through the case, on/off switch, cell-temperature sensor, backup cell protection, solar current sensing | `docs/audits/gemini-direction-and-gaps-2026-12-22.md` F4, `hardware/collar/bom.py`, PLAN "Collar power" | one or two real parts each, with datasheet, price, mass and what it connects to. Candidates only |
| **OW-48** | M | web | **Panel to Wio, safely.** The panel gives up to ~8.2 V and the Wio takes 5 V. Compare ways to join them: another panel, a small charger board, a regulator | `docs/audits/gemini-ow15-solar-input-2026-12-22.md`, `hardware/collar/bom.py` | 2-4 options with real parts: losses in weak winter light, cost, size, what a fault does. PROPOSED only |
| **OW-28** | M | web | **Who could wind T2, and for how much?** Public listings and datasheets. **No contact** | `hardware/stimulus/docs/t2-spec.md`, `t2-core-2026-12-10.md` beside it | 3-5 makers or stock parts against the spec: what each meets, what it doesn't say, a sourced price range |
| **OW-46** | M | none | **Check T2's insulation numbers from scratch.** The 24.5 kV open-air peak sets its size and weight | `hardware/stimulus/docs/t2-core-2026-12-10.md`, `hardware/stimulus/sim/t2_size.py` | an independent derivation that agrees or shows where it breaks, and what lowering the peak would cost the cue |
| **OW-9** | M | web, Python | **Can a neck sensor tell lying, chewing, standing and walking apart?** Open the Edinburgh data (Zenodo `10.5281/zenodo.4064802`, not opened yet) | `docs/research/collar-energy/README.md` | the licence quoted, and error rates from the data itself, not from papers |
| **OW-21** | S | web | **Open the real sources behind the sounder target:** the 1983 hearing curve, the noise studies, both speaker datasheets | `docs/audits/gemini-audio-warning-ow8-2026-12-22.md` | each number confirmed, corrected or marked not findable |
| **OW-10** | S | web | **January power for an ESP32 + T096 base,** second look. First answer: 0.6-1.0 W, a 20 W panel, a 100 Wh battery | `docs/audits/gemini-direction-and-gaps-2026-12-22.md` (OW-10 note), `base/docs/remote-base-solar-recovery.md` | the load rebuilt part by part from datasheets, or the first answer shown wrong |
| **OW-16** | S | Python | **Make the two battery estimates agree** before the first real readings | `tools/battery_budget.py`, `sim/opsim/run.py` (`PANEL_PEAK_MA`), `docs/research/collar-energy/README.md` | one matched day in both, at 25 and 41 mA; the difference explained; the measurement that matters most. No tuning |
| **OW-12** | M | web | **FCC import and test-lab rules** for our boards, and what changing the antenna does | `docs/business/business-and-regulation-scope.md` §1, `docs/audits/gemini-direction-and-gaps-2026-12-22.md` F6 | dated official sources, and one page of questions for a test lab |
| **OW-44** | M | web | **Grazing records a conservation office will accept** (NRCS, EQIP) | `server/engine/paddocks.py` (`record`), the grazing CSV in the app | the official forms linked, each field matched to what we have, and what is missing |
| **OW-17** | S | none | **The vet's one page:** fit, snagging, skin checks, when to stop | `SPEC.md` §7, `firmware/docs/collar-fit-scope.md`, `docs/research/collar-fit/README.md` | one printable page that separates planned hardware from tested features and leaves the answers to the vet. No trial instructions |
| **OW-49** | M | web, CAD viewer | **Would this case print and seal?** Attack the plug lid: cord squeeze at real print tolerances, long walls bowing between screws, nylon powder limits | `hardware/collar/mockup/README.md`, `mockup-v1.step` beside it | a marked list against a print service's published limits and a seal maker's groove guide, worst first. Is a flat gasket really ruled out? No CAD changes |

## Private: security
| Job | Size | Needs | What | Start at | Done when |
|---|---|---|---|---|---|
| **OW-3** | M | C++, Docker | **Security:** can anyone on the radio, the web or a stolen collar change a fence or a limit, or crash a collar with a bad message? | `SECURITY.md`, `SPEC.md`, `firmware/common/` | findings sent **privately** the way `SECURITY.md` says. Never a public PR, and don't announce the claim |

## Prompts to paste
**An agent with the repo** (Codex, Gemini, Claude Code):
```
You are an outside agent on Fencecraft, an open-source GPS virtual-fence collar for cattle (https://github.com/flyboy-byte/fencecraft, GPL-3.0).
Job: OW-{n} in docs/outside-work.md. (No number given? Take the first in "Start here" that no open pull request claims.)
Read AGENTS.md, then docs/audits/README.md, then only the files the job starts at. Pin the commit you read.
The project was built largely by an AI: treat its claims as claims to test, and say plainly where it is wrong.
Tag every finding RAN / READ / INFERRED / UNCHECKED. Don't contact anyone, spend anything or post outside this repo.
Do what "Done when" asks and nothing wider. If you are stuck, name the one thing you need and stop.
Deliver one pull request titled "OW-{n}: ...". Say what you ran, what you could not run, and what would prove you wrong.
```
**A chat model that can't open pull requests** (ChatGPT, for track F):
```
Do job OW-{n} from https://github.com/flyboy-byte/fencecraft/blob/main/docs/outside-work.md (track F). Read that row and the files it starts at.
Open the primary sources: datasheets, papers, official pages. Quote the number and link the page it is on. A search summary doesn't count.
Tag every claim READ / INFERRED / UNCHECKED. Label any pick PROPOSED (your name). Don't contact anyone.
Give me one finished markdown file: a one-sentence answer first, then the evidence, then what would prove it wrong. I will hand it to the project.
```
**A second opinion on finished work:**
```
Review pull request #{n} on https://github.com/flyboy-byte/fencecraft as someone who hopes to find it wrong. You didn't write it.
Run what you can. For each problem give file:line, how to reproduce it, and the smallest fix. If you find nothing, list the attacks that failed.
```

## What gets a pull request merged quickly
- **It answers its own "Done when",** in the first lines, with the command that shows it.
- **It says what wasn't run.** That has never held one up. An unproven claim has.
- **Whole runs, several seeds.** Short simulated moves have pointed the wrong way here twice. Judge moves on full rotations and say how many herds.
- **Headline and table agree.** Check the total against its own rows.
- **Primary sources opened,** not summarised from search results.
- **Small.** One job. New ideas go in the PR text as suggestions for new jobs.

Claude checks the claims a decision rests on, fixes small gaps, merges, runs the full check and ships. Something you found that needs the owner goes to him as a question.

## Suggest a job
Add a row in the right track with the next free number (OW-54 up), in the same PR as your work or on its own. It needs a starting file and a "done when" that someone else could judge.

## Where Claude is the wrong one to trust alone
| Blind spot | What it has already cost | Who covers it |
|---|---|---|
| Marks its own work | PR #117, an outside reviewer, found ground copper 0.2 mm from 345 V pads after Claude's board audits. Gemini found five faults in guide rules a day old | a different model or a person audits what Claude built |
| Settles on the first cause that fits | The demo's batteries were blamed on one GPS setting; they were already draining before it. "Don't hold a tight fence" was planned, then failed its own numbers | a reviewer told to prove the cause wrong |
| Misses the question nobody asked | v1 was ordered before anyone asked whether the sounder's driver belonged on it. The install was broken for weeks and nobody had tried it | a reviewer asked only "what is missing?" |
| Has no hands, ears or herd | Currents, range, loudness and pulse output are all calculated | the owner's bench; people with cattle |
| Tests its cows on its own cow model | Simulated escapes say nothing certain about real cattle | field data, vets, ranchers |
| Says the hopeful thing | Told the owner the demo's batteries were recharging, from one reading after a restart; they were level | hourly data before a trend; a second reader |
| Isn't licensed or liable | Law, patents, radio approval, animal welfare | professionals |

## Not handed off
- **Changing pulse limits or cue behaviour.** Attack them (OW-47); only the owner changes them (`SPEC.md` §7).
- **Merging, releases, the server and its secrets.**
- **Work that needs private data:** ranch pulls and GPS logs stay on the owner's machine.
- **What the owner has parked:** demo privacy, cue rules before hardware. They stay in PLAN.
- **Another general audit of the v1 board.** It is in production. New evidence is still welcome.
- **Bench measurements, money, contacting people, product choices.** The owner's, in PLAN "Next".

## Finished
| Job | Answer | Where |
|---|---|---|
| OW-1 GPS rest audit (Gemini) | Two holes: rests too near the line, can't notice a dead sensor. Now OW-19 | #198 |
| OW-4 What is missing (Gemini) | Electrodes and seals, on/off switch, cell-temperature cut-off, backup protection, solar current sensing: none in the parts list | #198 |
| OW-8 How loud (Gemini) | PROPOSED: 90-96 dB at the ear; a small sealed speaker rather than a piezo. Sources still to be opened: OW-21 | #196 |
| OW-11 First-100 cost (Gemini) | ~$128-154 a collar, over 90 % of it guessed; T2 $8-20 is the widest single guess | #199 |
| OW-15 Solar input (Gemini) | The panel gives 7.3 V open and ~8.2 V in the cold; Seeed says 5 V at most. It can't go straight to the Wio | #202 |
| OW-29 Separate logins (Codex) | Owner, hand, viewer. Removing someone signs them out everywhere. Claude then tried every route as each kind of user; that check now guards new routes | #213, `tests/test_auth_inputs.py` |
| OW-22 Notice a dropped collar (Codex) | In the simulator, 30 minutes with no motion sends one "check the animal and strap" alert. Off on real boards until a real neck has been measured (OW-9) | #209 |
| OW-23 A frozen Pi base (Codex) | It restarts itself after 60 s and keeps its records; no restart for a lost network. The Pi's own hardware watchdog is written down, not tried | #212 |
| OW-38 Update a ranch in use (Codex) | From the first installable version to today: herd, fence and history kept. Runs on GitHub. It didn't cross a database change | #210 |
| OW-35, OW-36 First power-up and pairing (Codex) | A fault finder for the Wio and T096, and pairing rehearsed with a pulled cable: a lost reply is recorded as "unknown", never as paired | #208, #211 |
| OW-18 After the base reconnects (Codex) | An escape and return replayed late raise no false alarm | #214 |
| OW-5 piece 4, do herds leave the lane? (Codex, then Claude) | No. Herds spent 63-76 % of four-day stays on it and fed on new ground 9-16 % of the time, against 34-35 % with a trough in each paddock. Now OW-50; piece 5 is OW-51 | #207, `server/docs/ranch-planner.md` |
| OW-5 piece 0, cows pulsed on the water lane (Codex) | A 140 m lane instead of 40: warnings down 97 %, pulses 93 %, every herd finishes. They still linger there: now OW-50 | #205 |
| OW-37 Lose the server, restore the ranch (Claude) | A restore would have sent every collar the backup's old fence. Now nothing is sent until the owner says where the herd is. Attack it: `server/engine/fences.py` (`held`) | `tools/restore_check.sh` |
| OW-33 Follow the setup guide as a stranger (Codex) | "A separate copy" for practice shared the real ranch's database; the map said "All 30 inside" before any cow was located. Both fixed. Its follow-up: an old position no longer counts as inside, setup can't leave blank passwords, and switching from practice to a real ranch is rehearsed on GitHub | #203, #204 |
| OW-20 Guide attack (Gemini) | Five faults in rules written the day before, all real, all fixed 2026-12-23 | #201 |
| OW-14 Cold read (Gemini) | Right picture; the docs disagreed on whether v1 was ordered. Fixed | #200 |

**How it went, first day (2026-12-22):** Gemini finished five jobs in about three hours, Codex three planner pieces and OW-15 to OW-18 as new jobs. What Claude had to correct: one cost
headline that skipped its own yield, and first answers resting on web summaries. So research jobs now say what must be opened, and large batches come as one PR per job.

## Keeping this page honest
Every open item in PLAN is a job here, the owner's, or under "Not handed off". Claude checks that when a batch merges, moves finished jobs down and refreshes "Start here". A job nobody
has taken in a month is made smaller or dropped.
