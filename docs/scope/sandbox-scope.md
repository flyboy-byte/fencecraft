# Sandbox ranches (scope, 2026-11-28)

Status: **scope** (lists what is unknown and the options; decides nothing). Owner direction (#64, LEANING): keep the
real-time public demo as it is, and add a **sandbox** where a visitor can change everything (speed, herd, pasture,
fences, settings), with its own herd and fences per visitor, "per IP or link or whatever, preferably IP, idk". This is
where accounts and separate herds get scoped. Owner's words, 2026-11-28: "If not speed up, then we keep a real time
demo, and a sandbox, sandbox can change everything, and sandbox is where we scope and add the whole element of accounts
and separate herds and fences".

## 1. What exists to build on (as built, checked 2026-11-28)
| Piece | Fits a sandbox how |
|---|---|
| Ranch files (`sim/ranches/`, 150 knobs) | A sandbox is a ranch file the visitor edits: herd mix, pasture, weather, GPS, radio, collar settings |
| Sim speed and pause (`--speed`, `<run>/control.json`) | Already runs at any speed; the engine and app show the sim's clock, not the wall clock (engine.md) |
| Save game (`--resume`, `state.npz` every sim minute) | A sandbox can sleep (process stopped) and wake where it left off |
| The sim's own web page (`opsim-ui`) | Map, speed, pause and daily results with no engine at all; reads run folders |
| Engine + app | One ranch per engine: one herd, one base (`"base1"`, repo audit R6), one owner password |
| Public mode | Rate limits and a visitor log per IP per day |

Costs measured so far: 30 cows at real time use ~30 MB and ~1-2 % of one core on the VPS; the same ranch runs about
700x real time on one laptop core (6 sim hours in 30 s). The engine is ~90 MB; the database grows ~3 MB per ranch per
day at 100 collars. The VPS has 4 cores and ~6 GB free, shared with the owner's other apps.

## 2. How a sandbox could be built (options, none chosen)
| | Option | What it is | Good | Costs |
|---|---|---|---|---|
| S1 | **Sim page only** | Each sandbox is a sim process plus the sim's own web page; no engine, no base agent, no radio bridge | Cheapest by far; speed and knobs already work; seconds to start | Not the ranch app: no fence editor as built, no alerts or history views; would need a fence editor added to the sim page |
| S2 | **Engine per sandbox** | Each sandbox gets its own sim + agent + engine process and database (schema) | Exactly the real app; no engine changes | ~150 MB+ and 3 processes per sandbox; ~20-30 awake at once on this VPS; slow to start |
| S3 | **Multi-ranch engine** | One engine serves many ranches: a `ranch_id` on every table, per-ranch login or link, one sim process per awake sandbox, the radio bridge per ranch | The real app; it is also exactly what Scale 2 needs (ROADMAP: "multi-ranch accounts in the engine") | The biggest change: every query, the WebSocket to agents, alerts, exports, tests |
Claude's reading (PROPOSED): S1 first gives a working sandbox in days and teaches what people actually change; S3 is
the lasting answer because Scale 2 needs it anyway. S2 is a dead end (resources).

## 3. Who owns a sandbox: IP, link, or account

**Answered 2026-11-28 (#65, CHOSEN): a browser id**, a random id made on first visit and kept in that browser (a
cookie). The IP only limits how many new sandboxes one address can make. The table below is kept for the reasoning.

| | IP address | Private link (+ remembered in the browser) | Account (email or passkey) |
|---|---|---|---|
| Effort for the visitor | none | none; bookmark or keep the tab | sign-up |
| Phone switching Wi-Fi ↔ cell | **loses the sandbox** (new IP) | keeps it | keeps it |
| Carrier NAT, offices, a household | **strangers share one sandbox** | each has their own | each has their own |
| Share it with someone ("look at my herd") | can't | send the link | invite |
| Privacy | IP stored as the key | a random code; IP only for limits | email stored |
| Abuse limits | natural | IP used for "N new sandboxes per day" | per account |
Claude's recommendation (PROPOSED): **link**, created on first visit, kept in a cookie and shown as "your sandbox
link", with the IP used only to rate-limit new sandboxes. Accounts only when someone needs a sandbox across devices or
a real ranch (Scale 2). The owner decides.

## 4. What a visitor could change (proposed list)
Speed (pause, 1x, 10x, 60x, max) · herd size and mix (dry, pairs, yearlings) · cow response (normal / poor) · pasture
size, place on the map, troughs, shade · weather season · GPS quality and radio layer (the presets in `sim/ranches/`) ·
fence plan (static, strip, shift) and their own fences · collar settings (sound length, level, training, report
interval) · faults (base outage, collar resets) · reset to a preset. Not changeable anywhere: the firmware's hard limits
(they're compile-time by design, AGENTS.md).

## 5. Lifecycle and limits (proposed defaults, each a knob)
- Created on first click of "Open a sandbox"; a preset to start from.
- Asleep after 30 min without a viewer (save game, process stopped); wakes on the next visit.
- Deleted after 14 days unvisited.
- Caps: 50 cows per sandbox, 8 awake at once, 3 new sandboxes per IP per day, max speed 60x while awake (CPU).
- The real-time demo stays separate and unchanged.

## 6. Unknowns
| Unknown | Why it matters | How to find out |
|---|---|---|
| How many people will use it | sizes S1 vs S3 and the caps | the visitor log and feedback on the live demo |
| What they change most | which knobs go in the UI first | log changes in S1 |
| Whether fast-forwarded history confuses the app's day counters ("today") | the app counts per ranch day | try S1/S3 at 60x |
| CPU at high speed with many sandboxes | the VPS is shared | load test before opening it |
| Data kept per sandbox, and for how long | privacy and disk | owner decision (like the IP log retention) |

## 7. Suggested order (PROPOSED, none started)
1. ~~Owner picks IP or link~~ browser id (#65). Still open: S1 first or straight to S3 (§2).
2. S1: "Open a sandbox" button on the demo → a sandbox sim with the sim page, speed slider, knobs panel, fence drawing.
3. Watch what people do for a couple of weeks (visitor log, feedback).
4. S3: multi-ranch engine, so sandboxes get the full ranch app, and Scale 2 ranches come for free.
