# PLAN: the one state file

**Live `7e7c917` (2026-12-07).** `main` is ahead: collar firmware 3, not live. Updated 2026-12-07.

This is the only file that says where Fencecraft stands and what is next. No other plan, handoff or open list. When
something ships, breaks or is decided, change this file. History (every older plan, list, handoff and the detail behind
old items): [docs/history/](docs/history/). Why things are the way they are: [docs/decisions.md](docs/decisions.md).

## What it is
An open-source GPS virtual-fence collar for cattle you buy once, a LoRa base, a self-hosted engine and a phone app. All
of it runs today **in software**: the real collar firmware on simulated cattle, live at https://ranch.flyboybyte.com
with private ranches at `/mine`. **No hardware is built** (board chosen: Seeed Wio Tracker L1, none bought). No rancher
has used it yet; the owner has talked to some who are interested.

## How we work (owner)
- **Build, check simply, ship on the owner's word, then reason from what happened.** While building: only the one test
  file touched. The full check runs once, inside `tools/release.sh "what changed"`. No batches of sims or trials; the
  owner tries things in his private ranch and we read what it did.
- **Ask with the question tool**, 2-4 options, the recommended one first. Never a list of questions in a reply or a doc.
- **Pulses are part of the design.** Hard limits stay compile-time constants in the collar.
- Owner choices are CHOSEN; things he describes in his own words are LEANING; Claude's numbers are PROPOSED.
- Commit straight to `main`. The repo is public: pushing publishes. **Send nothing to openpasture without his OK.**

## This week's goals (owner, 2026-12-07)
1. The app ready to send to anyone: polish, not a redesign (ours is the better design; openpasture's is better finished).
2. Collar firmware clean, and safe moving fences.
3. The sim working with openpasture both ways, a bigger contribution to them, and a study of their project.
4. More on collar hardware, circuits and the business.
5. Enclosures, fastening and form factor: a research write-up by the end of the week.
6. The project in three parts (FOSS idea, working with openpasture, the business): a leaning, not decided.

## Next, in order (take the top open one)
| # | Item | Done when |
|---|---|---|
| 1 | **Ship collar firmware 3** | The sim's safety monitor accepts a way-home pulse after remembered warnings (`sim/opsim/scenario.py:285` expects a full tone); the app shows a cow "behind the moving line, held by the outer fence" (event `BEHIND`); AGENTS, SPEC and the manual say warnings are remembered across her turns; the outer ring goes on every guided step (v6, v7, v8, rotations); then `tools/release.sh` on the owner's word |
| 2 | **App polish, screen by screen** | Every screen walked at 390 and 412 px (screenshots to the owner), each problem fixed: map and move card (closed ground darkened like openpasture), Herd tab, cow sheet, Fence tab and Move herd, alerts, More, private-ranch start; a newcomer can make a ranch, draw a paddock and move the herd unaided |
| 3 | **Enclosure research** (`hardware/docs/collar-enclosure-research.md`) | How cattle collars are built (Nofence, Gallagher, Halter, Vence, openpasture's CC-BY collar docs): top unit and weight, strap, buckle, sizes and weights, sealing, UV and cold, antennas, buzzer, panel, pulse contacts, tamper, repair, small-batch routes and costs; a recommended first form factor; claims tagged |
| 4 | **Collar hardware on paper** | Real sizes and weights of the Wio L1, cell, panel and pulse board; how the pulse reaches the cow through hair; a priced shopping list for 1 and 5 collars (not ordered); a rough box in SolidCraft; accelerometer or not (the L1 has no IMU) |
| 5 | **Pulse board to stage 4** (`hardware/stimulus/`, pcb-design skill) | Redesigned for **1-2 J** (owner, 2026-12-07; the v0 design was 0.31 J at 250 V); requirements put to the owner on a phone page; every part sourced with stock and price; a perfboard plan testable with a multimeter; schematic as code; a fit check. Also: one carrier board joining the Wio, pulse board, cell, panel and buzzer, or wires? |
| 6 | **Business** | A one-page answer to Gallagher (price over 5 years, 3 ft accuracy, warranty); cost of goods at 1, 50 and 500 from real part prices; a proposed price and model; the ranchers he talked to written up in `docs/interviews/` without names |
| 7 | **openpasture** | Why their 20-minute move stalled at 6-7 of 12 (read their sweep rules first); [their study](docs/research/competitor-openpasture-2026-12-01.md) updated; an issue drafted offering our cattle on their collar core over their protocol, for the owner's OK (their rule: an issue before anything bigger than a fix) |
| 8 | **Wrapping fence (v8)** | The owner runs one in his private ranch after item 1 ships; we read it and change what it shows. It stays a private-ranch trial until he says |
| 9 | **Road sides and urgent alerts** (owner: "more aggressive on largest borders") | An edge marked as road puts the collar's line 30 m inside it; a cow behind the moving line near a road, or out through a road side, is pushed at once as urgent; fresh warnings on the outer line |
| 10 | **Three parts** | A README with three sections pointing at what exists; folders only when the owner decides |

## Decided 2026-12-07 (owner)
- Moving fences carry an **outer ring**: a cow through the moving line is held by the bigger fence (#111), on every
  guided move.
- An **escaped cow is guided home** (#112): GPS every second, sound while she heads away, silence when she turns, the
  warnings remembered across her turns, then a pulse. Numbers PROPOSED: 2 pulses an escape, 30 min, 2 warned turns, a
  turn counts after 3 s.
- **Cattle pulse ceiling 1-2 J** (was 0.45 J in code and design). Collar constant raised to 2 J; the pulse board is
  redesigned for it; still far under the 5 J limit of IEC 60335-2-76.
- App: polish, not a redesign. The three-part split: a leaning.
- **Subscriptions allowed for optional service** (#8 changed; owner: "the foss and business are different but can
  coexist"): self-hosting stays free; managed hosting, updates, setup
  and custom work can be paid. No price approved. ChatGPT's PRs #78 (research brief) and #79 (commercial thesis) stay
  open as context; arithmetic in #79 checked, its competitor prices not fetched.

## Live, and not
- **Live:** everything up to `7e7c917`: phone polish step 1, the wrapping-fence trial, the track-mode fix, the move's
  water-hold message, the openpasture bridge (local tool).
- **Not live:** collar firmware 3 (outer ring, way home, turn memory).
- **Built, never checked on anything real:** all of it. Results so far: [docs/test-results.md](docs/test-results.md).

## Last session (2026-12-07)
Long day: test triage and run archive; track mode fixed; openpasture both ways (`sim/docs/opencollar.md`); polish step
1; wrapping fence; firmware 3; the docs reworked into this one file. Stopped before item 1.

## Later (not this week)
Buying hardware (needs money) · GPS log beside a fence (waits for the board) · the test lab (off) · cow-model work ·
GPS mode default and false warnings near the line · Android app packaging · shared ranch logins · offline herd data ·
backup restore practice · delete old database dumps holding visitor IPs by 2026-12-30. Every older item with its detail:
[history/open-items-to-2026-12-07.md](docs/history/open-items-to-2026-12-07.md).
