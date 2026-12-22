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
| Isn't licensed or liable | Law, patents, radio approval, animal welfare | professionals |

## 1. AI jobs, ready to start
Check open PRs by number **and subject** before starting. One job per pull request, titled with its number (e.g. `OW-15: ...`). An open PR claims that piece. OW-3 stays private, including the claim.
For a small job, send the row and its starting files. Stop at the requested evidence or name the one missing input. Leave integration to Claude. Follow
[audits/README.md](audits/README.md) §3-4 for a review, §7 for research. "Fit" is a suggestion; anyone may take any job.

**Check Claude's work (a different model, please)**
| Job | Start at | Done when |
|---|---|---|
| **OW-1** Audit `gnss_mode` 2, the GPS rest built 2026-12-21. Can a cow reach the line unwarned? How would the collar notice an accelerometer stuck on "still"? | `firmware/common/src/collar.cpp` (`still`, `track_activity`), `firmware/common/tests/test_collar.cpp` | a failing test, or a list of the attacks that didn't work; a stuck-sensor check proposed |
| **OW-2** Attack the base failure table: which "built" claims are wrong, what is missing? Include the 2026-12-21 watchdog | `base/docs/base-options.md`, `firmware/base_host/`, `firmware/base_esp32/` | each row confirmed or refuted by a run or `file:line` |
| **OW-3** Security: can anyone on the radio, the web or a stolen collar change a fence or a limit? | `SECURITY.md`, `SPEC.md`, `firmware/common/` | findings sent **privately** the way `SECURITY.md` says, never in a public PR |
| **OW-4** "What is missing?" on the whole collar: list what a finished collar needs that no doc or parts list mentions | `hardware/collar/`, `docs/system-integration.md` | a ranked list, each with where it should have been |

**Build (fit: Codex, or an embedded contributor)**
| Job | Start at | Done when |
|---|---|---|
| **OW-5** Planner: the five pieces | `server/docs/ranch-planner.md`, "Next for Codex" | one piece per PR. See #192, #193 and #195 for pieces 1–3. Check the return-trip evidence in #195 before claiming a full loop works |
| **OW-6** HTTPS for the Pi-free base | `firmware/base_host/README.md` | a wrong certificate is refused on native_sim, and the RAK5010 build still fits (RAM is at 70 % before TLS) |
| **OW-7** Collar events rewrite about 1 KB of flash twice each: append instead | `firmware/common/src/collar.cpp` (`save_events`) | no event lost across a cut at any write; flash written per event, before and after |

**Research and arithmetic (fit: ChatGPT or another model with good web search)**
| Job | Start at | Done when |
|---|---|---|
| **OW-8** How loud must the warning be at a cow's ear, in wind, and at what pitch? Our tone is 2-4 kHz | `hardware/collar/README.md`, `firmware/docs/hardware-architecture.md` | a target in dB at the ear with sources, and 2-3 sounders that could meet it |
| **OW-9** Can a neck accelerometer tell lying, chewing, standing and walking apart? Any open cattle data? | `docs/research/collar-energy/README.md` | sources, licences, and error rates a collar could really get |
| **OW-10** January power for an ESP32 + T096 base that listens all day | `base/docs/remote-base-solar-recovery.md`, `base/docs/base-options.md` | watt-hours a day, panel and battery size, with each input tagged |
| **OW-11** First-100 cost with the pulse stage in it (Codex #89 F3) | `hardware/collar/bom.py`, `hardware/stimulus/docs/cost-v1-2026-12-11.md` | one total, what is quoted and what is guessed |
| **OW-12** Do today's FCC import and test-lab rules touch our Seeed and Heltec boards? | `docs/business/business-and-regulation-scope.md` §1 | dated official sources, and a one-page question list for a test lab |

**Look at it (fit: a model that can drive a browser)**
| Job | Start at | Done when |
|---|---|---|
| **OW-13** Walk Alerts, More, Ranch and the planner at 390 and 412 px, as a rancher who has read nothing | your own simulated ranch: `tools/local-ranch.sh up 10` | screenshots, and the first five things that confuse, worst first |
| **OW-14** Cold read: say what this project is and what is unclear, from the repo alone | `README.md`, then wherever it sends you | a page; no outside hints |

### Small jobs that unblock a person (PROPOSED, Codex, 2026-12-22)

| Job | Start at | Done when |
|---|---|---|
| **OW-15** Prepare the solar input question for the telemetry reviewer. Research only. | `docs/audits/codex-physical-collar-design-2026-12-11.md` F1, `hardware/collar/bom.py` | Half a page comparing the exact P123 variant and Wio L1 input. Link manufacturer limits, distinguish open circuit from loaded voltage and operating from absolute limits. Flag any unknown board revision or missing cold-weather limit. End with what to check on arrival. No wiring recommendation. |
| **OW-16** Reconcile collar power estimates before the first current readings. Independent arithmetic check. | `tools/battery_budget.py` Parts and SIM, `sim/opsim/run.py` PANEL_PEAK_MA, `docs/research/collar-energy/README.md` | Reproduce one matched day in both models. Show pack capacity, sun profile, losses, GPS on-time and net mAh at both 25 and 41 mA. Explain residual differences and name the measurement most likely to change the result. Keep legacy estimates labelled. No tuning. |
| **OW-17** Prepare the vet's one-page fit review. Technical writer. | `SPEC.md` §7, `firmware/docs/collar-fit-scope.md`, `docs/research/collar-fit/README.md` | One printable page separating proposed hardware from tested features. Trace the strap-off alert from sensor to display and mark any missing link. Ask about fit, snagging, skin checks and stop criteria. Leave answers to the specialist. No animal trial instructions. |
| **OW-18** Check what a rancher sees after the base reconnects. Test contributor. | `tests/test_base_upload_recovery.py`, `tests/test_ingest_freshness.py`, `server/engine/alerts.py` | One local regression case with synthetic times. Queue an escape and return during an outage, restart the base, replay after a newer status and retry a lost reply. Show event order, duplicates, current alert and last contact. Report any mismatch with expected behaviour. No private logs, live modem or new alert policy. |

## 2. People: free, but the owner asks them
| Who | What only they can tell us | Ready to hand over |
|---|---|---|
| 3-5 ranchers | Would they use it, what would they refuse, who fixes it | `docs/business/rancher-walkthrough.md` |
| A large-animal vet or extension livestock specialist | Collar fit and sores, pulse and warning welfare, what to watch for in a trial | `SPEC.md` §7, `docs/research/collar-fit/`; one-page summary from OW-17 first |
| Outdoor telemetry builder | Review the low-voltage power path before the lid or board is frozen | Short brief below, OW-15 for input limits |
| Ham radio friends | Antenna on a wet neck, range over real ground, a second pair of hands on range day | `docs/research/collar-energy/bench-and-range-plan.md` |
| Open-source contributors | OW-5 to OW-7 and OW-13 | `CONTRIBUTING.md`; would need GitHub issues, which are public posts |

### Short brief for the telemetry builder

Start with PLAN’s “Collar power” paragraph. Attach the OW-15 sheet when ready. The owner can relay a reply privately. No GitHub setup, schematic or parts order needed.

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

## Keeping this page honest
A finished job leaves the table when its PR merges. A job nobody has taken after a month is either rewritten smaller or dropped.
