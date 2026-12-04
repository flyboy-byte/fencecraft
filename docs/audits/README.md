# Auditing Fencecraft: start here

A map, not a rulebook. Read anything, question anything, including this page and past decisions. The one ask: say how
you know each finding (ran it, read it, or guessing), and if you couldn't check something, say that.

## Where to look
| You want | Read |
|---|---|
| What the system is | [SPEC.md](../../SPEC.md), [manual.md](../manual.md) |
| What is built and open | [PLAN.md](../../PLAN.md), [HANDOFF.md](../../HANDOFF.md) |
| Why something is the way it is | [decisions.md](../decisions.md) ("Live now" first; rows can be challenged) |
| Past audits | this folder, indexed in [docs/README.md](../README.md#audits--current-reviews-older-ones-historyaudits) |

Docs can be stale. Where a doc and the code or a test disagree, trust what you can run, and report the doc.

## Checking things
```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests
.venv/bin/pytest -q -m "not db and not native and not browser"   # fast
tools/check.sh                                                   # everything, about 10 min, needs Docker or OP_TEST_DB
```

## The 2026-12-03 batch: what is and isn't proven
**Test record:** firmware 47, 0 failed. One full Python run: 260 passed, 2 failed, 8 skipped (Chromium). Both failures
were stale expectations (a restore-message test, a generated file); fixed, and only those two files were rerun.
There is **no release receipt** for this commit, so run `tools/check.sh` before any deploy. Nothing deployed.

| Change | Where | Evidence | Not checked |
|---|---|---|---|
| F7 water memory | `sim/opsim/cattle/` (`water_for`, `learning.hear`) | unit test of the choice only | learning from a real warning; that it unsticks the live move; cow scores, F1, F2 not rerun |
| Live move stuck: cause | live DB and sim status read 2026-12-03 | **inferred** from cow positions, trough places and the nearest-water code | not reproduced in a local run |
| F11 pulse state | `collar.cpp` (flag 128), `ui.js` `pulseAvailability`, `views.js` | builds; existing tests | no test of the flag or the card; not seen in a browser |
| F20 fence numbers | `fences.py` `_free_version` | existing tests | no wrap-around test |
| F22 counter ceiling | `base_radio.cpp`, `base/agent/core.py` | firmware test of the stop | the Pi topping up the range |
| Temporary report rate | `Config.ttl_q`, `collar.cpp`, `moves.py` | firmware test of expiry | reboot mid-move; the engine does not resend after a collar drops it |
| F27 weather traces | `weather.py`, `sim/weather/*.csv` (synthetic) | same trace gives same samples | restart/restore; whether "cold-no-charge" really stops charging |
| F6 | `fit.py` default step 1 s | none | dt 1 against 5 never compared |
| Move screen: v6/v7, report rate | `app/web/move.js` | none | not opened in a browser |
| Trial `--water front` | `tools/herd_move_trial.py` | none | never run; v7 not tuned |
| F29 ranch manager A-B | `tools/ranch_manager.py` | test of `decide()` only | never run against an engine; no field tasks (slice C) |

**Not built:** lane-following cut, collar warn-on-time-to-line, F8 refit, F24 cow side, F14 OpenCollar, F3 check,
W2 phone walk.

**Worth a hard look (suspicions, unverified):** water memory is kept by trough order, so removing a trough mark could
move it to the wrong trough; after `ttl_q` expires the engine may expect faster reports than the collar sends; fence
numbers held only by an offline collar's stored-but-not-running fence are not in `_free_version`'s held set.

## Filing findings
`docs/audits/<model>-<topic>-<YYYY-MM-DD>.md` plus a row in the docs index. Include file and line, what is wrong, and
how to check it.
