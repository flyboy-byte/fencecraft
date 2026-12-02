# PLAN — where Fencecraft is, what's left, and what comes next

Status: **public demo live at https://ranch.flyboybyte.com with sandbox ranches at `/mine`, history playback, Move herd, saved paddocks and the sandbox's own clock (`62d29df` 2026-12-01 evening: learned-the-fence rule; `ff9d6bf`: audit fixes; `c6ba38c`: paddocks, rotation, guided moves; `bea3e1c` ~14:50 UTC: cow-page day charts, groups left out of moves, Since you last looked, collar health, timed moves; `81e3b27` 06:30 UTC: map water = real troughs, cow reasons, hourly herd logs, `tools/fleet.py`; before that `1bce301`, land-boundary repair deployed 2026-12-01 03:42 UTC); repo GPL-3.0-or-later; hardware paused.** Last updated 2026-12-01 (evening).

Owner decisions and their delivery plans are labelled with their row in [docs/decisions.md](docs/decisions.md).
Other recommendations remain proposals attributed to their author. The current priority is the independent cattle
simulator chosen in #96. This file is the living state; [ROADMAP.md](ROADMAP.md) stays the picture of
each scale, [HANDOFF.md](HANDOFF.md) the session-to-session notes. Update this file when a section stops being true.

---

## 1. Direction and where we are
| Direction | Decision |
|---|---|
| End goal: real collars to sell; the demo and sim are the proving ground | #70 (owner) |
| Now: a full ranch sim with geofencing as a public demo; hardware paused, not cancelled | #58 (owner) |
| Simulator identity: independent open cattle/world simulation in a physical enclosure; Fencecraft is an optional integration, not required to run cows | #96 (owner, 2026-11-30); assessed, not implemented |
| Next chapter: a sandbox ranch per browser on the same address, with every simulator setting and commercial-style workflows | #64-#67, #82 (owner) |
| In the sandbox a rancher judging virtual fencing beats fun | #71 (owner) |
| Cattle first, sheep later | #73 (owner) |
| This month: sandbox live, cows believable (these two first), then rancher feedback | #72, #78 (owner) |
| Live ranch: view only once sandboxes exist; admin can still edit; runs mostly on its own | #76 (owner), #69 (leaning) |
| Region: mainly the Texas panhandle south toward Midland, also eastern New Mexico | #16 |

The whole system exists **in software**: real collar firmware (C++, 40 tests) runs on simulated cows in a simulated
pasture, talks over a simulated radio to a real base agent, engine, database and phone app, and that chain runs live on
the VPS as a public demo, where each browser can also make a ranch of its own. The cows are fitted to real USDA steer GPS collars (6 of 9 measures on held-out animals).
**No hardware exists**: no collar board chosen, no pulse board built, nothing measured, nothing on an animal. The
go/no-go for hardware (#50: the pulse board must work and be profitable) is untested. The demo link has not been sent to
anyone.

## 2. Status by layer
✅ built and tested · 🚧 partial, or built but unproven · ❌ not started · ⏸ paused or deferred by the owner
Feature by feature: [features.md](docs/design/features.md).

| | Layer | State | Evidence |
|---|---|---|---|
| ✅ | Collar firmware core | Fence check, cue state machine (audio, pulse, escape), hard limits, crypto, protocol, fence download, event queue. Not built: activity, bulk log and time-beacon messages | 40 C++ tests; [firmware-spec](docs/design/firmware-spec.md) |
| ✅ | Simulator | Firmware unchanged on simulated GPS, radio, battery, solar, pulse board; 30-100 cows; 151 settings in ranch files (margin added 2026-11-30) | [sim/README.md](sim/README.md), [sim/ranches/](sim/ranches/) |
| 🚧 | Cow model | Fitted to CPER steers: E 6/9 held out; A 15/20 (20/20 before the fit); fence B+G 5/8; cow-calf and yearling classes never scored | [cow-fitting](docs/sim/cow-fitting.md), [cow-model §9](docs/sim/cow-model.md) |
| ✅ | Base agent, engine, app | Ingest, Postgres+PostGIS, alerts, fence editor with keep-outs, delivery, history, heat map, exports | [engine.md](docs/design/engine.md); all 154 Python tests passed 2026-11-30, the phone-browser ones included |
| ✅ | Public demo | Live: 30 cows, daily strip grazing, explainer, feedback form, IP log (30 days, placeholder). **View only since 2026-11-30** (#76); the admin can still edit. 2026-11-30 23:38 UTC: 30 collars, fence v4, no safety violations, 0 feedback | [deploy/vps/](deploy/vps/) |
| ✅ | Live data pipeline | `tools/vps-pull.sh`: per-day and per-fence learning, fence targets on live data | [sim/README.md](sim/README.md) |
| 🚧 | Sandbox | **Live 2026-11-30** at `/mine`: browser-owned ranch, presets, full app, fast-forward, all settings, move preview, **Move herd** (the fence opens to a new paddock and closes behind each cow). 2 ranches run at once, others queue. Checked live with 3 test visitors; **no long soak or crowd test**. Accounts not built | [sandbox-scope](docs/scope/sandbox-scope.md), [review](docs/audits/claude-pr-review-2026-11-30.md) |
| ❌ | Research on commercial app screens | Needed for #74 | sandbox-scope §3b |
| 🚧 | Demo capacity and security | Worker capped (75 % CPU, 320 MB); about 55 MB used with two ranches; live data reads 8 ms median during the 2-minute check. API rate and connection limits are on, shared by all visitors, not load tested | [demo operations](docs/scope/demo-operations.md) |
| 🚧 | Longitudinal demo research | Built and deployed with collection **off** (opt-in; the flags are not set). Retention, coverage and export/restore never tried on the VPS | [demo operations](docs/scope/demo-operations.md#data-collection) |
| 🚧 | PWA and Android app (TWA) | PWA live: installable, offline entry, one refresh at a time, says when its data is stale. Android package and signing not made; not tried on a range of real phones | [demo operations](docs/scope/demo-operations.md#pwa-and-android-wrapper) |
| ⏸ | Pulse board | Scaffolded, requirements drafted, unanswered; nothing ordered | [STATE.md](hardware/stimulus/STATE.md) |
| ⏸ | Collar board, base hardware, mechanics, field tests | None chosen or run; Pi 4 on hand | [docs index "Paused hardware"](docs/README.md) |
| ❌ | Customer validation | 0 interviews; target 5+ interviews, 2+ pilot sites | [validation.md](docs/design/validation.md) |

**2026-12-01 ~14:50 UTC `bea3e1c`** (A5-A8, move skips groups; deployed with `deploy/vps/ship.sh`, backups `pre-20261201T14*.dump` on the VPS). **2026-12-01 06:30 UTC feature release `81e3b27`** (#99, no owner wait): Q1/Q2/Q5/Q6/Q7. Backup `pre-fleet-20261201T0627Z` (VPS only); old code `~/open-pasture-1bce301-pre-fleet-20261201T0627Z`; box_check passed; four services active. `python tools/fleet.py` reads every ranch.

**2026-11-30 land repair:** release `1bce301` installed 2026-12-01 03:42 UTC; all four services active, live herd 30/30 on fence v5. VPS-only database/state backup and retained old release; no PR. Boundary API verified with a disposable ranch, then deleted. No artificial destination steering (#97). See [land fix](docs/scope/sim-land-scope.md) for validation limits and rollback.

## 3. What's done (dated)
| Date | Done |
|---|---|
| 2026-11-26 | Scope, spec, decisions log, protocol and firmware specs, gap audit (#30-#42), stimulus design proposal |
| 2026-11-26/27 | Firmware core and host tests; sim HAL; radio model; fake owner; web page |
| 2026-11-27 | Base agent, engine, ranch app (#55); 300-collar load test and 100-cow soak on the laptop |
| 2026-11-27 | Cow model 2 (#57), cattle classes (#60, #61), cows fitted to real USDA data; fence targets revised on outside evidence |
| 2026-11-27 | Docs reorganised; 8 scope docs (PRs #5-#13); competitor reference data; ranch files (150 settings) |
| 2026-11-27 | **Live** at ranch.flyboybyte.com: strip grazing, explainer, feedback form, live-data pipeline, collars report within a minute of rebooting |
| 2026-11-27 | Sandbox scoped (#64-#68); cow expansion plan (PR #14) |
| 2026-11-27/28 | Every doc read and stale facts fixed; direction set in three question rounds (#70-#81) |
| 2026-11-29 | Optional demo research SQL isolated with savepoints for review. Ranch actions can commit after a research write fails or reaches its per-statement deadline. |
| 2026-11-30 | **Sandbox live** (#84): PRs #15, #17-#20, #22-#44 and #21's audit docs combined, five blockers fixed, tests and a rollback rehearsal passed, deployed with a backup; live data unchanged |
| 2026-11-30 | **History playback and shock locations** (#86): tap a cow for each pulse's time, place and fence; History button plays the herd back. Phone layout gives the map more room |
| 2026-11-30 | Vendor app research (#74): [screens and flows against ours](docs/research/commercial-app-screens.md) from public pages; parity table corrected |
| 2026-11-30 | **Step 3 deployed** (`33917cc`): older sandboxes take database changes (checked on the box with a test ranch); a deploy leaves the sim running. Database dumped and old release kept first; all 30 collars on fence v4 afterwards, no safety violations |
| 2026-11-30 | **Paddock size and marks** (step 4, #88): acres and fence length while drawing; water, gates and other marks; warning when a fence leaves out all marked water; the sim marks its troughs. Deployed (`c3829f2`) after a rehearsal; the live ranch and one existing sandbox took the new table, 30 collars on fence v4, no safety violations |
| 2026-11-30 | **Per-collar fences** (step 5, herd-move H1): the engine can give some collars a fence of their own; nothing in the app did yet. Deployed (`4ea31ab`) after a rehearsal; the sim kept running; 30 collars on fence v4, no open alerts, no safety violations |
| 2026-11-30 | **Move herd** (step 6, herd-move H2-H3, #87, #89): draw the new paddock, the fence opens, then closes behind each cow once 9 in 10 are across. 8 of 8 simulated moves finished with no safety violation; one cow in one of them was outside her new fence for 4 minutes (the owner said deploy). Also fixed three findings of Codex's audit (PR #45). Deployed (`876c135`) after a rehearsal; the sim kept running |
| 2026-11-30 | The 30 old pull requests closed on the owner's word, branches kept ([record](docs/audits/claude-pr-review-2026-11-30.md#closed-2026-11-30)) |
| 2026-11-30 | [Sim and moves audit](docs/audits/sim-and-moves-audit-2026-11-30.md), then on the owner's "Fix all that": the fake owner remembers its fence across restarts and makes edits as often as set (none on the demo, #94); the strip holds at the field's end; Move herd waits for two reports inside and one interval after the switch, names silent cows, says how many run the new fence (#95); the sandbox rotation stops once a visitor fences; the herd list counts the last 24 h; replay opens with every cow. **Saved paddocks** (#90) and Move herd from a paddock; the **sandbox on its own clock**, "Day N", up to 240x (#91). Step 7 rescoped ([demo-rotation-scope](docs/scope/demo-rotation-scope.md)); [simulator gap list](docs/sim/gap.md) (#93). Deployed (`a16e034`, 2026-12-01 02:37 UTC) after the full suite and a rehearsal; the sim restarted and its next strip went forward (v5, 26 → 30 acres). Repo licensed **GPL-3.0-or-later** (#9) |

---

## 4. Parity with the competition
What commercial systems do ([virtual-fence-collars](docs/research/ref/virtual-fence-collars.md),
[features.md](docs/design/features.md), [firmware-update-scope](docs/scope/firmware-update-scope.md),
[commercial-app-screens](docs/research/commercial-app-screens.md)) against what we have.
✓ = stated in those sources; n/p = not published there (the vendor may well have it); ✗ = sources say they don't. "Us" = what exists today (software, proven only in the sim).

| Feature | Nofence | Halter | eShepherd | Vence | Monil | Us |
|---|---|---|---|---|---|---|
| Species | cattle, sheep, goats | cattle | cattle >200 kg | cattle | cattle, sheep | cattle first (#73); sheep later (limits only, no sheep model) |
| Draw / move fences on a phone | ✓ | ✓ | ✓ | ✓ | ✓ | ✅ |
| Keep-out zones | ✓ | ✓ | ✓ | ✓ | ✓ | ✅ (up to 8) |
| Sound first, pulse last, capped | ✓ | ✓ (+vibration, L/R) | ✓ | ✓ | ✓ | ✅ firmware; pulse hardware ❌ |
| Escape state, auto re-enable on return | ✓ | n/p | n/p | n/p | ✓ | ✅ |
| Fence works with no network | ✓ | n/p | 24 h after loss | n/p | ✓ | ✅ by design (fence on collar) |
| Scheduled / moving fences to walk the herd | n/p | ✓ | ✓ (moving: early access) | n/p | planned | 🚧 Move herd with a start time (tried in the sim only); no chained moves or moving fence |
| Different fences for different animals | ✓ | ✓ | ✓ | ✓ | ✓ | 🚧 engine only, used during a herd move; no groups |
| Live map, track history | ✓ | ✓ | ✓ | ✓ | ✓ | ✅ with playback and pulse locations |
| Distance, activity per animal | n/p | ✓ | n/p | n/p | ✓ | 🚧 distance only; rest/graze/walk not built |
| Grazing heat maps | ✓ | ✓ | ✓ | n/p | ✓ | ✅ |
| Days since grazed, rotation planning | n/p | ✓ | n/p | n/p | planned | ❌ |
| Heat (estrus) detection | ✗ | ✓ | ✗ | ✗ | ✓ | ❌ (#62 PROPOSED) |
| Calving alerts | ✗ | after calving | ✗ | ✗ | ✓ | ❌ (#62 PROPOSED) |
| Welfare log, pulse caps per day | published caps | published charter | n/p | n/p | n/p | ✅ caps in firmware; per-animal counts and events; full collar log ❌ |
| Collar-off / strap-broken detection | n/p | n/p | n/p | n/p | n/p | ❌ app alert exists, collar never raises it ([collar-fit-scope](docs/scope/collar-fit-scope.md)) |
| Battery / solar health per collar | n/p | n/p | n/p | n/p | n/p | ✅ in sim |
| Remote firmware updates | ✓ (cellular) | ✓ | ✓ | ✓ | n/p | ❌ USB only ([firmware-update-scope](docs/scope/firmware-update-scope.md)) |
| Link | cellular (+sat) | LoRaWAN towers / sat | LTE-M or LoRa base | LoRaWAN base | LTE-M/NB-IoT | LoRa, own base (#2, #22) |
| Data export / open API | n/p | n/p | n/p | n/p | n/p | ✅ CSV, GeoJSON, open API |
| Phone alerts | ✓ | ✓ | ✓ | n/p | ✓ | ✅ built (ntfy), not turned on in the demo |
| Try it before buying (public demo) | n/p | n/p | n/p | n/p | n/p | ✅ live demo and own-ranch sandbox |
| Self-hostable, no subscription | ✗ | ✗ | ✗ | ✗ | ✗ | ✅ by design (#1, #8) |
| Price | ~$289-349/cow + sub | ~$60-96/yr lease | ~$250-300 + sub | lease; base $10-12.5k | ~$310 yr 1, ~$80/yr | target ~$100/collar (#47), base ~$165 (INF) |

**Read** (software only, proven in the sim): we are near parity for fencing, maps and history, and ahead on openness and cost (on paper).
We are behind on everything that needs hardware (all of it unproven), and on groups, schedules, health sensing and
remote updates. The differentiators to protect: no subscription, works without cell coverage, open and repairable,
far cheaper per head, and a published stimulus spec (most vendors don't publish one).

## 5. What ranchers will expect of us
The bar the commercial systems set, and where we stand. Sources: competitor sheet, [market](docs/research/market-and-funding.md),
[validation questions](docs/design/validation.md), cow-model targets.

| Expectation | What they're used to | Us today | Gap |
|---|---|---|---|
| Cattle stay in | studies and vendors: most cows learn in ~7-10 days, cues ~0.1 % of the day (Halter) | sim: 100 % inside, 0 violations; warnings double over a week where studies show them flat (B2) | real animals ❌; fix B2 (#77) |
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

### 6a. Open with the owner
Product and demo (these affect current work):
| # | Item | Default until answered |
|---|---|---|
| #30-#35 | "Those safety rules are dumb": which, and why, not said. They run in the sim (sound ≥ 5 s before a pulse; 3 warning rounds then give up; no pulse standing or not heading out; no cue when a fence moves onto a cow; daily cap) | unchanged, proposals |
| #77 | What "believable cows" must cover (leaning: doubling warnings fixed, plus on-screen oddities) | that |
| #87 | How a herd move works (Claude's proposal): open the fence, close behind each cow once 9 in 10 are across; alert after 24 h; replaces the sandbox's staged move ([choices](docs/scope/herd-move-scope.md) §7). With #89, the choices made while building | live as proposed (the owner asked for it to be built and deployed, 2026-11-30); change any choice on their word |
| #74 | Copy the best of each app (leaning). Research done 2026-11-30: [what to copy](docs/research/commercial-app-screens.md) §6 | Claude's order there is a proposal |
| #69 | What "really autonomous" must cover for the live ranch | recover a bad fence, say when down, backups (A12) |
| #66 | Sandbox details: one per browser? keep history on reset? lifetime? max speed? daily fence moves on? | [sandbox-scope](docs/scope/sandbox-scope.md) §11 |
| — | Visitor IP log retention | 30 days (placeholder) |
| PR #14 | Merged without review; its cow plan order is a proposal | keep |
| #75 | Walking the herd: built as **Move herd** (live 2026-11-30); schedules or chains of moves are not | one move with a start time |
| — | Merged but not in our plan: research data collection (opt-in), Android wrapper prep, collar repair note | keep, collection flags off |
| — | ~~The 30 PRs (#15-#44) are still open on GitHub, though merged by hand (#16 not used)~~ CLOSED 2026-11-30 on the owner's word; branches kept ([record](docs/audits/claude-pr-review-2026-11-30.md#closed-2026-11-30)) | — |
| — | Sandbox slots: 2 run at once, a watched ranch keeps its slot 5 min (#85). The box has room for more | 2 |
| — | Six database dumps on the box (before the sandbox, steps 3-6 and paddocks) hold visitor IPs | delete all by 2026-12-30 (the visitor log's 30 days) |

Later (hardware is paused, or not needed yet):
| # | Item | Default |
|---|---|---|
| R7 | Pulse ceiling: docs ~0.7 J cattle / 0.34 J sheep; code 450 / 340 mJ | code values |
| #54 | How the collar judges movement (GPS cadence near the fence) | current firmware rules |
| #51 / #23 | Firmware framework: Zephyr vs Arduino | undecided |
| #13, #19 | Collar board | undecided |
| #43 | Pulse topology: SCR + cap (leaning) | Claude's design stays a proposal |
| #50 | Go/no-go criteria for the pulse board | ROADMAP's proposed criteria |
| #62 | Breeding states and alerts in the sim | not started |
| ~~#9~~ | ~~Licences~~ | GPL-3.0-or-later, applied 2026-11-30 (owner: "gpl3 for now") |

### 6b. Known problems (found, not fixed)

| Problem | Where found | Size |
|---|---|---|
| ~~Invisible physical field border blocks the owner’s `dif2` move~~ | [land fix](docs/scope/sim-land-scope.md), confirmed against running sandbox 2026-11-30 | fixed and deployed `1bce301`, 2026-12-01 03:42 UTC; land boundary drawn and enforced; saved move preserved. Cows retain natural movement (#97) |
| ~~A herd move can start closing within the first report interval after the opened fence switches on, going by the half of the herd heard since~~ | live check 2026-11-30 | fixed and deployed 2026-11-30 (#95) |
| ~~During a herd move the app's "N fenced in the new paddock" counts cows given the new fence, whether or not their collar runs it yet~~ | read 2026-11-30 | fixed in code 2026-11-30: "N given the new paddock, M running it" |
| ~~**The sim's fake owner forgets its fence on restart**:~~ fixed and deployed 2026-11-30 (the next live strip went forward); the next daily move pulls the fence back 40 m (live: 280 → 240 m, due about 2026-12-01 20:34 UTC); every deploy that restarts the sim repeats it (S1) | [sim audit](docs/audits/sim-and-moves-audit-2026-11-30.md), 2026-11-30 | small; **public-facing** |
| ~~The fake owner's random edits run 60× less often than set~~ fixed and deployed 2026-11-30; (once-a-minute call, per-second chance), so soaks barely exercised keep-outs and fences moved onto cows (S2) | sim audit | small; turn edits off on the demo when fixed (owner's call) |
| Step 7 can't use the strip plan (rescoped: [demo-rotation-scope](docs/scope/demo-rotation-scope.md)); ~~sandbox rotations replace a visitor's paddock~~ fixed in code 2026-11-30: each new strip contains the old, so a move finishes at once. Needs 2-3 paddocks and a lane, water in each (S3). Sandbox rotations can replace a visitor's paddock right after their move (S4) | sim audit | design, before step 7 |
| ~~A move waits forever, with no alert,~~ fixed in code 2026-11-30 (named in the alert): if a cow given the new fence goes silent before running it; another move is refused until cancelled (M2) | sim audit (read, not seen) | small |
| ~~A cow can wander back out between the report that says "across" and the next report~~ fixed in code 2026-11-30 (two reports):, which delivers her fence: the trials' 4-minute miss, will recur (M3). Fix: two reports in a row, or a wider margin | sim audit | small |
| Move trials never tried a lane, cows with calves, no water, a night start or a radio outage | sim audit §3 | trial before step 7 |
| Warnings rise over a week instead of staying flat (B2 2.29, band 0.5-1.3); top-tenth cows not distinct enough (B4); cows avoid the virtual line more than steers avoid a real fence (G1 0.11) | cow-model §9 | biggest sim-fidelity gap for the fence |
| Dry cows fell from 20/20 to 15/20 when fitted to steers (A2, A4, A8, A11, A14) | cow-model §9 | fit overreach or easy targets: unknown |
| Cows with calves and yearlings never scored (C, D), yet a third of the demo herd is pairs | cow-model §9 | medium |
| E misses on held-out steers: long-day distance (E2), resting step (E5, GPS model), hour pattern (E8) | cow-fitting | small |
| Radio loss 5.8 % at 100 collars, mostly collisions despite slots | engine.md soak | medium; matters at scale |
| GPS error near the line raises false "escaped / outside" alerts | engine.md soak | **rancher-facing** |
| Fence takes up to ~10 min to reach every collar (one report interval) | demo | expected by design; say so in the app |
| ~~A sim restart makes every collar "Check collar" for ~10 min~~ | demo 2026-11-27 | fixed 2026-11-27 (firmware) |
| ~~Every engine restart also restarts the sim (`Requires=` in its unit), so each deploy reboots the collars for 1-3 min even when `install.sh` prints "sim left running"~~ | live deploy 2026-11-30 | fixed and deployed 2026-11-30; a second install on the box left the sim's process and start time unchanged |
| ~~The sim retries a refused fence or settings call at every step when the engine answers with an error other than 400, 409 or 422 (a 500, say), instead of waiting~~ | reading `sim/opsim/bridge.py` `flush`, 2026-11-30; not seen live | fixed with step 4: waits 5 s; deployed 2026-11-30 |
| ~~The demo banner squeezes into a narrow column on a phone~~ | live check 2026-11-30 | fixed 2026-11-30 |
| Events before the first GPS fix are stamped 0 | slot-timing scope | welfare log gap |
| No firmware version in STATUS; no remote update path | firmware-update scope | blocks any fleet |
| Session tokens can't be revoked; OP_SECRET optional in compose (R2) | repo audit | security, before multi-user |
| Agent's SQLite buffer has no size cap; no data retention job | engine.md | ops |
| Never run on a Pi; arm64 never built | engine.md | blocks Scale 1 base |
| Repeater forwarding, timing and loops unspecified | repeater scope | before any repeater |
| BW250 default is outside the FCC 500 kHz digital-modulation case | lora-network scope | pick SF9/BW500 after T5 |
| ACTIVITY message never sent; heat and calving alerts (#62) would need new firmware or must work from positions | checked 2026-11-28 | blocks activity features |
| Sandbox checkpoint and database clock can diverge after a crash | `sandbox_runner.py`, `sim/opsim/state.py` | Fast-forward completion now waits for both writes in review. General crash reconciliation needs a checkpoint timestamp. |

**Open from 2026-12-01 (the app/paddock build day)**
| Item | Where | Size |
|---|---|---|
| Rotation plan, guided moves, strip grazing, split and drills never run in a live sandbox (the box's 5-a-day sandbox quota was used up); checked by tests, the local ranch and `tools/herd_move_trial.py` only | HANDOFF | check first thing |
| Snapping: logic unit-tested (`tests/web/snap.test.mjs`), never seen snapping in a browser; lanes in Move herd don't snap | `app/web/snap.js` | small |
| Guided move: 3 seeds of a cow model never fitted to moves; not tried with a lane, calves, night start, radio outage; trial pulses windows differ from older open runs | [guided-move.md](docs/sim/guided-move.md) | trial more before claiming |
| Rotation: a move that needs a lane waits unless one was drawn between those two paddocks before; no lane editor inside the plan; days count from the herd being in, so the calendar's later dates are optimistic | `rotation.py` | small-medium |
| Rest target 30 d is a Claude guess (PROPOSED), now a ranch setting | `paddocks.py` | owner's call |
| Paddock page "stays" count only fences sent from a saved paddock; history from before 2026-12-01 strips (no paddock id) is missing | `paddocks.stays` | expected |
| "Hasn't moved" fired on 8 of 30 live cows resting through the evening; rule tightened (85 % of the rest moved), but the cows themselves lie still through the dusk bout (A2/A4 misses) | alerts.py, R track | R item |
| Cow scoreboard 72/81: A2 rest 13+ h, A4 lying bouts 5-6/day, C3 mothers walk no less than dry cows; E (CPER) not re-run since the 19 L water change | cow-fitting.md | R |
| Drills end early on a worker restart (not checkpointed) | faults.md F5 | small |
| Paddock chips are HTML markers: many paddocks (50+) may crowd the map; no clustering | `map.js` | when it shows |
| Guided move stalls while any cow is unheard ("Waiting to hear where 3 cows are", 2.5+ ranch h in the 2026-12-01 sandbox run; outcome not recorded) | audit §3 | S-M |
| Rotation finds a missing lane only when it reaches that step (12 ranch h in) | audit §3 | S |
| "Learned the fence" shows 25/30 still learning on the settled live herd (rule: no pulse in the last 20 warnings) | audit §1 | S |
| A full test run went red after a deploy (test-only; fixed `64390c0`): read the pytest summary before `ship.sh` | process | — |

~~Also found 2026-11-30 while scoping, not yet harmful: **an existing sandbox never gets database changes** (`schema.sql` is
applied only when it is created), so the next new table would break older sandboxes.~~ Fixed in code 2026-11-30 (§7
step 3), deployed 2026-11-30: the engine applies it to every sandbox at start; one that can't take it shows "reset to try
again".

**Found in the pull requests before the deploy, all fixed 2026-11-30** ([review](docs/audits/claude-pr-review-2026-11-30.md)).
| Problem | Fix |
|---|---|
| ~~Rolling back after the database move shows an empty ranch, and upgrading again stops the engine~~ | `deploy/vps/rollback-live.sql`; the engine removes empty leftovers and stops with a message if both layouts hold data |
| ~~With 3 visitors and 2 simulator slots, ranches reload every few seconds~~ | a watched ranch keeps its slot 5 min; others queue and are told (#85) |
| ~~Setting any of four values to 0 stops the sandbox; one error stops it until reset~~ | zero refused; 3 retries (5 s, 30 s, 2 min), a safety violation stops at once |
| ~~A sandbox is deleted 14 days after creation, even if used daily~~ | each visit extends it and its cookie |
| ~~Installer doesn't update the web server config or start the sandbox service~~ | `install.sh` runs the worker when switched on and flags an old nginx site; steps in [deploy/vps](deploy/vps/README.md) |

Codex's [current state audit](docs/audits/current-state-audit-2026-11-30.md) (PR #45) found three more: Cancel not
replacing a stored fence, a busy sandbox holding up engine start, and long playback dropping fence changes. All three
were fixed with step 6 ([what was done](docs/audits/work-log-2026-11-30.md)).

**Sandbox limits as they are** (differ from sandbox-scope): 4 awake, never sleep (unwatched capped at 60x, since
2026-12-01), 5 new per address per day (3), 32 in all; every settings change resets and clears history; no ranch-file export; all ranches run
in one process, so a native crash stops them all until it restarts.

### 6c. Unknowns only the outside world can answer
Hide and wool impedance (sets real pulse energy) · real collar loss rates and breakaway forces · TX/NM NRCS payment
schedules and whether an open system qualifies · 2026 tariffs and FCC Covered List effect on the BOM · highway escape
liability in Texas · neck sizes at the first ranch · real GPS time-to-first-fix under brush · whether a university would
trial the board. Each has a "where to get it" in its scope doc ([docs/scope/](docs/scope/)).

---

## 7. What comes next
**Audit done 2026-12-01 ([Monil-rancher audit](docs/audits/monil-rancher-audit-2026-12-01.md)).** Fixed with it: a rotation
no longer moves the herd into a paddock with no water marked; "day 1 of 0.25"; sandbox calendar dates; Show all fits
paddocks. **Proposed next, in order (owner picks; table §4 of the audit):** 1 paddocks + rotation on the live demo (owner's
call, overlaps step 7) · 2 "learned" = turns back on sound ≥ 90 % · 3 training card (day N of 7, heard/felt per cow) ·
4 Off fence / Back on per animal · 5 "Pulse paused" alert at the firmware cap · 6 quieter map (legend folded, chips
tappable) · 7 rotation checks lanes/water when made · 8 guided move doesn't stall on one silent cow · 9-11 small UI.

**Business and direction docs (2026-12-01, owner: "move forwards on planning and documenting the actual business").**
[Business plan](docs/business/business-plan.md) (gates G1-G5, price proposal $179-229 a collar, next 90 days) ·
[where it stands](docs/audits/where-it-stands-2026-12-01.md) (software half live; no collar, no pulse board, 0 interviews) ·
[openpasture compared](docs/research/competitor-openpasture-2026-12-01.md) (prototype collar, $50 reservations, a test-harness sim) ·
[one ranch engine](docs/sim/ranch-engine.md) (merge the two sims, E1; a real Wio L1 in the loop, E5). Board: Wio Tracker L1 (#101).
Proposed order: G1 ask ranchers → boards + HAL → pulse perfboard → E1 → E5. Owner picks.

**Direction (owner, 2026-12-01; #98/#99).** Fencecraft is a **commercial-style virtual-fence collar app running on a
realistic simulated ranch**. The app is the product; the sim is what makes it real without hardware, and later the test
bed for real collars and firmware. Build, commit to `main`, deploy without waiting; each feature ships with something to
watch and a quick check; the owner gives feedback. Don't drift into cow-sim-only work, and don't strip out realism or
faults either: the app has to look right **and** handle a real ranch's problems.

**Paddocks first (owner, 2026-12-01, #100: "nail down paddocks way more"):** ~~paddocks on the map everywhere~~ (named
chips, tinted herd / ready / resting / never; built) · ~~paddock page~~ (stays, rest, water, notes, actions; built) ·
~~rotation plan~~ (days per paddock, moves itself on; built, `rotation.py`) · ~~guided move~~ (fence closes in behind
the herd, [guided-move.md](docs/sim/guided-move.md); built) · ~~map top card: herd's paddock and rotation step~~ ·
~~rest target per ranch~~ (Fence tab "Ready after N days rested") · ~~rotation calendar~~ (8-week strip) · ~~split a
paddock~~ (paddock page → Split in two: two taps, pieces named by side) · ~~drawing snaps~~ to other paddocks' corners
and edges and the land boundary (`snap.js`, node test). All built 2026-12-01. Next: owner feedback; lanes that snap;
a paddock's grass (needs a forage estimate the app doesn't have).

**Three tracks, worked in this order of priority (one feature at a time, rotating so no track stalls):**
| Track | What it is for | Next items, in order |
|---|---|---|
| **A. The app** (first) | What a rancher sees and does: commercial-app parity ([commercial-app-screens §6](docs/research/commercial-app-screens.md), [app-gaps](docs/scope/app-gaps-scope.md)) | ~~A1 learned the fence~~ live `ddd435b` · ~~A2 choose alerts + "hasn't moved"~~ built 2026-12-01 (More → Phone alerts; `not_moving`: within 25 m for 8 h while the herd's median cow moved 100 m+) · ~~A3 last data kept on the phone~~ built 2026-12-01 (`0b50df3`, opens offline with "No signal · showing the ranch as of …"; checked in Chromium offline) · ~~A4 groups with their own fence~~ built 2026-12-01 (`groups.py`: Herd tab Groups card, Fence tab "Put a group here", group colour on map; a herd fence leaves grouped collars on theirs; ~~Move herd still moves everyone~~ fixed 2026-12-01 `c9f8ba5`: a move leaves grouped cows on their fence and doesn't wait for them) · ~~A5 cow page~~ built 2026-12-01 (`329ce0c`: 14-day warnings-with-pulse-dots and km-per-day charts, tap a day for its track; `/api/collars/{id}/days`) · ~~A6 "Since you last looked"~~ built 2026-12-01 (top of Alerts: warnings, pulses, who was pulsed, low batteries, now) · ~~A7 move at 6 AM / 6 PM ranch time~~ built 2026-12-01 · ~~A8 collar health~~ built 2026-12-01 (More: battery trend %/day over 3 days, days left, signal, heard; `/api/fleet/health`) · "Hasn't moved" now needs 85 % of the other cows to have moved (8 of 30 live cows fired at once on 2026-12-01 under the median rule) · ~~A9 strip grazing~~ built 2026-12-01 (`strips.py`: paddock → Strip graze, front steps N/E/S/W by 25-200 m every 6 h-3 d; first strip reaches past the herd; only the front moves; stops if another fence is sent; checked in Chromium on the local ranch) · ~~A10 paddock rest~~ built 2026-12-01 (paddock list: "in 3 d" / "rested 12 d"; `paddocks.grazing`) · ~~A11 animal record~~ built 2026-12-01 (ear tag, class, born, notes on the cow page; tag searchable in Herd) · next: A12 weekly ranch report (PDF/print), A13 calving/health notes timeline |
| **F. Faults** | The app must show and survive real problems; later the firmware must too | ~~**F1** fault level per ranch~~ built 2026-12-01: Off / Realistic / Harsh buttons at the top of the sandbox's Advanced settings (GPS spells and dropouts, collar resets, base outage/reboot; radio physics unchanged) · ~~F2 fault page~~ [docs/sim/faults.md](docs/sim/faults.md) 2026-12-01 · ~~F3~~ built 2026-12-01: after a restart the base stays deaf until no collar is in safe mode (30-180 s), so no "no GPS" boot reports reach the app (collars still restart; BOOT events still arrive) · ~~F4 Break something~~ built 2026-12-01 (sandbox More tab: base off 30 min, one GPS off 1 h, reset a collar, pulse board fault 2 h; [faults.md](docs/sim/faults.md)) · next: F5 drills survive a worker restart; F6 a slowly failing battery |
| **R. Realistic cows** | Cows that behave like cattle so the app's numbers mean something ([realism framework](docs/sim/realism-framework.md), [cow plan](docs/sim/cow-development.md)) | ~~A/C baseline~~ **65/81** at `6375e28` (2026-12-01; misses every seed: A2 rest 13.4-13.9 h, A4 lying bouts 5.2-6.1, A11 drinking visits 4.6-4.8, A14 hot-night share 0.04-0.09, C3 ~1.0; A8 distance seed 1). Result in `~/projects/op-audit/runs/score/baseline-6375e28/` · ~~re-score night make-up~~ **68/81** (2026-12-01, `runs/score/nightmakeup-d8e6d9d`): A14 passes all seeds, C3 seed 1 fixed; A8 distance now misses seed 2 too (7.84 km, band ≤7.5) · ~~walking distance~~ **72/81** (2026-12-01, `thirst_trip_l` 12 -> 19 L: A8 and A11 pass every seed; [cow-fitting.md](docs/sim/cow-fitting.md)) · next R: rest bouts (A2/A4; cows lying still through the dusk bout on the live ranch) · Q4 cattle classes (C) · calves stopped by fences · D drinking/rest bouts |

Tools built for the loop: `python tools/fleet.py` (every ranch, maps, hourly herd log), the standalone viewer
(`opsim-cows --view`: tap a cow for why, draw fences/gates/water). Sandboxes keep running when closed (max 60x).

Built 2026-11-30/12-01 under this direction: Q1-Q10 below, A1, heat-gated night grazing (A14), sandboxes never sleep,
"Waiting for GPS". Lesson: batch deploys; each sandbox-worker restart reboots sandbox collars until F3 is done.

**Sim build queue (Q1-Q10 built 2026-11-30/12-01):**
| # | Feature | Watch it by |
|---|---|---|
| Q1 | Water you draw on the map becomes a real trough the cows drink from (audit F6). **Built 2026-11-30**, checked every 5 s; deleting the mark removes it | draw a water mark in your sandbox; thirsty cows walk to it |
| Q2 | Tap a cow in the viewer: her needs, what she is doing and why (cow-development M). **Built 2026-11-30**: `why` + `odds` per cow in `observe()`, need bars, path line | `opsim-cows --view`, tap any cow |
| Q3 | Daily rhythm: graze at dawn/dusk and in cool nights, rest in shade at midday heat (R). **Night make-up after hot days built 2026-12-01** (`709a847`, cow-fitting.md); full A/C re-score pending | viewer at 240x through a hot day |
| Q4 | Cattle classes behave differently: calves stay near mothers, yearlings roam more (C) | `--cattle mixed`, watch pairs vs yearlings |
| Q5 | Show the viewer's real speed when the machine cannot keep up (audit F3). **Built 2026-11-30** | set 1000x |
| Q6 | Sim logs on the server: compact, pullable summaries (herd, cues, fences, per sandbox) to decide from (#99). **Built 2026-11-30**: one `metrics.jsonl` line per sim hour with doing/why/thirst/heat/spread, sandboxes too | `tools/` pull script prints a digest |
| Q7 | Automated sandbox review: one command that snapshots every sandbox (state, moves, alerts, cows) (#99). **Built 2026-11-30**: `python tools/fleet.py` | one report per run |
| Q8 | Edit the world while it runs: tap to add/remove troughs and shade in the viewer (`Simulation.add_place/remove_place`, saved in checkpoints). **Built 2026-11-30** | `opsim-cows --view`, Tap to: Add trough |
| Q9 | Sandbox herd list shows each simulated cow's activity and reason. **Built and live 2026-12-01 (`9624c4d`)** | `/mine`, Herd tab |
| Q10 | Real fences and gates inside the land: cows can't cross wire or a shut gate, route through open gates they know, graze on their own side (`Pasture.fences`, `route`, `crossing`). Viewer: Fence / Gate tools. **Built 2026-11-30**; calves still pass under (not modelled) | `opsim-cows --view`, draw a fence; [screenshot](docs/sim/images/viewer-fences-phone.png) |
Full A/C baseline running 2026-11-30 (seeds 1-3, 60 adults, 7 days); result goes here when done.

**Decision #96 — build the independent cattle simulator (owner, 2026-11-30).**
The simulator owns cattle behaviour, their physically enclosed world, simulation time, observation, persistence and
validation. It must run and be useful without collars, firmware, radio, a database or the Fencecraft application.
Fencecraft becomes an optional integration that observes the same world and supplies collar cues. This is the
current development priority. The [earlier assessment](docs/audits/standalone-cattle-sim-assessment-2026-11-30.md)
identified the coupling and incomplete checkpoints. **Built on PR #46 (2026-11-30), not deployed:** a NumPy-only
world/package, CLI and phone/desktop viewer, exact world checkpoints, A/C/E scoreboard and optional real-collar
adapter example. [As-built guide](docs/sim/standalone.md). No destination steering (#97) or cow-parameter refit.
Historical A 15/20 and E 6/9 remain historical; the new full A/C run was interrupted when the owner requested a prompt
PR wrap-up. C remains unscored. Engineering smoke checks do not count as animal realism validation.

Verification for this PR: **33 focused tests passed; 6/6 engineering smoke checks** (three seeds); NumPy-only wheel
built/installed/tested in an isolated environment; actual phone/desktop viewer checked in Chromium; optional
native-collar adapter confirmed all six collars reporting on fence 1. Longer A/C evaluation and world-test selection
interrupted at the owner's request to wrap up. No new behavioural pass count, Docker run or deploy for this PR.

**Delivery plan for #96:**
1. **Tooling built on PR #46:** A/C/E scoreboard and complete world checkpoints. **Still open:** finish a full baseline evaluation; B/G/D stay in the optional integrated calibrator.
2. ~~Expose the existing cows/world loop as a simulation-only runner, output and viewer~~ — built on PR #46, 2026-11-30; independent wheel/install and rectangle enclosure checked. Not deployed.
3. Improve cows against that baseline: heat/night grazing, rest bouts, water trips, long walking days, class differences and physical-boundary/social behaviour; independent data and rancher review for broader claims.
4. **Native-collar adapter example built and tested on PR #46:** independent world plus real host-built firmware, ideal GPS, radio reports/fence delivery, audio/pulse-only feedback. Full engine/GPS-error integration remains in the legacy runner. Physical barriers/gates/resources remain future work.

**Realism standard proposal (Codex, 2026-11-30):** [framework](docs/sim/realism-framework.md), requested as a
separate PR from #47. Covers coherent body needs, routines, space/resources, individuals/relationships and memory;
credibility requires agreement across patterns and controlled responses. Evidence gates are specific to demo,
behavioural testing, collar testing or quantitative prediction. This establishes no new biological pass counts.

**Cow-development proposal (Codex, 2026-11-30):** [work packet](docs/sim/cow-development.md), requested after PR #46.
Proposed order within item 3: **B baseline → M measurement/decision diagnostics → R rhythm and C class scoring**;
then choose D drinking/rest, V individual distance variation or S social/resource knowledge according to those results.
World-response scenes (W) accompany each relevant experiment. Stop to record a null result when a hypothesis fails;
adding complexity is not an exit condition. Each package names current evidence, likely code and its completion gate.
This proposal changes no target bands and is not a new owner choice of biological mechanism.

The older demo steps below remain backlog. The sandbox launch (#84) is complete; its former priority and
Track B's older fence-first order are superseded by #96. Hardware remains paused.

**Existing demo backlog and completed work**
| # | Step | Done when |
|---|---|---|
| ~~0~~ | ~~Combine PRs #17-#20 and #22-#44, fix the five in §6b, merge once, back up, deploy (owner's go, #84)~~ DONE 2026-11-30 | tests passed; rollback rehearsed; live ranch data unchanged |
| ~~1~~ | ~~Research the commercial apps' screens from public pages (#74)~~ DONE 2026-11-30: [commercial-app-screens](docs/research/commercial-app-screens.md) | a doc listing their screens and flows against ours |
| 2 | Design walking the herd (#75): [herd-move-scope](docs/scope/herd-move-scope.md), written 2026-11-30 and tried in the sim (owner asked for permission to build step 6 in the resume message, 2026-11-30; not read point by point) | a written design the owner has seen |
| ~~3~~ | ~~Groundwork: existing sandboxes take database changes; a deploy stops restarting the sim ([app-gaps](docs/scope/app-gaps-scope.md) §0)~~ DONE 2026-11-30 | an old sandbox upgrades in a test and on the box; sim uptime unchanged by a second install |
| ~~4~~ | ~~Paddock facts: acres and fence length; water and gates on the map (app-gaps §1-2)~~ DONE 2026-11-30 | acres change while drawing; a fence without water warns |
| ~~5~~ | ~~Different cows on different fences, in the engine (herd-move H1)~~ DONE 2026-11-30 | two fences held through the simulated radio; one-fence ranches unchanged |
| ~~6~~ | ~~**Move the herd** in the sandbox, engine and app (herd-move H2-H3)~~ DONE 2026-11-30, with one miss the owner accepted: [one close in 240](docs/scope/herd-move-scope.md#5a-run-again-through-the-real-engine-2026-11-30) left a cow outside for 4 minutes | sim: all across, nobody loose from a close, no safety violation; works on a phone |
| 7 | The demo ranch walks its herd round three saved paddocks (herd-move H4). Couldn't work with the strip plan; rescoped 2026-11-30: [demo-rotation-scope](docs/scope/demo-rotation-scope.md). A trial with the demo herd first. Owner 2026-11-30: "idk", so not started | a week on the live ranch, checked with `vps-pull` |
| 8 | Who has learned the fence; choose alerts, add "hasn't moved" (app-gaps §3-4) | numbers match the sim's record; no false "hasn't moved" in a normal week |
| 9 | Last data on the phone with no signal (app-gaps §5) | phone test offline |
| 10 | Groups with their own fence (app-gaps §6; the biggest gap, needs step 5) | two groups, two paddocks, a sim week |
| — | Finish the sandbox: soak, create/reset cycles and load test (sandbox-scope §10), alongside step 6 | a visitor can make, tune and reset a ranch; live ranch view only (#76) |
| — | Cows (#77): stop warnings doubling, then what a rancher would notice on screen (Track B1) | B2 inside 0.5-1.3; owner has watched and listed oddities |
| — | Finish the rename to Fencecraft (#10); nothing blocks it now | app, docs, code and server paths where worth it |
Cows can run beside any of 3-9. Each step ends tested, deployed and written down.

**Then:** ranchers try it and say something (§8, Track E). Proposed point: after step 7 and the cow work, with their
answers free to reorder 8-10.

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
| A6 | §7 steps 5-7. **First missing feature (owner, #75).** Move-the-herd: draw a new paddock and move the herd there over a day (a Halter headline feature, though Halter says no fence sweeps the cattle: [§5](docs/research/commercial-app-screens.md)). The staged-move demo starts holds after collar confirmation. | parity, and the most "wow" thing a demo can show | M |
| A7 | §7 step 10. Groups: put some cows on a different fence (e.g. pairs vs dry) | parity (#4 in §4) | L |
| A8 | TWA (Android app wrapper) for the demo | #53, #58 | S-M |
| A9 | Rename to Fencecraft (#10): repo and part of the app done; code, paths and most docs not | the old name is another project's | S |
| A10 | ~~**Sandbox** (#64-#67, #71, #82): own ranch per browser at `/mine`, full app, speed and all settings~~ LIVE 2026-11-30. Left: long soak, create/reset cycles, what step 3 in §7 turns up | owner direction; [sandbox-scope](docs/scope/sandbox-scope.md) | L |
| A11 | ~~Replay slider on the real-time demo (last day, fast, viewer only)~~ DONE 2026-11-30 (#86): 6 h to 31 days, with shocks | speed without breaking the shared ranch | M |
| A12 | Live ranch runs on its own (#69, leaning): recovers from a bad fence, says when it's down, backs itself up | "really autonomous"; what it must cover is not set | M |
| A13 | Move the demo ranch toward the Texas panhandle (#16); needs a fresh sim run | eastern NM was Claude's default; owner says it doesn't matter much | S |

### Track B — sim fidelity ("dial it in")
**Current focus: the independent simulator (#96), delivered in the sequence at the top of §7.**
[docs/sim/gap.md](docs/sim/gap.md) remains the detailed gap inventory. Its older fence-first order and the
phases below are historical proposals, superseded where they conflict with #96.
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
E1 after the sandbox and cows (#78), send the demo to ranchers with 3-4 questions (§8) · E2 the Monil family and other users of commercial systems:
the 10 questions in validation.md · E3 ask the TX and NM NRCS offices whether an open system can be paid under EQIP ·
E4 re-price the BOM with 2026 tariffs · E5 name when going past friends (licence: GPL-3.0-or-later since 2026-11-30, #9).

## 8. Sending the demo to ranchers (after sandbox and cows, #78)

2026-11-28 (owner): the link has **not** been sent to anyone. Sandbox and cows go first (#78).

**As of 2026-11-27, about 8:45 pm:** 0 feedback entries and no fence edits by visitors. The visitor log shows about a dozen
addresses (including ours and a script); whether the link has gone to anyone is not recorded.

**Before sending:** don't deploy within 15 minutes of sharing (collars reboot and show "Check collar"; today every
deploy that restarts the engine does this, §6b).
Check `tools/vps-pull.sh` or the map: all green, fence delivered. History charts fill over the first day.

**Questions worth asking them** (from validation.md, shortened):
1. What do you run, how many head, what kind of country?
2. Have you tried or looked at virtual fence (which one)? What stopped you or what bugs you?
3. Looking at the demo: what would you use first? What's missing?
4. What would you pay per head, once, with no subscription?

Log answers in `docs/interviews/` (one file per person, no names unless they agree).

The Android release still needs a package ID and signing certificate. The TWA runbook now includes a generator and exact Nginx route for the public association.

## 9. How we'll know we're getting somewhere (PROPOSED gates)
| Gate | Met when |
|---|---|
| Sandbox ready for the public | P5 done; caps hold under load; the owner says go. Owner's go given and live 2026-11-30 (#84); **load not tested** |
| Cows believable (#77) | warnings flat over a week (B2) and the owner's on-screen list is cleared |
| Demo is worth sharing widely | a week live with no restarts, false alerts fixed, feedback button in, 3+ ranchers have used it |
| Cows good enough to tune the fence | Track B gate (B1-B3) |
| Numbers safe to quote outside the project | cows pass on a second dataset (not only Colorado steers) |
| Restart hardware | owner's call (#58); then #50 is the gate for the whole project |
