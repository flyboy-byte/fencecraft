# Lessons — <board name>

Every mistake caught on this board, with when and what caught it. At bring-up and after each order, propose the ones
that would help any board as a line for the `pcb-design` skill (see its "Lessons back to the skill" section).

| Date | Stage | What went wrong or nearly did | What caught it | General? | Sent to skill |
| --- | --- | --- | --- | --- | --- |

## 2026-12-12: "11M" in SPICE is 11 milliohms
`sim/hybrid.py`'s VCAP divider was written `RVS hv 0 11M`. SPICE reads M as milli, so the store was shorted and every
case delivered ~0 J. Caught because every row showed "store left 0 V", including the no-fire DC case; bisected by
deleting one element at a time. Write `Meg`. Worth a line in the skill's simulation notes (proposed, owner's OK).
