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

## State of the work queue (2026-12-04)
PLAN §3 has one row per item with what is built, how it is checked and what is missing. Rows marked "built and
tested" have focused tests named there; the full-suite result for the final commit is its receipt in
`runs/receipts/` (local only) or HANDOFF. Things nobody has checked yet: the app cards in a browser, a trial with a
real lane, the ranch manager on the live ranch, why the live box's first move stuck (the local cause is in PLAN §3
item 1; the box itself was not looked at).

**New on 2026-12-04, not yet audited by anyone else:** the board layer `firmware/collar/src/board_hal.cpp` (radio
receive windows, GPS power pin, NVS; built, never run), the OpenCollar host shim `sim/opencollar/oc_bank.c` (flash
swapped per call), the GPS-by-time rule `Collar::need_continuous_gnss` with `gnss_mode` 1, v7's restored back margin
(`push.herd_line`, `push.step`), and the year arithmetic in `tools/ranch_year.py`.

**Worth a hard look (suspicions, unverified):** progress along a bent way jumps a few metres on the inside of a
corner (`guide.Way`); trough memory slots are matched within 8 m, so two troughs closer than that share one; the
ranch manager trusts `started` from the rotation API to tell its rotation from a person's; F7's "on her way" test
(`Herd.water_fear_of`) uses a straight walk, so a warning place round a corner of a lane may not count; the
OpenCollar bank keeps every collar in one process-wide array in the shim, so only one bank can exist at a time.

## Filing findings
`docs/audits/<model>-<topic>-<YYYY-MM-DD>.md` plus a row in the docs index. Include file and line, what is wrong, and
how to check it.
