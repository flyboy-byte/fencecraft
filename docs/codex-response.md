# Response to the Codex audit

Status 2026-11-26. Covers [codex-audit.md](codex-audit.md) (PR #1); PR #2's fixes are merged; PR #3
([feasibility assessment](codex-feasibility-assessment.md)) is context. "Proposed" below is Claude's suggestion, not a
decision. Run numbers come from the simulator, whose model values are guesses.

| # | Finding | Status | What was done / what's left |
|---|---|---|---|
| 1 | State and sampling precedence | Partly | Host tests added for GPS loss, long fix gaps, fence switch, low battery (the sim had found flapping in two of these). Left: one full transition table with table-driven tests |
| 2 | Recorded pasture traces first | **Not done** | Needs real traces: walk a fence line with a phone logging GPX. Then a replay tool runs them through the collar code |
| 3 | Staged vs active fence | Done in sim | Each run reports running / stored / unknown from what the base heard; test for a reboot across the switch time. Left: same view in the real app, three-collar partial-move test |
| 4 | Durable alert hand-off | Partly | Base no longer ACKs an event it couldn't queue for the Pi (test). Repeats are counted once; arrival delay is measured. **Left, real gap:** a Pi crash after queueing still loses it. Proposed: base ACKs only after the Pi confirms it stored the event. Event numbers restart at reboot, so identity needs the time too |
| 5 | Receiver recovery | **Open, real bug** (from reading the code) | Neither side saves the last counter it accepted. After a restart it can't authenticate a sender whose counter is past 65535, and a rebooted collar would accept a replayed old downlink. Proposed: save it on both sides |
| 6 | Release files match checked files | Done | PR #2. The stimulus `checks.json` is still empty, so release refuses until checks list the files. The pcb-design skill's copy was not changed |
| 7 | Stale bench plan and build steps | Done | Warning on the bench plan; build notes in the firmware spec and AGENTS.md |
| 8 | "No open stimulus design" claim | Done | Reworded in SPEC.md |
| 9 | Closer competitor, name collision | Noted | Added to prior-art-github.md as reported, not checked |
| 10 | Standards and energy comparisons | Partly | Caveat added in SPEC.md. Left: cite the exact manufacturer documents |
| 11 | Where it can be used, failure response | Partly | Poor-responding herd run (below). Left: trial checklist, before any animal use |
| 12 | Per-collar coverage | Done in sim | Longest silence, event delay and a base-outage scenario are in every summary |
| 13 | Events with unknown time or position | Open | Protocol change. The sim counts events with no time (the boot events) |
| 14 | Fence round trip, map to collar | Done (2026-11-27) | Golden fences: the engine encodes them, the collar's code must read each test point within 10 cm (`tests/test_fence_fixtures.py`, `test_fixtures.cpp`) |

## Scenario runs, 100 cows (2026-11-26)
| Run | Safety violations | Inside fence | Pulses | Escapes | Note |
|---|---|---|---|---|---|
| 7 days, normal herd | 0 | 99.8 % | 463 | 25 | Longest silence from any collar 36 min at 10 min reports |
| 7 days, poor-responding herd | 0 | 99.9 % | 701 | 53 | Pulses stay at 0.6-0.9 per cow per day instead of fading |
| 2 days, base off 6 h | 0 | 99.7 % | 253 | 6 | No events dropped; some arrived 6 h late |
