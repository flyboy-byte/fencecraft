# The three-part thesis: what it means for Fencecraft (Claude, 2026-12-07)

A response to ChatGPT's [PR #78](https://github.com/flyboy-byte/fencecraft/pull/78) (product and hardware thesis) and
[PR #79](https://github.com/flyboy-byte/fencecraft/pull/79) (commercial thesis), read in full and checked against the
repo at `4be08e0`. **Proposals only**: nothing here is a decision, and PLAN.md is not changed by it. Tags: **SEEN** (in
code or repo docs), **DOC** (a source document), **REP** (reported), **INF** (Claude's inference).

The owner's position (2026-12-07): "Chatgpt is right. The foss and business are different but can coexist." The
subscription change in #8 is one consequence of that. This file works out the others.

## 1. The thesis, restated as three projects with different goals

| | FOSS project | Working with openpasture | The business |
|---|---|---|---|
| What counts as success | Others can read, run, build and audit it; it outlives any company | Less duplicated work; shared interfaces; both projects get better | A rancher pays, the collars work for years, and support doesn't eat the owner's time |
| What it optimises | Clarity, safety invariants, reuse, licences that allow it | Interfaces, protocol meaning, licence compatibility, trust | Cost of goods, reliability, support load per ranch, liability, cash |
| Kind of evidence | Tests and readable code | Their source, and their acceptance of an issue or PR | Quotes, measured parts, real ranch data, money |
| Owns | Firmware core, protocol, engine, app, sim, open hardware designs | Adapters, a shared device schema, fixtures, upstream fixes | Product choices (which board, enclosure, price), installation, service, customer data, warranty |

The thesis in one line (#78): **be the architect and integrator of an owner-controlled open system; reuse first; own
hardware only where a measured need pays for it; sell equipment, installation and service, not permission.** I agree
with it. The rest of this file is where it bites, and where I push back on it.

## 2. What it changes in the existing project

### 2a. The simulator's job shrinks to two of its three faces (challenge to ROADMAP Phase 3)
ROADMAP #102 makes the engine a test harness, a demo **and a business simulator** ("the numbers in the business plan
come from engine runs, not guesses"). Under this thesis the third face doesn't hold. Every input that drives the
business numbers is uncalibrated: cow response to cues (the lab audit's A5: simulated cows feel every pulse the same),
GPS error on a moving animal, battery draw and solar (45/107 mAh/day, never measured, SEEN
`firmware/docs/electrical-architecture.md:43`), radio range (T5, never run). Engine runs that feed guesses through a
model are still guesses, with more decimal places. **INF.**

- **Keep:** the sim as a test harness (it runs the real firmware, SEEN `sim/opsim/native.py`) and as the demo.
- **Stop expanding:** fence features tuned only in the sim (PLAN items 8 and 9, wrapping fence and road sides) until one
  real GPS track beside a real fence exists to tune against.
- **Change the order:** calibration data before more engine. One Wio L1 (~$27-33, REP) logging GPS and current beside a
  fence turns three of the four big unknowns into measurements.

### 2b. Hardware selection: stay at maturity level 1, and say so
#78's four levels map onto the repo like this:

| Level | Fencecraft today | Under the thesis |
|---|---|---|
| 1. Off-the-shelf boards | Wio Tracker L1 chosen (#101), Pi base | **Stay here** through the first 5-10 collars |
| 2. Carrier on certified modules | PLAN item 5 asks "one carrier board, or wires?" | Only after hand-assembling 5 collars shows where wiring fails. Premature now |
| 3. Integrated board | — | Only when cost of goods at a real volume demands it |
| 4. Own RF | — | Not foreseeable |

The one unavoidable custom piece is the **stimulus**. That makes it the riskiest part on every axis at once: safety,
welfare, liability, certification, and the go/no-go (#50). It is also the piece openpasture doesn't have (audio only,
REP, `docs/research/competitor-openpasture-2026-12-01.md`).

### 2c. The 1-2 J decision should be reopened (strong challenge)
Today's decision raised the cattle ceiling to 1-2 J (owner, 2026-12-07) and put a 1-2 J pulse-board redesign into PLAN
item 5. Three problems:

1. **It's above the market leader.** Nofence's own manual says its pulse is **up to 0.7 J for cattle and 0.34 J for
   sheep and goats** (DOC, [Nofence safety instructions](https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/safety-instructions)).
   Our sheep ceiling is already 340 mJ (SEEN `limits.hpp:61`), so it matches. The cattle ceiling of 2 J is ~3x Nofence's.
   eShepherd publishes no figure ("commercial in confidence") and is described as lower in energy than an electric
   fence (REP, [PMC7940360](https://pmc.ncbi.nlm.nih.gov/articles/PMC7940360)).
2. **Stored is not delivered.** Our firmware turns millijoules into a capacitor voltage (½CV², SEEN `collar.cpp:35-44`),
   so 2 J is *stored* energy. Energizer makers separate stored from output joules
   ([Drovers](https://www.drovers.com/news/stored-joules-vs-output-joules-what-really-powers-electric-fence)). Which
   one Nofence's 0.7 J is isn't stated. Compare like with like before choosing.
3. **Nobody knows the right number.** A University of Tasmania project notes there is little empirical evidence for
   acceptable upper limits on virtual-fence shocks
   ([UTAS](https://www.utas.edu.au/tia/research/research-projects/project/livestock-production/behavioural-response-of-dairy-cows-to-virtual-fencing-training)).
   #78 says plainly: don't pick a dose from a fence-energizer standard.

For the business this matters more than for the FOSS project. A commercial collar delivering 3x the leader's pulse is
a liability and marketing problem the day it's sold. **Proposal:** keep the firmware's level table at 0.3 J
(`LEVEL_ENERGY_MJ`, SEEN `limits.hpp:63`; it hasn't changed). Design the pulse board for **≤0.7 J delivered**, a ceiling
the owner can raise later with a reason. Hold the 1-2 J redesign until the owner has seen these figures.

### 2d. Transport: keep LoRa as the default, stop it leaking into the engine
The thesis treats LoRa vs LTE-M as open, with an owner leaning to LoRa. The repo is LoRa-shaped all the way up: slots,
base store-and-forward, COBS framing, the base agent. openpasture went LTE-M (nRF9151, REP). The business case differs
by herd size: LTE-M has no base to install or support but a SIM per collar; LoRa has one base, which is an install job
(service revenue) and a failure point the business has to support. #79's payload-only sums put shared backhaul at about
$74-160 over 5 years for 100 collars against $1,400-6,100 for direct SIMs (arithmetic checked, tariffs not).

- The firmware already keeps transport behind `RadioHal` (SEEN `firmware/common/include/op/hal.hpp`). Good.
- **Proposal (architecture, not a lock-in):** give the engine one **device-message boundary**: position, status, event,
  fence-ack and config messages, with the transport left out of them. The LoRa base agent becomes one gateway into it. An
  LTE collar, or an OpenCollar over its HTTP protocol, becomes another. The openpasture bridge
  (`sim/opsim/openpasture_link.py`) already speaks part of their side. This is the seam that lets the three projects
  share work without one stack being forced on the others.
- **The cheap evidence first:** LTE-M and NB-IoT coverage maps for the target counties (#16), checked against carrier
  maps. If coverage is good where the first ranches are, the case for LTE-M gets much stronger.

### 2e. Software architecture: customization without forks
The business sells setup, hosting and custom work (#79). Each piece has a FOSS-compatible shape:

| Business need | Shape that keeps one codebase | In the repo today |
|---|---|---|
| Managed hosting of many ranches | Multi-tenant engine, one schema per ranch | Sandboxes already use one Postgres schema each (SEEN `server/engine/db.py:39`). The seed is there |
| Per-ranch customization | Settings and plugins: export adapters, alert channels, report templates | Settings exist; no extension points |
| Reports a rancher hands on (NRCS 528, lease head-days) | Export adapters in the open engine | openpasture has them, we don't (REP) |
| Low support cost | Fleet health, remote diagnostics, update rollout, backup and restore practice | Partly there (alerts, fleet.py); backup restore is in "Later" |
| Leaving us | Data export, credential handover, collars keep fencing with no server | Collars fence alone by design (#4). Export exists (`exports.py`), not as a full migration |
| Safety | Never customer-tunable | Hard limits are compile-time (SEEN). Keep it so |

**Licences (INF, check before acting):** our code is GPL-3.0-or-later. OpenCollar's firmware is Apache-2.0 (REP):
their core may go into ours, but our GPL code can't go into theirs unless the owner, as copyright holder, licenses that
part Apache-2.0. Their server is AGPL-3.0. GPLv3 §13 lets the two be combined, but hosting a modified AGPL server for
customers obliges publishing the changes. Our GPL engine has no such duty when hosted, so per-customer server code
*could* stay private. #79 says prefer upstreamable features anyway, and I agree.

**Simulated-data hygiene** (from the openpasture study) moves from nice-to-have to a requirement before the first paid
collar. Simulated collars must never show up in a customer's records.

### 2f. Pricing: where #79 is too kind to us
#79's arithmetic is correct. Its framing flatters Fencecraft in four places:

1. **Upfront we're not cheaper.** At $199 we're above the Nofence N3 introductory price of $170 (REP, #79). Our case is
   all in the recurring cost, and it assumes collars last 5 years with low repair cost. Nofence advertises a 10-year
   warranty (REP). We have no durability evidence at all.
2. **Service break-even is fragile.** At $55 a ranch a month the break-even is 0.8 support hours a month (#79). In the
   Texas panhandle one site visit is a day's driving. Managed service needs paid site visits, or a seasonal or annual
   fee that covers one visit, or it loses money on the first fault.
3. **The owner's time is the constraint.** One person plus AI agents can build software. Installing bases and
   swapping collars needs a person on the ranch. This favours a small number of nearby pilot ranches and self-serve kits
   over a managed-service promise at scale.
4. **The business docs are public.** `docs/business/` is in a GPL repo anyone can read, including competitors and
   openpasture. The FOSS project gains nothing from public margin targets. Moving pricing and customer notes to a
   private place is a real choice for the owner, not a tidy-up.

### 2g. Working with openpasture: smallest step, then the seam
Their project and ours already overlap in most of the stack. Theirs is ahead on a physical collar, reservations and
reports (REP). Ours is ahead on the sim, the pulse logic and a public demo. Under the thesis the useful split is
**not** "two full stacks racing":

- **Smallest meaningful step:** an issue to them (their rule: an issue before anything big) offering what we already
  have: their core running in our sim, the stalled 20-minute move as a reproducible case, and a question about a shared
  device schema. Owner's OK first (PLAN: send nothing without it).
- **The seam** is the device-message boundary in 2d. If they want it, both servers can talk to both collars. If not, we
  lose nothing.
- **Not now:** consolidation, or relying on their server or collar as a dependency. #78 is right that it needs their
  governance and roadmap first.
- **Where we differ, and should keep differing until data says otherwise:** cattle-first in Texas and New Mexico, LoRa
  for patchy coverage, a pulse (they have none), and guided moves without sweeping (#97).

## 3. How development priorities should change (proposal)
The four uncertainties that decide everything are (1) does any rancher want this from us, at what price and model;
(2) real GPS, power and radio; (3) a pulse that is safe, legal and effective; (4) how much openpasture already covers.
PLAN's "Next" list touches (3) and (4) a little and (1) on paper only. Proposed order, with today's PLAN item numbers:

| New | What | Why it's here |
|---|---|---|
| 1 | Ship collar firmware 3 (PLAN 1) | Already in flight; finish it |
| 2 | Show the demo to 3-5 ranchers, with `docs/business/rancher-walkthrough.md`, asking also *buy outright vs pay for service* | Cheapest answer to (1); nothing else tells us price or model |
| 3 | Buy one Wio L1 for a non-stimulating GPS, current and range log beside a fence (owner's money call) | Answers (2), and calibrates the sim |
| 4 | Pulse: settle requirements before the board (PLAN 5, re-scoped) | 2c: commercial benchmarks, delivered vs stored energy, what welfare review a sold product needs |
| 5 | openpasture issue, owner-approved (PLAN 7) | Answers (4) before we build more of what they have |
| 6 | Enclosure research, hardware on paper (PLAN 3, 4) | Already scheduled; feeds cost of goods |
| 7 | App polish (PLAN 2), aimed at what step 2 shows | Polish for the demo ranchers actually see |
| later | Wrapping fence, road sides (PLAN 8, 9); carrier board; three-part folders (PLAN 10) | Sim-only features wait for real tracks; folders wait for the owner |

## 4. Keep these open, and what evidence would close each
| Open question | Closed by |
|---|---|
| LoRa, LTE-M or hybrid | Coverage at the first ranches; base install cost; real SIM quotes |
| Board level 1 → 2 | Assembly failures and time across 5 hand-built collars |
| Own collar core vs OpenCollar core | openpasture's answer to the issue; both on the same real board |
| Own server vs theirs | Whether they take a shared device schema |
| Pulse energy | Delivered-energy benchmarks; welfare review; real cattle response, measured carefully |
| Price and model | 3-5 rancher conversations; real part quotes at 1, 5 and 50 |
| Repo split into three | Owner's call; first move only private business material, if anything |

## 5. On #78 and #79 themselves
- **#78 asks Deep Research for 8 deliverables across 7 topics.** That's a lot of AI text for a project whose rule is
  "you don't pass a gate by writing more docs". If it runs, narrow it to the questions that change the next physical
  step: coverage in the target counties, commercial pulse energies and welfare obligations for a product that is sold,
  and OpenCollar's real hardware and licence state.
- **#79's competitor prices** are reported, not fetched by me. They replace the business plan's Nofence figure (~$289 +
  $97/yr) with N3 at $170 + $55/yr, an introductory offer.
- Both are good. Both stop short of the uncomfortable parts: the pulse energy, the owner's time, and the business docs
  being public.
