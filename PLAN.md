# PLAN — where Open Pasture is, what's left, and what comes next

Status: **public demo live at https://ranch.flyboybyte.com (2026-11-27) with a feedback form; sandbox scoped (#64); hardware paused (#58).** Goal: real collars to sell, demo as proving ground (#70); cattle first (#73). Last updated 2026-11-28.

Written by Claude from the repo's own docs (sources linked in each section). Everything under "Next" and every order or
recommendation here is **PROPOSED (Claude)**; owner choices are marked CHOSEN / LEANING with their row in
[docs/decisions.md](docs/decisions.md). This file is the living state; [ROADMAP.md](ROADMAP.md) stays the picture of
each scale, [HANDOFF.md](HANDOFF.md) the session-to-session notes. Update this file when a section stops being true.

---

## 1. Where we are, in one paragraph
The whole system exists **in software**: real collar firmware (C++, 40 tests) runs on simulated cows in a simulated
pasture, talks over a simulated radio to a real base agent, engine, database and phone app, and that whole chain now
runs live on the VPS as a public demo anyone can open and draw fences on. The cows are fitted to real USDA steer GPS
collars (6 of 9 measures on held-out animals). **No hardware exists**: no collar board chosen, no pulse board built,
nothing measured, nothing on an animal. The project's own go/no-go (#50: the pulse board must work and be profitable)
has not been tested. The demo is the first thing outsiders can see, so rancher feedback is now the cheapest, most
valuable input we can get.

## 2. Status by layer
✅ built and tested · 🚧 partial, or built but unproven · ❌ not started · ⏸ paused or deferred by the owner

| | Layer | State | Evidence |
|---|---|---|---|
| ✅ | Collar firmware core | Fence check, cue state machine (audio → pulse → escape), hard limits, crypto, protocol, fence download, event log | 40 C++ tests; [firmware-spec](docs/design/firmware-spec.md); repo audit "checked and fine" |
| ✅ | Simulator | Firmware unchanged on simulated GPS, radio, battery, solar, pulse board; 30-100 cows; 150 knobs in ranch files | [sim/README.md](sim/README.md), [sim/ranches/](sim/ranches/) |
| 🚧 | Cow model | Fitted to CPER steers: E 6/9 held out; A 15/20 (dropped from 20/20 by the fit); fence B+G 5/8; classes C/D never scored | [cow-fitting](docs/sim/cow-fitting.md), [cow-model §9](docs/sim/cow-model.md) |
| ✅ | Base agent, engine, app | Ingest, Postgres+PostGIS, alerts, fence editor with keep-outs, delivery tracking, history, heat map, exports | [engine.md](docs/design/engine.md); engine tests; laptop soak |
| ✅ | Public demo | Live on the VPS, HTTPS, visitor edit limits, IP log (30 days, placeholder), explainer | this session; [deploy/vps/](deploy/vps/) |
| ✅ | Live data pipeline | `tools/vps-pull.sh` → per-day, per-fence learning, fence targets on live data | [sim/README.md](sim/README.md) "Data from the live demo" |
| ❌ | TWA (Android wrapper) | Not started | #53, #58 |
| ⏸ | Pulse board | Scaffolded, requirements drafted, not answered; nothing ordered | [hardware/stimulus/STATE.md](hardware/stimulus/STATE.md) |
| ❌ | Collar board (brain) | Not chosen; candidates only | [hardware-options](docs/hardware/hardware-options.md); #19 |
| ❌ | Base station hardware | Pi 4 on hand; antenna-site power open | [base-station-scope](docs/scope/base-station-scope.md) |
| ⏸ | Collar mechanics | Deferred by the owner ("a long ways from now") | #46 |
| ❌ | Field and animal tests | None | [phase1-bench-plan](docs/hardware/phase1-bench-plan.md) |
| ❌ | Customer validation | 0 interviews logged; target 5+ interviews, 2+ pilot sites | [validation.md](docs/design/validation.md) |

## 3. What's done (dated)
| Date | Done |
|---|---|
| 2026-11-26 | Scope, spec, decisions log, protocol and firmware specs, gap audit (#30-#42), stimulus design proposal |
| 2026-11-26/27 | Firmware core + host tests; sim HAL (libopsim); radio model; fake owner; web page |
| 2026-11-27 | Base agent, engine, ranch app (#55); 300-collar load test and 100-cow soak on the laptop |
| 2026-11-27 | Cow model 2 (#57), cattle classes (#60, #61), cows fitted to real USDA data; fence targets revised on outside evidence |
| 2026-11-27 | Docs reorganised into folders with an index; 8 scope docs (PRs #5-#13); competitor reference data |
| 2026-11-27 | Public demo mode; VPS kit; ranch files (150 knobs) |
| 2026-11-27 | **Live** at ranch.flyboybyte.com; strip-grazing demo ranch; explainer; live-data pipeline; cow expansion plan (PR #14) |

---

## 4. Parity with the competition
What commercial systems do ([virtual-fence-collars](docs/research/ref/virtual-fence-collars.md),
[features.md](docs/design/features.md), [firmware-update-scope](docs/scope/firmware-update-scope.md)) against what we have.
✓ = stated in those sources; n/p = not published there (the vendor may well have it); ✗ = sources say they don't. "Us" = what exists today (software, proven only in the sim).

| Feature | Nofence | Halter | eShepherd | Vence | Monil | Us |
|---|---|---|---|---|---|---|
| Species | cattle, sheep, goats | cattle | cattle >200 kg | cattle | cattle, sheep | cattle first (#73); sheep later (limits only, no sheep model) |
| Draw / move fences on a phone | ✓ | ✓ | ✓ | ✓ | ✓ | ✅ |
| Keep-out zones | n/p | n/p | n/p | n/p | n/p | ✅ (up to 8) |
| Sound first, pulse last, capped | ✓ | ✓ (+vibration, L/R) | ✓ | ✓ | ✓ | ✅ firmware; pulse hardware ❌ |
| Escape state, auto re-enable on return | ✓ | n/p | n/p | n/p | n/p | ✅ |
| Fence works with no network | n/p | n/p | 24 h after loss | n/p | n/p | ✅ by design (fence on collar) |
| Scheduled / moving fences to walk the herd | n/p | ✓ | n/p | n/p | planned | 🚧 activate-later exists; no schedules or walking |
| Groups (sick, weaning, breeding) | n/p | ✓ | n/p | n/p | n/p | ❌ one herd only |
| Live map, track history | ✓ | ✓ | ✓ | ✓ | ✓ | ✅ |
| Distance, activity per animal | n/p | ✓ | n/p | n/p | ✓ | 🚧 distance yes; activity needs IMU (#54) |
| Grazing heat maps | n/p | n/p | ✓ | n/p | planned | ✅ |
| Days since grazed, rotation planning | n/p | ✓ | n/p | n/p | planned | ❌ |
| Heat (estrus) detection | ✗ | ✓ | ✗ | ✗ | n/p | ❌ (#62 PROPOSED) |
| Calving alerts | ✗ | after calving | ✗ | ✗ | ✓ | ❌ (#62 PROPOSED) |
| Welfare log, pulse caps per day | published caps | published charter | n/p | n/p | n/p | ✅ caps in firmware; per-animal log |
| Collar-off / strap-broken detection | n/p | n/p | n/p | n/p | n/p | ❌ ([collar-fit-scope](docs/scope/collar-fit-scope.md)) |
| Battery / solar health per collar | n/p | n/p | n/p | n/p | n/p | ✅ in sim |
| Remote firmware updates | ✓ (cellular) | ✓ | ✓ | ✓ | n/p | ❌ USB only ([firmware-update-scope](docs/scope/firmware-update-scope.md)) |
| Link | cellular (+sat) | LoRaWAN towers / sat | LTE-M or LoRa base | LoRaWAN base | LTE-M/NB-IoT | LoRa, own base (#2, #22) |
| Data export / open API | n/p | n/p | n/p | n/p | n/p | ✅ CSV, GeoJSON, open API |
| Self-hostable, no subscription | ✗ | ✗ | ✗ | ✗ | ✗ | ✅ by design (#1, #8) |
| Price | ~$289-349/cow + sub | ~$60-96/yr lease | ~$250-300 + sub | lease; base $10-12.5k | ~$310 yr 1, ~$80/yr | target ~$100/collar (#47), base ~$165 (INF) |

**Read:** on software we are near parity for fencing, maps and history, and ahead on openness and cost (on paper).
We are behind on everything that needs hardware (all of it unproven), and on groups, schedules, health sensing and
remote updates. The differentiators to protect: no subscription, works without cell coverage, open and repairable,
far cheaper per head, and a published stimulus spec (most vendors don't publish one).

## 5. What ranchers will expect of us
The bar the commercial systems set, and where we stand. Sources: competitor sheet, [market](docs/research/market-and-funding.md),
[validation questions](docs/design/validation.md), cow-model targets.

| Expectation | What they're used to | Us today | Gap |
|---|---|---|---|
| Cattle stay in | studies and vendors: most cows learn in ~7-10 days, cues ~0.1 % of the day (Halter) | sim: 100 % inside, 0 violations; B2 miss (warnings don't fall as they should) | real animals ❌; explain B2 |
| Learning period and training | Halter and Monil train over 7-10 days | sim: settle-after-move target B5 ≤ 96 h; not yet checked against real training data | who trains, how (business) |
| Battery lasts | solar, "years"; Vence swaps twice a year | sim only; GPS dominates power (#54) | real power numbers ❌ (T3, T4) |
| Works where there's no cell | towers or cellular | LoRa base by design | range test ❌ (T5) |
| Alerts that are right | escape, low battery, no fix | built; GPS error near the line causes false escape alerts | fix false alerts (open finding) |
| Collar stays on, doesn't hurt | breakaway loads published (Nofence 200 kg cattle) | nothing | mechanics deferred (#46) |
| Pulse is humane and effective | 0.1-0.7 J published | ceilings 340/450 mJ in code; docs say 0.7 J (R7) | owner to pick; measure on the bench |
| Price | ~$65-100+/head/year all-in | target ~$100 one-off + no sub | prove the BOM with 2026 tariffs |
| Support, replacement | vendor support, dealers | none | Scale 2+ |
| Cost-share (EQIP) | vendors listed in NRCS schedules | unknown if an open system qualifies | ask TX/NM NRCS |

---

## 6. Open items, all in one place

### 6a. Waiting on the owner (decisions only he makes)
| # | Item | Default until answered |
|---|---|---|
| 10 | **Product name.** Rename now (owner). Claude's pick **Dryline** awaits an OK; earlier picks rejected | old name stays until confirmed |
| — | Visitor IP log retention | 30 days (placeholder) |
| R7 | Pulse ceiling: docs say ~0.7 J cattle / 0.34 J sheep; code has 450 / 340 mJ | code values stay |
| #54 | How the collar judges movement (GPS cadence near the fence) | current firmware rules |
| #51 / #23 | Firmware framework: Zephyr vs Arduino | undecided; only matters once hardware resumes |
| #13, #19 | Collar board | undecided |
| #43 | Pulse topology: SCR + cap (LEANING) | Claude's DESIGN.md stays a proposal |
| #50 | Go/no-go criteria for the pulse board | ROADMAP's proposed criteria |
| #62 | Breeding states and alerts in the sim | PROPOSED, not started |
| #9 | Licences | PARKED, repo private |
| — | Who gets the demo link, and what to ask them (not sent yet) | waits for sandbox and cows (#78) |
| #66 | Sandbox open questions (one per browser? keep history on reset? lifetime?) | defaults in sandbox-scope §11 |
| PR #14 | Merged without his review; Phase 0 order is a proposal | revert if he wants it reviewed |
| #30-#35 | Safety rules: owner calls them dumb; which and why not said | stay as proposals until hardware restarts |

### 6b. Known problems (found, not fixed)
| Problem | Where found | Size |
|---|---|---|
| Warnings rise over a week instead of staying flat (B2 2.29, band 0.5-1.3); top-tenth cows not distinct enough (B4); cows avoid the virtual line more than steers avoid a real fence (G1 0.11) | cow-model §9 | biggest sim-fidelity gap for the fence |
| Dry cows fell from 20/20 to 15/20 when fitted to steers (A2, A4, A8, A11, A14) | cow-model §9 | fit overreach or easy targets: unknown |
| Cows with calves and yearlings never scored (C, D), yet a third of the demo herd is pairs | cow-model §9 | medium |
| E misses on held-out steers: long-day distance (E2), resting step (E5, GPS model), hour pattern (E8) | cow-fitting | small |
| Radio loss 5.8 % at 100 collars, mostly collisions despite slots | engine.md soak | medium; matters at scale |
| GPS error near the line raises false "escaped / outside" alerts | engine.md soak | **rancher-facing** |
| Fence takes up to ~10 min to reach every collar (one report interval) | demo | expected by design; say so in the app |
| ~~A sim restart makes every collar "Check collar" for ~10 min~~ | demo 2026-11-27 | fixed 2026-11-27 (firmware + no needless restarts) |
| Events before the first GPS fix are stamped 0 | slot-timing scope | welfare log gap |
| No firmware version in STATUS; no remote update path | firmware-update scope | blocks any fleet |
| Session tokens can't be revoked; OP_SECRET optional in compose (R2) | repo audit | security, before multi-user |
| Agent's SQLite buffer has no size cap; no data retention job | engine.md | ops |
| Never run on a Pi; arm64 never built | engine.md | blocks Scale 1 base |
| Repeater forwarding, timing and loops unspecified | repeater scope | before any repeater |
| BW250 default is outside the FCC 500 kHz digital-modulation case | lora-network scope | pick SF9/BW500 after T5 |
| Ranch clock assumes 1x speed and never pauses; a paused ranch would raise "base offline" | sandbox-scope §2a, §4.2 | blocks the sandbox (P1); no effect on the live demo |

### 6c. Unknowns only the outside world can answer
Hide and wool impedance (sets real pulse energy) · real collar loss rates and breakaway forces · TX/NM NRCS payment
schedules and whether an open system qualifies · 2026 tariffs and FCC Covered List effect on the BOM · highway escape
liability in Texas · neck sizes at the first ranch · real GPS time-to-first-fix under brush · whether a university would
trial the board. Each has a "where to get it" in its scope doc ([docs/scope/](docs/scope/)).

---

## 7. What comes next
This is the only place that says what's next (#79). The order below is the owner's (#72, #78); the steps inside it are
PROPOSED (Claude).

**Now: sandbox and cows**
1. Research the commercial apps' screens from public pages (#74; sandbox-scope §3b).
2. Design walking the herd (#75).
3. Build the sandbox, P1 to P5 (sandbox-scope §10).
4. Cows: stop warnings doubling over a week, plus what a rancher would notice on screen (#77; Track B1).

**After:** ranchers try it and say something (§8, Track E).

The tracks below are the full backlog.

### Track A — the demo
| # | Item | Why | Size |
|---|---|---|---|
| A1 | ~~**Feedback button**~~ DONE 2026-11-27: form in the demo bar, stored without IP, owner reads `GET /api/feedback`, in `tools/vps-pull.sh` report | turns every visit into a validation interview (validation.md target: 5+) | S |
| A2 | Quieter false alerts near the line (require two reports or a distance past the line before "escaped") | the alert ranchers will notice first | M |
| A2b | ~~Collars stuck on "Check collar" for 10 min after a restart~~ DONE 2026-11-27: firmware reports within a minute of leaving safe mode; live restart: all green in 2.5 min | first impression | S |
| A3 | "Fence on its way: 12 of 30 collars" in plain words on the map while delivering | explains the 10-minute wait | S |
| A4 | Tap-a-cow: what she's doing (grazing / resting / walking from speed and position), her calf, days on the ranch | makes the cows feel alive | S |
| A5 | A day-one history: start the demo with a few days already run so charts aren't empty | first impression | M |
| A6 | **First missing feature (owner, #75).** Move-the-herd: draw a new paddock and let the fence walk the herd there over a day (Halter's headline feature) | parity, and the most "wow" thing a demo can show | M |
| A7 | Groups: put some cows on a different fence (e.g. pairs vs dry) | parity (#4 in §4) | L |
| A10 | **Sandbox: the next chapter** (#64-#68): own ranch per browser on the same address (`/mine`), full app, speed and a short list of tuning settings. Being scoped, build later: schema per ranch (also the Scale 2 account path), sandbox runner, phases P1-P5 (~2 weeks) | owner direction; [sandbox-scope](docs/scope/sandbox-scope.md) | L |
| A12 | Live ranch runs on its own (#69, leaning): recovers from a bad fence, says when it's down, backs itself up | "really autonomous"; what it must cover is not set | M |
| A13 | Move the demo ranch toward the Texas panhandle (#16); needs a fresh sim run | eastern NM was Claude's default; owner says it doesn't matter much | S |
| A11 | Replay slider on the real-time demo (last day, fast, viewer only) | speed without breaking the shared ranch | M |
| A8 | TWA (Android app wrapper) for the demo | #53, #58 | S-M |
| A9 | Rename: owner says now; waiting on the pick, then app, docs and repo | #10 | S |

### Track B — sim fidelity ("dial it in")
From [cow-expansion-plan](docs/sim/cow-expansion-plan.md) Phase 0, now with live data:
B1 explain B2 (switch off the outside-grass pull; add a "knows hot wire" trait) → B2 score cows with calves (C/D) →
B3 find why the dry cows dropped (refit with fit settings rolled back one at a time) → B4 the E misses → B5 breeding
states (#62) → B6 terrain. Every change runs the same loop: targets first, fit on one set, score once on another,
1 s vs 5 s check, record the result. **Gate:** no fence tuning until B1-B3 are done.

### Track C — firmware and protocol (software, no hardware needed)
C1 firmware version in STATUS · C2 event timestamps before first fix · C3 collision loss at 100 collars (slot plan) ·
C4 per-animal pulse-level rule (start low, raise on non-response, as Halter does) · C5 collar-off detection from
"still and tilted" in the sim · C6 repeater hop in the sim · C7 signed-update design on paper.

### Track D — hardware (paused by #58; nothing cancelled)
When the owner restarts it, ROADMAP Scale 0 Order 2 still holds: pulse board → order 1-2 → bench abuse tests →
measure → go/no-go (#50), then the brain board and T1-T5 field tests. The evidence scope says to bench into a
realistic hide load, not only 500 Ω.

### Track E — the business and the outside world
E1 send the demo to ranchers with 3-4 questions (below) · E2 the Monil family and other users of commercial systems:
the 10 questions in validation.md · E3 ask the TX and NM NRCS offices whether an open system can be paid under EQIP ·
E4 re-price the BOM with 2026 tariffs · E5 name and licence when going past friends.

## 8. Sending the demo to ranchers (after sandbox and cows, #78)
2026-11-28 (owner): the link has **not** been sent to anyone. Sandbox and cows go first (#78).

**As of 2026-11-27, about 8:45 pm:** 0 feedback entries and no fence edits by visitors. The visitor log shows about a dozen
addresses (including ours and a script); whether the link has gone to anyone is not recorded.

**Before sending:** don't redeploy the sim within 15 minutes of sharing (collars reboot and show "Check collar").
Check `tools/vps-pull.sh` or the map: all green, fence delivered. History charts fill over the first day.

**Questions worth asking them** (from validation.md, shortened):
1. What do you run, how many head, what kind of country?
2. Have you tried or looked at virtual fence (which one)? What stopped you or what bugs you?
3. Looking at the demo: what would you use first? What's missing?
4. What would you pay per head, once, with no subscription?

Log answers in `docs/interviews/` (one file per person, no names unless they agree).

## 9. How we'll know we're getting somewhere (PROPOSED gates)
| Gate | Met when |
|---|---|
| Demo is worth sharing widely | a week live with no restarts, false alerts fixed, feedback button in, 3+ ranchers have used it |
| Cows good enough to tune the fence | Track B gate (B1-B3) |
| Numbers safe to quote outside the project | cows pass on a second dataset (not only Colorado steers) |
| Restart hardware | owner's call (#58); then #50 is the gate for the whole project |
