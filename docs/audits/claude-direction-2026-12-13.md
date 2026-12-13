# Claude: direction, 2026-12-13

**Verdict:** Mostly aimed right (pulse board first, fence logic on the collar, depth over breadth), but the v1 order
proves the board, not the project: #50 has no criteria, T2 is the real critical path, and the collar's power budget
does not close on the Wio's GNSS receiver.

**Commit:** `6334674` · **Reviewer:** Claude Opus 5.5 · **Time spent:** about an hour, read only

## Coverage
| Area | Covered? | How (ran / read / skimmed) |
|---|---|---|
| PLAN, ROADMAP, decisions | yes | read |
| Pulse board state, readiness, bring-up | partly | read STATE.md, readiness-v1.md, skimmed bringup-v1.md |
| Collar energy research | yes | read `docs/research/collar-energy/README.md` |
| Commit spread since 2026-12-06 | yes | ran `git log --since=2026-12-06 --name-only` |
| Firmware build and RAM | no | another session covers it |
| App, server, sim code | no | out of scope for a direction pass |

## Findings (most severe first)

### F1. The v1 order cannot answer the go/no-go it is meant to answer
- **Severity:** RISK
- **Evidence:** READ
- **Where:** `docs/decisions.md:35` (#50 "Criteria not set"); `hardware/stimulus/docs/readiness-v1.md:13`
- **What's wrong:** #50 makes the pulse board the go/no-go for the whole project, but no criteria exist. The order
  buys charge, hold, fire and dump into a dummy load at ≤ 150 V bare. With no T2 there is no delivered pulse and no
  cow, so bring-up will pass or fail against nothing.
- **Smallest fix (proposal):** set #50's criteria before the board arrives. A draft to start from is below
  ("Draft go/no-go criteria"); every number in it is a placeholder for the owner.
- **Assumptions:** bring-up follows `bringup-v1.md` as written.

### F2. T2 is the critical path, and it is behind the board
- **Severity:** RISK
- **Evidence:** READ
- **Where:** `hardware/stimulus/STATE.md` Open ("T2 part and size"); `PLAN.md:55`; `docs/research/collar-energy/README.md:66`
- **What's wrong:** no purchasable T2 exists; estimated 150-300 g, sized by 25 kV insulation, which could take the
  collar to ~1.0-1.3 kg with T2 on top. Size, mass, cost and delivery all hinge on it, and it is sequenced after v1.
- **Smallest fix (proposal):** run the energiser measurement (#137) and T2 quotes alongside the v1 order, not after it.
  Quotes are free to ask for; sending them is the owner's word.
- **Assumptions:** none.

### F3. The collar's power budget does not close on the L76K
- **Severity:** RISK
- **Evidence:** READ (calculated in the repo, not measured)
- **Where:** `docs/research/collar-energy/README.md:40-45`
- **What's wrong:** at Seeed's ~41 mA the 200 × 200 m case is 624 mAh/day of GNSS against ~203 mAh/day of harvest
  (−421). The repo's own table shows no schedule change closes it; a ~7.5 mA receiver does. So the Wio (#101) is likely
  the reference board, not the shipping collar, and that changes the enclosure, cost and carrier plan.
- **Smallest fix (proposal):** keep #139 (decide on measurement), but make the Wio's GPS current the first bench
  number and plan now for a carrier board with a low-power receiver if it confirms.
- **Assumptions:** the 41 mA figure is Seeed's XIAO L76K sheet, not Quectel's.

### F4. The ~$100 target is already used up before the pulse stage
- **Severity:** RISK
- **Evidence:** READ
- **Where:** `docs/decisions.md:34` (#47); `docs/research/collar-energy/README.md:66`
- **What's wrong:** the v0 volume estimate is $98.89 with no pulse stage and no T2, and its labour and yield are
  unmeasured. #50 also says "profitable", so the target is part of the go/no-go.
- **Smallest fix (proposal):** the owner states whether ~$100 is a hard limit or an aspiration, and a pulse-stage cost
  ceiling goes into #50's criteria.
- **Assumptions:** none.

### F5. Software breadth still takes effort #142 says to spend on hardware
- **Severity:** NOTE
- **Evidence:** RAN `git log --since=2026-12-06 --name-only --pretty=format: | cut -d/ -f1 | sort | uniq -c`
- **What's wrong:** hardware leads (691 file changes), but app, server, sim, tests and tools together are ~380, and the
  standalone C++ base (2026-12-13) works ahead of #136's Pi base with nothing measured.
- **Smallest fix (proposal):** pause new app features (PLAN item 8), the standalone base, hybrid research (#143) and
  further v1 audits (round 10; #142 calls them diminishing) until v1 bring-up and the first Wio measurements are in.
- **Assumptions:** file-change counts are a rough proxy for effort.

### F6. No rancher has seen it
- **Severity:** NOTE
- **Evidence:** READ `PLAN.md` "No rancher has used it"; item 7
- **What's wrong:** 3-5 walkthroughs cost almost nothing, need no hardware, and could answer "buy outright or service"
  before the cost decisions in F4.
- **Smallest fix (proposal):** move item 7 up to run in parallel with the order.
- **Assumptions:** none.

## Draft go/no-go criteria for #50 (PROPOSED (Claude), every number a placeholder for the owner)
Grouped by when each can be judged. A NO at any stage sends the design back, not the project, unless the owner says so.

| # | Stage | Criterion | Placeholder |
|---|---|---|---|
| G1 | v1 bench | Charges to the 0.5 J level from one 18650 within a time limit; holds; fires; dumps; OV cut trips inside its worst-case window | ≤ __ s to 0.5 J; cut 322-345 V |
| G2 | v1 bench | Pack energy per pulse at each level fits the daily budget with F3's receiver | ≤ __ mAh per 0.5 J pulse |
| G3 | with a T2 | Delivered energy into a fixed resistive load at the 0.5 J level is a set share of stored | ≥ __ % into __ Ω |
| G4 | with a T2 | T2 + pulse board fit the 141 mm top unit; whole collar under a mass limit | ≤ __ kg |
| G5 | cost | Pulse stage including T2, landed, at 50-100 units, keeps the collar within #47 | ≤ $__ |
| G6 | own herd | Audio first, then the lowest level that works: a cow turns at the line in a set share of approaches, with no welfare flags from the owner | ≥ __ of __ approaches |

G6 is the only criterion that answers "does it work on a cow"; the rest say whether it is buildable and affordable.

## Ideas beyond the brief (optional)
- INFERRED: G6 may reach a cow sooner with the owner's own energiser transformer (#137) as a stand-in T2 on the bench
  than with a sourced T2, provided its mass is ignored for that test.

## Triage (filled in by the owner or his agent)
| Finding | Status | Where it went / why |
|---|---|---|
| F1 | open | |
| F2 | open | |
| F3 | open | |
| F4 | open | |
| F5 | open | |
| F6 | open | |
