# Outside work: what to hand off, and to whom

2026-12-22. The owner: "Be self aware and find all areas we can delegate outside work, not just codex". Who does what below is PROPOSED (Claude).
[PLAN.md](../PLAN.md) stays the one list of what is next; this page says who else could do a piece of it.

**Listing a job here sends nothing to anyone.** Contacting a person, posting outside the repo and spending money each need the owner's word first.

## Why: where Claude is the wrong one to trust alone
| Blind spot | What it has already cost | Who covers it |
|---|---|---|
| Marks its own work | PR #117, an outside reviewer, found ground copper 0.2 mm from 345 V pads after Claude's board audits | a different model or a person audits what Claude built |
| Settles on the first cause that fits | The demo's batteries were blamed on one GPS setting; they were already draining before it. "Don't hold a tight fence" was planned, then failed its own numbers | a reviewer told to prove the cause wrong |
| Misses the question nobody asked | v1 was ordered before anyone asked whether the sounder's driver belonged on it | a reviewer asked only "what is missing?" |
| Has no hands, ears or herd | Currents, range, loudness and pulse output are all calculated | the owner's bench; people with cattle |
| Tests its cows on its own cow model | Simulated escapes say nothing certain about real cattle | field data, vets, ranchers |
| Says the hopeful thing | Told the owner the demo's batteries were recharging, from one reading after a restart; they were level | hourly data before a trend; a second reader |
| Isn't licensed or liable | Law, patents, radio approval, animal welfare | professionals |

## 1. AI jobs, ready to start
Check open PRs by number **and subject** before starting. One job per pull request, titled with its number (e.g. `OW-15: ...`). An open PR claims that piece. OW-3 stays private, including the claim.
For a small job, send the row and its starting files. Stop at the requested evidence or name the one missing input. Leave integration to Claude. Follow
[audits/README.md](audits/README.md) §3-4 for a review, §7 for research. "Fit" is a suggestion; anyone may take any job.

### Start here
The five that matter most now. Take the first one no open PR has claimed.
| Order | Job | Why it is first | Fit |
|---|---|---|---|
| 1 | **OW-5**, piece 0: cows stuck on the water lane | 24-46 pulses for 6 cows in 10 h; the planner offers these layouts today | Codex |
| 2 | **OW-29** logins for a ranch's people | every commercial app has them; ours has one password | Codex |
| 3 | **OW-22** notice a dropped collar | the app shows an alert no collar can send | Codex |
| 4 | **OW-30** who hasn't been to water | a rancher's first welfare question, and the data is already there | Codex or Gemini |
| 5 | **OW-27** the parts missing from the collar's list | the cost and the design both leave them out | Gemini or ChatGPT |

**Check Claude's work (a different model, please)**
| Job | Start at | Done when |
|---|---|---|
| **OW-2** What is left of the base failure table: outbox full or corrupt, SIM cap or throttling, clock lost after a reboot with no internet, and a column for the Pi-free base | `docs/audits/gemini-direction-and-gaps-2026-12-22.md` F5, `base/docs/base-options.md` | each new cell backed by a run or `file:line` |
| **OW-21** Open the primary sources behind OW-8: the 1983 cattle hearing curve, the noise studies, both speaker datasheets. The first pass used summaries | `docs/audits/gemini-audio-warning-ow8-2026-12-22.md` | each number confirmed, corrected or marked not findable |
| **OW-3** Security: can anyone on the radio, the web or a stolen collar change a fence or a limit? | `SECURITY.md`, `SPEC.md`, `firmware/common/` | findings sent **privately** the way `SECURITY.md` says, never in a public PR |

**Build (fit: Codex, or an embedded contributor)**
| Job | Start at | Done when |
|---|---|---|
| **OW-19** Make `gnss_mode` 2 safe to consider: notice an accelerometer stuck on "still" when fixes show her moving, and don't let a trotting cow reach the line before the GPS wakes. Stays off by default | `firmware/common/src/collar.cpp` (`still`, `handle_gnss`), the same report's F1 and F2 | tests for a dead sensor and a 3 m/s wake at a 10 m and a 15 m zone; what the saving is afterwards (`tools/ranch_diag.py`) |
| **OW-5** Planner: piece 0 first (cows stuck on the water lane), then 4 and 5, one per PR (1-3 merged as #192, #193, #195) | `server/docs/ranch-planner.md`, "Next for Codex" | that list |
| **OW-29** More than one login: owner (everything), hand (move the herd, records, alerts), viewer (look only). Each person their own password, made and removed by the owner | `server/engine/api.py` (`login`, `owner`, `ranch_editor`), `server/engine/schema.sql`, `app/web/views.js` (More) | tests for what each role can't do; removing someone signs them out; a ranch with only `OP_PASSWORD` works as today. No email, no outside accounts |
| **OW-30** Who hasn't been to water. Work it out from reports within reach of a water mark; show it on her page and alert after a time the owner sets | `server/engine/marks.py`, `server/engine/alerts.py`, `server/engine/api.py` (`collars/{cid}/days`) | right on a simulated ranch against where the cows truly were, with the miss rate at a 10-minute report; says "not known" across a gap |
| **OW-31** Two welfare alerts: a cow pressed at a line again and again, and one far from the herd for hours | `server/engine/alerts.py`, `server/docs/engine.md` | caught in simulation, and false alarms a day for 30 cows over a week |
| **OW-32** Hours grazing, resting and walking, from positions alone | `server/engine/api.py`, `sim/docs/cow-model.md` | error against the simulator's true activity, by class; shown as an estimate, or a clear "10-minute reports can't tell" |
| **OW-33** Follow `docs/first-ranch.md` part 1 on a machine that has never seen this project, and use the app for an hour as the rancher | `docs/first-ranch.md` | every step that was unclear or wrong, fixed in the same PR |
| **OW-22** Notice a dropped collar. The engine and app can show "collar off or strap broken", but no firmware sends it, and a collar lying in the grass looks like a resting cow | `firmware/docs/collar-fit-scope.md`, `EV_COLLAR_OFF` in `firmware/common/include/op/proto.hpp`, the simulator's `collar_off` drill in `sim/opsim/run.py` | the drill raises the alert; how long it takes, and how many false alarms resting cows cause over several simulated days. Off by default if it needs an accelerometer the board lacks |
| **OW-23** A hang on the Pi base restarts it. Docker restarts a crash, not a hang | `base/docs/base-options.md` (failure table), `base/README.md`, `deploy/` | a hung agent recovers in a test on a computer, a healthy one with no internet is left alone, and the Pi's own watchdog setup is written down |
| **OW-24** First proof for a collar with no base: a cellular client on a computer, against a throwaway ranch | `base/docs/direct-lte.md`, "First proof before a board redesign", step 1 | that step's checks pass: lost reply, reboot mid-download, no duplicate events, no access to another collar. No modem, no change to the live service |
| **OW-6** HTTPS for the Pi-free base | `firmware/base_host/README.md` | a wrong certificate is refused on native_sim, and the RAK5010 build still fits (RAM is at 70 % before TLS) |
| **OW-25** Why do warnings climb in a small paddock? The demo went from ~0.6 to ~2.5 an hour per cow in 4.3 ha. Work from a simulated copy, not the live data | `tools/ranch_diag.py`, `sim/ranches/live.toml` | paddock size, grass and battery varied one at a time on the same seeds, and which one does it |
| **OW-26** `tests/test_e2e.py::test_sim_agent_engine` failed once on a busy machine. Find the cause; a rerun that passes is not an answer | `tests/test_e2e.py` | the failure reproduced and fixed, or how many runs under load without one |
| **OW-7** Collar events rewrite about 1 KB of flash twice each: append instead, and notice a failed write (`save_events` ignores one today) | `firmware/common/src/collar.cpp` (`save_events`) | no event lost across a cut at any write; flash written per event, before and after |

**Research and arithmetic (fit: ChatGPT, Gemini or another model with good web search)**
| Job | Start at | Done when |
|---|---|---|
| **OW-9** Open the Edinburgh neck-accelerometer data (Zenodo `10.5281/zenodo.4064802`, named by Gemini, not opened): licence, sample rate, and how well a simple rule tells lying, chewing, standing and walking apart | `docs/research/collar-energy/README.md` | the licence quoted, and error rates from the data itself, not from papers |
| **OW-10** Second look at January power for an ESP32 + T096 base. First answer: 0.6-1.0 W, a 20 W panel and a 100 Wh battery | the same report's OW-10 note, `base/docs/remote-base-solar-recovery.md` | the load rebuilt from datasheets part by part, or the first answer shown wrong |
| **OW-27** Parts the collar needs and its list leaves out: electrodes and their sealed feed-through, on/off switch, cell-temperature sensor, backup cell protection, solar current sensing | `docs/audits/gemini-direction-and-gaps-2026-12-22.md` F4, `hardware/collar/bom.py`, PLAN "Collar power" | one or two real parts for each, with datasheet, price, mass and what it connects to. Candidates only; nothing chosen |
| **OW-28** Who could wind T2, and for how much? Public listings and datasheets only, **no contact** | `hardware/stimulus/docs/t2-spec.md`, `hardware/stimulus/docs/t2-core-2026-12-10.md` | 3-5 makers or stock parts against the spec, each with what it meets, what it doesn't say, and a sourced price range |
| **OW-12** FCC import and test-lab rules for our Seeed and Heltec boards, and what swapping the antenna does to their approval. The exact FCC IDs come when the boards arrive | `docs/business/business-and-regulation-scope.md` §1, the same report's F6 | dated official sources, and a one-page question list for a test lab |

**Look at it (fit: a model that can drive a browser)**
| Job | Start at | Done when |
|---|---|---|
| **OW-13** Walk Alerts, More, Ranch and the planner at 390 and 412 px, as a rancher who has read nothing | your own simulated ranch: `tools/local-ranch.sh up 10` | screenshots, and the first five things that confuse, worst first |

"The same report" is `docs/audits/gemini-direction-and-gaps-2026-12-22.md`.

### Small jobs that unblock a person (PROPOSED, Codex, 2026-12-22)

| Job | Start at | Done when |
|---|---|---|
| **OW-16** Reconcile collar power estimates before the first current readings. Independent arithmetic check. | `tools/battery_budget.py` Parts and SIM, `sim/opsim/run.py` PANEL_PEAK_MA, `docs/research/collar-energy/README.md` | Reproduce one matched day in both models. Show pack capacity, sun profile, losses, GPS on-time and net mAh at both 25 and 41 mA. Explain residual differences and name the measurement most likely to change the result. Keep legacy estimates labelled. No tuning. |
| **OW-17** Prepare the vet's one-page fit review. Technical writer. | `SPEC.md` §7, `firmware/docs/collar-fit-scope.md`, `docs/research/collar-fit/README.md` | One printable page separating proposed hardware from tested features. Trace the strap-off alert from sensor to display and mark any missing link. Ask about fit, snagging, skin checks and stop criteria. Leave answers to the specialist. No animal trial instructions. |
| **OW-18** Check what a rancher sees after the base reconnects. Test contributor. | `tests/test_base_upload_recovery.py`, `tests/test_ingest_freshness.py`, `server/engine/alerts.py` | One local regression case with synthetic times. Queue an escape and return during an outage, restart the base, replay after a newer status and retry a lost reply. Show event order, duplicates, current alert and last contact. Report any mismatch with expected behaviour. No private logs, live modem or new alert policy. |

## 2. People: free, but the owner asks them
| Who | What only they can tell us | Ready to hand over |
|---|---|---|
| 3-5 ranchers | Would they use it, what would they refuse, who fixes it | `docs/business/rancher-walkthrough.md` |
| A large-animal vet or extension livestock specialist | Collar fit and sores, pulse and warning welfare, what to watch for in a trial | `SPEC.md` §7, `docs/research/collar-fit/`; one-page summary from OW-17 first |
| Outdoor telemetry builder | Review the low-voltage power path before the lid or board is frozen | Short brief below, and the OW-15 sheet |
| Ham radio friends | Antenna on a wet neck, range over real ground, a second pair of hands on range day | `docs/research/collar-energy/bench-and-range-plan.md` |
| Open-source contributors | OW-5 to OW-7 and OW-13 | `CONTRIBUTING.md`; would need GitHub issues, which are public posts |

### Short brief for the telemetry builder

Start with PLAN’s “Collar power” paragraph. Attach the [OW-15 sheet](audits/gemini-ow15-solar-input-2026-12-22.md). The owner can relay a reply privately. No GitHub setup, schematic or parts order needed.

> We’re keeping the Wio L1 and LoRa for the first build. Looking at the panel, charger, protected pack and tracker, where would you expect the first field failure? What protection would you verify on the Wio before adding anything? Which one measurement or board marking would settle it? A marked-up photo or three lines is enough. If the input path is unresolved, say what blocks the decision.

Optional second review after the owner identifies the board revision: sketch what stays powered when switched off, what recovers after a flat pack, and where cell temperature is sensed. Mark unknowns. Keep the pulse board out of both reviews.

## 3. Paid: the owner decides, and when
| Who | For | Not before |
|---|---|---|
| High-voltage or pulse-power engineer, a few hours | Insulation, stored energy, single faults, what happens if the switch fails on. The strongest case on this page: AI has done every full engineering pass so far | v1's bench numbers exist; **before any animal wears a pulse** |
| Transformer maker | T2, the output transformer, wound and insulation-tested | the owner's energiser is measured (#137) |
| Local lab, makerspace or repair shop with a scope and a high-voltage probe | The pulse waveform. The owner dropped this test on 2026-12-09 (Fluke 87 only, no scope); listed in case borrowed gear changes that | he wants it back, and v1 fires into a dummy load |
| 3D-print service | The inert mock-up in a tough outdoor plastic | the solar input is settled (PLAN item 4) |
| Patent attorney; agricultural attorney; insurance broker | Freedom to operate; fence law and terms of use; liability | the pulse works and anyone outside friends gets a collar |
| FCC test lab | Pre-scan, then approval | the collar board is chosen |

## 4. The owner's own jobs
Nobody else can do these: bench measurements, the LTE band at the pasture, money, contacting people, and choices about the product. They are in PLAN "Next".

## 5. Not handed off
- **Pulse limits and cue behaviour.** Outsiders may challenge them; only the owner changes them (`SPEC.md` §7).
- **Merging, releases, the server and its secrets.** Claude merges and ships on the owner's word.
- **Work that needs private data:** ranch pulls and GPS logs stay on the owner's machine. So replaying the two guided moves and the three costly fence steps stays with Claude.
- **Demo privacy and the owner's parked questions.** He said not now; they stay in PLAN.
- **Another general audit of the v1 board.** It is in production; passes were giving less and less (#142). New evidence is still welcome.

## Paste-ready prompt
```
You are doing one outside job for Fencecraft, an open-source GPS virtual-fence collar for cattle
(https://github.com/flyboy-byte/fencecraft, GPL-3.0). Job: OW-{n}, in docs/outside-work.md.
Read AGENTS.md, then docs/audits/README.md, then only the files the job starts at. Pin the commit you read.
The project was built largely by an AI: treat its claims as claims to test, and say plainly where it is wrong.
Tag every finding RAN / READ / INFERRED / UNCHECKED. Don't contact anyone, spend anything or post outside this repo.
Finish what "Done when" asks and nothing wider. For OW-3 follow SECURITY.md privately, never a PR.
Otherwise deliver one pull request, or the finished text if you can't open one.
```

## Finished
| Job | Answer | Where |
|---|---|---|
| OW-1 GPS rest audit (Gemini) | Two holes: rests too near the line, can't notice a dead sensor. Now OW-19 | #198 |
| OW-4 What is missing (Gemini) | Electrodes and seals, on/off switch, cell-temperature cut-off, backup protection, solar current sensing: none in the parts list | #198 |
| OW-8 How loud (Gemini) | PROPOSED: 90-96 dB at the ear; a small sealed speaker rather than a piezo. Sources still to be opened: OW-21 | #196 |
| OW-11 First-100 cost (Gemini) | ~$128-154 a collar, over 90 % of it guessed; T2 $8-20 is the widest single guess | #199 |
| OW-15 Solar input (Gemini) | The panel gives 7.3 V open and ~8.2 V in the cold; Seeed says 5 V at most. It can't go straight to the Wio | #202 |
| OW-20 Guide attack (Gemini) | Five faults in rules written the day before, all real, all fixed 2026-12-23 | #201 |
| OW-14 Cold read (Gemini) | Right picture; the docs disagreed on whether v1 was ordered. Fixed | #200 |

**How it went, first day (2026-12-22):** Gemini finished five jobs in about three hours, Codex three planner pieces and OW-15 to OW-18 as new jobs. What Claude had to correct: one cost
headline that skipped its own yield, and first answers resting on web summaries. So research jobs now say what must be opened, and large batches come as one PR per job.

## Keeping this page honest
Every open item in PLAN is either a job here, the owner's, or listed under "Not handed off". Claude checks that when a batch merges, and refreshes "Start here".
A finished job leaves the table when its PR merges. A job nobody has taken after a month is either rewritten smaller or dropped.
